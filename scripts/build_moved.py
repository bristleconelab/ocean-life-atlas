"""Ocean Life Atlas moved into Fauna Atlas (2026-11-28): every old address keeps working.

Writes moved/_redirects (Cloudflare Pages, 301):
  /species/<slug>/  -> the same animal's Fauna Atlas page, matched by scientific name (Fauna's /animals/<slug>/),
                       else the Fauna globe on that species (#sp=<GBIF key>, from GBIF's name match)
  /places/<slug>/   -> the Fauna globe at that place (#at=lat,lon)
  /species/, /places/, /about/ -> the Fauna index pages
The root and unknown paths serve moved/index.html, which turns an old #at= / #sp=<WoRMS AphiaID> link into a Fauna one
in the browser (WoRMS name -> GBIF key).

usage: python3 -I scripts/build_moved.py <fauna-atlas dist dir>
"""
import glob
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAUNA = 'https://fauna.bristleconelab.org'


def title(path):
    with open(path, encoding='utf-8') as fh:
        m = re.search(r'<title>([^<]*)', fh.read())
    return m.group(1) if m else ''


def main():
    fauna_dist = sys.argv[1]
    by_sci = {}
    for f in glob.glob(os.path.join(fauna_dist, 'animals', '*', 'index.html')):
        m = re.search(r'\(([^)]+)\)', title(f))
        if m:
            by_sci[m.group(1).lower()] = os.path.basename(os.path.dirname(f))
    lines, pages, globe, unmatched = [], 0, 0, []
    for f in sorted(glob.glob(os.path.join(ROOT, 'public', 'species', '*', 'index.html'))):
        slug = os.path.basename(os.path.dirname(f))
        m = re.search(r'\(([^)]+)\)', title(f))
        sci = m.group(1) if m else ''
        if sci.lower() in by_sci:
            lines.append(f'/species/{slug}/ {FAUNA}/animals/{by_sci[sci.lower()]}/ 301')
            pages += 1
            continue
        req = urllib.request.Request('https://api.gbif.org/v1/species/match?' + urllib.parse.urlencode({'name': sci, 'kingdom': 'Animalia'}),
                                     headers={'User-Agent': 'ocean-life-atlas-moved/1.0'})
        g = {}
        for attempt in range(4):  # GBIF sometimes holds a request for a minute
            try:
                g = json.load(urllib.request.urlopen(req, timeout=60)) if sci else {}
                break
            except (TimeoutError, OSError):
                time.sleep(10 * (attempt + 1))
        key = g.get('acceptedUsageKey') or g.get('speciesKey') or g.get('usageKey')
        if key:
            lines.append(f'/species/{slug}/ {FAUNA}/#sp={key} 301')
            globe += 1
        else:
            lines.append(f'/species/{slug}/ {FAUNA}/animals/ 301')
            unmatched.append(sci or slug)
    for f in sorted(glob.glob(os.path.join(ROOT, 'public', 'places', '*', 'index.html'))):
        slug = os.path.basename(os.path.dirname(f))
        with open(f, encoding='utf-8') as fh:
            m = re.search(r'"latitude":(-?[\d.]+),"longitude":(-?[\d.]+)', fh.read())
        lines.append(f'/places/{slug}/ {FAUNA}/#at={float(m.group(1)):.2f},{float(m.group(2)):.2f} 301' if m else f'/places/{slug}/ {FAUNA}/places/ 301')
    lines += [f'/species/ {FAUNA}/animals/ 301', f'/places/ {FAUNA}/places/ 301', f'/about/ {FAUNA}/ 301']
    with open(os.path.join(ROOT, 'moved', '_redirects'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(lines) + '\n')
    print(f'{len(lines)} rules: {pages} species to Fauna pages, {globe} to the Fauna globe, {len(unmatched)} unmatched {unmatched[:5]}')


if __name__ == '__main__':
    sys.exit(main())
