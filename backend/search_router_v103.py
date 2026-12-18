"""Prefer documented accountless search & first-party agenda; never add a billed fallback."""
from .search_extra_v103 import search_extra
def route_search(query,tags=None):
    return search_extra(query,tags)
