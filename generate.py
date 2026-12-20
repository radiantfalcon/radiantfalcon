"""Regenerate the public profile with Python 3.10+."""
import base64
from hashlib import sha256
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
.float{animation:float 2.5s infinite ease-in-out}
.beat{animation:beat 2s infinite}
@keyframes beat{0%,38%,60%,100%{transform:translateY(0)}45%,53%{transform:translateY(-4px)}}
.glint{animation:glint 5.5s infinite ease-in-out}
@keyframes glint{0%,66%{transform:translateX(-170px)}100%{transform:translateX(460px)}}
.run{animation:run 9s linear infinite}

.hop{animation:hop 1.5s infinite}
@keyframes hop{0%,42%,100%{transform:translateY(0)}67%{transform:translateY(-13px)}}
.twinkle{animation:twinkle 1.8s ease-in-out infinite}
@keyframes twinkle{50%{opacity:.32}}

.wave{animation:wave 6.1s steps(119,end) infinite alternate}
@keyframes float{50%{transform:translateY(-9px)}}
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


def save(key,w,h,content,seed=0,radius=0):
    field,offset = animation(w,h,seed)
    if not key.startswith('hero'):
        field = '<g opacity=".17">'+field+'</g>'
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


HEART = ('.ww.ww.', 'wppwppw', 'wpppppw', '.wpppw.', '..wpw..', '...w...')
GEM = ('..w..','.wlw.','wlpvw','.wpw.','..w..')
CAT = ('....w....w.', '....ww..ww.', '....wwwwww.', 'w...w.w.w..', 'wwwwwwwwww.', '.wwwwwwww..', '.w.ww..w...', '.w..w..w...')
CHEST = ('..wwwwwwwww..','.wlvvvvvvvlw.','wlvpppppppvlw','wlvpppppppvlw',
         'wwwwwlllwwwww','vpppw.k.wpppv','vpppwlllwpppv','vlvvvvvvvvvlv','wwwwwwwwwwwww')
COLORS = dict(w='#f7f3ff',l='#c6aaff',p='#9554ff',v='#5e2cc2',k='#090416')


def sprite(rows,x,y,size,action='',delay=0):
    paths = {}
    for j,row in enumerate(rows):
        for i,c in enumerate(row):
            if c in COLORS:
                paths[c] = paths.get(c,'') + f'M{i} {j}h1v1h-1z'
    art = ''.join(f'<path fill="{COLORS[c]}" d="{path}"/>' for c,path in paths.items())
    return (f'<g transform="translate({x} {y})"><g class="{action}" style="animation-delay:{delay}s">'
            f'<g transform="scale({size})">{art}</g></g></g>')


def hero(mobile,count):
    w,h = (390,272) if mobile else (846,260)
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
    content += f'<rect x="0" y="{h-52}" width="100%" height="52" fill="#090612" opacity=".92"/>'
    content += label(22 if mobile else 32,h-17,'Projects',20,700)
    content += label(w-(22 if mobile else 32),h-17,f'{count:02} REPOS',12,600,True,'end')
    for i in range(3):
        px = (293 if mobile else 313) + i*(16 if mobile else 21)
        py = 97 if mobile else 53
        content += sprite(HEART,px,py,1.6 if mobile else 2.2,'beat',i*.13)
    start,end = (112,276) if mobile else (142,706)
    content += f'<svg x="{start}" y="{h-51}" width="{end-start}" height="48" viewBox="0 0 {end-start} 48" overflow="hidden">'
    content += '<path d="M0 41H846" stroke="#9b77ff" opacity=".43" stroke-dasharray="5 4"/>'
    for i in range(2 if mobile else 6):
        content += sprite(GEM,36+i*(80 if mobile else 96),14,2.25,'twinkle',i*.15)
    content += f'<style>@keyframes run{{from{{transform:translateX(-32px)}}to{{transform:translateX({end-start}px)}}}}</style><g class="run">'+sprite(CAT,0,18,2.25,'hop')+'</g></svg>'
    save('arcade-header' +('-mobile' if mobile else ''),w,h,content)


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


