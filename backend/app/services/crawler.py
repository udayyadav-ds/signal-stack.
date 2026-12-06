import hashlib
from datetime import datetime, timezone
from urllib.parse import urlparse
import urllib.robotparser
import httpx
from bs4 import BeautifulSoup

USER_AGENT = "SignalStackBot/1.0 (Educational/Research)"

def _can_crawl(url: str) -> tuple[bool, str]:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False, "Invalid or non-HTTP URL"
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    rp = urllib.robotparser.RobotFileParser()
    try:
        rp.set_url(robots_url)
        rp.read()
        if not rp.can_fetch(USER_AGENT, url):
            return False, "Disallowed by robots.txt"
    except Exception:
        pass
    return True, "Allowed"

async def crawl_source_url(company_id: str, source_id: str, category: str, source_name: str, url: str) -> dict:
    allowed, reason = _can_crawl(url)
    now = datetime.now(timezone.utc)
    if not allowed:
        return {
            "ok": False,
            "health_status": "Blocked/Restricted",
            "reason": reason,
            "crawled_at": now,
            "records": [],
        }

    try:
        async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
            resp = await client.get(url, headers={"User-Agent": USER_AGENT})
        if resp.status_code >= 400:
            health = "Dead/404" if resp.status_code in (404, 410) else f"HTTP {resp.status_code}"
            return {
                "ok": False,
                "health_status": health,
                "reason": f"Upstream returned HTTP {resp.status_code}",
                "crawled_at": now,
                "records": [],
            }

        soup = BeautifulSoup(resp.text, "lxml")
        records = []

        # Extract RSS/Atom <item> or <entry> blocks when present
        entries = soup.find_all(["item", "entry"])[:5]
        if entries:
            for idx, item in enumerate(entries):
                title_el = item.find("title")
                link_el = item.find("link")
                desc_el = item.find(["description", "summary", "content"])
                title = title_el.get_text(" ", strip=True) if title_el else f"{source_name} item {idx + 1}"
                link = ""
                if link_el:
                    link = link_el.get("href") or link_el.get_text(" ", strip=True)
                link = (link or str(resp.url)).strip()
                snippet = BeautifulSoup(desc_el.get_text(" ", strip=True), "html.parser").get_text(" ", strip=True)[:350] if desc_el else title
                raw_key = f"{company_id}|{source_id}|{title}|{link}|{snippet}"
                content_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
                records.append({
                    "title": title[:220],
                    "content_hash": content_hash,
                    "evidence_snippet": snippet or title,
                    "source_url": link if link.startswith(("http://", "https://")) else str(resp.url),
                    "published_at": now,
                    "category": category,
                    "is_verified": True,
                })
        else:
            page_title = (soup.title.string or source_name).strip() if soup.title and soup.title.string else source_name
            blocks = [
                el.get_text(" ", strip=True)
                for el in soup.find_all(["h1", "h2", "h3", "p"])
                if len(el.get_text(" ", strip=True)) > 45
            ][:3]
            for idx, block in enumerate(blocks):
                raw_key = f"{company_id}|{source_id}|{idx}|{block[:250]}"
                content_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
                records.append({
                    "title": f"{page_title[:140]} — Excerpt {idx + 1}",
                    "content_hash": content_hash,
                    "evidence_snippet": block[:350],
                    "source_url": str(resp.url),
                    "published_at": now,
                    "category": category,
                    "is_verified": True,
                })

        return {
            "ok": True,
            "health_status": "Healthy",
            "reason": "Fetched and parsed public content",
            "crawled_at": now,
            "records": records,
        }
    except Exception as exc:
        return {
            "ok": False,
            "health_status": "Fetch Error",
            "reason": f"{type(exc).__name__}: {exc}",
            "crawled_at": now,
            "records": [],
        }
