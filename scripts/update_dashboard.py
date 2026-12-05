"""Render the README dashboard from GitHub's public profile data."""
import concurrent.futures as futures
import datetime as dt
import hashlib
from html import escape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen

USER = 'AryanGupta-234'
API = 'https://api.github.com/'
PROJECTS = (
    ('PyAutoPilot', 'Python utility that reads script imports and installs missing packages with pip.'),
    ('Image-fitter', 'Tkinter desktop app that pads images to fit common social media dimensions.'),
    ('instagram_api-using-flask', 'Flask app for working with Instagram reels and scheduling content.'),
    ('Nobad-VPN', 'Open-source WireGuard VPN for Windows with a kill switch and network trust checks.'),
)
FONT = ('system-ui,Segoe UI,sans-serif', 'ui-monospace,Consolas,monospace')
BG, PANEL, EDGE, WHITE, MUTED, GREEN = '#0d1217', '#151b23', '#252c36', '#edf3fa', '#a1aab6', '#39d353'
LEVELS = ('#202833', '#0e4429', '#006d32', '#26a641', '#39d353')
GLYPHS = {
    '0':'111/101/101/101/111','1':'010/110/010/010/111','2':'111/001/111/100/111',
    '3':'111/001/111/001/111','4':'101/101/111/001/001','5':'111/100/111/001/111',
    '6':'111/100/111/101/111','7':'111/001/001/001/001','8':'111/101/111/101/111',
    '9':'111/101/111/001/111','K':'101/110/100/110/101','.':'0/0/0/0/1',
    'A':'010/101/111/101/101','B':'110/101/110/101/110','C':'111/100/100/100/111',
    'D':'110/101/101/101/110','E':'111/100/110/100/111','F':'111/100/110/100/100',
    'G':'111/100/101/101/111','H':'101/101/111/101/101','I':'111/010/010/010/111',
    'J':'001/001/001/101/111','L':'100/100/100/100/111','M':'10001/11011/10101/10001/10001',
    'N':'1001/1101/1011/1001/1001','O':'111/101/101/101/111','P':'111/101/111/100/100',
    'Q':'1110/1000/1010/1001/1110','R':'110/101/110/101/101','S':'111/100/111/001/111',
    'T':'111/010/010/010/010','U':'101/101/101/101/111','V':'101/101/101/101/010',
    'W':'10001/10001/10101/11011/10001','X':'101/101/010/101/101','Y':'101/101/010/010/010',
    'Z':'111/001/010/100/111','>':'100/010/001/010/100',' ':'00/00/00/00/00','-':'000/000/111/000/000',
}

def compact(n):
    return f'{n/1000:.1f}K' if n >= 1000 else str(n)

def http(url, api=False):
    headers = {'User-Agent': 'NOBAD-GitHub-profile'}
    if api:
        headers['Accept'] = 'application/vnd.github+json'
        if os.getenv('GH_TOKEN'):
            headers['Authorization'] = 'Bearer '+os.environ['GH_TOKEN']
    with urlopen(Request(url, headers=headers), timeout=20) as f:
        return f.read()

class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'td' and a.get('data-date') and a.get('data-level') in '0 1 2 3 4'.split():
            self.days[dt.date.fromisoformat(a['data-date'])] = int(a['data-level'])

def collect(snapshot=None):
    def get(name, url, api=True):
        raw = (snapshot / name).read_bytes() if snapshot else http(url, api)
        return json.loads(raw) if api else raw.decode('utf-8')
    with futures.ThreadPoolExecutor() as pool:
        jobs = {
            'user': pool.submit(get, 'dashboard-user', API+f'users/{USER}'),
            'repos': pool.submit(get, 'dash-repos', API+f'users/{USER}/repos?type=owner&per_page=100'),
            'vpn': pool.submit(get, 'dash-vpn', API+'repos/nobad-studio/Nobad-VPN'),
            'commits': pool.submit(get, 'dash-commits', API+'search/commits?'+urlencode({'q':'author:'+USER,'per_page':1})),
            'prs': pool.submit(get, 'dash-prs', API+'search/issues?'+urlencode({'q':f'author:{USER} is:pr is:public','per_page':1})),
            'calendar': pool.submit(get, 'dashboard-contrib', f'https://github.com/users/{USER}/contributions', False),
        }
        return {key:job.result() for key,job in jobs.items()}

