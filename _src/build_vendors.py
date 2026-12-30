#!/usr/bin/env python3
from datetime import datetime
import html
import json
import re
from pathlib import Path
from urllib.parse import urlsplit
import os
import sys
from vendor_links import DOMAINS, vendor_link

# Expected vendor layout: ROOT/<slug>/{description.txt, image files...} — no subdirs, no copying

if len(sys.argv) != 3:
    print("Usage: build_vendors.py <root> <build_json>", file=sys.stderr)
    sys.exit(1)

ROOT = sys.argv[1]
BUILD_JSON = sys.argv[2]


def yaml_quote(s: str) -> str:
    if s is None:
        s = ""
    s = str(s).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{s}"'


def html_text(s):
    return html.escape(s or "")


def html_attr(s):
    return html.escape(s or "", quote=True)


SITE_BASE = "https://www.edgeofliberty.us"
VENUE_CITY = "Valparaiso"
VENUE_REGION = "IN"


def clean_truncate(s, limit):
    """Collapse whitespace and truncate on a word boundary (never mid-word)."""
    s = " ".join((s or "").split())
    if len(s) <= limit:
        return s
    return s[:limit].rsplit(" ", 1)[0].rstrip(" ,.;:—-")


def build_title(name, short_desc):
    """Keyword- and location-rich <title>, e.g.
    'Down The Rabbit Hole Sourdough – Artisan sourdough breads | Valparaiso, IN'."""
    if short_desc:
        base = clean_truncate(f"{name} – {short_desc}", 60)
        return f"{base} | {VENUE_CITY}, {VENUE_REGION}"
    return f"{name} | The Edge of Liberty Craft Fair, {VENUE_CITY} {VENUE_REGION}"


def build_social_title(name):
    """Short title for Facebook/Twitter cards; keep the event context visible."""
    return f"{name} at The Edge of Liberty Craft Fair"


def build_meta_description(text, short_desc, name):
    """Clean, sentence-safe meta description with product + location, never cut mid-word."""
    base = (text.split("\n")[0].strip() if text else "") or short_desc or name
    suffix = f" Find {name} at The Edge of Liberty Craft Fair in {VENUE_CITY}, {VENUE_REGION}."
    base = clean_truncate(base, max(40, 157 - len(suffix)))
    if base and base[-1] not in ".!?":
        base += "."
    return (base + suffix).strip()


def vendor_jsonld(v, name, slug, hero_image, desc):
    """Organization + breadcrumb structured data so search engines recognize the vendor."""
    url = f"{SITE_BASE}/{slug}/"
    org = {"@type": "Organization", "@id": url + "#org", "name": name, "url": url}
    if desc:
        org["description"] = clean_truncate(desc, 300)
    if hero_image:
        org["image"] = f"{SITE_BASE}/{slug}/{hero_image}"
    same_as = [
        (v.get(field) or "").strip()
        for field in ("website", "store", "facebook", "instagram", "youtube", "tiktok")
        if (v.get(field) or "").strip().startswith("http")
    ]
    if same_as:
        org["sameAs"] = same_as
    if (v.get("public_phone") or "").strip():
        org["telephone"] = v["public_phone"].strip()
    if (v.get("public_email") or "").strip():
        org["email"] = v["public_email"].strip()
    org["areaServed"] = {"@type": "City", "name": f"{VENUE_CITY}, Indiana"}
    breadcrumb = {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE_BASE + "/"},
            {"@type": "ListItem", "position": 2, "name": name, "item": url},
        ],
    }
    graph = {"@context": "https://schema.org", "@graph": [org, breadcrumb]}
    return '<script type="application/ld+json">\n' + json.dumps(graph, indent=2, ensure_ascii=False) + "\n</script>\n"


def product_lines(text):
    # Treat only a whole block of short labels as a list. Keep prose and
    # explicitly marked Markdown lists in the existing renderer.
    for block in re.split(r"(?m)(^[ \t]*\n)", text):
        items = block.splitlines()
        if len(items) > 1 and all(
            0 < len(item.strip()) <= 48 and len(item.split()) <= 6
            and not item.strip().startswith(("- ", "* ", "• "))
            and not item.rstrip().endswith((".", "!", "?", ",", ":", ";"))
            for item in items
        ):
            yield from ("- " + item for item in items)
        else:
            yield from items