def card(index,date,name,r,mobile):
    w,h = (195,214) if mobile else (423,188)
    body = glass(w,h,8,17)
    body += f'<g clip-path="url(#pane)"><path class="glint" style="animation-delay:{index%3*.65}s" d="M78 0h46L46 {h}H0z" fill="white" opacity=".055"/></g>'
    desc = ('Fork · ' if r['fork'] else '') + (SHORT.get(r['description'], r['description']) or r['language'] or 'New repository')
    if mobile:
        if r['description'] in SHORT and not r['fork']:
            desc = desc.replace('Ad-free music for Android and the terminal, with offline playlists and synced lyrics.', 'Ad-free music with synced lyrics on Android and in the terminal.')
        for j,line in enumerate(textwrap.wrap(name,14,max_lines=2,placeholder='…')):
            body += label(20,36+j*19,line,16,700)
        body += icon('arrow',157,24,.6)
        for j,line in enumerate(textwrap.wrap(desc,22,max_lines=4,placeholder='…')):
            body += label(20,79+j*16,line,13)
        body += '<path d="M20 142H175" stroke="white" opacity=".25"/>'
        stats = [(20,164),(100,164),(20,188)]
    else:
        title = name if len(name)<=31 else name[:30]+'…'
        body += label(27,46,title,min(21,490/len(title)),700)
        body += icon('arrow',377,30,.69)
        for j,line in enumerate(textwrap.wrap(desc,47,max_lines=3,placeholder='…')):
            body += label(27,75+19*j,line,15)
        body += '<path d="M27 130H396" stroke="white" opacity=".22"/>'
        stats = [(27,157),(99,157),(193,157)]
    values = [r['stargazers_count'],r['forks_count'],date or '—']
    for key,(x,y),stat in zip(('star','fork','clock'),stats,values):
        value = ('Last commit  ' if key=='clock' and not mobile else '')+str(stat)
        body += icon(key,x,y-12,.63)+label(x+21,y,value,14 if mobile else 13,600)
    save('repo-'+('compact-' if mobile else 'wide-')+name,w,h,body,index%4)


def picture(key,alt,width=100,suffix='-mobile',compact=None):
    compact = compact or key+suffix
    return (f'<picture><source media="(max-width: 800px)" srcset="assets/{compact}.svg">'
            f'<img align="top" width="{width}%" src="assets/{key}.svg" alt="{escape(alt)}"></picture>')


