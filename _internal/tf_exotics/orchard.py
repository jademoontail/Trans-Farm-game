"""In-game greenhouse simulation and sprite layout."""
from pathlib import Path
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter
HOME=Path(__file__).resolve().parent

PRODUCTS={'Maple':'Raw Maple Syrup','Apple':'Apple','Orange':'Orange','Pear':'Lust Pear','Coconut':'Coconut'}
TYPES={'Maple':'Sugar Maple','Apple':'Apple Tree','Orange':'Orange Tree','Pear':'Lust Pear Tree','Coconut':'Coconut Palm'}
WAIT=30
PRICE=25
TAPS=[(701,870),(1030,879),(821,1219)]
OUTLETS=[(666,886),(1059,894),(821,1229)]
FRUITS=[(390,351),(742,225),(1100,338),(242,598),(693,520),(1220,583)]
PALM=[(552,420),(711,374),(880,405),(464,560),(653,545),(983,545)]
def points(kind):
    return TAPS if kind=='Maple' else PALM if kind=='Coconut' else FRUITS
CHANCE = .05
def fresh():
    return dict(version=5,unlocked=False,time=0.,stock=0,trees=[],selected=0)

def cycle(tree):
    return WAIT / 1.5 if tree.get('desired') else WAIT

def plant(s,source,is_volunteer,desired,kind,name=''):
    if not s['unlocked'] or kind not in TYPES:return False
    tree=dict(kind=kind,species='Erotiarbor',volunteer=is_volunteer,desired=desired,name=name.strip()[:32] or f"{TYPES[kind]} {len(s['trees'])+1}",source=source,slots=[None]*3 if kind=='Maple' else [],total=0)
    if kind!='Maple':tree['slots']=[s['time']+cycle(tree)]*6
    s['selected']=len(s['trees']);s['trees'].append(tree)
    return True
def current(s):
    return s['trees'][s['selected']] if s['trees'] else None
def ready(s,t):
    return sum(v is not None and v<=s['time'] for v in t['slots'])
def interact(s,i,resources,*,tree=None):
    t=current(s) if tree is None else tree
    if not t or not 0<=i<len(t['slots']):return 'invalid'
    v=t['slots'][i]
    if v is None:
        if not s['stock']:return 'buy'
        s['stock']-=1;result='installed'
    elif v>s['time']:return 'waiting'
    else:
        name=PRODUCTS[t['kind']];resources[name]=resources.get(name,0)+1;t['total']+=1;result='harvest'
    t['slots'][i]=s['time']+cycle(t)
    return result
@lru_cache(None)
def asset(name):
    with Image.open(HOME/'assets'/name) as im:return im.convert('RGBA')
def resize(im,w,h):
    return im.resize((w,h),Image.Resampling.LANCZOS)
@lru_cache(5)
def base(kind):
    out=Image.new('RGBA',(1536,1872))
    if kind=='Coconut':
        out.alpha_composite(resize(asset('Palm.webp'),1248,1872),(144,0))
    else:
        out.alpha_composite(asset('tree.png'),(256,336))
        out.alpha_composite(resize(asset(kind+'.png'),1536,874))
    return out
@lru_cache(40)
def fruit(kind,phase):
    a=asset('fruit-'+kind+'.png')
    a=a.crop(a.getchannel('A').point(lambda x:255 if x>24 else 0).getbbox())
    size=(175 if kind=='Pear' else 141 if kind=='Coconut' else 153)*phase//5
    a.thumbnail((size,size),Image.Resampling.LANCZOS)
    out=Image.new('RGBA',(a.width+16,a.height+16))
    border=a.getchannel('A').filter(ImageFilter.MaxFilter(11))
    edge=Image.new('RGBA',a.size,'#ffdf79' if phase==5 else '#263f23')
    edge.putalpha(border);out.alpha_composite(edge,(8,8));out.alpha_composite(a,(8,8))
    return out
def phases(s,t):
    return tuple(-1 if v is None else 5 if v<=s['time'] else 1+min(3,int(max(0,cycle(t)-v+s['time'])*4/cycle(t))) for v in t['slots'])
def render(kind,stages,stock):
    out=base(kind).copy()
    for i,((x,y),phase) in enumerate(zip(points(kind),stages)):
        if kind!='Maple':
            if phase==1:continue
            a=fruit(kind,phase)
        elif phase==-1:
            if stock:
                d=ImageDraw.Draw(out)
                d.ellipse((x-48,y-48,x+48,y+48),'#183d2b','#ffdc8c',7)
                d.line((x-20,y,x+20,y),'#ffdc8c',8);d.line((x,y-20,x,y+20),'#ffdc8c',8)
            continue
        else:
            n=[166,158,148][i]
            a=resize(asset(['Left.png','Right.png','Fork.png'][i]),n,n)
        out.alpha_composite(a,(x-a.width//2,y-a.height//2))
    return out

def advance(g,dt):
    """Run on the farm clock, independently of the currently displayed tree."""
    if dt<=0:return
    s=g.grove
    s['time']+=dt
    if not s['trees'] or 'Harvesting' not in g.researched_jobs:return
    workers=g.get_harvesters()
    if not workers:return
    visible=current(s)
    for tree in s['trees']:
        count=0
        for index,due in enumerate(tree['slots']):
            # None is an empty tap socket. Workers never install hardware.
            if due is None or due>s['time']:continue
            if interact(s,index,g.resources,tree=tree)!='harvest':continue
            count+=1
            last=index
            worker=workers[g.harvest_assignment_index % len(workers)]
            g.harvest_assignment_index+=1
            totals=g.daily_member_harvests.setdefault(g.get_daily_member_key(worker),{})
            product=PRODUCTS[tree['kind']]
            totals[product]=totals.get(product,0)+1
        if count:
            g.daily_crop_harvests[product]=g.daily_crop_harvests.get(product,0)+count
            if tree is visible and getattr(g,'grove_ui',None):
                g.grove_ui.automatic(tree,last,count)