def render_markdownish(text, products=False):
    lines = product_lines(text) if products else text.splitlines()
    out = []
    in_list = False

    for line in lines:
        line = line.rstrip()

        if not line.strip():
            if in_list:
                out.append("</ul>")
                in_list = False
            out.append("<br>")
            continue

        if line.startswith("- ") or line.startswith("* "):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{html_text(line[2:].strip())}</li>")
        else:
            if in_list:
                out.append("</ul>")
                in_list = False
            out.append(f"<p>{html_text(line)}</p>")

    if in_list:
        out.append("</ul>")

    return "\n".join(out)


with open(BUILD_JSON, encoding="utf-8") as f:
    data = json.load(f)

# Identity ingestion is independent of annual directory/publication eligibility.
identity_vendors = data["vendors"]
for vendor in identity_vendors:
    phone = (vendor.get("public_phone") or "").strip()
    if not re.fullmatch(r"(?:\([2-9][0-9]{2}\)|[2-9][0-9]{2})[ .-]*[2-9][0-9]{2}[ .-]*[0-9]{4}", phone):
        vendor["public_phone"] = ""
    for field in (*DOMAINS, 'website', 'store'):
        if field in vendor:vendor[field] = vendor_link(field, vendor[field])
    # Retired BCF storefront must not reappear from historical registration data.
    for field in ('website', 'store'):
        link = urlsplit(vendor.get(field) or '')
        if (link.hostname or '').lower().removeprefix('www.') == 'batshitcrazyfarms.com':
            if field == 'store' or '/ols/' in link.path or link.path.startswith('/off-season-market'):
                vendor[field] = ''

directory_vendors = [v for v in identity_vendors
                     if "participation" not in v or any(v["participation"].values())]
page_vendors = [v for v in identity_vendors
                if v in directory_vendors or os.path.isfile(os.path.join(ROOT, v["slug"], "index.html"))]
regular_vendors = [v for v in page_vendors if v.get("type") != "Sponsor"]
sponsors = [v for v in directory_vendors if v.get("type") == "Sponsor"]

# Scaffold step: ensure directories and description.txt for regular vendors
for v in regular_vendors:
    slug = v["slug"]
    outdir = os.path.join(ROOT, slug)
    os.makedirs(outdir, exist_ok=True)
    desc_path = os.path.join(outdir, "description.txt")
    if not os.path.exists(desc_path):
        with open(desc_path, "w", encoding="utf-8") as f:
            pass

# Generate vendors dropdown include (alphabetical, scrollable)
includes_dir = os.path.join(ROOT, "_includes")
os.makedirs(includes_dir, exist_ok=True)

dropdown_path = os.path.join(includes_dir, "vendors_dropdown.html")

sorted_vendors = sorted([v for v in directory_vendors if v.get("type") != "Sponsor"], key=lambda v: v["name"].lower())

vendors_2027 = [v for v in sorted_vendors if v.get("participation", {}).get("2027")]

with open(dropdown_path, "w", encoding="utf-8") as df:
    df.write('<div class="dropdown-menu dropdown-scroll">\n')
    df.write('<a href="/book/" target="_top" rel="noopener">Become a Vendor</a>\n')
    df.write('<div class="dropdown-divider"></div>\n')
    for v in vendors_2027:
        df.write(f'<a href="/{html_attr(v["slug"])}/">{html_text(v["name"])}</a>\n')
    df.write('</div>\n')

# Generate home_vendors.html include (intro + list)
home_vendors_path = os.path.join(includes_dir, "home_vendors.html")

with open(home_vendors_path, "w", encoding="utf-8") as hf:
    other_vendors = [v for v in sorted_vendors if v not in vendors_2027]
    groups = [("Our 2027 Craft Fair Vendors", vendors_2027),
              ("Other Craft Fair Vendors", other_vendors)] if data.get("years") else [("Our Craft Fair Vendors", sorted_vendors)]
    for heading, vendors in groups:
        if not vendors:
            continue
        hf.write(f"<h2>{heading}</h2>\n")
        hf.write('<div class="home-vendor-list">\n')
        for v in vendors:
            name = v["name"]
            slug = v["slug"]
            short_desc = (v.get("short_description") or "").strip()
            if short_desc:
                hf.write(f'<p><a href="/{html_attr(slug)}/">{html_text(name)}</a> — {html_text(short_desc)}</p>\n')
            else:
                hf.write(f'<p><a href="/{html_attr(slug)}/">{html_text(name)}</a></p>\n')
        hf.write('</div>\n')

count = 0

