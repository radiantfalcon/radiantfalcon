"""Regenerate the public profile with Python 3.10+."""
import json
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
<pattern id="grid" width="7" height="7" patternUnits="userSpaceOnUse"><rect width="5" height="5" fill="white"/></pattern>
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
.wave{animation:wave 9s ease-in-out infinite alternate}
@keyframes float{50%{transform:translateY(-9px)}}
@keyframes wave{to{transform:translate(30px,-18px) scale(1.04)}}
}
</style>"""


def label(x,y,s,size=18,bold=400,mono=False,anchor='start'):
    return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{bold}" text-anchor="{anchor}" class="{"m" if mono else ""}">{escape(str(s))}</text>'


def save(key,w,h,content,seed=0,radius=26):
    # Overlapping diagonal ridges quantized through a stationary pixel grid.
    ridges = ''
    for i in range(4):
        x = int(w * (i*.43-.42 + (seed%4)*.063))
        ridges += f'<path d="M{x} {h+70} q-45 {-h*.8} {w*.21} {-h*.77} t{w*.19} {-h*.7}"/>'
    field = '<g class="wave" fill="none" filter="url(#blur)">' + ''.join(
        f'<g stroke="{color}" stroke-width="{size}">{ridges}</g>'
        for color,size in [('#241248',115),('#5326ad',55),('#a375ff',23),('#fff',8)]) + '</g>'
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
{DEFS}
<clipPath id="crop"><rect width="100%" height="100%" rx="{radius}"/></clipPath>
<g clip-path="url(#crop)">
<rect width="100%" height="100%" fill="#07050d"/>
<g mask="url(#pixels)">{field}</g>
{content}</g></svg>'''
    (ART / (key+'.svg')).write_text(svg+'\n')


def glass(w,h,pad=14,r=26):
    box = f'x="{pad}" y="{pad}" width="{w-2*pad}" height="{h-2*pad}" rx="{r}"'
    return f'''<clipPath id="pane"><rect {box}/></clipPath>
<g clip-path="url(#pane)">
<rect width="100%" height="100%" fill="#090810" opacity=".83"/>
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
    w,h = (420,350) if mobile else (900,290)
    x = w//2 if mobile else 48
    anchor = 'middle' if mobile else 'start'
    content = '<rect width="100%" height="100%" fill="#030209" opacity=".42"/>'
    content += f'<g transform="translate({"145 33" if mobile else "587 57"}) scale({.53 if mobile else 1})">{PAD}</g>'
    y = 206 if mobile else 146
    content += label(x,y,'Anubhav',69 if mobile else 100,900,False,anchor)
    for i,line in enumerate(['Building random shit with AI.', 'Part time student and full time gamer.']):
        content += label(x,y+44+i*31,line,20 if mobile else 24,600,False,anchor)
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


def card(mobile,index,date,name,r):
    w,h = (420,254) if mobile else (900,216)
    x = 32 if mobile else 44
    body = glass(w,h)
    title = name if len(name)<50 else name[:46]+'…'
    if mobile and len(title)>22:
        title = title[:21]+'…'
    body += label(x,65,title,min(34,(w-100)/(.64*len(title))),700)
    body += icon('arrow',w-x-24,42)
    desc = ('Fork · ' if r['fork'] else '') + (SHORT.get(r['description'], r['description']) or r['language'] or 'New repository')
    lines = textwrap.wrap(desc,37 if mobile else 80,max_lines=3 if mobile else 2,placeholder='…')
    for j,line in enumerate(lines):
        body += label(x,99+24*j,line,17 if mobile else 19)
    body += f'<path d="M{x} {h-76}H{w-x}" stroke="white" opacity=".22"/>'
    for key,offset,stat in [('star',0,r['stargazers_count']),('fork',95 if mobile else 180,r['forks_count']),('clock',181 if mobile else 366,date or '—')]:
        value = str(stat)
        if mobile and isinstance(stat,int) and stat>=1000:
            value = f'{stat//1000}k'
        if key=='clock':
            value = ('Last commit  ' if not mobile else '') + value
        elif not mobile:
            value += ' '+key+('s' if stat!=1 else '')
        body += icon(key,x+offset,h-57,.85)+label(x+offset+28,h-40,value,16 if mobile else 18,600)
    save('repo-'+name+('-small' if mobile else '-wide'),w,h,body,index)


def picture(key,alt,card=False):
    small,wide = ('-small','-wide') if card else ('-mobile','')
    return f'<picture><source media="(max-width: 640px)" srcset="assets/{key}{small}.svg"><img width="100%" src="assets/{key}{wide}.svg" alt="{escape(alt)}"></picture>'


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
        nav.append(f'<a href="{url}"><img src="assets/{title}.svg" width="145" alt="{title}"></a>')
    blocks.append('<p align="center">'+'\n'.join(nav)+'</p>')
    for i,(date,name,r) in enumerate(repos):
        for mobile in (False,True):
            card(mobile,i,date,name,r)
        alt = f"{name} — {r['description'] or ''} · {r['stargazers_count']} stars · {r['forks_count']} forks · Last commit {date or 'none'}"
        blocks.append(f'<a href="{HOME}/{name}">'+picture('repo-'+name,alt,True)+'</a>')
    badges = []
    for i,lang in enumerate(languages):
        w = 44+len(lang)*11
        save(f'lang-{i}',w,44,glass(w,44,3,15)+label(w//2,28,lang,17,700,False,'middle'),i,16)
        badges.append(f'<img src="assets/lang-{i}.svg" alt="{escape(lang)}" height="30">')
    if badges:
        blocks.append('<p align="center">'+'\n'.join(badges)+'</p>')
    Path('README.md').write_text('\n\n'.join(blocks)+'\n')


if __name__ == '__main__':
    render(*collect())
