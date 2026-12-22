#!/usr/bin/env python3
"""Turn a draft in posts/*.md into a finished article page for goodmanagement.co.uk,
add its card to the Insights page and its address to the sitemap, then move the draft
to posts/published/. Same post format as the Good Maintenance site:

---
title: ...
tag: Regulation
summary: One line for the Insights card.
date: 2026-12-22
---
Opening paragraph (becomes the lede).

## Heading
Paragraph with an optional [link](/article-slug).

## Questions people ask
Question?
Answer.

Closing line.
"""
import re, html, json, os, sys, datetime, glob, shutil
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOMAIN = "https://goodmanagement.co.uk"
TEMPLATE = "article-planned-maintenance.html"

def rd(p): return open(os.path.join(ROOT, p), encoding="utf-8").read()
def wr(p, s): open(os.path.join(ROOT, p), "w", encoding="utf-8").write(s)
_e = lambda s: html.escape(s, quote=True).replace("&#x27;", "&#8217;")
def e(s):
    out, pos = "", 0
    for m in re.finditer(r"\[([^\]]+)\]\(([^)\s]+)\)", s):
        out += _e(s[pos:m.start()]) + f'<a href="{_e(m.group(2))}">{_e(m.group(1))}</a>'; pos = m.end()
    out += _e(s[pos:])
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)
    return out
def strip_links(s): return re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)

def slugify(t):
    s = re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")
    words = [w for w in s.split("-") if w not in ("a","an","the","and","of","to","for","in","on","our","your","is","can","what","why","how","do","does","under","new","you","it","when","we","i","should","does","work","step","by")]
    return "article-" + "-".join(words[:6])

def parse(raw):
    m = re.match(r"^---\s*\n([\s\S]*?)\n---\s*\n?([\s\S]*)$", raw)
    if not m: raise ValueError("missing frontmatter")
    meta = {}
    for line in m.group(1).split("\n"):
        if ":" in line:
            k, v = line.split(":", 1); meta[k.strip()] = v.strip()
    body = m.group(2).strip()
    if body.split("\n", 1)[0].strip() == meta.get("title"):
        body = body.split("\n", 1)[1].strip() if "\n" in body else ""
    blocks = re.split(r"\n(?=## )", "\n" + body)
    intro = [p.strip() for p in blocks[0].strip().split("\n\n") if p.strip()]
    secs, faq, closing = [], [], []
    for b in blocks[1:]:
        head, _, txt = b.strip().partition("\n")
        head = head[3:].strip(); paras = [p.strip() for p in txt.strip().split("\n\n") if p.strip()]
        if head.lower().startswith("questions people ask") or head.lower().startswith("frequently asked"):
            for p in paras:
                q, _, a = p.partition("\n")
                if a.strip() and q.strip().endswith("?"): faq.append((q.strip(), a.strip()))
                else: closing.append(p)
        else: secs.append((head, paras))
    return meta, intro, secs, faq, closing

def existing_cards():
    ins = rd("insights.html")
    return re.findall(r'<div class="card">\s*<div class="tag">([^<]*)</div>\s*<h3>([^<]*)</h3>\s*<p>([^<]*)</p>\s*<a class="more" href="([^"]+)">', ins)

