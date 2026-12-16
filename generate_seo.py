#!/usr/bin/env python3
"""Generate per-job, per-company and per-category static SEO pages,
sitemap.xml and robots.txt for PrivateJob.

Run after ANY edit to index.html (e.g. daily jobs cron adds jobs):
    python3 generate_seo.py
Reads DATA/DESCS/OFFICIAL from index.html in this folder and writes:
    jobs/<key>.html        (one crawlable page per job)
    companies/<slug>.html  (one page per company, real jobs + logo)
    categories/<slug>.html (one page per homepage category box)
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

ALIAS = {"Tata Consultancy Services (TCS)": "TCS", "TCS NQT": "TCS",
         "Infosys InfyTQ": "Infosys", "Wipro NLTH": "Wipro",
         "Cognizant GenC": "Cognizant"}


def norm_company(name):
    return ALIAS.get(name or "", name or "")


def slugify(name):
    slug = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")
    return slug or "company"


def load_logos():
    """Real company logos (data URIs) already embedded in index.html."""
    text = open(os.path.join(HERE, "index.html"), encoding="utf-8").read()
    m = re.search(r"var COMPANY_LOGOS = (\{.*?\});\n", text, re.S)
    if not m:
        return {}
    try:
        return json.loads(m.group(1))
    except Exception:
        return {}


CATEGORIES = [
    ("latest-jobs", "Latest Private Jobs 2026",
     "All private jobs currently listed on PrivateJob. Apply directly on "
     "the company's official website — no registration, no fees."),
    ("walkin", "Walk-in Interviews 2026",
     "Walk-in interviews and interview calls listed on PrivateJob. "
     "Confirm the venue on the company's official page before you go."),
    ("internship", "Internships 2026",
     "Internships and apprentice programs for students and freshers, "
     "with apply links to the company's official page."),
    ("results", "Private Job Results / Shortlist Status",
     "How to check private company results and shortlist status on the "
     "official portal."),
    ("wfh", "Work From Home Jobs",
     "Work from home — remote and hybrid private jobs listed on PrivateJob."),
    ("syllabus", "Syllabus / Test Pattern 2026",
     "Online test pattern and syllabus pages for major private companies."),
    ("shortlist", "Shortlist Updates",
     "Shortlist updates for major private job drives."),
]


def category_job_keys():
    """Job keys per homepage category box, read from index.html joblists."""
    text = open(os.path.join(HERE, "index.html"), encoding="utf-8").read()
    out = {}
    for slug, _title, _desc in CATEGORIES:
        if slug == "latest-jobs":
            continue  # filled with all jobs in main()
        m = re.search(r'<section class="box" id="%s">(.*?)</section>' % slug,
                      text, re.S)
        keys = []
        if m:
            for k in re.findall(r'data-job="([^"]+)"', m.group(1)):
                if k not in keys:
                    keys.append(k)
        out[slug] = keys
    return out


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
<p><a href="/">Home</a> &raquo; <a href="{company_url}">{company} jobs</a></p>
<h1>{title}</h1>
<p class="company"><a href="{company_url}">{company}</a></p>
<p>{date_line}</p>
<div class="card">{short}</div>
{rows_html}
{desc_html}
{fee_html}
{how_html}
<p><a class="apply" href="{apply_url}" rel="nofollow noopener" target="_blank">Apply on the official website</a></p>
<p><a href="{company_url}">More {company} jobs on PrivateJob</a> &middot; <a href="/">All private jobs</a></p>
<p class="note">Applications are submitted on the company's official website. PrivateJob never charges any fee.</p>
<p class="note">PrivateJob is built by <a href="/about.html">Saurabh Varma</a>.</p>
</main>
</body>
</html>
"""


