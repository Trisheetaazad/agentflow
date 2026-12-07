import hashlib
import ipaddress
import json
import socket
import time
from collections import deque
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urldefrag
from urllib.robotparser import RobotFileParser

import requests
import trafilatura
from bs4 import BeautifulSoup

USER_AGENT = 'OnboardingDemoBot/1.0'
KEYWORDS = ('service', 'pricing', 'price', 'menu', 'treatment', 'about', 'contact', 'faq', 'hours', 'book', 'policy', 'policies')
MAX_BYTES = 8_000_000

def validate_url(url, host=None):
    parts = urlsplit(url)
    if parts.scheme not in ('http', 'https') or not parts.hostname or parts.username or parts.password:
        raise ValueError('Use a public http or https website URL without credentials.')
    if host and parts.hostname.lower() != host:
        raise ValueError('Redirect or link leaves the original host.')
    try:
        addresses = socket.getaddrinfo(parts.hostname, parts.port or (443 if parts.scheme == 'https' else 80), type=socket.SOCK_STREAM)
    except (OSError, ValueError) as exc:
        raise ValueError(f'Cannot resolve host: {exc}') from exc
    if not addresses or any(not ipaddress.ip_address(x[4][0]).is_global for x in addresses):
        raise ValueError('Only publicly routable hosts are allowed.')
    return parts.hostname.lower()

def fetch(url, host, parser=None):
    # Do not follow redirects automatically: each destination must pass the same checks.
    for _ in range(5):
        validate_url(url, host)
        if parser is not None and not parser.can_fetch(USER_AGENT, url):
            raise ValueError("Redirect destination disallowed by robots.txt.")
        with requests.get(url, headers={'User-Agent': USER_AGENT}, timeout=15, allow_redirects=False, stream=True) as r:
            if r.is_redirect:
                url = urljoin(url, r.headers['Location'])
                continue
            r.raise_for_status()
            content = bytearray()
            for chunk in r.iter_content(16384):
                content.extend(chunk)
                if len(content) > MAX_BYTES:
                    raise ValueError('Page exceeds 8 MB limit.')
            return url, bytes(content), r.headers.get('Content-Type', '')
    raise ValueError('Too many redirects.')

def crawl(url, directory, limit=15, delay=1):
    host = validate_url(url)
    origin = f'{urlsplit(url).scheme}://{urlsplit(url).netloc}'
    robots_url = origin + '/robots.txt'
    parser = RobotFileParser()
    parser.set_url(robots_url)
    try:
        _, body, _ = fetch(robots_url, host)
        parser.parse(body.decode('utf-8', errors='replace').splitlines())
    except requests.HTTPError as exc:
        if exc.response.status_code in (401, 403):
            raise ValueError('robots.txt denies access (HTTP 401/403).') from exc
        if exc.response.status_code != 404:
            raise ValueError('Could not check robots.txt; try again later.') from exc
        parser.parse([])
    except (requests.RequestException, ValueError) as exc:
        raise ValueError(f'Could not check robots.txt: {exc}') from exc
    directory.mkdir(parents=True, exist_ok=True)
    queue = deque([urldefrag(url)[0]])
    seen, pages = set(), []
    while queue and len(pages) < limit:
        current = queue.popleft()
        if current in seen:
            continue
        seen.add(current)
        if not parser.can_fetch(USER_AGENT, current):
            print(f'Skipping disallowed page: {current}')
            continue
        time.sleep(max(delay, parser.crawl_delay(USER_AGENT) or 0))
        try:
            final, content, content_type = fetch(current, host, parser)
            if final != current and not parser.can_fetch(USER_AGENT, final):
                print(f'Skipping redirected page disallowed by robots.txt: {final}')
                continue
            if 'html' not in content_type.lower():
                continue
            html = content.decode('utf-8', errors='replace')
            soup = BeautifulSoup(html, 'html.parser')
            for tag in soup.select('script, style, nav, footer, header'):
                tag.decompose()
            cleaned = trafilatura.extract(html, include_tables=True) or soup.get_text(' ', strip=True)
            if not cleaned.strip():
                continue
            filename = hashlib.sha256(final.encode()).hexdigest()[:16] + '.txt'
            (directory / filename).write_text(cleaned, encoding='utf-8')
            pages.append({'url': final, 'file': filename})
            print(f'[{len(pages)}/{limit}] {final}')
            # Links from raw HTML, including navigation links.
            for a in BeautifulSoup(html, 'html.parser').select('a[href]'):
                link = urldefrag(urljoin(final, a['href']))[0]
                p = urlsplit(link)
                label = (p.path + ' ' + a.get_text(' ', strip=True)).lower()
                if p.scheme in ('http','https') and p.hostname and p.hostname.lower() == host and any(k in label for k in KEYWORDS) and link not in seen:
                    queue.append(link)
        except (requests.RequestException, ValueError) as exc:
            print(f'Could not fetch {current}: {exc}')
    (directory / 'manifest.json').write_text(json.dumps(pages, indent=2), encoding='utf-8')
    if not pages:
        raise ValueError('No readable pages found. The site may block crawlers or require JavaScript.')
    return pages
