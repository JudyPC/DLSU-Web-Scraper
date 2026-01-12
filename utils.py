import re
from urllib.parse import urljoin, urlparse

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

ROOT_DOMAIN = "dlsu.edu.ph"


def allowed(link: str) -> bool:
    #accepts in-domain only
    try:
        p = urlparse(link)
        return (
            p.scheme in ("http", "https")
            and p.hostname
            and p.hostname.endswith(ROOT_DOMAIN)
        )
    except Exception:
        return False


def absolutise(current_url: str, href: str) -> str | None:
    #if url absolute
    if not href:
        return None
    joined = urljoin(current_url, href)
    return joined if allowed(joined) else None
