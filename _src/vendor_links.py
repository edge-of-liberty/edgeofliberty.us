"""Format website links for display or approved edits, never mutate historical data."""
import re
from urllib.parse import urlsplit

DOMAINS = dict(facebook='facebook.com', instagram='instagram.com', tiktok='tiktok.com',
               youtube='youtube.com')
PATTERNS = dict(facebook=r'[a-z0-9.]+', instagram=r'[\w.]{1,30}', tiktok=r'[\w.]{1,24}',
                youtube=r'[\w.-]+')

def vendor_link(field, value):
    raw = (value or '').strip()
    domain = DOMAINS.get(field, '')  # Website/store are formatted only for public display.
    if not raw or len(raw)>2048 or re.search(r'[\s\\<>"\x00-\x1f]',raw):
        return ''
    absolute = re.match(r'https?://[^/]',raw,re.I)
    if absolute or (re.match(r'(?:[a-z0-9-]+\.)+[a-z]{2,}(?:[/?#]|$)',raw,re.I)
                    and (not domain or '/' in raw or raw.endswith(domain))):
        link = raw if absolute else 'https://'+raw
        try:
            u = urlsplit(link)
            if u.username is not None or u.port == 0 or len(link)>2048:return ''
            return link if re.fullmatch(r'([a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}',u.hostname or '',re.I) else ''
        except ValueError:
            return ''
    if not domain or raw.startswith('//'):return ''
    handle = raw.removeprefix('/').removesuffix('/').removeprefix('@')
    prefix = 'https://www.'+domain+'/'
    paths = {'facebook':r'groups/[\w.-]+|profile\.php\?id=\d+', 'youtube':r'(channel|c|user)/[\w.-]+'}
    if field in paths and re.fullmatch(paths[field],handle,re.ASCII):return prefix+handle
    if field=='youtube' and not re.match(r'/?@',raw):return ''
    if not re.fullmatch(PATTERNS[field],handle,re.I|re.ASCII) or '..' in handle or handle.startswith('.') or handle.endswith('.') or len(handle)>100:return ''
    return prefix+('@' if field in ('youtube','tiktok') else '')+handle+('/' if field=='instagram' else '')
