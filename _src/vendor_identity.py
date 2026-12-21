"""Public URL aliases only; private order emails never enter this file."""
import json
import re
from pathlib import Path
from html import escape
ROOT=Path(__file__).resolve().parents[1]
PATTERN=re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')

def slugify(name):
    import unicodedata
    return re.sub('[^a-z0-9]+','-',unicodedata.normalize('NFKD',name).encode('ascii','ignore').decode().lower().replace('&','')).strip('-')

def planning_slug(value):
    # Keep established IDs. Normalize Unicode formula results, never paths or sheet errors.
    raw=value.strip()
    if raw.isascii() or re.search(r'[/\\?#%:]|[\x00-\x1f]',raw):
        return raw
    return slugify(raw)

def load(root=ROOT):
    path=Path(root)/'_data/vendor-aliases.json'
    aliases=json.loads(path.read_text()) if path.exists() else {}
    for old,new in aliases.items():
        if not PATTERN.fullmatch(old) or not PATTERN.fullmatch(new):raise ValueError('Invalid vendor URL alias')
        canonical(old,aliases)
    return aliases

def canonical(slug,aliases):
    seen=set()
    while slug in aliases:
        if slug in seen:raise ValueError('Vendor redirect cycle')
        seen.add(slug);slug=aliases[slug]
    return slug

def rename(root,old,new):
    root=Path(root);aliases=load(root)
    if not PATTERN.fullmatch(new) or not PATTERN.fullmatch(old):raise ValueError('Invalid vendor slug')
    old=canonical(old,aliases)
    if old==new:return
    journal=root/'_local/vendor-rename.json'
    intent={'old':old,'new':new}
    recovery=json.loads(journal.read_text()) if journal.exists() else None
    if recovery and recovery!=intent:raise ValueError('Another vendor rename requires recovery first')
    if new in aliases or ((root/new).exists() and recovery!=intent):raise ValueError('New vendor URL already exists')
    if not recovery:
        journal.parent.mkdir(exist_ok=True)
        journal.write_text(json.dumps(intent))
    # A durable intent permits recovery if interrupted after the directory move.
    if (root/old).exists():
        if (root/new).exists():raise ValueError('Both rename directories exist; manual review required')
        (root/old).rename(root/new)
    elif not (root/new).exists():(root/new).mkdir()
    aliases[old]=new
    aliases={key:canonical(value,aliases) for key,value in aliases.items()}
    target=root/'_data/vendor-aliases.json';temp=target.with_suffix('.tmp')
    temp.write_text(json.dumps(aliases,indent=2)+'\n');temp.replace(target)
    journal.unlink(missing_ok=True)
    redirects(root,aliases)

def redirects(root=ROOT,aliases=None):
    root=Path(root);aliases=load(root) if aliases is None else aliases
    for old in aliases:
        url='https://www.edgeofliberty.us/'+canonical(old,aliases)+'/'
        path=root/old;path.mkdir(exist_ok=True)
        (path/'index.html').write_text('<!DOCTYPE html>\n<html lang="en">\n<head>\n  <meta charset="UTF-8">\n  <title>Redirecting…</title>\n  <meta http-equiv="refresh" content="0; url='+escape(url,quote=True)+'">\n  <link rel="canonical" href="'+escape(url,quote=True)+'">\n  <script>window.location.replace('+json.dumps(url)+');</script>\n</head>\n<body>\n  <p>Redirecting to <a href="'+escape(url,quote=True)+'">'+escape(url)+'</a></p>\n</body>\n</html>\n')
