#!/usr/bin/env python3
"""Generate per-job static SEO pages, sitemap.xml and robots.txt for PrivateJob.

Run after ANY edit to index.html (e.g. daily jobs cron adds jobs):
    python3 generate_seo.py
Reads DATA/DESCS/OFFICIAL from index.html in this folder and writes:
    jobs/<key>.html  (one crawlable page per job)
    sitemap.xml, robots.txt
Only facts present in the data are used; unknown fields are omitted.
"""
import html
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = "https://privatejob.live"

EXTRACT_JS = r"""
const fs=require('fs');
const s=fs.readFileSync(process.argv[2],'utf8');
const start=s.indexOf('function J(o)');
const end=s.indexOf('\n};\n\nvar detail =',start);
eval(s.slice(start,end+3)+';global.DATA=DATA;global.DESCS=typeof DESCS!=="undefined"?DESCS:{};global.OFFICIAL=OFFICIAL;');
console.log(JSON.stringify({DATA:global.DATA,DESCS:global.DESCS,OFFICIAL:global.OFFICIAL}));
"""


def load_data():
    js = os.path.join(HERE, ".extract_tmp.js")
    with open(js, "w", encoding="utf-8") as f:
        f.write(EXTRACT_JS)
    try:
        out = subprocess.check_output(
            ["node", js, os.path.join(HERE, "index.html")], text=True)
    finally:
        os.unlink(js)
    return json.loads(out)


