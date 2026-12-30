"""Regenerate the public profile with Python 3.10+."""
import base64
import math
import random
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


def animation(w,h,x,y,viewport):
    # Sample in page coordinates, including partial cells at clickable joins.
    palette,rows = frames()
    left,top = int(x//6),y//6
    cols = math.ceil((x+w)/6)-left
    lines = (y+h+5)//6-top
    pixels = bytearray()
    # Reflect the sample past the bottom instead of restarting each panel.
    lookup = []
    for v in range(top,top+lines):
        sy = 71-abs(v%142-71)
        sx = (133-viewport//6)//2 + left + round(8*math.sin(v/22))
        lookup.append([sy*134+1+132-abs((sx+u)%264-132) for u in range(cols)])
    for frame in range(120):
        base = frame*72*134
        for line in lookup:
            pixels.append(0)
            pixels.extend(rows[base+i] for i in line)
    png = (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',cols,lines*120,8,3,0,0,0))
           +chunk(b'PLTE',palette)+chunk(b'IDAT',zlib.compress(pixels))+chunk(b'IEND',b''))
    uri = base64.b64encode(png).decode()
    dx,dy = left*6-x,top*6-y
    return (f'<image class="wave" x="{dx}" y="{dy}" width="{cols*6}" height="{lines*720}" '
            f'preserveAspectRatio="none" style="image-rendering:pixelated" href="data:image/png;base64,{uri}"/>',
            lines*6*119,dx,dy)


def save(key,w,h,content,mobile,percent=100):
    viewport = 390 if mobile else 846
    start,y = cursor[viewport]
    x = viewport*start/100
    assert start+percent <= 100
    cursor[viewport] = (0,y+h) if start+percent==100 else (start+percent,y)
    field,offset,dx,dy = animation(w,h,x,y,viewport)
    defs = DEFS.replace('OFFSET',str(offset)).replace('id="grid"',f'id="grid" x="{dx}" y="{dy}"')
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" preserveAspectRatio="none">
{defs}
<rect width="100%" height="100%" fill="#07050d"/>
<g mask="url(#pixels)" opacity=".72">{field}</g>
{content}</svg>"""
    (ART / (key+'.svg')).write_text(svg+'\n')


def panel(w,h):
    return f'<rect x="9" y="9" width="{w-18}" height="{h-18}" rx="15" fill="#030207" fill-opacity=".64"/>'


BIO = 'Building random shit with AI. Part time student and full time gamer.'
PAD = """<g class="float" fill="white">
<path d="M15 30h20V10h65v14h46V10h65v20h20v40h10v45h10v50h-15v14h-42v-14h-15v-16h-15v-15H82v15H67v16H52v14H10v-14H-5v-50H5V70h10z" stroke="#0a0716" stroke-width="9"/>
<path fill="#b19aff" d="M0 133h10v20h32v-15h15v-15h15v-10h102v10h15v15h15v15h32v-20h10v29h-15v12h-34v-14h-15v-16h-15v-15H79v15H64v16H49v14H15v-12H0z"/>
<path fill="#100d1a" d="M49 43h19v20h20v19H68v20H49V82H29V63h20zM103 91h15v8h-15zM128 91h15v8h-15zM171 75h21v21h-21z"/>
<path fill="#7541ed" d="M196 48h21v21h-21z"/>
<path d="M-14 11h8v10H4v8H-6v10h-8V29h-10v-8h10zM247 -9h8V1h10v8h-10v10h-8V9h-10V1h10z"/>
</g>"""


SKY_STYLE = """<style>
@media(prefers-reduced-motion:no-preference){
.spark{animation:twinkle 3s ease-in-out infinite}
@keyframes twinkle{0%,100%{opacity:.3}45%{opacity:1}}
.drift{animation:drift 5s ease-in-out infinite}
@keyframes drift{50%{transform:translate(4px,-7px) rotate(5deg)}}
.jet{animation:burn .38s steps(2) infinite alternate}
@keyframes burn{to{transform:scaleY(1.35)}}
.flight{animation:fly 12s ease-in-out infinite}
.turn{animation:turn 12s linear infinite}
@keyframes turn{0%,48%{transform:rotate(0deg)}52%,96%{transform:rotate(180deg)}100%{transform:rotate(360deg)}}
@keyframes fly{0%,100%{transform:translateX(0)}50%{transform:translateX(TRAVELpx)}}
}
</style>"""

# Each sprite is drawn on a tiny square grid to match the controller.
SHIP = (
    '.....w.....',
    '....wpw....',
    '...wpppw...',
    '...wwwwl...',
    '...wdddl...',
    '...wdvdl...',
    '...wdddl...',
    '..pwwwwlp..',
    '.ppwlllvpp.',
    '.pvllllvvp.',
    '.v..vvv..v.',
)
PLANET = (
    '.....lllll.....',
    '...llwwlllpv...',
    '..lwwllppppvv..',
    '.lwlpppppllpvv.',
    '.lpppplllllpvv.',
    'lppplllllpppvvv',
    'lllllpppppvvvvv',
    'llpppppvvvvvvvd',
    'ppppvvvvvpppvvd',
    'ppvvvvvpppvvvdd',
    '.vvvppppvvvddd.',
    '.ppppvvvvvdddd.',
    '..vvvvvvddddd..',
    '...vvvvddddd...',
    '.....ddddd.....',
)


def sprite(rows):
    colors = dict(w='#fffaff',l='#d5c3ff',p='#a678ff',v='#6637dd',d='#301669')
    paths = {key:[] for key in colors}
    for y,row in enumerate(rows):
        for x,c in enumerate(row):
            if c in paths:
                paths[c].append(f'M{x} {y}h1v1h-1z')
    return ''.join(f'<path fill="{colors[c]}" d="{"".join(path)}"/>' for c,path in paths.items())


def rocket(x,y,size,angle):
    return f"""<g transform="translate({x} {y}) scale({size}) rotate({angle})">
<g transform="translate(-5.5 -5.5)">{sprite(SHIP)}
<g transform="translate(4 11)"><g class="jet">
<path fill="#985bff" d="M0 0h3v3H2v2H1V3H0z"/>
<path fill="#f4ebff" d="M1 0h1v3H1z"/></g></g></g></g>"""


def sparkle(x,y,r,i):
    color = ['#fff','#bba0ff','#ede5ff'][i%3]
    # Curved shoulders keep even the faintest twinkles visibly pointed.
    shape = 'M0 -1Q.12 -.15 .86 0Q.12 .15 0 1Q-.12 .15 -.86 0Q-.12 -.15 0 -1Z'
    r = max(5,r)
    return (f'<path class="spark" style="animation-delay:-{i*0.71%3:.2f}s" '
            f'transform="translate({x} {y}) scale({r})" fill="{color}" d="{shape}"/>')


def accents(seed,w,mobile):
    rng = random.Random(seed)
    points = [(w-27,63),(w-23,156)] if mobile else [(w-70,76),(w-40,110),(w-92,131)]
    return ''.join(sparkle(x+rng.randint(-3,3),y,7 if i==0 else 5,rng.randrange(99))
                   for i,(x,y) in enumerate(points))


def sky(mobile,rng):
    px,py,size = (62,56,1.8) if mobile else (539,120,3.1)
    rx,ry = (320,49) if mobile else (435,66)
    stars = ([(25,85,2),(115,33,3),(276,77,2),(365,31,3)] if mobile else
             [(338,43,3),(408,157,2),(499,39,3),(581,171,2),(782,142,3)])
    body = ''.join(sparkle(x+rng.randint(-5,5),y+rng.randint(-4,4),r,i) for i,(x,y,r) in enumerate(stars))
    body += f"""<g transform="translate({px} {py}) scale({size})"><g class="float">
<g transform="rotate(-20)"><ellipse rx="12" ry="2.5" fill="none" stroke="#ad83ff" stroke-width="1"/></g>
<g transform="translate(-7.5 -7.5)">{sprite(PLANET)}</g>
<g transform="rotate(-20)"><path d="M-12 0a12 2.5 0 0 0 24 0" fill="none" stroke="#f3eaff" stroke-width="1.2"/></g></g></g>"""
    body += f'<g transform="translate({rx} {ry})"><g class="drift">'+rocket(0,0,2.2 if mobile else 3,40)+'</g></g>'
    return body


def orbit(mobile,h):
    left,right = (139,265) if mobile else (178,685)
    y = h-29
    dots = ''.join(sparkle(x,y,3.5,i) for i,x in enumerate([left,right]))
    return (SKY_STYLE.replace('TRAVEL',str(right-left-36)) + dots +
            f'<path stroke="#b896ff" stroke-opacity=".48" stroke-dasharray="2 6" d="M{left} {y}H{right}"/>'
            f'<g transform="translate({left+18} {y})"><g class="flight"><g class="turn">{rocket(0,0,1.45,90)}</g></g></g>')


def hero(mobile,count,seed):
    w,h = (390,316) if mobile else (846,306)
    x = w//2 if mobile else 48
    anchor = 'middle' if mobile else 'start'
    content = """<linearGradient id="shade"><stop stop-color="#07040e" stop-opacity=".84"/>
    <stop offset=".46" stop-color="#07040e" stop-opacity=".73"/>
    <stop offset="1" stop-color="#07040e" stop-opacity="0"/></linearGradient>"""
    shade = '#07040e' if mobile else 'url(#shade)'
    content += f'<rect width="100%" height="100%" fill="{shade}" opacity="{.72 if mobile else 1}"/>'
    content += '<g transform="translate(0 15)">'
    content += f'<g transform="translate({"155 23" if mobile else "615 55"}) scale({.31 if mobile else .55})">{PAD}</g>'
    content += sky(mobile,random.Random(seed)) + "</g>"
    y = 148 if mobile else 108
    content += label(x,y,'Anubhav',43 if mobile else 59,800,False,anchor)
    for i,line in enumerate(['Building random shit with AI.', 'Part time student and full time gamer.']):
        content += label(x,y+36+i*25,line,16 if mobile else 17,500,False,anchor)
    content += f'<rect x="0" y="{h-64}" width="100%" height="64" fill="#090612" opacity=".58"/>'
    content += label(22 if mobile else 32,h-23,'Projects',20,700)
    content += label(w-(22 if mobile else 32),h-23,f'{count:02} REPOS',12,600,True,'end')
    content += orbit(mobile,h)
    save('hero-stellar'+('-mobile' if mobile else ''),w,h,content,mobile)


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


def card(date,name,r,mobile):
    w,h = (195,256) if mobile else (423,226)
    body = panel(w,h) + SKY_STYLE.replace("TRAVEL","0")
    body += accents(name+date,w,mobile)
    desc = ('Fork · ' if r['fork'] else '') + (SHORT.get(r['description'], r['description']) or r['language'] or 'New repository')
    if mobile:
        if r['description'] in SHORT and not r['fork']:
            desc = desc.replace('Ad-free music for Android and the terminal, with offline playlists and synced lyrics.', 'Ad-free music with synced lyrics on Android and in the terminal.')
        for j,line in enumerate(textwrap.wrap(name,12,max_lines=2,placeholder='…')):
            body += label(22,43+j*21,line,16,700)
        body += icon('arrow',157,31,.6)
        for j,line in enumerate(textwrap.wrap(desc,21,max_lines=4,placeholder='…')):
            body += label(22,92+j*19,line,13)
        body += '<path d="M22 169H173" stroke="white" opacity=".14"/>'
        stats = [(22,195),(104,195),(22,224)]
    else:
        title = name if len(name)<=31 else name[:30]+'…'
        body += label(33,55,title,min(21,490/len(title)),700)
        body += icon('arrow',370,39,.69)
        for j,line in enumerate(textwrap.wrap(desc,36,max_lines=3,placeholder='…')):
            body += label(33,91+22*j,line,15)
        body += '<path d="M33 158H390" stroke="white" opacity=".14"/>'
        stats = [(33,190),(107,190),(194,190)]
    values = [r['stargazers_count'],r['forks_count'],date or '—']
    for key,(x,y),stat in zip(('star','fork','clock'),stats,values):
        value = ('Last commit  ' if key=='clock' and not mobile else '')+str(stat)
        body += icon(key,x,y-12,.63)+label(x+21,y,value,14 if mobile else 13,600)
    save('repo-stellar-'+('compact-' if mobile else 'wide-')+name,w,h,body,mobile,50)


def picture(key,alt,width=100,suffix='-mobile',compact=None):
    compact = compact or key+suffix
    return (f'<picture><source media="(max-width: 800px)" srcset="assets/{compact}.svg">'
            f'<img align="top" width="{width}%" src="assets/{key}.svg" alt="{escape(alt)}"></picture>')


def navigation(title,mobile,width):
    w,h = (390 if mobile else 846)*width/100, 58 if mobile else 64
    content = f'<rect width="{w}" height="{h}" fill="black" opacity=".62"/>'
    if mobile:
        content += label(w/2,34,title,14,600,False,'middle')
    else:
        x = w/2 - len(title)*4 - 13
        content += icon(title,x,23,.75)
        content += label(x+27,37,title,16,600)
    save('nav-stellar-'+title+('-mobile' if mobile else ''),w,h,content,mobile,width)


def footer(languages,mobile):
    w = 390 if mobile else 846
    margin = 23 if mobile else 33
    x,y = (margin,84) if mobile else (176,54)
    content = label(margin,46 if mobile else 54,'Languages',17,700)
    for lang in languages:
        size = 32 + len(lang)*9
        if x + size > w-margin:
            x,y = margin,y+34
        content += f'<circle cx="{x+3}" cy="{y-5}" r="3" fill="#ba9aff"/>'
        content += label(x+14,y,lang,15,500)
        x += size
    h = y+41
    save('footer-lunar'+('-mobile' if mobile else ''),w,h,panel(w,h)+content,mobile)


cursor = {}


def render(repos,languages):
    ART.mkdir(exist_ok=True)
    for pattern in ('repo-*.svg', 'lang-*.svg','footer*.svg'):
        for file in ART.glob(pattern):
            file.unlink()
    # Re-roll when projects change, never on a timer alone.
    seed = repr([(name,date) for date,name,_ in repos])
    cursor.update({390:(0,0),846:(0,0)})
    blocks = []
    for title,url,width in [('Instagram','https://www.instagram.com/wdymanubhav/',33),
                            ('Repositories',HOME+'?tab=repositories',34),
                            ('Certifications','CERTIFICATIONS.md',33)]:
        for mobile in (False,True):
            navigation(title,mobile,width)
        blocks.append(f'<a href="{url}">'+picture('nav-stellar-'+title,title,width)+'</a>')
    for mobile in (False,True):
        hero(mobile,len(repos),seed)
    blocks.append(picture('hero-stellar','Anubhav — '+BIO+' Projects'))
    for date,name,r in repos:
        for mobile in (False,True):
            card(date,name,r,mobile)
        alt = f"{name} — {r['description'] or ''} · {r['stargazers_count']} stars · {r['forks_count']} forks · Last commit {date or 'none'}"
        blocks.append(f'<a href="{HOME}/{name}">'+picture('repo-stellar-wide-'+name,alt,50,compact='repo-stellar-compact-'+name)+'</a>')
    if len(repos)%2:
        for mobile in (False,True):
            w,h = (195,256) if mobile else (423,226)
            save('repo-more'+('-compact' if mobile else ''),w,h,
                 panel(w,h) + label(w//2,h//2+6,'All repositories ↗',16,600,False,'middle'),mobile,50)
        blocks.append(f'<a href="{HOME}?tab=repositories">'+picture('repo-more','All repositories',50,'-compact')+'</a>')
    if languages:
        for mobile in (False,True):
            footer(languages,mobile)
        blocks.append(picture('footer-lunar','Languages — '+', '.join(languages)))
    assert all(start == 0 for start,_ in cursor.values())
    # Adjacent inline images must not have whitespace between them.
    Path('README.md').write_text('<p align="center">'+''.join(blocks)+'</p>\n')


if __name__ == '__main__':
    render(*collect())
