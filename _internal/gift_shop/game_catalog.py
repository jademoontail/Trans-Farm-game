"""Read-only asset discovery for Trans-Farm. Never imports or executes game code."""
import ast
from functools import lru_cache
import json
import re
from pathlib import Path

EXTS={'.png','.webp','.jpg','.jpeg','.gif','.bmp'}
CATEGORIES=('Magazines','Clothing','Toys','Farm Produce')

def images(folder, recursive=False):
    if not folder.is_dir(): return []
    return sorted((p for p in (folder.rglob('*') if recursive else folder.iterdir()) if p.is_file() and p.suffix.lower() in EXTS),key=lambda p:p.name.casefold())

def key(s): return re.sub(r'[^a-z0-9]','',s.casefold())
def pretty(s): return s.replace('_',' ').replace('-',' ').strip().title()
def read_json(path):
    try: return json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError,ValueError): return {}

def definitions(root):
    path=(Path(root)/'trans_farm.py').resolve()
    try: st=path.stat()
    except OSError: return {}
    return _definitions_cached(path,st.st_mtime_ns,st.st_size)

@lru_cache(maxsize=4)
def _definitions_cached(path,mtime,size):
    out={}
    try: tree=ast.parse(path.read_text(encoding='utf-8-sig'))
    except (OSError,SyntaxError,UnicodeError): return out
    wanted={'gift_items','collar_types','personal_massager','crop_definitions','product_icon_files','resource_prices','resources'}
    for node in ast.walk(tree):
        if isinstance(node,ast.Assign):
            for t in node.targets:
                if isinstance(t,ast.Attribute) and isinstance(t.value,ast.Name) and t.value.id=='self' and t.attr in wanted:
                    try: value=ast.literal_eval(node.value)
                    except (ValueError,TypeError,SyntaxError): continue
                    if isinstance(value,dict): out.setdefault(t.attr,{}).update(value)
    return out