def strip_tags(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()


def esc(s):
    return html.escape(str(s or ""), quote=True)


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{title} | PrivateJob</title>
<meta name="description" content="{meta_desc}" />
<link rel="canonical" href="{canonical}" />
<meta property="og:type" content="website" />
<meta property="og:title" content="{title}" />
<meta property="og:description" content="{meta_desc}" />
<meta property="og:url" content="{canonical}" />
<meta property="og:image" content="{site}/logo.svg" />
<link rel="icon" type="image/png" href="/logo.svg" />
<script type="application/ld+json">{jsonld}</script>
<style>
  body{{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;margin:0;color:#222;background:#fdf7f9}}
  header{{background:#7a0f2c;color:#fff;padding:14px 20px;display:flex;align-items:center;gap:12px}}
  header img{{width:44px;height:44px;border-radius:50%}}
  header a{{color:#fff;text-decoration:none;font-weight:700;font-size:20px}}
  main{{max-width:820px;margin:0 auto;padding:24px 18px 48px}}
  h1{{font-size:26px;line-height:1.3;margin:8px 0}}
  .company{{color:#7a0f2c;font-weight:700}}
  .card{{background:#fff;border:1px solid #eedde3;border-radius:14px;padding:20px;margin:18px 0}}
  table{{border-collapse:collapse;width:100%}}
  th,td{{border:1px solid #eedde3;padding:8px 10px;text-align:left;font-size:15px}}
  th{{background:#fdf3f6}}
  .apply{{display:inline-block;background:#7a0f2c;color:#fff;padding:14px 28px;border-radius:999px;
         text-decoration:none;font-weight:700;font-size:17px;margin:10px 0}}
  .note{{color:#555;font-size:14px}}
  ul{{padding-left:20px}}
</style>
</head>
<body>
<header><img src="/logo.svg" alt="PrivateJob logo" /><a href="/">PrivateJob</a></header>
<main>
<p><a href="/">&larr; All jobs</a></p>
<h1>{title}</h1>
<p class="company">{company}</p>
<p>{date_line}</p>
<div class="card">{short}</div>
{rows_html}
{desc_html}
{fee_html}
{how_html}
<p><a class="apply" href="{apply_url}" rel="nofollow noopener" target="_blank">Apply on the official website</a></p>
<p class="note">Applications are submitted on the company's official website. PrivateJob never charges any fee.</p>
</main>
</body>
</html>
"""


def job_page(key, job, desc, apply_url):
    title = job.get("title", key)
    company = job.get("company", "")
    short_html = job.get("short", "")
    meta_desc = strip_tags(short_html)[:300] or (
        f"{title} at {company}. Apply on the company's official website, free.")
    canonical = f"{SITE}/jobs/{key}.html"

    rows = job.get("rows") or []
    rows_html = ""
    if rows:
        trs = "".join(
            "<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>"
            for r in rows)
        rows_html = (f'<div class="card"><h2>Vacancy details</h2>'
                     f"<table>{trs}</table></div>")

    desc_html = ""
    if desc:
        parts = []
        if desc.get("summary"):
            parts.append(f"<p>{esc(desc['summary'])}</p>")
        for field, heading in (("resp", "Responsibilities"),
                               ("elig", "Eligibility")):
            items = desc.get(field) or []
            if isinstance(items, str):
                items = [items]
            if items:
                lis = "".join(f"<li>{esc(i)}</li>" for i in items)
                parts.append(f"<h2>{heading}</h2><ul>{lis}</ul>")
        if parts:
            desc_html = '<div class="card">' + "".join(parts) + "</div>"

    fee = job.get("fee") or []
    fee_html = ""
    if fee:
        lis = "".join(f"<li>{esc(f)}</li>" for f in fee)
        fee_html = f'<div class="card"><h2>Fee &amp; salary</h2><ul>{lis}</ul></div>'

    how_html = ""
    if job.get("how"):
        how_html = (f'<div class="card"><h2>How to apply</h2>'
                    f"<p>{job['how']}</p></div>")

    location = ""
    if rows and len(rows[0]) > 1:
        location = str(rows[0][1])
    jsonld = {
        "@context": "https://schema.org",
        "@type": "JobPosting",
        "title": title,
        "description": meta_desc,
        "hiringOrganization": {"@type": "Organization", "name": company},
        "url": canonical,
        "directApply": False,
    }
    if location and "pan india" not in location.lower():
        jsonld["jobLocation"] = {
            "@type": "Place",
            "address": {"@type": "PostalAddress",
                        "addressLocality": location,
                        "addressCountry": "IN"},
        }
    else:
        jsonld["jobLocationType"] = "TELECOMMUTE" if "remote" in (
            title + location).lower() else None
        jsonld = {k: v for k, v in jsonld.items() if v is not None}
        jsonld["applicantLocationRequirements"] = {
            "@type": "Country", "name": "India"}

    return PAGE.format(
        title=esc(title), meta_desc=esc(meta_desc), canonical=canonical,
        site=SITE, jsonld=json.dumps(jsonld, ensure_ascii=False),
        company=esc(company), date_line=esc(job.get("date", "")),
        short=short_html, rows_html=rows_html, desc_html=desc_html,
        fee_html=fee_html, how_html=how_html, apply_url=esc(apply_url))


def main():
    data = load_data()
    jobs, descs, official = data["DATA"], data["DESCS"], data["OFFICIAL"]
    jobs_dir = os.path.join(HERE, "jobs")
    os.makedirs(jobs_dir, exist_ok=True)
    # remove stale pages
    for fn in os.listdir(jobs_dir):
        if fn.endswith(".html") and fn[:-5] not in jobs:
            os.unlink(os.path.join(jobs_dir, fn))
    for key, job in jobs.items():
        page = job_page(key, job, descs.get(key), official.get(key, "/"))
        with open(os.path.join(jobs_dir, key + ".html"), "w",
                  encoding="utf-8") as f:
            f.write(page)
    urls = [SITE + "/"] + [f"{SITE}/jobs/{k}.html" for k in jobs]
    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n'
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
               + "".join(f"<url><loc>{u}</loc></url>\n" for u in urls)
               + "</urlset>\n")
    with open(os.path.join(HERE, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(sitemap)
    with open(os.path.join(HERE, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
    print(f"generated {len(jobs)} job pages + sitemap.xml + robots.txt")


if __name__ == "__main__":
    sys.exit(main())
