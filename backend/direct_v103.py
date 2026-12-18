"""Explicit public document analysis with the same URL, robots and TLS policy as live research."""
from datetime import datetime,timezone
import time
from urllib.parse import urlsplit
from .discovery import safe_url,_network_with_retry,_parser,_row,_stamp
from .robots_v103 import fresh,remember
from .incident_v102 import SourceFailure

def read_direct(url, *, fetch=None, clock=None):
    approved=safe_url(url)
    deadline=time.monotonic()+23
    host=urlsplit(approved).hostname
    read=fetch or (lambda u:_network_with_retry(u,deadline))
    policy=None if fetch else fresh(host)
    if policy is None:
        policy_url=safe_url(f"https://{host}/robots.txt",robots=True)
        try:
            body=read(policy_url)
            if fetch:
                from .robots_v103 import Policy
                policy=Policy(body)
            else:
                policy=remember(host,body)
        except ValueError:
            raise SourceFailure("ROBOTS_UNREADABLE") from None
    if not policy.can_fetch("NEXORA",approved):
        raise SourceFailure("ROBOTS_DISALLOWED")
    source=_row(approved,"Organizer source",_parser(read(approved)),"",_stamp(clock))
    if fetch: source.update(mode="fixture",provenance="Controlled fixture; no live retrieval")
    companion="https://aicommunitydays.ai/hackathon"
    if approved.rstrip("/")=="https://aicommunitydays.ai/hackathon/morocco" and policy.can_fetch("NEXORA",companion):
        try:
            related=_parser(read(companion))
            source["companion"]={"url":companion,"text":"\n".join(related.lines)[:18000],"observed_on":_stamp(clock)}
        except (OSError,ValueError,SourceFailure):
            # No claimed exact hour when the same-organizer corroboration is inaccessible.
            pass
    return source
