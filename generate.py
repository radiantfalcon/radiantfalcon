"""Regenerate the public profile with Python 3.10+."""
import base64
import struct
import zlib
import json
from functools import cache
import os
import textwrap
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

OWNER = 'radiantfalcon'
HOME = f'https://github.com/{OWNER}'
ART = Path('assets')
KNOWN = set('Python Kotlin Java Rust JavaScript TypeScript HTML CSS Shell Go C C++ C# Swift Dart Ruby PHP Scala Lua SQL R Vue Svelte Objective-C PowerShell Haskell Elixir Zig Clojure Perl Julia Solidity SCSS'.split())


def get(path):
    headers = {'Accept': 'application/vnd.github+json'}
    if token := os.getenv('GITHUB_TOKEN'):
        headers['Authorization'] = 'Bearer ' + token
    with urlopen(Request('https://api.github.com/' + path, headers=headers), timeout=30) as response:
        return json.load(response)


def collect():
    repos, languages = [], {}
    page = 1
    while True:
        batch = get(f'users/{OWNER}/repos?per_page=100&page={page}&type=owner')
        for r in batch:
            name = r['name']
            if name.lower() in (OWNER, '.github') or r['private']:
                continue
            base = f'repos/{OWNER}/{name}'
            try:
                history = get(base + '/commits?per_page=1')
            except HTTPError as err:
                if err.code == 451:
                    continue
                if err.code != 409:
                    raise
                history = []
            date = history[0]['commit']['committer']['date'][:10] if history else ''
            repos.append((date, name, r))
            if not r['fork']:
                for lang, size in get(base + '/languages').items():
                    if lang in KNOWN:
                        languages[lang] = languages.get(lang, 0) + size
        if len(batch) < 100:
            break
        page += 1
    return sorted(repos, reverse=True), sorted(languages, key=lambda k: (-languages[k], k))


DEFS = """
<defs>
<pattern id="grid" width="6" height="6" patternUnits="userSpaceOnUse"><rect x="1" y="1" width="4" height="4" fill="white"/></pattern>
<mask id="pixels"><rect width="100%" height="100%" fill="url(#grid)"/></mask>
<linearGradient id="glass" x2=".22" y2="1">
<stop stop-color="#ffffff" stop-opacity=".22"/><stop offset=".19" stop-color="#c9baff" stop-opacity=".09"/>
<stop offset=".68" stop-color="#786699" stop-opacity=".08"/><stop offset="1" stop-color="#e7dbff" stop-opacity=".17"/></linearGradient>
<linearGradient id="rim" x2=".9" y2=".4"><stop stop-color="white"/><stop offset=".27" stop-color="#ffffff" stop-opacity=".25"/><stop offset=".62" stop-color="#ede7ff" stop-opacity=".65"/><stop offset=".88" stop-color="#ffffff" stop-opacity=".2"/><stop offset="1" stop-color="white"/></linearGradient>
<filter id="blur" x="-20%" y="-30%" width="140%" height="160%"><feGaussianBlur stdDeviation="8"/></filter>
</defs>
<style>
text{font-family:Arial,Helvetica,sans-serif;fill:white}
.m{font-family:'Courier New',monospace;font-weight:bold;letter-spacing:1px}
@media(prefers-reduced-motion:no-preference){
.float{animation:float 4s infinite ease-in-out}
.wave{animation:wave 6.1s steps(119,end) infinite alternate}
@keyframes float{50%{transform:translateY(-5px)}}
@keyframes wave{to{transform:translateY(-OFFSETpx)}}
}
</style>"""


def label(x,y,s,size=18,bold=400,mono=False,anchor='start'):
    return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{bold}" text-anchor="{anchor}" class="{"m" if mono else ""}">{escape(str(s))}</text>'


@cache
def frames():
    # Indexed, unfiltered PNG. One pixel per cell sampled from the
    # Violet Blocks preview at https://www.nesdesign.co/shaders/ascii-010
    png = Path(__file__).with_name('violet.png').read_bytes()
    pos, data = 8, bytearray()
    while pos < len(png):
        n, tag = struct.unpack_from('>I4s',png,pos)
        payload = png[pos+8:pos+8+n]
        if tag == b'PLTE':
            palette = payload
        if tag == b'IDAT':
            data.extend(payload)
        pos += n+12
    rows = zlib.decompress(data)
    assert len(rows)==134*72*120 and not any(rows[::134])
    return palette,rows


def chunk(tag,data):
    return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))