def scan(root,bundled):
    root=Path(root).resolve(); assets=root/'assets'; vc=assets/'VisitorCenter'; data=root/'data'/'VisitorCenter'
    if not (root/'trans_farm.py').is_file() or not assets.is_dir():
        raise ValueError('Select the Trans-Farm folder containing trans_farm.py and assets.')
    defs=definitions(root); items={c:[] for c in CATEGORIES}; articles={}; pages={}; issues={}; notes={}; seen=set(); names=set(); warnings=[]
    def resolve(rel):
        p=assets/rel
        if p.is_file(): return p
        return next((p.with_suffix(ext) for ext in sorted(EXTS) if p.with_suffix(ext).is_file()),None)
    def add(cat,name,path,identity=None):
        ident=(cat,identity or key(name))
        if ident in seen: return None
        seen.add(ident); base=name; i=2
        while name in names: name=f'{base} ({i})'; i+=1
        names.add(name); items[cat].append((name,str(path) if path else None))
        if not path: warnings.append(f'No artwork: {name}')
        return name
    manifest=read_json(data/'stories.json'); mags=manifest.get('magazines',{}) if isinstance(manifest,dict) else {}
    if not isinstance(mags,dict): mags={}
    covers={p.stem:p for p in images(vc/'Covers')}; article_files={p.stem:p for p in (data/'Articles').glob('*.txt')}; page_dirs={p.name:p for p in (vc/'Pages').glob('*') if p.is_dir()}
    for stem in sorted(set(covers)|set(mags)|set(article_files)|set(page_dirs),key=str.casefold):
        m=re.fullmatch(r'\d+-(.+?)(?:-(\d+))?',stem)
        pub=m.group(1) if m else stem; issue=int(m.group(2) or 1) if m else 1
        # Keep the publication identity stable even when metadata calls it "SIN 2".
        base=re.sub(r'-\d+$','',stem) if issue>1 else stem
        base_meta=mags.get(base,{})
        title=base_meta.get('title',pretty(pub)) if isinstance(base_meta,dict) else pretty(pub)
        name=add('Magazines',f'{title} — Issue {issue}',covers.get(stem),stem)
        if name:
            issues[name]=(key(pub),issue)
            if stem in article_files: articles[name]=article_files[stem]
            if stem in page_dirs: pages[name]=images(page_dirs[stem],True)
    # Only the real gift shop/supply merchandise definitions, not every icon.
    def item(name,rel):
        if not isinstance(rel,str): return
        stem=Path(rel).stem
        cat='Clothing' if re.search(r'uniform|support_gear|collar|gloves|sweater|shirt|pants|hat|dress|clothing|outfit|boots|shoes',stem,re.I) else 'Toys'
        p=resolve(rel)
        hanger=bundled/(stem+'_hanger.png')
        if stem.startswith('item_support_gear_') and hanger.is_file(): p=hanger
        add(cat,name,p,stem.casefold())
    for table in ('collar_types','gift_items'):
        for name,info in defs.get(table,{}).items():
            if isinstance(info,dict): item(name,info.get('image'))
    pm=defs.get('personal_massager',{}); item('Personal Massager',pm.get('image'))
    # Only harvested crops and finished sellable products, never intermediate parts.
    harvest_names={v.get('slug'):v.get('harvest_name') for v in defs.get('crop_definitions',{}).values() if isinstance(v,dict) and v.get('slug') and v.get('harvest_name')}
    for slug,name in harvest_names.items(): add('Farm Produce',name,resolve(f'Farm/{slug}_harvest.png'))
    aliases={'Cheese':'crafted_cheese','A Dozen Eggs':'crafted_dozen_eggs','Jewelry':'crafted_jewelry','Sweater':'crafted_sweater','Protein Shake':'crafted_protein_shake'}
    prices=defs.get('resource_prices',{})
    known=set(prices)|set(defs.get('resources',{}))|set(harvest_names.values())
    for name in sorted(known):
        if key(name) in {'labor','credits','tfserum'}: continue
        if re.search(r'empty jar|glass tube|needle|circuitry|mutagen|component|dna|seed packet',name,re.I): continue
        if name in harvest_names.values(): continue
        slug=name.lower().replace(' ','_')
        p=resolve('Items/'+aliases.get(name,'product_'+slug)+'.png')
        rel=defs.get('product_icon_files',{}).get(name)
        if not p and isinstance(rel,str): p=resolve(rel)
        if not p and (slug.endswith('_jam') or slug.startswith('pickled_')): p=resolve('Fabricator/'+slug+'_stage_3.png')
        if key(name)=='sweater' and (bundled/'crafted_sweater_hanger.png').is_file(): p=bundled/'crafted_sweater_hanger.png'
        cat='Clothing' if key(name)=='sweater' else 'Toys' if key(name)=='jewelry' else 'Farm Produce'
        add(cat,name,p)
    # Journal descriptions are optional; display them only when the exact name matches.
    for fn in ('items.txt','crops.txt','products.txt'):
        try: txt=(root/'data'/'journal'/fn).read_text(encoding='utf-8-sig')
        except (OSError,UnicodeError): continue
        parts=re.split(r'^\[([^\]\n]+)\]\s*$',txt,flags=re.M)
        for i in range(1,len(parts)-1,2): notes[key(parts[i])]=parts[i+1].strip()
    for cat in CATEGORIES:
        if cat!='Magazines': items[cat].sort(key=lambda x:x[0].casefold())
    return items,articles,pages,issues,notes,warnings


def sales_metadata(root, catalog):
    defs=definitions(Path(root))
    gifts={}
    for table in ('gift_items','collar_types'):
        for name,info in defs.get(table,{}).items():
            if isinstance(info,dict): gifts[key(name)]=info.get('cost')
    if defs.get('personal_massager'): gifts[key('Personal Massager')]=defs['personal_massager'].get('cost')
    prices={key(n):v for n,v in defs.get('resource_prices',{}).items()}
    result={}
    for cat,entries in catalog.items():
        for name,_ in entries:
            k=key(name)
            kind='magazine' if cat=='Magazines' else 'gift' if k in gifts else 'produce'
            price=100 if kind=='magazine' else gifts.get(k) if kind=='gift' else prices.get(k)
            result[name]=(kind,price if isinstance(price,(int,float)) and price>=0 else None)
    return result
