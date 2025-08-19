# ## elza_mini/core/web.py | 18:20 - 16. aug. 2025.
from __future__ import annotations
import urllib.parse, requests

UA = {"User-Agent": "Elza-Mini/1.0 (+windows; tkinter)"}

def wiki_search(query: str, lang: str = "lv") -> dict | None:
    """
    Atgriež dict: {title, url, extract, lang} vai None, ja nav atrasts.
    1) Mēģina nosaukuma meklēšanu; 2) Ja nav, mēģina summary pēc ievadītā nosaukuma.
    """
    q = (query or "").strip()
    if not q: 
        return None

    # 1) Title search → atrodam "key"
    try:
        s_url = f"https://{lang}.wikipedia.org/w/rest.php/v1/search/title?q=" + urllib.parse.quote(q) + "&limit=1"
        r = requests.get(s_url, headers=UA, timeout=10)
        if r.ok:
            js = r.json()
            items = js.get("pages") or js.get("results") or js.get("items") or []
            if items:
                key = items[0].get("key") or items[0].get("title")
                if key:
                    return _wiki_summary_by_title(key, lang)
    except Exception:
        pass

    # 2) Tiešs summary ar pašu frāzi (ja ir precīzs nosaukums)
    try:
        return _wiki_summary_by_title(q, lang)
    except Exception:
        return None

def _wiki_summary_by_title(title: str, lang: str) -> dict | None:
    t_enc = urllib.parse.quote(title.replace(" ", "_"))
    sum_url = f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{t_enc}"
    r = requests.get(sum_url, headers=UA, timeout=10)
    if not r.ok:
        return None
    js = r.json()
    if js.get("type") == "https://mediawiki.org/wiki/HyperSwitch/errors/not_found":
        return None
    title = js.get("title") or title
    extract = (js.get("extract") or "").strip()
    url = js.get("content_urls", {}).get("desktop", {}).get("page") or js.get("canonicalurl")
    if not extract:
        return None
    return {"title": title, "url": url, "extract": extract, "lang": lang}
