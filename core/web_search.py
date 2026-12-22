import difflib
import re
import unicodedata
from typing import Optional
import requests

from core.config_loader import setup_logger


WIKI_API_URL = "https://es.wikipedia.org/w/api.php"
HEADERS = {"User-Agent": "LEO-Local-Assistant/1.0 (https://localhost)"}

QUERY_PREFIX_RE = re.compile(
    r"^(?:de\s+)?(?:qu[eé]\s+es|qui[eé]n\s+es|d[oó]nde\s+(?:queda|est[aá]|se\s+ubica)|"
    r"ubicaci[oó]n\s+de|capital\s+de|definici[oó]n\s+de|cu[aá]ndo\s+fue)\s+(?:el|la|los|las|un|una)?\s*",
    re.IGNORECASE,
)


def _normalize(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text.lower())
    without_accents = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9\s]", " ", without_accents).strip()


class WebSearch:
    def __init__(self, timeout: int = 8) -> None:
        self.timeout = timeout
        self.logger = setup_logger("SEARCH")

    def _clean_query(self, query: str) -> str:
        cleaned = QUERY_PREFIX_RE.sub("", query.strip()).strip(" ???!.")
        if cleaned != query.strip(" ???!."):
            return cleaned or query.strip()

        words = query.strip(" ???!.").split()
        prefixes = (
            "que es", "quien es", "donde queda", "donde esta",
            "donde se encuentra", "donde se ubica", "ubicacion de",
            "capital de", "definicion de", "cuando fue",
        )
        for pref in prefixes:
            n = len(pref.split())
            if len(words) > n:
                candidate = _normalize(" ".join(words[:n]))
                if difflib.SequenceMatcher(None, candidate, pref).ratio() >= 0.80:
                    return " ".join(words[n:]).strip(" ???!.")
        return cleaned or query.strip()

    def _is_disambiguation(self, title: str, extract: str) -> bool:
        t = _normalize(title)
        e = _normalize(extract[:250])
        return "desambiguacion" in t or "puede referirse a" in e or "pueden referirse a" in e

    def search_wikipedia(self, query: str) -> Optional[dict[str, str]]:
        raw_query = (query or "").strip()
        if not raw_query:
            return None

        cleaned_query = self._clean_query(raw_query)
        target_norm = _normalize(cleaned_query)
        target_tokens = {tok for tok in target_norm.split() if len(tok) > 2}

        try:
            search_params = {
                "action": "query",
                "list": "search",
                "srsearch": cleaned_query,
                "srlimit": 5,
                "format": "json",
                "utf8": 1,
            }
            resp = requests.get(
                WIKI_API_URL,
                params=search_params,
                headers=HEADERS,
                timeout=self.timeout,
            )
            resp.raise_for_status()
            results = resp.json().get("query", {}).get("search", [])
            if not results:
                return None

            candidates = [r.get("title", "") for r in results if r.get("title")]
            if not candidates:
                return None

            summary_params = {
                "action": "query",
                "prop": "extracts",
                "exintro": True,
                "explaintext": True,
                "redirects": 1,
                "titles": "|".join(candidates[:5]),
                "format": "json",
            }
            summary_resp = requests.get(
                WIKI_API_URL,
                params=summary_params,
                headers=HEADERS,
                timeout=self.timeout,
            )
            summary_resp.raise_for_status()
            pages = summary_resp.json().get("query", {}).get("pages", {})

            best_page: Optional[tuple[int, str, str]] = None
            for page in pages.values():
                title = (page.get("title") or "").strip()
                extract = (page.get("extract") or "").strip()
                if not title or not extract:
                    continue
                if self._is_disambiguation(title, extract):
                    continue

                title_norm = _normalize(title)
                score = 0
                if title_norm == target_norm:
                    score += 100
                elif target_norm and target_norm in title_norm:
                    score += 50

                title_tokens = set(title_norm.split())
                score += len(target_tokens & title_tokens) * 15

                if best_page is None or score > best_page[0]:
                    best_page = (score, title, extract)

            if best_page is None:
                return None

            _, best_title, best_extract = best_page
            return {
                "title": best_title,
                "summary": best_extract[:1200],
            }
        except requests.RequestException as exc:
            self.logger.error("Error consultando Wikipedia: %s", exc)
            return None


    def search_web(self, query: str, max_results: int = 3) -> str:
        """Busca primero en Wikipedia y, si no hay resultados, usa DuckDuckGo."""
        wiki_res = self.search(query)
        if wiki_res and "No encontr?" not in wiki_res and "No se pudo" not in wiki_res:
            return wiki_res

        try:
            from duckduckgo_search import DDGS
            with DDGS() as ddgs:
                results = list(ddgs.text(query, region="es-es", max_results=max_results))
            if not results:
                return ""
            lines = []
            for r in results:
                title = r.get("title", "").strip()
                body = r.get("body", "").strip()
                if title and body:
                    lines.append(f"- {title}: {body}")
            return "\n".join(lines)
        except Exception:
            return ""
