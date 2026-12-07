import base64
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from email import policy
from email.parser import BytesParser
import unittest
from unittest.mock import patch

from workflow import booking
from workflow.booking_email import (
    BookingEmailDeliveryError,
    BookingEmailNotConfigured,
    is_portfolio_source,
    send_portfolio_booking_email,
)
from workflow.booking_requests import notify_owner, register_request


class Response:
    def __init__(self, status_code, body=None):
        self.status_code = status_code
        self.body = body or {}

    def json(self):
        return self.body


class BookingEmailTests(unittest.TestCase):
    def test_portfolio_source_requires_exact_https_url(self):
        self.assertTrue(is_portfolio_source('https://trisheetaazad.github.io/portfolio/'))
        for url in (
            'http://trisheetaazad.github.io/portfolio/',
            'https://trisheetaazad.github.io/portfolio/other',
            'https://trisheetaazad.github.io/portfolio/?next=other',
            'https://trisheetaazad.github.io.evil.example/portfolio/',
            'https://user@trisheetaazad.github.io/portfolio/',
        ):
            with self.subTest(url=url):
                self.assertFalse(is_portfolio_source(url))

    @patch.dict('os.environ', {
        'GMAIL_CLIENT_ID': 'client-id',
        'GMAIL_CLIENT_SECRET': 'client-secret',
        'GMAIL_REFRESH_TOKEN': 'refresh-token',
        'GMAIL_SENDER': 'trisheetaazad@gmail.com',
    }, clear=True)
    @patch('workflow.booking_email.requests.post')
    def test_sends_unconfirmed_request_to_fixed_owner(self, post):
        post.side_effect = [
            Response(200, {'access_token': 'access-token'}),
            Response(200, {'id': 'gmail-message-id'}),
        ]
        send_portfolio_booking_email({
            'name': 'Visitor Example',
            'phone': '5550100',
            'start': '2026-03-01T10:00:00+00:00',
            'call_id': 'call-reference',
        })

        self.assertEqual(post.call_count, 2)
        self.assertEqual(post.call_args_list[0].args[0], 'https://oauth2.googleapis.com/token')
        self.assertEqual(post.call_args_list[1].args[0], 'https://gmail.googleapis.com/gmail/v1/users/me/messages/send')
        self.assertEqual(post.call_args_list[1].kwargs['headers']['Authorization'], 'Bearer access-token')
        encoded = post.call_args_list[1].kwargs['json']['raw']
        raw = base64.urlsafe_b64decode(encoded + '=' * (-len(encoded) % 4))
        message = BytesParser(policy=policy.default).parsebytes(raw)
        self.assertEqual(message['To'], 'trisheetaazad@gmail.com')
        self.assertIn('not a confirmed appointment', message.get_content())
        self.assertIn('Visitor Example', message.get_content())

    @patch.dict('os.environ', {}, clear=True)
    @patch('workflow.booking_email.requests.post')
    def test_missing_oauth_configuration_fails_before_network(self, post):
        with self.assertRaises(BookingEmailNotConfigured):
            send_portfolio_booking_email({})
        post.assert_not_called()

    @patch.dict('os.environ', {
        'GMAIL_CLIENT_ID': 'client-id',
        'GMAIL_CLIENT_SECRET': 'client-secret',
        'GMAIL_REFRESH_TOKEN': 'refresh-token',
        'GMAIL_SENDER': 'Trisheeta <trisheetaazad@gmail.com>',
    }, clear=True)
    @patch('workflow.booking_email.requests.post')
    def test_invalid_sender_blocks_configuration_and_send(self, post):
        from workflow.booking_email import gmail_is_configured

        self.assertFalse(gmail_is_configured())
        with self.assertRaises(BookingEmailNotConfigured):
            send_portfolio_booking_email({})
        post.assert_not_called()

    @patch.dict('os.environ', {
        'GMAIL_CLIENT_ID': 'client-id',
        'GMAIL_CLIENT_SECRET': 'client-secret',
        'GMAIL_REFRESH_TOKEN': 'refresh-token',
        'GMAIL_SENDER': 'trisheetaazad@gmail.com',
    }, clear=True)
    @patch('workflow.booking_email.requests.post')
    def test_gmail_rejection_is_reported_as_delivery_failure(self, post):
        post.side_effect = [Response(200, {'access_token': 'access-token'}), Response(403)]
        with self.assertRaises(BookingEmailDeliveryError):
            send_portfolio_booking_email({
                'name': 'Visitor Example',
                'phone': '5550100',
                'start': '2026-03-01T10:00:00+00:00',
                'call_id': 'call-reference',
            })


class MemoryStore:
    def __init__(self, state):
        self.state = state

    @contextmanager
    def locked_key(self, _key):
        yield self.state


class BookingRequestTests(unittest.TestCase):
    def test_failed_email_can_be_retried_without_duplicate_after_success(self):
        state = {'appointments': [], 'opt_outs': []}
        item = booking.appointment(
            'Visitor Example',
            '5550100',
            (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
            'call-reference',
        )
        item.update(status='pending_confirmation', reminders=[])
        saved = register_request(state, item, notify_owner=True)
        store = MemoryStore(state)

        with patch(
            'workflow.booking_requests.send_portfolio_booking_email',
            side_effect=[BookingEmailDeliveryError('temporary failure'), None],
        ) as send:
            with self.assertRaises(BookingEmailDeliveryError):
                notify_owner(store, 'session-key', saved['id'])
            self.assertEqual(saved['email_status'], 'failed')
            self.assertEqual(notify_owner(store, 'session-key', saved['id']), 'sent')
            self.assertEqual(notify_owner(store, 'session-key', saved['id']), 'sent')
            self.assertEqual(send.call_count, 2)
        self.assertEqual(saved['status'], 'pending_confirmation')

    def test_expired_sending_lease_can_be_retried(self):
            state = {'appointments': [{
                'id': 'request-1',
                'email_status': 'sending',
                'email_attempted_at': (datetime.now(timezone.utc) - timedelta(minutes=6)).isoformat(),
            }]}
            with patch('workflow.booking_requests.send_portfolio_booking_email') as send:
                self.assertEqual(notify_owner(MemoryStore(state), 'session-key', 'request-1'), 'sent')
                send.assert_called_once()


if __name__ == '__main__':
    unittest.main()