for v in regular_vendors:
    slug = v["slug"]
    name = v["name"]

    outdir = os.path.join(ROOT, slug)
    # No directory creation here; scaffold step already ensured it

    # Images and description live directly in ROOT/<slug>/ — no duplication, no copying
    src_dir = outdir

    images = []
    exts = {".jpg", ".jpeg", ".png", ".webp", ".gif"}

    if os.path.isdir(src_dir):
        for fn in sorted(os.listdir(src_dir)):
            if fn.startswith("."):
                continue
            if fn.lower() == "description.txt":
                continue

            _, ext = os.path.splitext(fn)
            if ext.lower() in exts:
                images.append(fn)

    # Primary image for OG / social sharing (first alphabetically)
    hero_image = images[0] if images else ""

    # Description sources
    desc_path = os.path.join(src_dir, "description.txt")
    file_text = ""
    if os.path.exists(desc_path):
        with open(desc_path, encoding="utf-8") as f:
            file_text = f.read().strip()

    short_desc = (v.get("short_description") or "").strip()
    body_text = file_text or short_desc
    lead_source = short_desc or (body_text.split("\n")[0].strip() if body_text else "")

    page_title = build_title(name, short_desc)
    social_title = build_social_title(name)
    meta_desc = build_meta_description(short_desc or file_text, short_desc, name)
    img_alt = clean_truncate(f"{name} – {short_desc}", 110) if short_desc else name

    page = Path(outdir) / 'index.html'
    previous = page.read_text(encoding='utf-8') if page.is_file() else ''
    with open(page, "w", encoding="utf-8") as f:
        f.write("---\n")
        f.write("layout: default\n")
        f.write(f"title: {yaml_quote(page_title)}\n")
        f.write(f"og_title: {yaml_quote(social_title)}\n")

        # OG / social metadata (used by layout)
        if hero_image:
            f.write(f"image: {yaml_quote(f'/{slug}/{hero_image}')}\n")
            f.write(f"og_image: {yaml_quote(f'/{slug}/{hero_image}')}\n")

        if meta_desc:
            f.write(f"description: {yaml_quote(meta_desc)}\n")
            f.write(f"og_description: {yaml_quote(meta_desc)}\n")

        f.write("---\n\n")

        # Structured data: identify the vendor as an Organization + breadcrumb
        f.write(vendor_jsonld(v, name, slug, hero_image, lead_source))

        f.write('<section class="vendor-page">\n')
        f.write(f"<h1>{html_text(name)}</h1>\n")

        f.write('<div class="vendor-content">\n')

        # SEO lead line: product + location keywords as real, crawlable body copy
        if lead_source:
            lead = (
                f"{html_text(lead_source)} — find {html_text(name)} at The Edge of Liberty "
                f"Craft Fair in {VENUE_CITY}, {VENUE_REGION} (Northwest Indiana)."
            )
            f.write(f'<p class="vendor-lead">{lead}</p>\n')

        # Match the registration editor; omit empty sections and their headings.
        for filename,heading in [('description.txt','About the vendor'),('products.txt','Products and services')]:
            path=os.path.join(src_dir,filename)
            if os.path.isfile(path):
                with open(path,encoding='utf-8') as content_file:
                    content=content_file.read()
                if content.strip():
                    f.write(f'<section class="vendor-profile-section"><h3>{heading}</h3>\n')
                    f.write(render_markdownish(content, products=filename=="products.txt"))
                    f.write('\n</section>\n')

        # Contact & Links block
        contact_fields = [
            ("website", ""),
            ("store", ""),
            ("facebook", ""),
            ("instagram", ""),
            ("youtube", ""),
            ("tiktok", ""),
            ("public_email", "mailto:"),
            ("public_phone", "tel:"),
        ]
        links = []
        for field, prefix in contact_fields:
            val = (v.get(field) or "").strip()
            if val:
                if field == "public_email":
                    links.append(f'<li><a href="mailto:{html_attr(val)}">Email</a></li>')
                elif field == "public_phone":
                    links.append(f'<li><a href="tel:{html_attr(val)}">Phone</a></li>')
                else:
                    links.append(f'<li><a href="{html_attr(val)}">{html_text(field.capitalize())}</a></li>')

        if links:
            f.write("<h3>Contact & Links</h3>\n")
            f.write("<ul>\n")
            for link in links:
                f.write(link + "\n")
            f.write("</ul>\n")
        else:
            f.write('<p class="vendor-inperson-only">This vendor currently sells in person at our craft fairs only.</p>\n')

        entries = sorted((d for d in v.get("dates", [])
                          if (d.get("status") or "").strip().casefold() != "absent"),
                         key=lambda d: datetime.strptime(d["display"], "%B %d, %Y"))
        year_entries = [(year, [d for d in entries if d["slug"].endswith(f"-{year}")])
                        for year in data.get("years", [])]
        populated_years = [(year, dates) for year, dates in year_entries if dates]
        if entries:
            f.write('<div class="vendor-dates">\n')
            f.write("<h3>Find us at these craft fair dates</h3>\n")
            if len(populated_years) == 2:
                f.write('<div class="vendor-year-columns">\n')
                for year, dates in populated_years:
                    f.write(f'<section class="vendor-year"><h4>{year} Craft Fairs</h4>\n<ul>\n')
                    for d in dates:
                        f.write(f'<li><a href="/{html_attr(d["slug"])}/">{html_text(d["display"])}</a></li>\n')
                    f.write("</ul>\n</section>\n")
                f.write('</div>\n')
            else:
                f.write("<ul>\n")
                for d in entries:
                    f.write(f'<li><a href="/{html_attr(d["slug"])}/">{html_text(d["display"])}</a></li>\n')
                f.write("</ul>\n")
            f.write("</div>\n")

        # Photos section
        if images:
            f.write("<h3>Gallery</h3>\n")
            f.write('<div class="vendor-photos constrained-gallery">\n')
            f.write('<div class="vendor-masonry">\n')
            for img in images:
                src = img
                f.write(f'<img class="vendor-photo" src="{html_attr(src)}" alt="{html_attr(img_alt)}" loading="lazy">\n')
            f.write("</div>\n")
            f.write("</div>\n")

        f.write("</div>\n")

        f.write("</section>\n")

    # An unchanged rebuild must not deploy solely to strip publication proofs.
    suffix = re.search(r'(?:\n<!-- eol-approved:[a-f0-9]{64} -->\n)+\Z', previous)
    if suffix and previous[:suffix.start()] == page.read_text(encoding='utf-8'):
        page.write_text(previous, encoding='utf-8')
    count += 1

