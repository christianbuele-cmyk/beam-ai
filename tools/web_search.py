import html
import re
from difflib import SequenceMatcher
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from ddgs import DDGS
import requests
from lxml import etree

def search_web(query):

    results = []

    with DDGS() as ddgs:

        search_results = list(
            ddgs.text(query, max_results=5)
        )

    for r in search_results:

        results.append(
            f"""
Titulo: {r['title']}
Resumen: {r['body']}
"""
        )

    return "\n".join(results)

def search_news(query="España"):

    from datetime import datetime, timezone, timedelta

    results = []
    seen_titles = set()

    query_lower = query.lower().strip()

    relevance_terms = [query_lower]

    if query_lower in [
        "inteligencia artificial",
        "ia",
        "artificial intelligence"
    ]:
        relevance_terms = [
            "inteligencia artificial",
            "artificial intelligence",
            " ia ",
            " ai ",
            "openai",
            "chatgpt",
            "gemini",
            "copilot",
            "nvidia"
        ]

    with DDGS() as ddgs:
        news_results = list(
            ddgs.news(
                query,
                region="es-es",
                max_results=30
            )
        )

    now = datetime.now(timezone.utc)
    limit = now - timedelta(hours=48)

    recent_news = []

    for r in news_results:
        raw_date = str(r.get("date", "")).strip()

        try:
            published = datetime.fromisoformat(
                raw_date.replace("Z", "+00:00")
            )
        except (ValueError, TypeError):
            continue

        if not (limit <= published <= now):
            continue

        title = str(r.get("title", "")).lower()
        body = str(r.get("body", "")).lower()

        searchable_text = f" {title} {body} "

        if not any(
            term in searchable_text
            for term in relevance_terms
        ):
            continue

        recent_news.append((published, r))

    recent_news.sort(
        key=lambda item: item[0],
        reverse=True
    )

    unique_news = []
    seen_signatures = []

    for published, r in recent_news:

        title = str(r.get("title", "")).lower()

        title_words = set(
            re.findall(r"[a-záéíóúüñ0-9]+", title)
        )

        is_duplicate = False

        for seen_words in seen_signatures:

            if not title_words or not seen_words:
                continue

            common_words = title_words & seen_words

            similarity = len(common_words) / min(
                len(title_words),
                len(seen_words)
            )

            if similarity >= 0.55:
                is_duplicate = True
                break

        if is_duplicate:
            continue

        seen_signatures.append(title_words)
        unique_news.append((published, r))

        if len(unique_news) >= 8:
            break
    for published, r in unique_news:

        results.append(
            f"""
Fecha: {published.isoformat()}
Fuente: {r.get('source', '')}
Titulo: {r.get('title', '')}
Resumen: {r.get('body', '')}
URL: {r.get('url', '')}
"""
        )
    return "\n".join(results)

def titles_are_similar(title_a, title_b, threshold=0.82):
    def normalize_title(title):
        normalized = re.sub(
            r"[^\w\s]",
            "",
            title.lower()
        )
        normalized = re.sub(
            r"\s+",
            " ",
            normalized
        ).strip()
        return normalized

    normalized_a = normalize_title(title_a)
    normalized_b = normalize_title(title_b)

    if not normalized_a or not normalized_b:
        return False

    similarity = SequenceMatcher(
        None,
        normalized_a,
        normalized_b
    ).ratio()

    if similarity >= threshold:
        return True

    stopwords = {
        "a", "al", "con", "de", "del", "el", "en",
        "la", "las", "los", "para", "por", "que",
        "se", "su", "sus", "un", "una", "unos", "unas",
        "y", "the", "of", "to", "in", "on", "for", "and"
    }

    words_a = {
        word for word in normalized_a.split()
        if len(word) >= 4 and word not in stopwords
    }

    words_b = {
        word for word in normalized_b.split()
        if len(word) >= 4 and word not in stopwords
    }

    if not words_a or not words_b:
        return False

    shared_words = words_a & words_b

    overlap = len(shared_words) / min(
        len(words_a),
        len(words_b)
    )

    return similarity >= 0.65 and overlap >= 0.60