@cache
def animation(w,h,seed):
    palette,rows = frames()
    cols,lines = min(133,(w+5)//6), (h+5)//6
    x = (seed*53)%(134-cols)
    y = (seed*7)%(73-lines)
    pixels = bytearray()
    for frame in range(120):
        for row in range(lines):
            start = (frame*72+y+row)*134+x+1
            pixels.append(0)
            pixels.extend(rows[start:start+cols])
    png = (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',cols,lines*120,8,3,0,0,0))
           +chunk(b'PLTE',palette)+chunk(b'IDAT',zlib.compress(pixels))+chunk(b'IEND',b''))
    uri = base64.b64encode(png).decode()
    return (f'<image class="wave" width="{w}" height="{lines*720}" preserveAspectRatio="none" '
            f'style="image-rendering:pixelated" href="data:image/png;base64,{uri}"/>',lines*6*119)


def save(key,w,h,content,seed=0,radius=26):
    field,offset = animation(w,h,seed)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
{DEFS.replace('OFFSET',str(offset))}
<clipPath id="crop"><rect width="100%" height="100%" rx="{radius}"/></clipPath>
<g clip-path="url(#crop)">
<rect width="100%" height="100%" fill="#07040e"/>
<g mask="url(#pixels)">{field}</g>
{content}</g></svg>'''
    (ART / (key+'.svg')).write_text(svg+'\n')


def glass(w,h,pad=14,r=26):
    box = f'x="{pad}" y="{pad}" width="{w-2*pad}" height="{h-2*pad}" rx="{r}"'
    return f'''<clipPath id="pane"><rect {box}/></clipPath>
<g clip-path="url(#pane)">
<rect width="100%" height="100%" fill="#090810" opacity=".74"/>
<path d="M{w*.52} {h+55} Q{w*.65} 0 {w} 8" stroke="#9771ff" stroke-width="90" fill="none" opacity=".19" filter="url(#blur)"/>
<rect {box} fill="url(#glass)" stroke="white" stroke-opacity=".1" stroke-width="7"/></g>
<rect {box} fill="none" stroke="url(#rim)" stroke-width="1.6"/>'''


BIO = 'Building random shit with AI. Part time student and full time gamer.'
PAD = """<g class="float" fill="white">
<path d="M15 30h20V10h65v14h46V10h65v20h20v40h10v45h10v50h-15v14h-42v-14h-15v-16h-15v-15H82v15H67v16H52v14H10v-14H-5v-50H5V70h10z" stroke="#0a0716" stroke-width="9"/>
<path fill="#b19aff" d="M0 133h10v20h32v-15h15v-15h15v-10h102v10h15v15h15v15h32v-20h10v29h-15v12h-34v-14h-15v-16h-15v-15H79v15H64v16H49v14H15v-12H0z"/>
<path fill="#100d1a" d="M49 43h19v20h20v19H68v20H49V82H29V63h20zM103 91h15v8h-15zM128 91h15v8h-15zM171 75h21v21h-21z"/>
<path fill="#7541ed" d="M196 48h21v21h-21z"/>
<path d="M-14 11h8v10H4v8H-6v10h-8V29h-10v-8h10zM247 -9h8V1h10v8h-10v10h-8V9h-10V1h10z"/>
</g>"""


def hero(mobile):
    w,h = (390,222) if mobile else (846,204)
    x = w//2 if mobile else 48
    anchor = 'middle' if mobile else 'start'
    content = """<linearGradient id="shade"><stop stop-color="#07040e" stop-opacity=".58"/>
    <stop offset=".46" stop-color="#07040e" stop-opacity=".38"/>
    <stop offset="1" stop-color="#07040e" stop-opacity="0"/></linearGradient>"""
    shade = '#07040e' if mobile else 'url(#shade)'
    content += f'<rect width="100%" height="100%" fill="{shade}" opacity="{.46 if mobile else 1}"/>'
    content += f'<g transform="translate({"155 23" if mobile else "615 55"}) scale({.31 if mobile else .55})">{PAD}</g>'
    y = 126 if mobile else 94
    content += label(x,y,'Anubhav',43 if mobile else 59,800,False,anchor)
    for i,line in enumerate(['Building random shit with AI.', 'Part time student and full time gamer.']):
        content += label(x,y+30+i*22,line,16 if mobile else 17,500,False,anchor)
    save('hero'+('-mobile' if mobile else ''),w,h,content)


ICONS = {
    'star':'M12 2l3 6.5 7 1-5.1 5 .9 7-5.8-3.4-6 3.4 1-7-5-5 7-1z',
    'fork':'M5 8v2q0 3 7 3t7-3V8M12 13v4M8 5a3 3 0 1 1-6 0 3 3 0 1 1 6 0M22 5a3 3 0 1 1-6 0 3 3 0 1 1 6 0M15 20a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
    'clock':'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2',
    'Instagram':'M8 2h8q6 0 6 6v8q0 6-6 6H8q-6 0-6-6V8q0-6 6-6M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0M17.5 6.5h.2',
    'Repositories':'M2 6V4h8l3 3h9v13H2zM2 10h20',
    'Certifications':'M19 9a7 7 0 1 1-14 0 7 7 0 1 1 14 0M8 15l-1 7 5-3 5 3-1-7',
    'arrow':'M4 20L20 4M5 4h15v15'}


def icon(key,x,y,scale=1):
    return f'<path transform="translate({x} {y}) scale({scale})" d="{ICONS[key]}" fill="none" stroke="white" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'


# Use shorter copy only while the upstream descriptions match.
SHORT = {'A free and open-source music project to stream music with no ads, download playlists, and play in the background with synced lyrics. Available for Android (App/Termux) and Terminal  (Windows/Linux/macOS).': 'Ad-free music for Android and the terminal, with offline playlists and synced lyrics.', 'Desktop version of OpenTunes for Windows. Stream music with no ads, download playlists, and listen offline with synced lyrics.': 'Stream music on Windows, save playlists offline and follow synced lyrics.'}


def card(index,date,name,r):
    w,h = 414,180
    body = glass(w,h,9,20)
    title = name if len(name)<=31 else name[:30]+'…'
    body += label(27,47,title,min(22,490/len(title)),700)
    body += icon('arrow',369,31,.69)
    desc = ('Fork · ' if r['fork'] else '') + (SHORT.get(r['description'], r['description']) or r['language'] or 'New repository')
    for j,line in enumerate(textwrap.wrap(desc,47,max_lines=3,placeholder='…')):
        body += label(27,73+19*j,line,14)
    body += '<path d="M27 124H387" stroke="white" opacity=".22"/>'
    for key,x,stat in [('star',27,r['stargazers_count']),('fork',99,r['forks_count']),('clock',192,date or '—')]:
        value = str(stat)
        if key=='clock':
            value = 'Last commit  ' + value
        body += icon(key,x,139,.63)+label(x+21,151,value,13,600)
    save('repo-'+name,w,h,body,index%4,22)


def picture(key,alt):
    return f'<picture><source media="(max-width: 640px)" srcset="assets/{key}-mobile.svg"><img width="100%" src="assets/{key}.svg" alt="{escape(alt)}"></picture>'


def render(repos,languages):
    ART.mkdir(exist_ok=True)
    for pattern in ('repo-*.svg', 'lang-*.svg'):
        for file in ART.glob(pattern):
            file.unlink()
    hero(False)
    hero(True)
    blocks = [picture('hero','Anubhav — '+BIO)]
    nav = []
    for title,url in [('Instagram','https://www.instagram.com/wdymanubhav/'),('Repositories',HOME+'?tab=repositories'),('Certifications','CERTIFICATIONS.md')]:
        save(title,190,56,glass(190,56,4,20)+icon(title,19,17,.9)+label(50,34,title,18,700),2,22)
        nav.append(f'<a href="{url}"><img src="assets/{title}.svg" width="121" alt="{title}"></a>')
    blocks.append('<p align="center">'+'\n'.join(nav)+'</p>')
    cards = []
    for i,(date,name,r) in enumerate(repos):
        card(i,date,name,r)
        alt = f"{name} — {r['description'] or ''} · {r['stargazers_count']} stars · {r['forks_count']} forks · Last commit {date or 'none'}"
        cards.append(f'<a href="{HOME}/{name}"><img width="410" src="assets/repo-{name}.svg" alt="{escape(alt)}"></a>')
    for start in range(0,len(cards),2):
        blocks.append('<p align="center">'+'\n'.join(cards[start:start+2])+'</p>')
    badges = []
    for i,lang in enumerate(languages):
        w = 44+len(lang)*11
        save(f'lang-{i}',w,44,glass(w,44,3,15)+label(w//2,28,lang,17,700,False,'middle'),i,16)
        badges.append(f'<img src="assets/lang-{i}.svg" alt="{escape(lang)}" height="25">')
    if badges:
        blocks.append('<p align="center">'+'\n'.join(badges)+'</p>')
    Path('README.md').write_text('\n\n'.join(blocks)+'\n')


if __name__ == '__main__':
    render(*collect())
