"""Gmail delivery for consultation requests made through Trisheeta's portfolio agent."""
import base64
from email.message import EmailMessage
from email.utils import parseaddr
import os
from urllib.parse import urlsplit

import requests

PORTFOLIO_EMAIL = 'trisheetaazad@gmail.com'
PORTFOLIO_HOST = 'trisheetaazad.github.io'
PORTFOLIO_PATH = '/portfolio'
GMAIL_CONFIG = ('GMAIL_CLIENT_ID', 'GMAIL_CLIENT_SECRET', 'GMAIL_REFRESH_TOKEN', 'GMAIL_SENDER')


class BookingEmailError(RuntimeError):
    pass


class BookingEmailNotConfigured(BookingEmailError):
    pass


class BookingEmailDeliveryError(BookingEmailError):
    pass


def is_portfolio_source(url):
    try:
        parsed = urlsplit(str(url))
        return (
            parsed.scheme.lower() == 'https'
            and parsed.hostname is not None
            and parsed.hostname.lower() == PORTFOLIO_HOST
            and parsed.port in (None, 443)
            and parsed.path.rstrip('/') == PORTFOLIO_PATH
            and not parsed.query
            and not parsed.fragment
            and parsed.username is None
            and parsed.password is None
        )
    except ValueError:
        return False


def gmail_is_configured():
    if not all(os.getenv(name, '').strip() for name in GMAIL_CONFIG):
        return False
    sender = os.getenv('GMAIL_SENDER', '').strip()
    return parseaddr(sender)[1].lower() == sender.lower()


def send_portfolio_booking_email(appointment):
    if not gmail_is_configured():
        raise BookingEmailNotConfigured(
            'Gmail booking notifications are not configured in Vercel.'
        )

    sender = os.environ['GMAIL_SENDER'].strip()
    if parseaddr(sender)[1].lower() != sender.lower():
        raise BookingEmailNotConfigured('GMAIL_SENDER must be a single email address.')

    message = EmailMessage()
    message['From'] = sender
    message['To'] = PORTFOLIO_EMAIL
    message['Subject'] = 'New portfolio consultation request'
    message.set_content(
        'A visitor submitted a consultation request through the portfolio voice agent.\n\n'
        'This is not a confirmed appointment. No calendar was checked or reserved.\n\n'
        f"Name: {appointment['name']}\n"
        f"Phone: {appointment['phone']}\n"
        f"Requested time (UTC): {appointment['start']}\n"
        f"Call reference: {appointment['call_id']}\n\n"
        'Please contact the visitor directly to confirm availability.'
    )
    raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode('ascii').rstrip('=')
    form = {
        'client_id': os.environ['GMAIL_CLIENT_ID'],
        'client_secret': os.environ['GMAIL_CLIENT_SECRET'],
        'refresh_token': os.environ['GMAIL_REFRESH_TOKEN'],
        'grant_type': 'refresh_token',
    }

    try:
        token_response = requests.post(
            'https://oauth2.googleapis.com/token',
            data=form,
            timeout=10,
        )
    except requests.RequestException as exc:
        raise BookingEmailDeliveryError('Could not connect to Google OAuth.') from exc
    if token_response.status_code != 200:
        raise BookingEmailDeliveryError(
            f'Google OAuth rejected the Gmail credentials (HTTP {token_response.status_code}).'
        )
    try:
        access_token = token_response.json().get('access_token')
    except (AttributeError, ValueError) as exc:
        raise BookingEmailDeliveryError('Google OAuth returned an invalid response.') from exc
    if not isinstance(access_token, str) or not access_token:
        raise BookingEmailDeliveryError('Google OAuth did not return an access token.')

    try:
        response = requests.post(
            'https://gmail.googleapis.com/gmail/v1/users/me/messages/send',
            headers={'Authorization': f'Bearer {access_token}'},
            json={'raw': raw_message},
            timeout=10,
        )
    except requests.RequestException as exc:
        raise BookingEmailDeliveryError('Could not connect to the Gmail API.') from exc
    if response.status_code not in (200, 202):
        raise BookingEmailDeliveryError(
            f'Gmail did not accept the notification (HTTP {response.status_code}).'
        )