def job_page(key, job, desc, apply_url):
    title = job.get("title", key)
    company = norm_company(job.get("company", ""))
    company_url = "/companies/%s.html" % slugify(company)
    _rows0 = job.get("rows") or []
    _loc = str(_rows0[0][1]) if _rows0 and len(_rows0[0]) > 1 else ""
    seo_title = title
    if company and company.lower() not in title.lower():
        seo_title = "%s — %s" % (company, title)
    if _loc and _loc.lower() not in seo_title.lower():
        seo_title = "%s — %s" % (seo_title, _loc)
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
    # Search Console (16 Dec 2026): JobPosting without datePosted is a
    # critical issue. Parse the displayed date; month-only listings use
    # the 1st of that month. Result/syllabus pages are not jobs, so they
    # get WebPage schema instead of JobPosting.
    import datetime as _dt
    _raw_date = str(job.get("date", "")).strip()
    _date_posted = None
    for _fmt in ("%d %B %Y", "%B %Y"):
        try:
            _date_posted = _dt.datetime.strptime(
                _raw_date.split(" — ")[0].strip(), _fmt).strftime("%Y-%m-%d")
            break
        except ValueError:
            pass
    if _date_posted is None:
        jsonld = {
            "@context": "https://schema.org",
            "@type": "WebPage",
            "name": title,
            "description": meta_desc,
            "url": canonical,
        }
        return PAGE.format(
            title=esc(seo_title), meta_desc=esc(meta_desc), company_url=company_url, canonical=canonical,
            site=SITE, jsonld=json.dumps(jsonld, ensure_ascii=False),
            company=esc(company), date_line=esc(job.get("date", "")),
            short=short_html, rows_html=rows_html, desc_html=desc_html,
            fee_html=fee_html, how_html=how_html, apply_url=esc(apply_url))
    jsonld = {
        "@context": "https://schema.org",
        "@type": "JobPosting",
        "title": title,
        "description": meta_desc,
        "datePosted": _date_posted,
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
        title=esc(seo_title), meta_desc=esc(meta_desc), company_url=company_url, canonical=canonical,
        site=SITE, jsonld=json.dumps(jsonld, ensure_ascii=False),
        company=esc(company), date_line=esc(job.get("date", "")),
        short=short_html, rows_html=rows_html, desc_html=desc_html,
        fee_html=fee_html, how_html=how_html, apply_url=esc(apply_url))


LISTING_PAGE = """<!doctype html>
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
  .logo{{max-height:64px;max-width:220px;background:#fff;border:1px solid #eedde3;border-radius:12px;padding:8px}}
  .card{{background:#fff;border:1px solid #eedde3;border-radius:14px;padding:20px;margin:18px 0}}
  .card ul{{list-style:none;padding:0;margin:0}}
  .card li{{padding:10px 0;border-bottom:1px solid #f6e6ec}}
  .card li:last-child{{border-bottom:0}}
  .card a{{color:#1a56db;text-decoration:none;font-weight:600}}
  .meta{{color:#555;font-size:14px}}
  .note{{color:#555;font-size:14px}}
</style>
</head>
<body>
<header><img src="/logo.svg" alt="PrivateJob logo" /><a href="/">PrivateJob</a></header>
<main>
<p><a href="/">Home</a> &raquo; {crumb}</p>
{logo_html}
<h1>{title}</h1>
<p>{intro}</p>
<div class="card"><ul>{items}</ul></div>
<p><a href="/">All private jobs on PrivateJob</a></p>
<p class="note">Applications are submitted on the company's official website. PrivateJob never charges any fee.</p>
<p class="note">PrivateJob is built by <a href="/about.html">Saurabh Varma</a>.</p>
</main>
</body>
</html>
"""


