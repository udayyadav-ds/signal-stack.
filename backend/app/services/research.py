from urllib.parse import urlparse
import urllib.robotparser
import httpx
from bs4 import BeautifulSoup

USER_AGENT = "SignalStackBot/1.0 (Educational/Research)"

def _allowed_by_robots(url: str) -> bool:
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        return False
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    rp = urllib.robotparser.RobotFileParser()
    try:
        with httpx.Client(timeout=4.0, follow_redirects=True) as client:
            resp = client.get(robots_url, headers={"User-Agent": USER_AGENT})
        if resp.status_code == 200:
            rp.parse(resp.text.splitlines())
            return rp.can_fetch(USER_AGENT, url)
        return True
    except Exception:
        return True

async def run_initial_research(company_name: str, url: str) -> dict:
    verified_facts = []
    assumptions = []
    page_summary = ""
    fetch_status = "not_attempted"

    if not url.startswith(("http://", "https://")):
        url = f"https://{url}"

    if not _allowed_by_robots(url):
        fetch_status = "blocked_by_robots_txt"
        assumptions.append({
            "claim": f"{company_name} operates on {url} and targets domain-relevant buyers.",
            "reason": "robots.txt disallowed automated fetching; treated as unverified assumption."
        })
    else:
        try:
            async with httpx.AsyncClient(timeout=5.0, follow_redirects=True) as client:
                resp = await client.get(url, headers={"User-Agent": USER_AGENT})
            fetch_status = f"http_{resp.status_code}"
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                title = (soup.title.string or "").strip() if soup.title and soup.title.string else ""
                meta_desc = ""
                meta_tag = soup.find("meta", attrs={"name": "description"})
                if meta_tag and meta_tag.get("content"):
                    meta_desc = str(meta_tag["content"]).strip()

                headings = [h.get_text(" ", strip=True) for h in soup.find_all(["h1", "h2"]) if h.get_text(" ", strip=True)][:6]
                paragraphs = [p.get_text(" ", strip=True) for p in soup.find_all("p") if len(p.get_text(" ", strip=True)) > 40][:6]
                page_summary = " ".join(paragraphs)[:1200]

                if title:
                    verified_facts.append({"claim": f"Page title: {title}", "source_url": str(resp.url)})
                if meta_desc:
                    verified_facts.append({"claim": f"Meta description: {meta_desc}", "source_url": str(resp.url)})
                for h in headings[:3]:
                    verified_facts.append({"claim": f"Headline/section: {h}", "source_url": str(resp.url)})
                if paragraphs:
                    verified_facts.append({"claim": f"Public copy excerpt: {paragraphs[0][:240]}", "source_url": str(resp.url)})
            else:
                assumptions.append({
                    "claim": f"Live fetch returned HTTP {resp.status_code} for {url}.",
                    "reason": "Public page could not be parsed directly; initial profile relies on URL/name context."
                })
        except Exception as exc:
            fetch_status = f"timeout_or_{type(exc).__name__}"
            assumptions.append({
                "claim": f"Timed out or failed fetching {url} ({type(exc).__name__}).",
                "reason": "Network timeout or connection restriction during initial fetch; logged as limitation/assumption."
            })

    assumptions.extend([
        {
            "claim": f"{company_name} has a primary core product/service and 1-2 highest-value customer segments.",
            "reason": "Inferred from company setup; requires founder confirmation in the 10-question interview."
        },
        {
            "claim": f"Competitors include both direct alternatives and substitutes addressing {company_name}'s core workflow.",
            "reason": "Standard market assumption pending interview and Signal Stack validation."
        }
    ])

    return {
        "company_name": company_name,
        "url": url,
        "fetch_status": fetch_status,
        "page_summary": page_summary,
        "verified_facts": verified_facts,
        "assumptions": assumptions,
    }