def search_news_rss(category="general", expanded=False):

    feeds = {
        "espana": [
            ("RTVE", "https://www.rtve.es/api/tematicas/1420/noticias.rss"),
            ("El Mundo", "https://e00-elmundo.uecdn.es/elmundo/rss/espana.xml"),
            ("elDiario.es", "https://www.eldiario.es/rss/"),
            ("El Confidencial", "https://rss.elconfidencial.com/espana/"),
            ("Europa Press", "https://www.europapress.es/rss/rss.aspx?ch=00066"),
            ("ABC", "https://www.abc.es/rss/feeds/abc_EspanaEspana.xml")
        ],
        "internacional": [
            ("RTVE", "https://www.rtve.es/api/tematicas/1021/noticias.rss"),
            ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml"),
            ("BBC Mundo", "https://feeds.bbci.co.uk/mundo/rss.xml"),
            ("DW World", "https://rss.dw.com/rdf/rss-en-world"),
            ("Euronews", "https://es.euronews.com/rss")
        ],
        "deportes": [
            ("RTVE", "https://www.rtve.es/api/tematicas/817/noticias.rss"),
            ("Marca", "https://e00-marca.uecdn.es/rss/futbol.xml")
        ],
        "tecnologia": [
            ("Xataka", "https://www.xataka.com/index.xml"),
            ("Computer Hoy", "https://computerhoy.20minutos.es/rss"),
            ("Genbeta", "https://www.genbeta.com/index.xml")
        ],
        "economia": [
            ("Expansion", "https://e00-expansion.uecdn.es/rss/economia.xml"),
            ("Cinco Días", "https://feeds.elpais.com/mrss-s/pages/ep/site/cincodias.elpais.com/portada")
        ],
        "ia": [
            ("OpenAI", "https://openai.com/news/rss.xml"),
            ("Google DeepMind", "https://deepmind.google/blog/rss.xml"),
            ("Google AI", "https://blog.google/innovation-and-ai/technology/ai/rss/"),
            ("Hugging Face", "https://huggingface.co/blog/feed.xml"),
            ("Mistral AI", "https://mistral.ai/news/rss"),
            ("NVIDIA", "https://blogs.nvidia.com/feed/")
        ],
        "ciencia": [
            ("Agencia SINC", "https://www.agenciasinc.es/feed/noticias")
        ],
        "salud": [
            ("Agencia SINC Salud", "https://www.agenciasinc.es/feed/Salud"),
            ("Ministerio de Sanidad", "https://www.sanidad.gob.es/gabinete/notap_rss.do")
        ],
        "ciberseguridad": [
            ("INCIBE", "https://www.incibe.es/ciudadania/avisos/feed"),
            ("INCIBE-CERT", "https://www.incibe.es/incibe-cert/alerta-temprana/avisos/feed")
        ]
    }
    category_labels = {
        "espana": "España",
        "internacional": "Internacional",
        "deportes": "Deportes",
        "tecnologia": "Tecnología",
        "economia": "Economía",
        "ia": "Inteligencia Artificial",
        "ciencia": "Ciencia",
        "salud": "Salud",
        "ciberseguridad": "Ciberseguridad"
    }

    if category == "general":
        selected_categories = [
            "espana",
            "internacional",
            "deportes",
            "tecnologia",
            "economia",
            "ia",
            "ciencia",
            "salud",
            "ciberseguridad"
        ]
    elif category in feeds:
        selected_categories = [category]
    else:
        selected_categories = ["espana"]

    results = []
    seen_titles = set()

    for category_key in selected_categories:

        category_results = []

        section = category_labels.get(
            category_key,
            category_key.capitalize()
        )

        for source_name, rss_url in feeds[category_key]:

            try:
                response = requests.get(
                    rss_url,
                    timeout=10,
                    headers={
                        "User-Agent": "BRLOX-AI/1.0"
                    }
                )

                response.raise_for_status()

                root = etree.fromstring(response.content)

                items = root.xpath("//item")[:5]

                for item in items:

                    title = (item.findtext("title") or "").strip()

                    normalized_title = re.sub(
                        r"[^\w\s]",
                        "",
                        title.lower()
                    )
                    normalized_title = re.sub(
                        r"\s+",
                        " ",
                        normalized_title
                    ).strip()

                    if any(
                        titles_are_similar(title, seen_title)
                        for seen_title in seen_titles
                    ):
                        continue

                    seen_titles.add(title)

                    raw_description = (
                        item.findtext("description") or ""
                    ).strip()

                    description = html.unescape(raw_description)
                    description = re.sub(
                        r"<[^>]+>",
                        " ",
                        description
                    )
                    description = re.sub(
                        r"\s+",
                        " ",
                        description
                    ).strip()

                    if len(description) > 600:
                        description = description[:600].rsplit(
                            " ",
                            1
                        )[0] + "..."
                    pub_date = (
                        item.findtext("pubDate") or ""
                    ).strip()

                    published_at = datetime.min.replace(
                        tzinfo=timezone.utc
                    )

                    if pub_date:
                        try:
                            published_at = parsedate_to_datetime(pub_date)

                            if published_at.tzinfo is None:
                                published_at = published_at.replace(
                                    tzinfo=timezone.utc
                                )

                            cutoff_date = (
                                datetime.now(timezone.utc)
                                - timedelta(days=7)
                            )

                            if published_at < cutoff_date:
                                continue

                        except (TypeError, ValueError, OverflowError):
                            pass
                    link = (item.findtext("link") or "").strip()
                    category_results.append(
                        (
                            published_at,
                            f"""
Categoria: {section}
Fecha: {pub_date}
Fuente: {source_name}
Titulo: {title}
Resumen: {description}
URL: {link}
"""
                        )
                    )

            except Exception as error:
                print(
                    f"RSS ERROR [{source_name}] "
                    f"{category_key}: {type(error).__name__}"
                )

        category_results.sort(
            key=lambda item: item[0],
            reverse=True
        )

        if category == "general":
            if expanded:
                selected_results = category_results[:12]
            else:
                selected_results = category_results[:3]
        else:
            selected_results = category_results[:12]

        results.extend(
            item[1] for item in selected_results
        )

    return "\n".join(results)