def listing_page(title, meta_desc, canonical, crumb, intro, job_items,
                 logo_html=""):
    items = "".join(
        '<li><a href="/jobs/%s.html">%s</a><div class="meta">%s</div></li>'
        % (k, esc(t), esc(m)) for k, t, m in job_items)
    jsonld = {"@context": "https://schema.org", "@graph": [
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home",
             "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": crumb,
             "item": canonical}]},
        {"@type": "ItemList", "name": title,
         "numberOfItems": len(job_items),
         "itemListElement": [
             {"@type": "ListItem", "position": i + 1, "name": t,
              "url": "%s/jobs/%s.html" % (SITE, k)}
             for i, (k, t, _m) in enumerate(job_items)]}]}
    return LISTING_PAGE.format(
        title=esc(title), meta_desc=esc(meta_desc), canonical=canonical,
        site=SITE, jsonld=json.dumps(jsonld, ensure_ascii=False),
        crumb=esc(crumb), intro=esc(intro), items=items,
        logo_html=logo_html)


ABOUT_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>About PrivateJob — Built by Saurabh Varma | PrivateJob</title>
<meta name="description" content="PrivateJob (privatejob.live) was built by Saurabh Varma. Big companies' latest job posts in one place, completely free — apply directly on the company's official website. No registration, no fees, no middleman, no mediator." />
<meta name="author" content="Saurabh Varma" />
<link rel="canonical" href="{site}/about.html" />
<meta property="og:type" content="profile" />
<meta property="og:title" content="About PrivateJob — Built by Saurabh Varma" />
<meta property="og:description" content="Saurabh Varma built PrivateJob so job seekers do not have to wander from site to site. Every job here applies on the company's own official website, free." />
<meta property="og:url" content="{site}/about.html" />
<meta property="og:image" content="{site}/logo.svg" />
<link rel="icon" type="image/png" href="/logo.svg" />
<script type="application/ld+json">{{"@context":"https://schema.org","@graph":[{{"@type":"Person","@id":"{site}/about.html#saurabh-varma","name":"Saurabh Varma","jobTitle":"Founder, PrivateJob","url":"{site}/about.html","description":"Saurabh Varma is the founder of PrivateJob (privatejob.live), a free private-jobs website listing big companies' latest job posts with direct apply links to each company's official careers page."}},{{"@type":"Organization","name":"PrivateJob","url":"{site}/","logo":"{site}/logo.svg","founder":{{"@id":"{site}/about.html#saurabh-varma"}}}},{{"@type":"WebSite","name":"PrivateJob","url":"{site}/","author":{{"@id":"{site}/about.html#saurabh-varma"}}}}]}}</script>
<style>
  body{{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;margin:0;color:#222;background:#fdf7f9}}
  header{{background:#7a0f2c;color:#fff;padding:14px 20px;display:flex;align-items:center;gap:12px}}
  header img{{width:44px;height:44px;border-radius:50%}}
  header a{{color:#fff;text-decoration:none;font-weight:700;font-size:20px}}
  main{{max-width:820px;margin:0 auto;padding:24px 18px 48px}}
  h1{{font-size:28px;line-height:1.3;margin:8px 0}}
  .card{{background:#fff;border:1px solid #eedde3;border-radius:14px;padding:20px;margin:18px 0}}
  .note{{color:#555;font-size:14px}}
</style>
</head>
<body>
<header><img src="/logo.svg" alt="PrivateJob logo" /><a href="/">PrivateJob</a></header>
<main>
<p><a href="/">Home</a> &raquo; About</p>
<h1>About PrivateJob — built by Saurabh Varma</h1>
<div class="card">
<p><b>PrivateJob (privatejob.live) was built by Saurabh Varma.</b></p>
<p>Saurabh Varma built PrivateJob for one simple reason: job seekers should not have to wander from site to site, and nobody should have to pay a middleman to reach a company's own job post.</p>
<p>On PrivateJob, the latest job posts of big companies — TCS, Infosys, Amazon, Accenture, Wipro, HCLTech, Deloitte, Cognizant and more — are listed in one place. Every Apply button opens the exact job page on that company's official website.</p>
<p>Everything here is simple and completely free: no registration, no fees, no middleman, no mediator.</p>
<p><a href="/">See the latest private jobs on PrivateJob</a></p>
</div>
<p class="note">&copy; 2026 PrivateJob — built by Saurabh Varma. Applications are submitted on the company's official website. PrivateJob never charges any fee.</p>
</main>
</body>
</html>
"""


def about_page():
    return ABOUT_PAGE.format(site=SITE)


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
    # per-company pages
    logos = load_logos()
    by_company = {}
    for key, job in jobs.items():
        by_company.setdefault(norm_company(job.get("company", "")), []).append(key)
    comp_dir = os.path.join(HERE, "companies")
    os.makedirs(comp_dir, exist_ok=True)
    comp_slugs = {slugify(c) for c in by_company if c}
    for fn in os.listdir(comp_dir):
        if fn.endswith(".html") and fn[:-5] not in comp_slugs:
            os.unlink(os.path.join(comp_dir, fn))
    for company, keys in sorted(by_company.items()):
        if not company:
            continue
        slug = slugify(company)
        items = [(k, jobs[k].get("title", k),
                  " · ".join(x for x in [jobs[k].get("date", "")] if x))
                 for k in keys]
        logo_html = ""
        if logos.get(company):
            logo_html = ('<p><img class="logo" src="%s" alt="%s logo" /></p>'
                         % (logos[company], esc(company)))
        title = "%s Jobs 2026 — %d Opening%s" % (
            company, len(keys), "s" if len(keys) != 1 else "")
        meta = ("%s jobs listed on PrivateJob: %d opening%s. Apply directly "
                "on the company's official website — no registration, "
                "no fees." % (company, len(keys),
                              "s" if len(keys) != 1 else ""))
        intro = ("%d %s job%s currently listed on PrivateJob. Click a job "
                 "for details; applying happens on the company's official "
                 "website, free." % (len(keys), company,
                                     "s" if len(keys) != 1 else ""))
        page = listing_page(title, meta, "%s/companies/%s.html" % (SITE, slug),
                            company + " jobs", intro, items, logo_html)
        with open(os.path.join(comp_dir, slug + ".html"), "w",
                  encoding="utf-8") as f:
            f.write(page)
    # per-category pages
    cat_keys = category_job_keys()
    cat_keys["latest-jobs"] = list(jobs.keys())
    cat_dir = os.path.join(HERE, "categories")
    os.makedirs(cat_dir, exist_ok=True)
    cat_slugs = {slug for slug, _t, _d in CATEGORIES if cat_keys.get(slug)}
    for fn in os.listdir(cat_dir):
        if fn.endswith(".html") and fn[:-5] not in cat_slugs:
            os.unlink(os.path.join(cat_dir, fn))
    for slug, title, desc in CATEGORIES:
        keys = [k for k in cat_keys.get(slug, []) if k in jobs]
        if not keys:
            continue
        items = [(k, jobs[k].get("title", k),
                  norm_company(jobs[k].get("company", ""))) for k in keys]
        page = listing_page(title, desc, "%s/categories/%s.html" % (SITE, slug),
                            title, desc, items)
        with open(os.path.join(cat_dir, slug + ".html"), "w",
                  encoding="utf-8") as f:
            f.write(page)
    with open(os.path.join(HERE, "about.html"), "w", encoding="utf-8") as f:
        f.write(about_page())
    urls = ([SITE + "/", SITE + "/about.html"]
            + [f"{SITE}/jobs/{k}.html" for k in jobs]
            + [f"{SITE}/companies/{slugify(c)}.html"
               for c in sorted(by_company) if c]
            + [f"{SITE}/categories/{slug}.html"
               for slug, _t, _d in CATEGORIES if cat_keys.get(slug)])
    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n'
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
               + "".join(f"<url><loc>{u}</loc></url>\n" for u in urls)
               + "</urlset>\n")
    with open(os.path.join(HERE, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(sitemap)
    with open(os.path.join(HERE, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
    print(f"generated {len(jobs)} job pages, {len(comp_slugs)} company pages, "
          f"{len(cat_slugs)} category pages, {len(urls)} sitemap URLs")


if __name__ == "__main__":
    sys.exit(main())
