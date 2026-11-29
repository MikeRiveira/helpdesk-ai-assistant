"""A tiny knowledge base: Markdown articles with an id, title and tags, searched by keyword."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

STOP = set("a an and are as at be but by can do for from has have how i in is it its me my no not of on or our "
           "please so that the their them there this to up was we what when with you your".split())


@dataclass
class Article:
    id: str
    title: str
    tags: list[str]
    body: str

    def text(self) -> str:
        return f"{self.title} {' '.join(self.tags)} {self.body}"


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9&]+(?:-[a-z0-9]+)?", text.lower())
    return [w for w in words if w not in STOP and len(w) > 1]


def load(folder: Path) -> list[Article]:
    articles = []
    for path in sorted(folder.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
        if not m:
            continue
        meta = dict(line.split(":", 1) for line in m.group(1).splitlines() if ":" in line)
        articles.append(Article(
            id=meta.get("id", path.stem).strip(),
            title=meta.get("title", path.stem).strip(),
            tags=[t.strip() for t in meta.get("tags", "").split(",") if t.strip()],
            body=m.group(2).strip(),
        ))
    return sorted(articles, key=lambda a: a.id)


def search(articles: list[Article], query: str, limit: int = 3) -> list[Article]:
    """Rank articles by BM25 over title, tags and body. Tag phrases found in the query count double."""
    if not articles:
        return []
    docs = [tokens(a.text()) for a in articles]
    avg = sum(len(d) for d in docs) / len(docs)
    df = Counter(w for d in docs for w in set(d))
    q = tokens(query)
    query_lower = query.lower()
    scored = []
    for article, doc in zip(articles, docs):
        tf = Counter(doc)
        score = 0.0
        for word in set(q):
            if word not in tf:
                continue
            idf = math.log(1 + (len(docs) - df[word] + 0.5) / (df[word] + 0.5))
            score += idf * tf[word] * 2.2 / (tf[word] + 1.2 * (0.25 + 0.75 * len(doc) / avg))
        tag_words = set(tokens(" ".join(article.tags)))
        score += 1.5 * len(tag_words & set(q))
        score += sum(2.0 for tag in article.tags if " " in tag and tag in query_lower)
        if score > 0:
            scored.append((score, article))
    scored.sort(key=lambda s: -s[0])
    return [a for _, a in scored[:limit]]