def navigation(title,mobile,width):
    w,h = (width*4,52) if mobile else (width*9,58)
    content = f'<path d="M0 {h-1}H{w}" stroke="#443455"/>'
    if not mobile:
        x = w//2 - len(title)*4 - 13
        content += icon(title,x,20,.75)
        content += label(x+27,34,title,16,600)

    else:
        content += label(w//2,31,title,15,600,False,'middle')
    save('nav-'+title+('-mobile' if mobile else ''),w,h,content,2)


def footer(languages,mobile):
    w = 390 if mobile else 846
    margin = 20 if mobile else 32
    x,y = (margin,72) if mobile else (185,48)
    content = label(margin,36 if mobile else 48,'Languages',17,700)
    for lang in languages:
        size = 32 + len(lang)*9
        if x + size > w-margin:
            x,y = margin,y+34
        content += f'<rect x="{x}" y="{y-10}" width="7" height="7" fill="#bc96ff"/>'
        content += label(x+14,y,lang,15,500)
        x += size
    content += f'<path d="M{margin} 12H{w-margin}" stroke="#453358"/>'
    save('footer'+('-mobile' if mobile else ''),w,y+28,content,3)


def shuffle(repos):
    # Stable across scheduled refreshes, a fresh puzzle when the project list changes.
    seed = sha256('|'.join(sorted(name for _,name,_ in repos)).encode()).digest()
    slots = [0,1,2]
    moves = [[0],[1],[2]]
    previous = None
    for n in range(6):
        options = [pair for pair in [(0,1),(1,2),(0,2)] if pair!=previous]
        a,b = previous = options[seed[n]%len(options)]
        slots[a],slots[b] = slots[b],slots[a]
        for chest in range(3):
            moves[chest].append(slots.index(chest))
    return moves


def game(repos):
    moves = shuffle(repos)
    winner = moves[0][-1]
    css = ['@media(prefers-reduced-motion:no-preference){']
    board = label(210,29,'Follow the gem',19,700,False,'middle')
    board += label(210,52,'Watch six swaps, then open a chest.',14,400,False,'middle')
    for i,track in enumerate(moves):
        # All three chests move together. The gem stays visible in still mode.
        start = track[-1]*125
        css.append(f'.c{i}{{animation:c{i} 10s linear infinite}}@keyframes c{i}{{')
        for n,slot in enumerate(track):
            begin = 0 if n==0 else 21+8*n
            end = 100 if n==6 else 21+8*n
            dx = slot*125-start
            css.append(f'{begin}%{{transform:translate({dx}px,0)}}')
            if end!=begin:
                css.append(f'{end}%{{transform:translate({dx}px,0)}}')
            if n<6:
                diff = track[n+1]-slot
                lift = -41 if diff>0 else 41 if diff<0 else 0
                css.append(f'{23+n*8}%{{transform:translate({dx+diff*22}px,{lift}px)}}{27+n*8}%{{transform:translate({dx+diff*103}px,{lift}px)}}')
        css.append('}')
        board += f'<g class="c{i}">'+sprite(CHEST,start+59,100,4)
        if i==0:
            board += '<g class="prize">'+sprite(GEM,start+77,72,3)+'</g>'
        board += '</g>'
        board += label(85+i*125,201,'ABC'[i],16,700,True,'middle')
    css.append('.prize{animation:hide 10s infinite}@keyframes hide{0%,16%{opacity:1}20%,100%{opacity:0}}}')
    board += '<style>'+''.join(css)+'</style>'
    puzzle = 'shuffle-'+''.join(str(slot) for track in moves for slot in track)
    save(puzzle,420,216,board,3)
    for key,win in [('loot',True),('empty',False)]:
        body = sprite(GEM if win else CAT,30,25,5 if win else 3,'beat')
        body += label(86,35,'+1 GEM' if win else 'You found a cat.',19,700)
        body += label(86,58,'Perfect tracking. GG!' if win else 'It stole your turn. Try another chest.',14)
        save(key,420,84,body,2)
    choices = []
    for i,key in enumerate('ABC'):
        win = i==winner
        result = 'loot' if win else 'empty'
        alt = 'You found the gem!' if win else 'A cat! Try another chest.'
        choices.append(f'<details><summary>Open chest {key}</summary>\n\n<picture><img width="420" src="assets/{result}.svg" alt="{alt}"></picture>\n\n</details>')
    return ('<details>\n<summary><strong>🎮 Play Gem Shuffle</strong> · 10-second loop</summary>\n\n'
            f'<picture><img width="420" src="assets/{puzzle}.svg" alt="Follow the gem through six chest swaps. The puzzle repeats every ten seconds."></picture>\n\n'
            +'\n\n'.join(choices)+'\n\n</details>\n')


def render(repos,languages):
    ART.mkdir(exist_ok=True)
    for pattern in ('repo-*.svg', 'lang-*.svg','footer*.svg','shuffle*.svg'):
        for file in ART.glob(pattern):
            file.unlink()
    blocks = []
    for title,url,width in [('Instagram','https://www.instagram.com/wdymanubhav/',33),
                            ('Repositories',HOME+'?tab=repositories',34),
                            ('Certifications','CERTIFICATIONS.md',33)]:
        for mobile in (False,True):
            navigation(title,mobile,width)
        blocks.append(f'<a href="{url}">'+picture('nav-'+title,title,width)+'</a>')
    for mobile in (False,True):
        hero(mobile,len(repos))
    blocks.append(picture('arcade-header','Anubhav — '+BIO+' Projects'))
    for i,(date,name,r) in enumerate(repos):
        for mobile in (False,True):
            card(i,date,name,r,mobile)
        alt = f"{name} — {r['description'] or ''} · {r['stargazers_count']} stars · {r['forks_count']} forks · Last commit {date or 'none'}"
        blocks.append(f'<a href="{HOME}/{name}">'+picture('repo-wide-'+name,alt,50,compact='repo-compact-'+name)+'</a>')
    if len(repos)%2:
        for mobile in (False,True):
            w,h = (195,214) if mobile else (423,188)
            save('repo-more'+('-compact' if mobile else ''),w,h,
                 label(w//2,h//2,'All repositories ↗',16,600,False,'middle'))
        blocks.append(f'<a href="{HOME}?tab=repositories">'+picture('repo-more','All repositories',50,'-compact')+'</a>')
    if languages:
        for mobile in (False,True):
            footer(languages,mobile)
        blocks.append(picture('footer','Languages — '+', '.join(languages)))
    # Adjacent inline images must not have whitespace between them.
    Path('README.md').write_text('<p align="center">'+''.join(blocks)+'</p>\n\n'+game(repos))


if __name__ == '__main__':
    render(*collect())
