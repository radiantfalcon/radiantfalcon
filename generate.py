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


@cache
def animation(w,h,seed,paired=False):
    palette,rows = frames()
    cols,lines = min(133,(w+5)//6), (h+5)//6
    x = (seed*53)%(134-cols)
    y = (seed*7)%(73-lines)
    if paired:
        # Adjacent windows into one frame, sharing the cell at the midpoint.
        cols = 33 if w == 195 else 67
        x = (seed % 2) * (cols-1)
        y = (seed // 2) * 9
    pixels = bytearray()
    for frame in range(120):
        for row in range(lines):
            start = (frame*72+y+row)*134+x+1
            pixels.append(0)
            pixels.extend(rows[start:start+cols])
    png = (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',cols,lines*120,8,3,0,0,0))
           +chunk(b'PLTE',palette)+chunk(b'IDAT',zlib.compress(pixels))+chunk(b'IEND',b''))
    uri = base64.b64encode(png).decode()
    width = w * cols / (cols-.5) if paired else w
    left = w-width if paired and seed%2 else 0
    position = f' x="{left}"' if left else ""
    return (f'<image class="wave"{position} width="{width}" height="{lines*720}" preserveAspectRatio="none" '
            f'style="image-rendering:pixelated" href="data:image/png;base64,{uri}"/>',lines*6*119)


def save(key,w,h,content,seed=0,radius=0):
    paired = key.startswith('repo-')
    field,offset = animation(w,h,seed,paired)
    defs = DEFS.replace('OFFSET',str(offset))
    layer = f'<g mask="url(#pixels)">{field}</g>'
    if paired and 'id="lens"' in content:
        layer = f'<g filter="url(#lens)">{layer}</g>'
    if paired:
        # Preserve the grid phase across the two independently clickable images.
        if seed%2:
            defs = defs.replace('id="grid"', 'id="grid" x="-3"')
        defs += '<style>text{text-shadow:0 1px 3px #07040e,0 0 5px #07040e}</style>'
    elif not key.startswith('hero'):
        layer = f'<g mask="url(#pixels)"><g opacity=".17">{field}</g></g>'
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
{defs}
<clipPath id="crop"><rect width="100%" height="100%" rx="{radius}"/></clipPath>
<g clip-path="url(#crop)">
<rect width="100%" height="100%" fill="#07040e"/>
{layer}
{content}</g></svg>'''
    (ART / (key+'.svg')).write_text(svg+'\n')


@cache
def lens_map(w,h,pad,r):
    """Encode the rounded lens surface normal in the red and green channels."""
    pixels = bytearray()
    for y in range(h):
        pixels.append(0)
        for x in range(w):
            dx,dy = x+.5-w/2,y+.5-h/2
            qx = abs(dx)-w/2+pad+r
            qy = abs(dy)-h/2+pad+r
            length = math.hypot(max(qx,0),max(qy,0))
            depth = r-length
            # The bevel bends light only near the edge. Keep the center flat.
            if length and 0 < depth < 13:
                bend = math.sin(math.pi*(depth/13)**.55)**2
                u = math.copysign(max(qx,0)/length,dx)
                v = math.copysign(max(qy,0)/length,dy)
                pixels.extend((round(127.5+126*bend*u), round(127.5+126*bend*v), 0))
            else:
                pixels.extend((128,128,0))
    png = (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))
           +chunk(b'IDAT',zlib.compress(pixels))+chunk(b'IEND',b''))
    return base64.b64encode(png).decode()


def glass(w,h,pad=8,r=22):
    box = f'x="{pad}" y="{pad}" width="{w-2*pad}" height="{h-2*pad}" rx="{r}"'
    # Refract the actual moving pixels at different wavelengths before placing type.
    channels = ''
    for c,scale,values in [('red',12,'1 0 0'),('green',16,'0 1 0'),('blue',20,'0 0 1')]:
        a,b,d = values.split()
        channels += f"""
<feDisplacementMap in="soft" in2="normal" xChannelSelector="R" yChannelSelector="G" scale="{scale}"/>
<feColorMatrix values="{a} 0 0 0 0  0 {b} 0 0 0  0 0 {d} 0 0  0 0 0 1 0" result="{c}"/>"""
    return f'''<defs>
<filter id="lens" x="0" y="0" width="{w}" height="{h}" filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB">
<feGaussianBlur in="SourceGraphic" stdDeviation="1" result="soft"/>
<feImage href="data:image/png;base64,{lens_map(w,h,pad,r)}" x="0" y="0" width="{w}" height="{h}" result="normal"/>
{channels}
<feComposite in="red" in2="green" operator="arithmetic" k2="1" k3="1" result="rg"/>
<feComposite in="rg" in2="blue" operator="arithmetic" k2="1" k3="1"/>
</filter>
<linearGradient id="edge" x1="0" y1="0" x2="1" y2=".7">
<stop stop-color="#a4f0ff"/><stop offset=".09" stop-color="#b796ff" stop-opacity=".68"/>
<stop offset=".27" stop-color="#8755ee" stop-opacity=".33"/>
<stop offset=".51" stop-color="#cd94ff" stop-opacity=".56"/>
<stop offset=".76" stop-color="#4737ab" stop-opacity=".39"/>
<stop offset=".93" stop-color="#86baff" stop-opacity=".7"/><stop offset="1" stop-color="#efacff"/>
</linearGradient>
</defs>
<rect {box} fill="#04020d" fill-opacity=".42" stroke="#03010a" stroke-opacity=".55" stroke-width="4"/>
<rect {box} fill="none" stroke="url(#edge)" stroke-width="1.55"/>'''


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
.meteor{animation:shoot 8s linear infinite;opacity:0}
@keyframes shoot{0%,68%{opacity:0}69%{opacity:1}82%,100%{opacity:0;transform:translate(-158px,66px)}}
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
    shape = ('M0 -1L.24 -.24 1 0 .24 .24 0 1 -.24 .24 -1 0 -.24 -.24Z'
             if r>2 else 'M-1 -1h2v2h-2z')
    return (f'<path class="spark" style="animation-delay:-{i*0.71%3:.2f}s" '
            f'transform="translate({x} {y}) scale({r})" fill="{color}" d="{shape}"/>')


ASTRONAUT = (
    '.....wwwww.....','....wwllllw....','...wwdddddpl...','...wlwldddpl...',
    '...wldddvvpl...','...wlvvvvppl.ww','....wwwwlll.wwl','..pppwwwwwlwwl.',
    '..pwwllppwlpl..','.wwllwlddwl....','.ll.lwwwwwl....','....lvvvvvl....',
    '....wwl.lww....','...wwl...lww...','...lll...lll...',
)
UFO = (
    '......lllll......','.....lwwpvvv.....','....lwwppvvvd....',
    '....lppppvvvd....','..lllwwwwwwwlll..','.wwpppppppppppww.',
    'pppwppppwppppwppp','.vvvvvvvvvvvvvvv.','...ddddddddddd...',
    '......llwll......','.....v..p..v.....','....p...v...p....',
)
SATELLITE = (
    'pppp.......pppp','lvvl..www..lvvl','pppp.lwwpl.pppp',
    'lvvlwlppplwlvvl','pppp.lvddl.pppp','lvvl..lll..lvvl',
    'pppp...l...pppp','.....wwwww.....','......lpl......','.......p.......',
)
MOON = (
    '...lllll...','..wwwwwll..','.wwppwwlll.','lwwppwwwllp',
    'lwwwwwllvlp','llwwwllvvpp','llwwlllplpp','plvllplpppv',
    '.ppplpppvv.','..ppppvvv..','...vvvvv...',
)
ALIEN = (
    '..p.......p..','...l.....l...','..llwwwwwll..','.lwwwwwwwwwl.',
    'lwwddwwwddwwl','lwwddwwwddwwl','lwwwwwwwwwwwl','plwwdddddwwlp',
    'plllllllllllp','p.p.......p.p','...pp...pp...',
)
ROVER = (
    '....w.......','....l..wwww.','....l..lvvl.','..wwwwwwll..',
    '.llpppllllw.','vvvvvvvvvvvv','.ldl....ldl.','.ppp....ppp.',
)
VISITORS = (ASTRONAUT,UFO,SATELLITE,MOON,ALIEN)


def visitor(rows,x,y,size,angle=0,delay=0):
    return (f'<g transform="translate({x} {y})"><g class="drift" style="animation-delay:-{delay}s">'
            f'<g transform="rotate({angle}) scale({size}) translate({-len(rows[0])/2} {-len(rows)/2})">'
            +sprite(rows)+'</g></g></g>')


def stardust(rng,boxes):
    # Keep every particle inside a text-free region; vary timing independently.
    stars = []
    for x,y,width,height,count in boxes:
        for i in range(count):
            px = x+(i+rng.random())*width/count
            py = rng.uniform(y,y+height)
            star = sparkle(round(px),round(py),rng.choice([.7,1,1,1.4,3,4]),rng.randrange(99))
            stars.append(star.replace('animation-delay:',f'animation-duration:{rng.uniform(2,6):.2f}s;animation-delay:'))
    return ''.join(stars)


def lunar_surface(w,y,rng):
    # A stepped horizon and craters below the language labels.
    points = []
    for x in range(0,w+6,6):
        height = round(2*math.sin(x/54)+math.sin(x/20)+rng.uniform(-.6,.6))
        if 42 <= x <= 78 or abs(x-(w-54)) <= 8:
            height = 0
        points.append(f'H{x}V{y+height*2}')
    result = (f'<path d="M0 {y}'+''.join(points)+f'V{y+22}H0Z" fill="#291456" stroke="#996ef8" stroke-width="1.4"/>')
    for _ in range(w//22):
        result += f'<rect x="{rng.randrange(w)}" y="{y+rng.randrange(6,17)}" width="{rng.randrange(3,13)}" height="2" fill="#100a23"/>'
    result += f'<g transform="translate(50 {y-16}) scale(2)">{sprite(ROVER)}</g>'
    result += f'<path d="M{w-54} {y+2}v-27" stroke="#eee4ff" stroke-width="2"/><path d="M{w-53} {y-25}h17v10h-17Z" fill="#ad75ff"/>'
    result += sparkle(w-45,y-20,4,6)
    return result


def sky(mobile,rng):
    px,py,size = (62,56,1.8) if mobile else (539,120,3.1)
    rx,ry = (320,49) if mobile else (435,66)
    stars = ([(22,87,4),(39,22,1),(104,39,6),(114,75,1),(244,88,3),(277,27,1),
              (359,76,5),(295,91,1),(19,130,1),(369,140,1),(83,201,4),(319,195,3)]
             if mobile else
             [(22,57,2),(93,22,5),(176,31,1),(279,21,2),(338,43,7),(393,104,1),
              (418,171,6),(470,131,2),(502,33,5),(551,62,1),(581,171,4),(634,23,1),
              (672,185,6),(751,33,4),(810,103,7),(786,170,1),(322,185,1),(56,181,1)])
    body = ''.join(sparkle(x+rng.randint(-5,5),y+rng.randint(-4,4),r,i) for i,(x,y,r) in enumerate(stars))
    body += f"""<g transform="translate({px} {py}) scale({size})">
<g transform="rotate(-20)"><ellipse rx="12" ry="2.5" fill="none" stroke="#ad83ff" stroke-width="1"/></g>
<g transform="translate(-7.5 -7.5)">{sprite(PLANET)}</g>
<g transform="rotate(-20)"><path d="M-12 0a12 2.5 0 0 0 24 0" fill="none" stroke="#f3eaff" stroke-width="1.2"/></g></g>"""
    body += f'<g transform="translate({rx} {ry})"><g class="drift">'+rocket(0,0,2.2 if mobile else 3,40)+'</g></g>'
    body += f"""<g transform="translate({286 if mobile else 602} 4) scale({.68 if mobile else 1})">
<g class="meteor" opacity="0"><path d="M0 0L68 -30L4 1Z" fill="#b697ff"/>
<circle r="2.4" fill="white"/></g></g>"""
    return body


def orbit(mobile,h):
    left,right = (139,265) if mobile else (178,685)
    y = h-23
    dots = ''.join(sparkle(x,y,3.5,i) for i,x in enumerate([left,right]))
    return (SKY_STYLE.replace('TRAVEL',str(right-left-36)) + dots +
            f'<path stroke="#b896ff" stroke-opacity=".48" stroke-dasharray="2 6" d="M{left} {y}H{right}"/>'
            f'<g transform="translate({left+18} {y})"><g class="flight"><g class="turn">{rocket(0,0,1.45,90)}</g></g></g>')


def hero(mobile,count,seed):
    w,h = (390,272) if mobile else (846,260)
    x = w//2 if mobile else 48
    anchor = 'middle' if mobile else 'start'
    content = """<linearGradient id="shade"><stop stop-color="#07040e" stop-opacity=".58"/>
    <stop offset=".46" stop-color="#07040e" stop-opacity=".38"/>
    <stop offset="1" stop-color="#07040e" stop-opacity="0"/></linearGradient>"""
    shade = '#07040e' if mobile else 'url(#shade)'
    content += f'<rect width="100%" height="100%" fill="{shade}" opacity="{.46 if mobile else 1}"/>'
    content += f'<g transform="translate({"155 23" if mobile else "615 55"}) scale({.31 if mobile else .55})">{PAD}</g>'
    content += sky(mobile,random.Random(seed))
    y = 126 if mobile else 94
    content += label(x,y,'Anubhav',43 if mobile else 59,800,False,anchor)
    for i,line in enumerate(['Building random shit with AI.', 'Part time student and full time gamer.']):
        content += label(x,y+30+i*22,line,16 if mobile else 17,500,False,anchor)
    content += f'<rect x="0" y="{h-52}" width="100%" height="52" fill="#090612" opacity=".92"/>'
    content += label(22 if mobile else 32,h-17,'Projects',20,700)
    content += label(w-(22 if mobile else 32),h-17,f'{count:02} REPOS',12,600,True,'end')
    content += orbit(mobile,h)
    save('hero-stellar'+('-mobile' if mobile else ''),w,h,content)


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


def card(index,date,name,r,mobile,art):
    w,h = (195,214) if mobile else (423,188)
    rng = random.Random(name+date)
    body = glass(w,h,8,18 if mobile else 24) + SKY_STYLE.replace("TRAVEL","0")
    body += visitor(art,146 if mobile else 355,54 if mobile else 85,
                    1.38 if mobile else 2.65,rng.randint(-15,15),rng.randrange(5))
    boxes = ([(20,13,143,4,6),(19,134,148,4,5),(127,157,43,13,3)]
             if mobile else [(22,15,368,6,13),(311,48,16,64,4),(389,60,12,60,3),(34,119,336,6,10)])
    body += stardust(rng,boxes)
    desc = ('Fork · ' if r['fork'] else '') + (SHORT.get(r['description'], r['description']) or r['language'] or 'New repository')
    if mobile:
        if r['description'] in SHORT and not r['fork']:
            desc = desc.replace('Ad-free music for Android and the terminal, with offline playlists and synced lyrics.', 'Ad-free music with synced lyrics on Android and in the terminal.')
        for j,line in enumerate(textwrap.wrap(name,12,max_lines=2,placeholder='…')):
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
        for j,line in enumerate(textwrap.wrap(desc,36,max_lines=3,placeholder='…')):
            body += label(27,75+19*j,line,15)
        body += '<path d="M27 130H396" stroke="white" opacity=".22"/>'
        stats = [(27,157),(99,157),(193,157)]
    values = [r['stargazers_count'],r['forks_count'],date or '—']
    for key,(x,y),stat in zip(('star','fork','clock'),stats,values):
        value = ('Last commit  ' if key=='clock' and not mobile else '')+str(stat)
        body += icon(key,x,y-12,.63)+label(x+21,y,value,14 if mobile else 13,600)
    save('repo-stellar-'+('compact-' if mobile else 'wide-')+name,w,h,body,index%4)


def picture(key,alt,width=100,suffix='-mobile',compact=None):
    compact = compact or key+suffix
    return (f'<picture><source media="(max-width: 800px)" srcset="assets/{compact}.svg">'
            f'<img align="top" width="{width}%" src="assets/{key}.svg" alt="{escape(alt)}"></picture>')


def navigation(title,mobile,width,seed):
    w,h = (width*4,52) if mobile else (width*9,58)
    content = f'<path d="M0 {h-1}H{w}" stroke="#443455"/>'
    rng = random.Random(seed+title)
    content += SKY_STYLE.replace("TRAVEL","0")
    if mobile:
        content += stardust(rng,[(7,6,w-14,5,4),(6,40,w-12,6,4)])
    else:
        content += stardust(rng,[(10,10,46,37,5),(w-58,10,48,37,5)])
        obj = {'Instagram':MOON, 'Repositories':UFO, 'Certifications':ALIEN}[title]
        content += visitor(obj,39 if title!='Repositories' else w-38,33,1.5,rng.randint(-20,10),rng.randrange(5))
    if not mobile:
        x = w//2 - len(title)*4 - 13
        content += icon(title,x,20,.75)
        content += label(x+27,34,title,16,600)

    else:
        content += label(w//2,31,title,15,600,False,'middle')
    save('nav-stellar-'+title+('-mobile' if mobile else ''),w,h,content,2)


def footer(languages,mobile,seed):
    rng = random.Random(seed+"footer")
    w = 390 if mobile else 846
    margin = 20 if mobile else 32
    x,y = (margin,72) if mobile else (185,48)
    content = label(margin,36 if mobile else 48,'Languages',17,700)
    content += SKY_STYLE.replace("TRAVEL","0")
    for i,lang in enumerate(languages):
        size = 32 + len(lang)*9
        if x + size > w-margin:
            x,y = margin,y+34
        content += sparkle(x+3,y-5,6,i)
        content += label(x+14,y,lang,15,500)
        x += size
    content += f'<path d="M{margin} 12H{w-margin}" stroke="#453358"/>'
    if mobile or x < w-182:
        ox,oy = (w-158,31) if mobile else (w-178,44)
        points = [(0,0),(29,-8),(52,4),(76,3),(96,14),(125,-4),(103,-10),(76,3)]
        points = [(a,b+rng.randint(-3,3)) for a,b in points[:-1]]
        points.append(points[3])
        line = ' '.join(f'{ox+dx},{oy+dy}' for dx,dy in points)
        content += f'<polyline points="{line}" stroke="#a992fa" opacity=".58" fill="none"/>'
        content += ''.join(sparkle(ox+dx,oy+dy,4 if i%2 else 2,i) for i,(dx,dy) in enumerate(points[:-1]))
    content += stardust(rng,[(12,y+9,w-24,16,w//36)])
    content += lunar_surface(w,y+40,rng)
    save('footer-lunar'+('-mobile' if mobile else ''),w,y+60,content,3)


def render(repos,languages):
    ART.mkdir(exist_ok=True)
    for pattern in ('repo-*.svg', 'lang-*.svg','footer*.svg'):
        for file in ART.glob(pattern):
            file.unlink()
    # Re-roll when projects change, never on a timer alone.
    seed = repr([(name,date) for date,name,_ in repos])
    rng = random.Random(seed)
    visitors = list(VISITORS)
    rng.shuffle(visitors)
    blocks = []
    for title,url,width in [('Instagram','https://www.instagram.com/wdymanubhav/',33),
                            ('Repositories',HOME+'?tab=repositories',34),
                            ('Certifications','CERTIFICATIONS.md',33)]:
        for mobile in (False,True):
            navigation(title,mobile,width,seed)
        blocks.append(f'<a href="{url}">'+picture('nav-stellar-'+title,title,width)+'</a>')
    for mobile in (False,True):
        hero(mobile,len(repos),seed)
    blocks.append(picture('hero-stellar','Anubhav — '+BIO+' Projects'))
    for i,(date,name,r) in enumerate(repos):
        for mobile in (False,True):
            card(i,date,name,r,mobile,visitors[i%len(visitors)])
        alt = f"{name} — {r['description'] or ''} · {r['stargazers_count']} stars · {r['forks_count']} forks · Last commit {date or 'none'}"
        blocks.append(f'<a href="{HOME}/{name}">'+picture('repo-stellar-wide-'+name,alt,50,compact='repo-stellar-compact-'+name)+'</a>')
    if len(repos)%2:
        for mobile in (False,True):
            w,h = (195,214) if mobile else (423,188)
            save('repo-more'+('-compact' if mobile else ''),w,h,
                 SKY_STYLE.replace('TRAVEL','0') + visitor(ALIEN,w//2,h//2-23,2) +
                 stardust(random.Random(seed),[(15,18,w-30,28,10),(15,h-36,w-30,18,9)]) +
                 label(w//2,h//2+25,'All repositories ↗',16,600,False,'middle'),len(repos)%4)
        blocks.append(f'<a href="{HOME}?tab=repositories">'+picture('repo-more','All repositories',50,'-compact')+'</a>')
    if languages:
        for mobile in (False,True):
            footer(languages,mobile,seed)
        blocks.append(picture('footer-lunar','Languages — '+', '.join(languages)))
    # Adjacent inline images must not have whitespace between them.
    Path('README.md').write_text('<p align="center">'+''.join(blocks)+'</p>\n')


if __name__ == '__main__':
    render(*collect())
