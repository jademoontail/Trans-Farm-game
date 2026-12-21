"""Repair resource schema and native resource cards from installed game definitions."""
import ast
import math
from pathlib import Path
from functools import lru_cache
import tkinter as tk

ROOT=Path(__file__).resolve().parents[1]
MAN='Man Milk'
MAN_ICON='Items/product_man_milk.png'
SPECIAL_CROPS={'Meat':'vegetable_lamb_unlocked','Bimberries':'bimberry_unlocked','Mutatoes':'mutato_unlocked'}
CHEESES={'Cheese','Goat Cheese','Sheep Cheese','Draconic Cheese','Demonic Cheese','Human Milk Cheese','Alien Cheese','Fowl Cheese','Canine Cheese','Drone Nutritional Block'}

def number(v):
    if isinstance(v,bool):return None
    try:
        n=float(v)
        return n if math.isfinite(n) and n>=0 else None
    except (ValueError,TypeError,OverflowError):return None

def positive(v):return (number(v) or 0)>0

def dictionary(v):return v if isinstance(v,dict) else {}

@lru_cache(maxsize=2)
def schema(root=ROOT):
    """Use the local game's own definitions, not stale prices from an update."""
    from .game_catalog import definitions
    d=definitions(Path(root)); icons={}; labels={}
    try:
        tree=ast.parse((Path(root)/'trans_farm.py').read_text(encoding='utf-8-sig'))
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='TransFarmGame')
        for m in cls.body:
            if not isinstance(m,ast.FunctionDef):continue
            if m.name=='stat_box':
                for n in ast.walk(m):
                    if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='icon_files' for t in n.targets):
                        icons.update(ast.literal_eval(n.value))
            if m.name=='build_header':
                for n in ast.walk(m):
                    if not isinstance(n,ast.Assign) or not isinstance(n.value,ast.Call):continue
                    c=n.value
                    if not isinstance(c.func,ast.Attribute) or c.func.attr!='stat_box' or len(c.args)<2 or not isinstance(c.args[1],ast.Constant):continue
                    for t in n.targets:
                        if isinstance(t,ast.Attribute):labels[c.args[1].value]=(t.attr,None)
                        elif isinstance(t,ast.Subscript) and isinstance(t.value,ast.Attribute) and isinstance(t.slice,ast.Constant):labels[c.args[1].value]=(t.value.attr,t.slice.value)
    except (OSError,ValueError,TypeError,SyntaxError,StopIteration):pass
    icons.setdefault(MAN,MAN_ICON);labels.setdefault(MAN,('man_milk_label',None))
    resources=dict(d.get('resources',{}));resources.setdefault(MAN,0)
    return resources,d.get('resource_prices',{}),icons,labels,d.get('product_icon_files',{})

def man_evidence(data):
    return bool(data.get('man_milk_unlocked')) or any(positive(data.get(k)) for k in ('man_milker_level','demon_touch_level','reading_material_level')) or positive(dictionary(data.get('resources')).get(MAN)) or MAN in (data.get('researched_jobs') or [])

def prepare_save(g,data):
    """Restore keys before native loading, so saved amounts are not skipped."""
    if not hasattr(g,'resources') or not isinstance(data,dict):return data
    defaults,_,_,_,_=schema();raw=dictionary(data.get('resources'));stores=dictionary(data.get('resource_stores'))
    clean=dict(data);clean['resources']=dict(raw);clean['resource_stores']=dict(stores)
    known=set(defaults)|set(g.resources)
    for n in known:
        g.resources.setdefault(n,0)
        g.resource_stores.setdefault(n,0)
        clean['resources'][n]=number(raw.get(n)) or 0
        clean['resource_stores'][n]=int(number(stores.get(n)) or 0)
    # Native legacy loading does not reset all absent level fields. Do not
    # let a previous farm's levels become evidence for this save.
    for k in ('man_milker_level','reading_material_level','demon_touch_level'):
        clean[k]=int(number(clean.get(k)) or 0)
    clean['man_milk_unlocked']=man_evidence(clean)
    # Remove stale dynamic sell button when loading a different, locked farm.
    if not clean['man_milk_unlocked']:
        b=getattr(g,'sell_resource_buttons',{}).pop(MAN,None)
        if b is not None and exists(b):b.destroy()
        g.resource_prices.pop(MAN,None)
    else:g.resource_prices.setdefault(MAN,10)
    return clean

def exists(w):
    try:return w is not None and bool(w.winfo_exists())
    except tk.TclError:return False

