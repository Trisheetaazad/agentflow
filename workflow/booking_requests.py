"""Persistence and owner-email delivery for appointment requests."""
from datetime import datetime, timedelta, timezone

from workflow import booking
from workflow.booking_email import BookingEmailError, send_portfolio_booking_email

EMAIL_SEND_LEASE = timedelta(minutes=5)


def register_request(state, item, notify_owner):
    saved = booking.add(state, item)
    if notify_owner and 'email_status' not in saved:
        saved['email_status'] = 'pending'
    return saved


def notify_owner(store, session_key, appointment_id):
    now = datetime.now(timezone.utc)
    with store.locked_key(session_key) as state:
        item = next((row for row in state['appointments'] if row['id'] == appointment_id), None)
        if not item:
            raise booking.BookingError('Appointment request not found.')
        if item.get('email_status') == 'sent':
            return 'sent'
        if item.get('email_status') == 'sending':
            try:
                attempted_at = datetime.fromisoformat(item['email_attempted_at'])
            except (KeyError, TypeError, ValueError):
                attempted_at = None
            if attempted_at and attempted_at.tzinfo is None:
                attempted_at = attempted_at.replace(tzinfo=timezone.utc)
            if attempted_at and now - attempted_at < EMAIL_SEND_LEASE:
                return 'sending'
        item['email_status'] = 'sending'
        item['email_attempted_at'] = now.isoformat()
        notification = item.copy()

    try:
        send_portfolio_booking_email(notification)
    except BookingEmailError:
        with store.locked_key(session_key) as state:
            item = next((row for row in state['appointments'] if row['id'] == appointment_id), None)
            if item:
                item['email_status'] = 'failed'
        raise

    with store.locked_key(session_key) as state:
        item = next((row for row in state['appointments'] if row['id'] == appointment_id), None)
        if not item:
            raise booking.BookingError('Appointment request disappeared before notification completed.')
        item['email_status'] = 'sent'
        item['email_sent_at'] = datetime.now(timezone.utc).isoformat()
    return 'sent'