def rect(x,y,w,h,fill,rx=0,stroke=None):
    extra = f' stroke="{stroke}"' if stroke else ''
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"{extra}/>'

def txt(x,y,s,value,color=WHITE,weight=400,mono=False):
    return f'<text x="{x}" y="{y}" fill="{color}" font-family="{FONT[mono]}" font-size="{s}" font-weight="{weight}">{escape(str(value))}</text>'

def pix(x,y,s,value,color=WHITE):
    paths=[]
    for c in value.upper():
        rows=GLYPHS.get(c,GLYPHS['-']).split('/')
        for j,line in enumerate(rows):
            for i,on in enumerate(line):
                if on=='1':
                    px,py=x+i*s,y+j*s
                    paths.append(f'M{px:g} {py:g}h{s:g}v{s:g}h{-s:g}z')
        x+=(max(map(len,rows))+1)*s
    return f'<path fill="{color}" shape-rendering="crispEdges" d="{"".join(paths)}"/>'

def tile(x,y,name):
    digest = hashlib.sha256(name.encode()).digest()
    p=[rect(x,y,90,90,'#183349',8)]
    for row in range(13):
        for j in range(7):
            i=row*7+j
            h=(digest[i%32] >> ((i//11)%7)) & 7
            if h > 2:
                for col in {j,12-j}:
                    p.append(rect(x+6+6*col,y+6+6*row,6,6,('#244b69','#2c638d','#3479ae')[h%3]))
    return ''.join(p)

def wrap(s, limit):
    out=['']
    for word in s.split():
        if out[-1] and len(out[-1])+len(word)+1>limit:
            out.append(word)
        else:
            out[-1]+=(' ' if out[-1] else '')+word
    return out

def render(data, avatar):
    user = data['user']
    repo={d['name']:d for d in data['repos']}
    stars=sum(r['stargazers_count'] for r in repo.values())
    repo['Nobad-VPN']=data['vpn']
    cal=Calendar()
    cal.feed(data['calendar'])
    if len(cal.days)<350:
        raise ValueError('GitHub contribution calendar was incomplete; leaving previous artwork unchanged')
    total=re.search(r'([0-9,]+)\s+contributions?\s+in\s+the\s+last\s+year',data['calendar'])
    if not total:
        raise ValueError('Missing annual GitHub contribution total')
    days=sorted(cal.days)
    longest=run=0
    for d in days:
        run=run+1 if cal.days[d] else 0
        longest=max(longest,run)
    end=days[-1]
    count_end=end if cal.days[end] else end-dt.timedelta(days=1)
    current=0
    while cal.days.get(count_end,0):
        current+=1
        count_end-=dt.timedelta(days=1)
    p=[rect(0,0,832,944,BG)]
    p.extend([rect(13,10,806,204,PANEL,13,EDGE),pix(45,45,2.2,'> ABOUT',GREEN),
        txt(45,104,28,'Aryan Gupta',weight=800),
        txt(45,137,16,'Founder of NOBAD · Systems & automation engineer,',MUTED,500),
        txt(45,158,16,'building privacy-first software with AI.',MUTED,500),
        txt(45,182,11,f"India · T.C.S · {user['followers']} followers · {user['public_repos']} repositories · {stars} stars",MUTED,mono=True),
        rect(677,61,113,113,WHITE,1),rect(680,64,107,107,BG),
        '<g transform="translate(685 69)">'+avatar+'</g>'])
    p.append(rect(13,233,806,74,PANEL,13,EDGE))
    metrics=[(compact(data['commits']['total_count']),'PUBLIC COMMITS'),(str(data['prs']['total_count']),'PUBLIC PULL REQS'),(str(stars),'STARS'),(str(longest),'BEST STREAK')]
    for i,(value,label) in enumerate(metrics):
        x=39+i*198
        p.extend([pix(x,248,4.8,value),pix(x,283,1.8,label,MUTED)])
    p.extend([pix(13,342,3.5,'> PROJECTS',GREEN),
              '<path d="M202 352H814" stroke="#29323b" stroke-dasharray="5 5"/>'])
    for i,(name,desc) in enumerate(PROJECTS):
        x=13+(i%2)*406
        y=385+(i//2)*160
        item=repo[name]
        p.extend([rect(x,y,394,151,PANEL,12,EDGE),tile(x+12,y+31,name),txt(x+120,y+40,12,name,WHITE,800,True)])
        for j,line in enumerate(wrap(desc,33)):
            p.append(txt(x+120,y+63+17*j,12,line,MUTED))
        p.extend([txt(x+120,y+134,13,'★  '+str(item['stargazers_count']),GREEN,600,True),
                  txt(x+313,y+134,11,item.get('language') or 'Source',MUTED,500,True)])
    p.extend([rect(13,725,806,205,PANEL,13,EDGE),pix(45,759,2.4,'> ACTIVITY',GREEN)])
    start=end-dt.timedelta(days=25*7+(end.weekday()+1)%7)
    for week in range(26):
        for row in range(7):
            d=start+dt.timedelta(days=week*7+row)
            if d<=end:
                p.append(rect(45+15*week,801+14*row,12,11,LEVELS[cal.days.get(d,0)],1))
    for i,(label,value) in enumerate([('CURRENT STREAK',f'{current} days'),('BEST STREAK',f'{longest} days'),('LAST 12 MONTHS',total.group(1))]):
        y=804+i*39
        p.extend([txt(491,y,9,label,MUTED,700,True),txt(491,y+20,19,value,WHITE,800)])
    p.append(txt(45,917,9,'LAST 26 WEEKS · PUBLIC GITHUB PROFILE',MUTED,500,True))
    description=f"GitHub profile for Aryan Gupta. {total.group(1)} contributions in the last year. Current streak {current} days. Best streak {longest} days."
    return '<svg xmlns="http://www.w3.org/2000/svg" width="832" height="944" viewBox="0 0 832 944" role="img" aria-labelledby="dashboard-title dashboard-desc"><title id="dashboard-title">Aryan Gupta · GitHub Dashboard</title><desc id="dashboard-desc">'+escape(description)+'</desc>'+''.join(p)+'</svg>\n'

def write_panels(content, asset_dir):
    """Split the artwork into README panels with independently linkable cards."""
    panels = [
        ("dashboard-overview.svg", 0, 0, 832, 385, "Aryan Gupta profile information and public GitHub stats"),
        ("dashboard-pyautopilot.svg", 0, 385, 416, 160, "PyAutoPilot · Python dependency installer"),
        ("dashboard-image-fitter.svg", 416, 385, 416, 160, "Image-fitter · Desktop image padding tool"),
        ("dashboard-instagram.svg", 0, 545, 416, 160, "instagram_api-using-flask · Instagram reel tools"),
        ("dashboard-vpn.svg", 416, 545, 416, 160, "NOBAD VPN · WireGuard client for Windows"),
        ("dashboard-activity.svg", 0, 705, 832, 239, "GitHub contribution heatmap and streaks"),
    ]
    markers = (
        '<rect x="13" y="385" width="394"',
        '<rect x="419" y="385" width="394"',
        '<rect x="13" y="545" width="394"',
        '<rect x="419" y="545" width="394"',
        '<rect x="13" y="725" width="806"',
    )
    offsets = [content.index('<rect '), *(content.index(m) for m in markers), content.rindex('</svg>')]
    if any(b <= a for a, b in zip(offsets, offsets[1:])):
        raise ValueError('Unexpected dashboard panel order')
    for i, (name, x, y, w, h, title) in enumerate(panels):
        body = content[offsets[i]:offsets[i+1]]
        header = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
                  f'viewBox="{x} {y} {w} {h}" role="img"><title>{escape(title)}</title>')
        panel = header + rect(x, y, w, h, BG) + body + '</svg>\n'
        (asset_dir / name).write_text(panel, encoding='utf-8')

if __name__=='__main__':
    location=Path(__file__).resolve().parent
    asset_dir=location.parent/'assets' if (location.parent/'assets'/'dashboard-avatar.svg').is_file() else location
    snapshot=Path(os.environ['NOBAD_DASH_SNAPSHOT']) if 'NOBAD_DASH_SNAPSHOT' in os.environ else None
    avatar=(asset_dir/'dashboard-avatar.svg').read_text(encoding='utf-8')
    content=render(collect(snapshot),avatar)
    write_panels(content, asset_dir)
    (asset_dir/'profile-dashboard.svg').write_text(content,encoding='utf-8')