def entitled(g,n):
    """Respect the installed game's actual research/harvest gates."""
    if n==MAN:return bool(getattr(g,'man_milk_unlocked',False))
    if n=='Honey':return bool(getattr(g,'honey_production_unlocked',False))
    if n in CHEESES:return g.is_cheese_unlocked(n)
    if n.endswith(' Milk') or n=='Drone Nutritional Fluid':return g.is_milk_resource_unlocked(n)
    jobs={j for j,v in getattr(g,'job_definitions',{}).items() if isinstance(v,dict) and v.get('product')==n}
    if jobs:return bool(jobs & set(getattr(g,'researched_jobs',())))
    for crop,v in getattr(g,'crop_definitions',{}).items():
        if isinstance(v,dict) and v.get('harvest_name')==n:
            return positive(g.resources.get(n)) or positive(getattr(g,'harvested_crops',{}).get(crop))
    return n in {'TF Serum','Credits','Eggs','Wool','Scales','Feathers','Labor'} or positive(g.resources.get(n))

def restore_fields(g,report):
    defaults,prices,icons,labels,products=schema()
    snapshot=getattr(g,'_resource_repair_saved',{})
    for n in set(defaults)|set(g.resources):
        if n not in g.resources or number(g.resources[n]) is None:
            g.resources[n]=number(dictionary(snapshot.get('resources')).get(n)) or 0;report.append(f'Restored storage record: {n}')
        if n not in g.resource_stores or number(g.resource_stores[n]) is None:
            g.resource_stores[n]=int(number(dictionary(snapshot.get('resource_stores')).get(n)) or 0);report.append(f'Restored reserve record: {n}')
    evidence={'resources':g.resources,'man_milk_unlocked':getattr(g,'man_milk_unlocked',False),'researched_jobs':getattr(g,'researched_jobs',())}
    for k in ('man_milker_level','reading_material_level','demon_touch_level'):evidence[k]=getattr(g,k,0)
    if man_evidence(evidence) and not getattr(g,'man_milk_unlocked',False):
        g.man_milk_unlocked=True;report.append('Restored Man Milk unlock from owned stock or dependent research')
    for n,p in prices.items():
        if n in g.resources and n not in g.resource_prices:
            g.resource_prices[n]=p;report.append(f'Restored sale price: {n}')
    if getattr(g,'man_milk_unlocked',False) and MAN not in g.resource_prices:
        g.resource_prices[MAN]=10;report.append('Restored Man Milk sale price')
    return icons,labels,products

