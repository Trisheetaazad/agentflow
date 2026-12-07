"""Read public web pages while preventing DNS-rebinding and private-network fetches."""
import http.client
import ipaddress
import socket
import ssl
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

MAX_BYTES = 1_000_000
USER_AGENT = 'AgentFlowDemoBot/1.0'

class UnsafeURL(ValueError):
    pass

class _PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, ip, timeout):
        super().__init__(host, 443, timeout=timeout, context=ssl.create_default_context())
        self._ip = ip
    def connect(self):
        raw = socket.create_connection((self._ip, 443), self.timeout)
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except BaseException:
            raw.close()
            raise

class _PinnedHTTP(http.client.HTTPConnection):
    def __init__(self, host, ip, timeout):
        super().__init__(host, 80, timeout=timeout)
        self._ip = ip
    def connect(self):
        self.sock = socket.create_connection((self._ip, 80), self.timeout)

def validate(url):
    try:
        p = urlsplit(url)
        if p.scheme not in ('http', 'https') or not p.hostname or p.username or p.password:
            raise UnsafeURL('Enter a public HTTP or HTTPS URL without credentials.')
        if p.port not in (None, 443 if p.scheme == 'https' else 80):
            raise UnsafeURL('Only standard web ports are supported.')
        host = p.hostname.encode('idna').decode('ascii').lower().rstrip('.')
        if len(host) > 253 or host == 'localhost' or host.endswith('.localhost'):
            raise UnsafeURL('Enter a public website.')
        infos = socket.getaddrinfo(host, p.port or (443 if p.scheme == 'https' else 80), type=socket.SOCK_STREAM)
        addresses = list(dict.fromkeys(info[4][0] for info in infos))
        if not addresses or any(not ipaddress.ip_address(ip).is_global or ipaddress.ip_address(ip).is_multicast or ipaddress.ip_address(ip).is_reserved for ip in addresses):
            raise UnsafeURL('Only public internet addresses are allowed.')
        return p, host, addresses
    except (ValueError, OSError, UnicodeError) as exc:
        if isinstance(exc, UnsafeURL):
            raise
        raise UnsafeURL('The website address could not be validated.') from exc

def fetch(url, *, redirects=3, allowed=None):
    for _ in range(redirects + 1):
        p, host, addresses = validate(url)
        if allowed is not None and not allowed(url):
            raise UnsafeURL('Redirect is outside the permitted website or blocked by robots.txt.')
        conn = (_PinnedHTTPS if p.scheme == 'https' else _PinnedHTTP)(host, addresses[0], 8)
        try:
            path = p.path or '/'
            if p.query:
                path += '?' + p.query
            conn.request('GET', path, headers={'Host': host, 'User-Agent': USER_AGENT, 'Accept': 'text/html,text/plain;q=0.9', 'Connection': 'close'})
            response = conn.getresponse()
            if response.status in (301, 302, 303, 307, 308):
                location = response.getheader('Location')
                if not location:
                    raise UnsafeURL('Invalid redirect.')
                url = urljoin(url, location)
                continue
            if response.status != 200:
                raise UnsafeURL(f'Website returned HTTP {response.status}.')
            content_type = response.getheader('Content-Type', '').lower()
            data = response.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise UnsafeURL('The page is too large.')
            return url, content_type, data.decode('utf-8', errors='replace')
        finally:
            conn.close()
    raise UnsafeURL('Too many redirects.')

class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ignored = 0
        self.parts = []
    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'noscript', 'svg'):
            self.ignored += 1
    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'noscript', 'svg') and self.ignored:
            self.ignored -= 1
    def handle_data(self, data):
        if not self.ignored and data.strip():
            self.parts.append(data.strip())

def read_page(url):
    p, host, _ = validate(url)
    robots_url = f'{p.scheme}://{host}/robots.txt'
    try:
        final, _, robots = fetch(robots_url, allowed=lambda target: urlsplit(target).hostname == host and urlsplit(target).scheme == p.scheme)
        if urlsplit(final).hostname != host:
            raise UnsafeURL('The robots.txt file redirects to another host.')
    except UnsafeURL as exc:
        if str(exc) != 'Website returned HTTP 404.':
            raise UnsafeURL('Could not check website crawling permissions.') from exc
        robots = ''
    parser = RobotFileParser()
    parser.parse(robots.splitlines())
    if not parser.can_fetch(USER_AGENT, url):
        raise UnsafeURL('This website does not allow this demo to read the page.')
    final, content_type, body = fetch(url, allowed=lambda target: urlsplit(target).hostname == host and urlsplit(target).scheme == p.scheme and parser.can_fetch(USER_AGENT, target))
    # A redirect may have different robots rules; do not fetch across origins unchecked.
    if urlsplit(final).hostname != host or urlsplit(final).scheme != p.scheme:
        raise UnsafeURL('Redirects to a different website are not supported.')
    if not parser.can_fetch(USER_AGENT, final):
        raise UnsafeURL('The redirected page does not permit this demo.')
    if 'text/html' not in content_type and 'text/plain' not in content_type:
        raise UnsafeURL('The website did not return an HTML or text page.')
    if 'text/html' in content_type:
        text = _Text()
        text.feed(body)
        body = '\n'.join(text.parts)
    if not body.strip():
        raise UnsafeURL('No readable text was found on the page.')
    return {'url': final, 'text': body[:30000]}