print(f"Generated {count} vendor pages", file=sys.stderr)

# Generate sponsors.html page
sponsors_path = os.path.join(ROOT, "sponsors.html")
with open(sponsors_path, "w", encoding="utf-8") as sf:
    sf.write("---\n")
    sf.write("layout: default\n")
    sf.write('title: "Sponsors"\n')
    sf.write("---\n\n")

    sf.write('<section class="sponsors-page">\n')
    sf.write('{% include sponsor_intro.html %}\n')
    sf.write('<table class="sponsors-table">\n')

    # Hidden header row for accessibility / alignment
    sf.write('<thead style="display:none;">\n')
    sf.write("<tr>\n")
    sf.write("<th>Company</th>\n")
    sf.write("<th>Link</th>\n")
    sf.write("<th>Contact</th>\n")
    sf.write("<th>Proof</th>\n")
    sf.write("</tr>\n")
    sf.write("</thead>\n")

    sf.write("<tbody>\n")

    for v in sponsors:
        name = (v.get("name") or "").strip()
        website = (v.get("website") or "").strip()
        facebook = (v.get("facebook") or "").strip()
        contact_email = (v.get("public_email") or "").strip()
        contact_phone = (v.get("public_phone") or "").strip()
        slug = (v.get("slug") or "").strip()

        # Determine website or facebook cell
        site_link = website if website else (facebook if facebook else "")

        # Determine public contact cell
        contact = contact_email if contact_email else (contact_phone if contact_phone else "")

        sf.write("<tr>\n")

        # Company
        sf.write(f'<td class="sponsor-name">{name}</td>\n')

        # Website / Facebook
        if site_link:
            label = "Facebook" if "facebook.com" in site_link.lower() else "Visit site"
            sf.write(f'<td class="sponsor-link"><a href="{site_link}" target="_blank" rel="noopener">{label}</a></td>\n')
        else:
            sf.write('<td class="sponsor-link"></td>\n')

        # Contact
        if contact:
            if contact_email:
                sf.write(f'<td class="sponsor-contact"><a href="mailto:{contact}">Email</a></td>\n')
            elif contact_phone:
                sf.write(f'<td class="sponsor-contact"><a href="tel:{contact}">Call</a></td>\n')
            else:
                sf.write(f'<td class="sponsor-contact">{contact}</td>\n')
        else:
            sf.write('<td class="sponsor-contact"></td>\n')

        # Proof link
        proof_link = f"/proof/{slug}.pdf"
        sf.write(f'<td class="sponsor-proof"><a href="{proof_link}" title="View sign proof" aria-label="View sign proof">📋</a></td>\n')

        sf.write("</tr>\n")

    sf.write("</tbody>\n")
    sf.write("</table>\n")
    sf.write("</section>\n")
