"""Read-only, exact-URL source fetcher; no redirect, proxy or tool execution."""
import http.client, socket, ssl, ipaddress, re, threading, time
from html.parser import HTMLParser
from urllib.parse import urlsplit
from .catalog import ALLOWED

def validate_url(url):
    if not isinstance(url,str) or url not in ALLOWED:
        raise ValueError("Select an exact organizer URL from the NEXORA source catalog.")
    return url

def public_address(value):
    try:
        ip = ipaddress.ip_address(value)
        if ip.version == 6 and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        return ip.is_global and not ip.is_multicast and not ip.is_reserved
    except ValueError:
        return False

class PageText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden = []
        self.parts = []
    def handle_starttag(self, tag, attrs):
        if tag in {"style","script","noscript","svg","template","iframe","head"}:
            self.hidden.append(tag)
    def handle_endtag(self, tag):
        if self.hidden and self.hidden[-1] == tag:
            self.hidden.pop()
    def handle_data(self, text):
        if not self.hidden and text.strip():
            self.parts.append(" ".join(text.split()))

class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, address):
        super().__init__(host, timeout=3, context=ssl.create_default_context())
        self.address = address
    def connect(self):
        raw = socket.create_connection((self.address, self.port), self.timeout)
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except Exception:
            raw.close()
            raise

def read_official(url):
    u = urlsplit(validate_url(url))
    addresses = dict.fromkeys(row[4][0] for row in socket.getaddrinfo(u.hostname,443,type=socket.SOCK_STREAM))
    if not addresses or not all(map(public_address,addresses)):
        raise ValueError("Source address unavailable or outside public address space.")
    connection = PinnedHTTPS(u.hostname,next(iter(addresses)))
    try:
        connection.request("GET",u.path or "/",headers={"Accept":"text/html, text/plain","Accept-Encoding":"identity","User-Agent":"NEXORA Evidence Reader/1.0"})
        r = connection.getresponse()
        if r.status != 200:
            raise ValueError(f"Source returned HTTP {r.status}; redirects are not followed.")
        mime = r.headers.get_content_type()
        if mime not in {"text/html","text/plain"} or r.getheader("Content-Encoding","identity") != "identity":
            raise ValueError("Unsupported source representation.")
        deadline = time.monotonic() + 4
        data = bytearray()
        while time.monotonic() < deadline:
            chunk = r.read1(16_384)
            if not chunk: break
            data.extend(chunk)
            if len(data) > 650_000: raise ValueError("Source is over the download limit.")
        else: raise TimeoutError("Source download exceeded its time budget.")
        content = bytes(data).decode(r.headers.get_content_charset() or "utf-8", errors="replace")
        if mime == "text/html":
            p = PageText(); p.feed(content)
            # Retain bounded display-only evidence near claim keywords.
            relevant = [part[:250] for part in p.parts if re.search(r'deadline|eligible|appli|scholar|student|invest|deadline|fee|cost',part,re.I)]
            return relevant[:14]
        return [" ".join(line.split())[:250] for line in content.splitlines() if line.strip()][:14]
    finally:
        connection.close()