def build(path):
    meta, intro, secs, faq, closing = parse(open(path, encoding="utf-8").read())
    for k in ("title", "tag", "summary"):
        if not meta.get(k): raise ValueError(f"missing {k}")
    title, tag, summary = meta["title"], meta["tag"], meta["summary"]
    date = meta.get("date") or datetime.date.today().isoformat()
    slug = meta.get("slug") or slugify(title)
    n = 2
    base = slug
    while os.path.exists(os.path.join(ROOT, slug + ".html")): slug = f"{base}-{n}"; n += 1
    url = f"{DOMAIN}/{slug}"
    alltext = " ".join(intro + [p for _, ps in secs for p in ps] + [q + " " + a for q, a in faq])
    mins = max(3, round(len(re.findall(r"\w+", alltext)) / 200))
    desc = strip_links(" ".join(intro))
    if len(desc) > 158: desc = desc[:155].rsplit(" ", 1)[0] + "."
    d = datetime.date.fromisoformat(date); dtxt = f"{d.day} {d.strftime('%B %Y')}"
    T = rd(TEMPLATE)
    gtag = T[:T.index('<meta charset="utf-8">')]
    links = T[T.index('<link rel="stylesheet"'):T.index('<meta property="og:title"')]
    schema = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": title, "description": desc,
              "datePublished": date, "dateModified": date,
              "author": {"@type": "Organization", "name": "The Good Management Company"},
              "publisher": {"@id": DOMAIN + "/#organisation", "@type": "Organization", "name": "The Good Management Company", "url": DOMAIN + "/"},
              "mainEntityOfPage": url}
    out = gtag + f'''<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_e(title)}</title>
<meta name="description" content="{_e(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:url" content="{url}">
{links}<meta property="og:title" content="{_e(title)}">
<meta property="og:description" content="{_e(desc)}">
<meta property="og:type" content="website">
<meta name="twitter:card" content="summary">
<script type="application/ld+json">
{json.dumps(schema, indent=2, ensure_ascii=False)}
</script>
'''
    if faq:
        fq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": strip_links(a)}} for q, a in faq]}
        out += f'<script type="application/ld+json">\n{json.dumps(fq, indent=2, ensure_ascii=False)}\n</script>\n'
    out += T[T.index("</head>"):T.index("<!-- ============ ARTICLE HEADING")]
    out += f'''<!-- ============ ARTICLE HEADING ============ -->
<section class="section section-white">
  <div class="container" style="max-width:640px">
    <div class="tag" style="font-family:Futura,'Century Gothic',Jost,sans-serif; text-transform:uppercase; letter-spacing:1.4px; font-size:10px; color:#8A94A6; margin-bottom:12px">{_e(tag)}</div>
    <h1 style="font-size:32px">{_e(title)}</h1>
    <p style="font-size:12.5px; color:#8A94A6; font-family:Futura,'Century Gothic',Jost,sans-serif; letter-spacing:0.6px; margin-top:14px">The Good Management Company &nbsp;·&nbsp; {dtxt} &nbsp;·&nbsp; {mins} min read</p>
  </div>
</section>
<!-- ============ ARTICLE BODY ============ -->
<section class="section" style="padding-top:0">
  <div class="container" style="max-width:640px">
'''
    for k, p in enumerate(intro):
        out += f'    <p{" class=\"lede\"" if k == 0 else ""}>{e(p)}</p>\n'
    H2 = '<h2 style="font-size:21px; margin-top:34px; margin-bottom:12px; text-align:left">'
    for h, ps in secs:
        out += f"    {H2}{e(h)}</h2>\n" + "".join(f"    <p>{e(p)}</p>\n" for p in ps)
    if faq:
        out += f"    {H2}Frequently asked questions</h2>\n" + "".join(f'    <h3 style="margin-top:22px">{e(q)}</h3>\n    <p>{e(a)}</p>\n' for q, a in faq)
    for c in closing: out += f"    <p>{e(c)}</p>\n"
    out += f'    <p style="margin-top:30px; font-size:13px; color:#8A94A6; font-style:italic">This article describes the position as at {d.strftime("%B %Y")} and is general information rather than legal advice. Anyone making a decision about their own building should take proper advice on it.</p>\n  </div>\n</section>\n'
    cards = existing_cards()
    rel = [c for c in cards if c[0] == tag] + [c for c in cards if c[0] != tag]
    out += '<!-- ============ RELATED ARTICLES (always three) ============ -->\n<section class="section section-white">\n  <div class="container">\n    <h2 style="text-align:center">Related</h2>\n    <div class="card-grid">\n'
    for t, h, s, u in rel[:3]:
        out += f'      <div class="card">\n        <div class="tag">{t}</div>\n        <h3>{h}</h3>\n        <p>{s}</p>\n        <a class="more" href="{u}">Read more</a>\n      </div>\n'
    out += "    </div>\n  </div>\n</section>\n\n" + T[T.index("<!-- ============ FOOTER"):]
    wr(slug + ".html", out)
    # Insights page: new card first, cards re-laid in rows of three
    ins = rd("insights.html")
    newcard = (_e(tag), _e(title), _e(summary), "/" + slug)
    allc = [newcard] + cards
    grids = ""
    for i in range(0, len(allc), 3):
        style = "" if i == 0 else ' style="margin-top:22px"'
        grids += f'    <div class="card-grid card-grid--light"{style}>\n'
        for t, h, s, u in allc[i:i + 3]:
            grids += f'      <div class="card">\n        <div class="tag">{t}</div>\n        <h3>{h}</h3>\n        <p>{s}</p>\n        <a class="more" href="{u}">Read more</a>\n      </div>\n'
        grids += "    </div>\n\n"
    a = ins.index('    <div class="card-grid card-grid--light">')
    b = ins.index('    <div class="pagination"')
    ins = ins[:a] + grids + ins[b:]
    if f">{_e(tag)}</button>" not in ins:
        fi = ins.index('<div class="filters"'); fe = ins.index("</div>", fi)
        ins = ins[:fe] + f'  <button type="button" aria-pressed="false">{_e(tag)}</button>\n    ' + ins[fe:]
    ins = re.sub(r"Showing \d+ of \d+ posts", f"Showing {len(allc)} of {len(allc)} posts", ins)
    wr("insights.html", ins)
    sm = rd("sitemap.xml")
    if url not in sm:
        sm = sm.replace("</urlset>", f"  <url>\n    <loc>{url}</loc>\n    <lastmod>{date}</lastmod>\n  </url>\n</urlset>")
        wr("sitemap.xml", sm)
    lp = os.path.join(ROOT, "llms.txt")
    if os.path.exists(lp):
        lt = rd("llms.txt")
        line = f"- [{title}]({url}): {summary[0].lower() + summary[1:] if summary else ''}".rstrip(". ") + "\n"
        if url + ")" not in lt and "## Articles\n\n" in lt:
            wr("llms.txt", lt.replace("## Articles\n\n", "## Articles\n\n" + line, 1))
    os.makedirs(os.path.join(ROOT, "posts", "published"), exist_ok=True)
    shutil.move(path, os.path.join(ROOT, "posts", "published", os.path.basename(path)))
    return slug

if __name__ == "__main__":
    for p in sorted(glob.glob(os.path.join(ROOT, "posts", "*.md"))):
        if os.path.basename(p).lower() == "readme.md": continue
        try: print("built", build(p))
        except Exception as ex: print("skipped", os.path.basename(p), ex)
