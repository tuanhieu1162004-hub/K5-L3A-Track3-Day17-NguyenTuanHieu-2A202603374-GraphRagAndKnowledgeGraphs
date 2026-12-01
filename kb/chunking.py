"""Part 2a — Chunking.

Two strategies so you can *measure* the difference in the benchmark:

  fixed    - sliding window of N characters (the naive baseline, provided)
  heading  - one chunk per markdown section, prefixed with a breadcrumb
             "Page title > H2 > H3" so a chunk still makes sense out of context (you write it)

Every chunk is a dict:
    {"id": "graph-nexus-features-pdf-export#3", "slug": ..., "title": ..., "section": ...,
     "breadcrumb": "PDF Export > Dependencies", "text": "PDF Export > Dependencies\n\nNone. ..."}
"""
from __future__ import annotations

import re

from .crawl import load_pages

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_FENCE = re.compile(r"^```")


def fixed_chunks(page: dict, size: int = 1200, overlap: int = 200) -> list[dict]:
    """Naive baseline: cut the page body every `size` characters with `overlap`."""
    body = page["markdown"]
    out, start, i = [], 0, 0
    while start < len(body):
        text = body[start:start + size]
        out.append(_chunk(page, i, page["title"], text))
        i += 1
        start += size - overlap
    return out


def heading_chunks(page: dict, max_chars: int = 2000) -> list[dict]:
    """One chunk per section, text prefixed with its breadcrumb.

    Rules:
      * A heading line (`## Foo`) starts a new section. Lines inside ``` code fences are
        never headings (code comments often start with '#').
      * The breadcrumb is the page title followed by the *current* H2/H3/... path, e.g.
        "Combos > Arrangements > Lens". The H1 is the page title, do not repeat it.
      * Skip sections whose body (without the breadcrumb) is empty.
      * If a section is longer than `max_chars`, split it on blank lines into pieces of at
        most ~max_chars, each piece keeping the same breadcrumb.
      * Chunk text = breadcrumb + "\\n\\n" + body. Use _chunk() to build the dict.
    """
    chunks = []
    body_lines = []
    heading_path = []
    in_fence = False

    def flush():
        body = "\n".join(body_lines).strip()

        if not body:
            body_lines.clear()
            return

        breadcrumb = " > ".join([page["title"]] + heading_path)

        blocks = []
        block_lines = []
        block_in_fence = False

        for line in body_lines:
            if _FENCE.match(line):
                block_in_fence = not block_in_fence
                block_lines.append(line)
                continue

            if not line.strip() and not block_in_fence:
                if block_lines:
                    blocks.append("\n".join(block_lines).strip())
                    block_lines = []
            else:
                block_lines.append(line)

        if block_lines:
            blocks.append("\n".join(block_lines).strip())

        current = ""

        for block in blocks:
            candidate = current + "\n\n" + block if current else block
            text = breadcrumb + "\n\n" + candidate

            if current and len(text) > max_chars:
                chunks.append(
                    _chunk(
                        page,
                        len(chunks),
                        breadcrumb,
                        breadcrumb + "\n\n" + current
                    )
                )
                current = block
            else:
                current = candidate

        if current:
            chunks.append(
                _chunk(
                    page,
                    len(chunks),
                    breadcrumb,
                    breadcrumb + "\n\n" + current
                )
            )

        body_lines.clear()

    for line in page["markdown"].splitlines():

        if _FENCE.match(line):
            in_fence = not in_fence
            body_lines.append(line)
            continue

        if in_fence:
            body_lines.append(line)
            continue

        match = _HEADING.match(line)

        if match:
            level = len(match.group(1))
            heading = match.group(2).strip()

            flush()

            if level == 1:
                heading_path = []
                continue

            heading_path = heading_path[:level - 2]
            heading_path.append(heading)
            continue

        body_lines.append(line)

    flush()

    return chunks
def _chunk(page: dict, i: int, breadcrumb: str, text: str) -> dict:
    return {"id": f"{page['slug']}#{i}", "slug": page["slug"], "title": page["title"],
            "section": page.get("section", ""), "breadcrumb": breadcrumb, "text": text}


def build_chunks(strategy: str = "heading", pages: list[dict] | None = None) -> list[dict]:
    pages = pages if pages is not None else load_pages()
    fn = heading_chunks if strategy == "heading" else fixed_chunks
    return [c for p in pages for c in fn(p)]


if __name__ == "__main__":
    for strategy in ("fixed", "heading"):
        chunks = build_chunks(strategy)
        sizes = sorted(len(c["text"]) for c in chunks)
        print(f"{strategy:8s} {len(chunks):5d} chunks, median {sizes[len(sizes) // 2]} chars, max {sizes[-1]}")
    sample = [c for c in build_chunks("heading") if c["slug"].endswith("pdf-export")][:3]
    for c in sample:
        print("\n---", c["id"], "|", c["breadcrumb"], "\n", c["text"][:300])