def repair(g,refresh=True):
    if not hasattr(g,'resources') or not hasattr(g,'resource_stores'):return []
    report=[];icons,labels,products=restore_fields(g,report)
    if not hasattr(g,'stat_frames') or not hasattr(g,'header_resource_grid'):return report
    # Rebuild only missing resource cards using native stat_box, retaining all
    # existing widgets and their layout. Do not manufacture new header categories.
    for n in icons:
        if n not in g.resources and n not in ('TF Serum','Credits'):continue
        wanted=entitled(g,n)
        frame=g.stat_frames.get(n);icon=getattr(g,'top_bar_icon_labels',{}).get(n)
        if wanted and (not exists(frame) or not exists(icon)) and n in labels:
            if exists(frame):frame.destroy()
            label=g.stat_box(g.header_resource_grid,n,len(g.header_resource_order))
            attr,key=labels[n]
            if key is None:setattr(g,attr,label)
            else:getattr(g,attr)[key]=label
            report.append(f'Rebuilt resource card: {n}')
        if not exists(g.stat_frames.get(n)):continue
        if n not in g.header_resource_order:
            g.header_resource_order.append(n);report.append(f'Restored resource order: {n}')
        if wanted and n in g.header_hidden_resources:
            g.header_hidden_resources.discard(n);report.append(f'Revealed resource: {n}')
        elif n==MAN and not wanted:
            g.header_hidden_resources.add(n)
        elif not wanted and positive(g.resources.get(n)):
            report.append(f'{n}: stock exists but its required research is not unlocked; stock preserved.')
        if wanted and hasattr(g,'top_bar_icon_files'):
            expected=icons[n]
            if g.top_bar_icon_files.get(n)!=expected:
                g.top_bar_icon_files[n]=expected;report.append(f'Restored icon mapping: {n}')
    g.header_resource_order=list(dict.fromkeys(g.header_resource_order))
    if getattr(g,'man_milk_unlocked',False):
        b=g.sell_resource_buttons.get(MAN)
        if b is not None and not exists(b):g.sell_resource_buttons.pop(MAN,None);b=None
        g.unlock_man_milk_ui()
        if b is None:report.append('Restored Man Milk Sell entry')
    # Restore missing native Sell entries for eligible known products, including
    # resources with existing stock. No credit or inventory amounts are changed.
    for n in g.resource_prices:
        if n not in g.resources or not entitled(g,n):continue
        b=g.sell_resource_buttons.get(n)
        if not exists(b):
            filename=products.get(n,icons.get(n,'Items/item_bonus.png'))
            g.product_icon_files[n]=filename
            icon=g.load_photo(filename,subsample=2);g.product_icons[n]=icon
            b=tk.Button(g.sell_content,image=icon,compound='left',text=f'Sell All {n}',command=lambda r=n:g.sell_resource(r),bg=g.colors['cream'],fg=g.colors['dark_text'],font=('Arial',9,'bold'),padx=8,pady=8,anchor='w',justify='left',wraplength=205)
            b.image=icon;g.sell_resource_buttons[n]=b;report.append(f'Restored Sell entry: {n}')
        if not b.winfo_manager():b.pack(fill='x',padx=12,pady=5);report.append(f'Revealed Sell entry: {n}')
    # The game owns its production rules. Run its normal refreshes rather than
    # simulating purchase methods (which would charge credits again).
    if refresh:
        g.sync_lactation_production();g.refresh_lactation_resource_ui();g.refresh_job_unlock_ui();g.refresh_cheese_unlock_ui()
        # Re-load icons even when widget exists but image handle was lost.
        for n in icons:
            if not entitled(g,n):continue
            w=getattr(g,'top_bar_icon_labels',{}).get(n)
            if exists(w):
                filename=icons[n];g.top_bar_icon_files[n]=filename
                # Drop only this resource's cached images, allowing real art to
                # replace a placeholder after files are restored.
                for k in list(getattr(g,'image_cache',{})):
                    if isinstance(k,tuple) and k and k[0]==filename:del g.image_cache[k]
                photo=g.load_photo(filename,target_size=g.get_resource_header_tile_metrics()[2]);w.configure(image=photo);w.image=photo;g.top_bar_icons[n]=photo
            b=getattr(g,'sell_resource_buttons',{}).get(n)
            if exists(b):
                filename=g.product_icon_files.get(n,products.get(n,icons[n]));photo=g.load_photo(filename,subsample=2);b.configure(image=photo);b.image=photo;g.product_icons[n]=photo
        g._resource_header_layout_signature=None;g.reflow_resource_header();g.update_ui()
    report.extend(f'Artwork unavailable: {n} (temporary labeled icon)' for n in sorted(getattr(g,'_resource_icon_fallbacks',set())))
    return report

def install_icons(cls):
    if not hasattr(cls,'load_photo'):return
    original=cls.load_photo
    def load_photo(g,filename,subsample=1,target_size=None):
        try:
            photo=original(g,filename,subsample=subsample,target_size=target_size)
            getattr(g,'_resource_icon_fallbacks',set()).discard(filename);return photo
        except (OSError,ValueError,tk.TclError):
            _,_,icons,_,products=schema()
            names={**icons,**products};allowed={v:k for k,v in names.items() if isinstance(v,str)}
            if filename not in allowed:raise
            from PIL import Image,ImageTk,ImageDraw
            size=max(1,int(target_size or round(320/max(1,subsample))))
            path=Path(filename.replace('\\','/'))
            # Use an intact backup or same-named alternate-format original,
            # without overwriting the player's files.
            assets=ROOT/'assets';candidates=[(assets/path).with_suffix(ext) for ext in ('.webp','.jpg','.jpeg','.png')]
            candidates+=sorted((ROOT/'UpdateBackups').glob('*/originals/assets/'+path.as_posix()),reverse=True)
            for candidate in candidates:
                try:
                    with Image.open(candidate) as source:
                        from PIL import ImageOps
                        im=ImageOps.pad(source.convert('RGBA'),(size,size),color=(0,0,0,0))
                    getattr(g,'_resource_icon_fallbacks',set()).discard(filename)
                    return ImageTk.PhotoImage(im,master=g.root)
                except (OSError,ValueError):continue
            im=Image.new('RGBA',(size,size),'#36494b');d=ImageDraw.Draw(im)
            letters=''.join(w[0] for w in allowed[filename].split())[:3]
            d.text((size/2,size/2),letters,fill='white',anchor='mm')
            if not hasattr(g,'_resource_icon_fallbacks'):g._resource_icon_fallbacks=set()
            g._resource_icon_fallbacks.add(filename)
            return ImageTk.PhotoImage(im,master=g.root)
    cls.load_photo=load_photo
