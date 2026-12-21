"""Trans-Farm Gift Shop interface, using the live farm inventory and daily ledger."""
from pathlib import Path
from dataclasses import dataclass, replace
from collections import OrderedDict
import re
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, font as tkfont
from PIL import Image, ImageTk, ImageDraw
if __package__:
    from .game_catalog import scan, key, sales_metadata
    from .shop_economy import Economy
else:
    from game_catalog import scan, key, sales_metadata
    from shop_economy import Economy

ROOT = Path(__file__).resolve().parent
ART = ROOT.parent / 'assets' / 'VisitorCenter' / 'GiftShop'

W, H = 1408, 1056
RESAMPLE = Image.Resampling.LANCZOS
CATEGORIES = ('Magazines', 'Clothing', 'Toys', 'Farm Produce')
ITEMS = {category: [] for category in CATEGORIES}
ARTICLES, PAGES, ISSUES, NOTES = {}, {}, {}, {}
CAT_OF = {name: cat for cat, items in ITEMS.items() for name, _ in items}
FILE_OF = {name: filename for items in ITEMS.values() for name, filename in items}

@dataclass(frozen=True)
class Slot:
    id: str
    category: str
    box: tuple  # x1,y1,x2,y2 in the original scene coordinate system
    anchor: tuple
    size: tuple
    mode: str = 'bottom'
    rim: int | None = None


MAGAZINE_LAYERS=('Back','Middle Back','Middle Front','Front')

def make_slots():
    slots = []
    # Each display has its own 83px bay. Covers fit inside the bay even
    # with all four offset layers; the group is centered dynamically.
    for row, floor in enumerate((375, 495, 618)):
        for col in range(3):
            x = 87 + col * 83
            prefix = f'M{row+1}-{col+1}'
            for layer, suffix in enumerate(MAGAZINE_LAYERS):
                left = x + layer*8
                right = x+83 if layer==3 else left+8
                slots.append(Slot(prefix+' '+suffix, 'Magazines',
                                  (left,floor-94,right,floor+10),
                                  (x+41.5,floor+2), (60,90)))
    # Four garments on each rail. Slight sprite overlap lets us retain
    # larger garments while using the extra hanging positions.
    for row, rail in enumerate((313,480)):
        for col in range(4):
            x = 377 + col*46
            slots.append(Slot(f'C{row+1}-{col+1}', 'Clothing',
                              (x,rail-15,x+46,rail+146),
                              (x+23,rail-8), (66,140), 'top'))
    for row, floor in enumerate((375,495,618)):
        for col in range(3):
            x=605+col*60
            slots.append(Slot(f'T{row+1}-{col+1}', 'Toys', (x,floor-88,x+60,floor+10), (x+30,floor), (56,83)))
    # Five individual produce positions. Clip sprites at the front lip of the
    # baskets, revealing the original wicker in front of them; don't paint over it.
    for row, rim in enumerate((355,477,598)):
        for col in range(5):
            x=839+col*35
            slots.append(Slot(f'P{row+1}-{col+1}', 'Farm Produce', (x,rim-61,x+35,rim+29), (x+17,rim+16), (39,60), 'bottom',rim))
    return slots

SLOTS=make_slots()
BY_ID={s.id:s for s in SLOTS}
# Fill each stack from rear to front before progressing to the next display.
MAGAZINE_ORDER=tuple(s for s in SLOTS if s.category=='Magazines')
MAGAZINE_RACK=(69,125,356,676)

def magazine_issue(name):
    """Publication and issue, using the displayed title (not upload suffixes)."""
    if name in ISSUES: return ISSUES[name]
    match = re.fullmatch(r'(.+) — Issue (\d+)', name)
    return (match.group(1), int(match.group(2))) if match else (name, 1)

MAGAZINE_STACKS = tuple(tuple(s for s in MAGAZINE_ORDER if s.id.split(' ',1)[0]==f'M{r}-{c}')
                        for r in range(1,4) for c in range(1,4))
STACK_OF = {s.id: stack for stack in MAGAZINE_STACKS for s in stack}

def publication(name):
    return str(magazine_issue(name)[0]).strip().casefold()

def stack_valid(names):
    if len(names)<=2: return True
    return len({publication(n) for n in names})==1 and len({magazine_issue(n)[1] for n in names})==len(names)

def stack_names(stock,stack):
    return [stock[s.id] for s in stack if s.id in stock]

def stack_box(stack):
    return (stack[0].box[0],stack[0].box[1],stack[-1].box[2],stack[-1].box[3])

class ShelfModel:
    def __init__(self):
        self.stock={}
        self.economy=Economy()
    def proposed(self,name,dest,source=None):
        if name not in CAT_OF or dest not in BY_ID or CAT_OF[name] != BY_ID[dest].category:
            return None
        trial=self.stock.copy()
        if source is not None:
            if trial.get(source)!=name: return None
            if source==dest: return trial
            previous=trial.pop(dest,None)
            trial.pop(source)
            if previous: trial[source]=previous
        elif dest in trial and CAT_OF[name]=='Magazines':
            if dest in self.economy.visible(self.stock) or name in trial.values(): return None
        trial[dest]=name
        if CAT_OF[name]=='Magazines':
            for stack in MAGAZINE_STACKS:
                if not stack_valid(stack_names(trial,stack)): return None
        if not self.economy.can_assign(name,trial,self.stock): return None
        return trial
    def put(self,name,dest,source=None):
        trial=self.proposed(name,dest,source)
        if trial is None: return False
        self.stock=trial
        if CAT_OF[name]=='Magazines':
            self.prioritize_stack(dest)
            if source in STACK_OF: self.prioritize_stack(source)
        return True
    def prioritize_stack(self,slot_id):
        stack=STACK_OF[slot_id]
        names=stack_names(self.stock,stack)
        groups={}
        for i,name in enumerate(names): groups.setdefault(publication(name),[]).append(i)
        for indices in groups.values():
            ordered=sorted((names[i] for i in indices),key=lambda name:magazine_issue(name)[1],reverse=True)
            for i,name in zip(indices,ordered): names[i]=name
        for s in stack: self.stock.pop(s.id,None)
        self.stock.update((s.id,name) for s,name in zip(stack,names))
    def next_magazine(self,name):
        # Prefer a compatible existing stack of this publication, otherwise
        # fill the earliest compatible position. Never overfill a mixed stack.
        candidates=[]
        for stack in MAGAZINE_STACKS:
            names=stack_names(self.stock,stack)
            free=next((s for s in stack if s.id not in self.stock),None)
            if free and stack_valid(names+[name]):
                match=bool(names) and all(publication(n)==publication(name) for n in names)
                candidates.append((not match,free))
        return min(candidates,key=lambda pair:pair[0])[1] if candidates else None
    def sort_magazines(self):
        """Repair only this rack from existing assignments; never add new stock.

        Group matching issues before pairing singletons. Rebuild all stack
        layers in one transaction so an invalid old stack cannot block repair.
        The first/oldest issue is rendered in front (last occupied layer).
        """
        rank={name:i for i,(name,_) in enumerate(ITEMS['Magazines'])}
        def order(name):
            return (rank.get(name,len(rank)),publication(name),magazine_issue(name)[1],name.casefold())
        names=[]; seen=set(); removed=[]
        for slot in MAGAZINE_ORDER:
            if slot.id not in self.stock: continue
            name=self.stock[slot.id]
            if CAT_OF.get(name)!='Magazines' or name in seen:
                removed.append(name); continue
            seen.add(name); names.append(name)
        groups={}
        for name in sorted(names,key=order): groups.setdefault(publication(name),[]).append(name)
        batches=[]; singles=[]
        for group in groups.values():
            pending=sorted(group,key=lambda n:(magazine_issue(n)[1],order(n)))
            while pending:
                batch=[]; issue_numbers=set()
                for name in pending[:]:
                    issue=magazine_issue(name)[1]
                    if issue not in issue_numbers:
                        batch.append(name); issue_numbers.add(issue); pending.remove(name)
                    if len(batch)==4: break
                if len(batch)==1: singles.extend(batch)
                else: batches.append(batch)
        singles.sort(key=order)
        batches.extend(singles[i:i+2] for i in range(0,len(singles),2))
        batches.sort(key=lambda batch:min(order(n) for n in batch))
        # An impossible corrupted rack can contain more publications than the
        # real rack can hold. Return overflow to the library, not destroy it.
        overflow=[n for batch in batches[len(MAGAZINE_STACKS):] for n in batch]
        trial={sid:name for sid,name in self.stock.items() if sid not in STACK_OF}
        for stack,batch in zip(MAGAZINE_STACKS,batches):
            assert stack_valid(batch)
            # Batch is oldest-first or library order; write back-to-front.
            trial.update((slot.id,name) for slot,name in zip(stack,reversed(batch)))
        self.stock=trial
        return {'placed':len(names)-len(overflow),'duplicates_or_invalid':removed,'overflow':overflow}

    def remove(self,source):
        self.stock.pop(source,None)
        if source in STACK_OF: self.prioritize_stack(source)

    def display_slot(self,slot):
        if slot.id not in STACK_OF: return slot
        stack=STACK_OF[slot.id]
        occupied=[s for s in stack if s.id in self.stock]
        if slot not in occupied: return slot
        rank=occupied.index(slot); count=len(occupied)
        # Larger covers with adaptive spacing: keep rear strips visible
        # while staying inside the 83px bay.
        dx={1:0,2:16,3:10,4:7}[count]
        x=stack[0].anchor[0]+(rank-(count-1)/2)*dx
        y=stack[0].anchor[1]-(count-1-rank)*2
        return replace(slot,anchor=(x,y))

class Art:
    def __init__(self):
        self.background=Image.open(ART/'gift_shop_empty.png').convert('RGBA').resize((W,H),RESAMPLE)
        self.items={}
        self.cache={}
    def load(self,name):
        if name not in self.items:
            filename=FILE_OF[name]
            try:
                if not filename: raise FileNotFoundError(name)
                with Image.open(ART/filename) as source: im=source.convert('RGBA')
                bbox=im.getchannel('A').getbbox()
                if bbox: im=im.crop(bbox)
                im.thumbnail((1200,1600),RESAMPLE)
            except (OSError,ValueError):
                im=Image.new('RGBA',(160,120),'#565b55'); d=ImageDraw.Draw(im)
                d.rectangle((3,3,156,116),outline='#d4c8a8',width=3)
                d.text((12,40),'NO ARTWORK',fill='white')
            self.items[name]=im
        return self.items[name]
    def reset(self):
        self.items.clear(); self.cache.clear()
    def fit(self,name,size):
        k=(name,size)
        if k not in self.cache:
            im=self.load(name).copy(); im.thumbnail(size,RESAMPLE); self.cache[k]=im
        return self.cache[k]
    def sprite(self,name,slot):
        im=self.fit(name,slot.size)
        x=round(slot.anchor[0]-im.width/2)
        y=slot.anchor[1] if slot.mode=='top' else slot.anchor[1]-im.height
        if slot.rim is not None:
            # Crop away the part behind the basket lip without distorting the sprite.
            visible=max(0,min(im.height,slot.rim-y))
            im=im.crop((0,0,im.width,visible))
        return im,x,y
    def compose(self,model):
        out=self.background.copy()
        visible=model.economy.visible(model.stock)
        for s in SLOTS:
            name=model.stock.get(s.id)
            if name:
                im,x,y=self.sprite(name,model.display_slot(s))
                if s.id not in visible:
                    im=im.copy()
                    im.putalpha(im.getchannel('A').point(lambda a: round(a*.30)))
                if im.height: out.alpha_composite(im,(x,y))
        return out

class GiftShop:
    def __init__(self,root,game_model):
        self.embedded=True; self.game_model=game_model
        self.root=root; self.art=Art(); self.model=game_model
        embedded=True
        self.drag=None; self.selected=None; self.ghost=None; self.preview=None
        self.scale=1; self.ox=0; self.oy=0; self.render_job=None
        self.palette_refs=[]; self.palette_items={}; self.scene_ref=None
        self.inventory_open=not bool(game_model); self.browse_press=None; self._scene_key=None; self._scene_image=None
        self._tile_cache=OrderedDict(); self._tile_rows=[]; self._tile_job=None
        self.sales_refresh_job=None
        self._warm_job=None
        self._loading_scene=False
        self._drawer_job=None; self._drawer_height=0; self._palette_width=None
        self._drawer_moving=False; self._drawer_panel_height=0; self._scene_height=0
        self._composite_key=None; self._composite=None; self._scene_photos=OrderedDict()
        style=ttk.Style(root)
        # Namespace the shop styles so the main game's theme is never changed.
        bg='#14282a' if game_model else '#252d28'
        style.configure('GiftShop.TFrame',background=bg)
        style.configure('GiftShop.TLabel',background=bg,foreground='#fff3d6')
        style.configure('GiftShop.TButton',padding=3)
        style.configure('GiftShop.TCheckbutton',background=bg,foreground='#fff3d6')
        self.top=top=ttk.Frame(root,style="GiftShop.TFrame",padding=4); top.pack(fill='x')
        ttk.Label(top,style="GiftShop.TLabel",text='Gift Shop',font=('Segoe UI',11 if embedded else 15,'bold')).pack(side='left')
        controls=top
        self.inventory_button=ttk.Button(controls,style="GiftShop.TButton",text='Inventory' if game_model else 'Close inventory',command=self.toggle_inventory); self.inventory_button.pack(side='right',padx=3)
        self.clear_button=ttk.Button(controls,style="GiftShop.TButton",text='Empty shelves',command=self.clear); self.clear_button.pack(side='right',padx=3)
        salesbar=ttk.Frame(root,style="GiftShop.TFrame",padding=(8,0,8,4)); salesbar.pack(fill='x')
        ttk.Button(salesbar,style="GiftShop.TButton",text='Sales report',command=self.sales_report).pack(side='left')
        self.sales_total=tk.StringVar(value='Day 1 | 0 visitors | 0 sold | 0 cr today')
        if embedded:
            ttk.Label(salesbar,style='GiftShop.TLabel',textvariable=self.sales_total).pack(side='left',padx=8,fill='x',expand=True)
        else:
            ttk.Label(salesbar,style='GiftShop.TLabel',textvariable=self.sales_total).pack(side='right')
        content=self.content=ttk.Frame(root,style="GiftShop.TFrame",padding=(8,0,8,0)); content.pack(fill='both',expand=True)
        side=self.side=ttk.Frame(content,style="GiftShop.TFrame",width=205 if embedded else 245,height=1)
        if game_model: pass  # Live inventory starts collapsed.
        else: side.pack(side='right',fill='y',padx=(8,0))
        side.pack_propagate(False)
        filters=ttk.Frame(side,style='GiftShop.TFrame'); filters.pack(fill='x') if game_model else None
        if game_model:
            actions=ttk.Frame(side,style='GiftShop.TFrame'); actions.pack(fill='x')
            ttk.Button(actions,style='GiftShop.TButton',text='Auto Stock',command=self.auto_stock).pack(side='left',padx=(0,5))
            self.markup_button=ttk.Button(actions,style='GiftShop.TButton',text='Visitor Center Markup',command=self.markup_dialog); self.markup_button.pack(side='left')
            ttk.Label(actions,style='GiftShop.TLabel',text='Available stock only • Prices shown are Gift Shop prices').pack(side='left',padx=8)
        self.category=tk.StringVar(value='All items')
        selector=ttk.Combobox(filters if game_model else side,textvariable=self.category,values=('All items',)+CATEGORIES,state='readonly',width=15); selector.pack(side='left' if game_model else 'top',fill='x'); selector.bind('<<ComboboxSelected>>',lambda e:self.draw_palette())
        self.search=tk.StringVar(); entry=ttk.Entry(filters if game_model else side,textvariable=self.search,width=18); entry.pack(side='left' if game_model else 'top',fill='x',padx=4 if game_model else 0,pady=(5,0) if not game_model else 0); self.search.trace_add('write',lambda *_: self.draw_palette())
        self.count=ttk.Label(filters if game_model else side,style="GiftShop.TLabel",text='',wraplength=400 if game_model else 240); self.count.pack(side='left' if game_model else 'top',fill='x',pady=2 if game_model else 5)
        area=ttk.Frame(side,style="GiftShop.TFrame"); area.pack(fill='both',expand=True)
        self.palette=tk.Canvas(area,bg='#1d241f',highlightthickness=0,width=205)
        bar=ttk.Scrollbar(area,orient='vertical',command=self.palette.yview); bar.pack(side='right',fill='y'); self.palette.pack(side='left',fill='both',expand=True); self.palette.configure(yscrollcommand=(lambda first,last:(bar.set(first,last),self.queue_palette_tiles())) if game_model else bar.set)
        self.palette.bind('<Configure>',self._drawer_palette_resize)
        self.palette.bind('<ButtonPress-1>',self.palette_press)
        self.palette.bind('<MouseWheel>',lambda e:self.palette.yview_scroll(-int(e.delta/120) if abs(e.delta)>=120 else (-1 if e.delta>0 else 1),'units'))
        self.palette.bind('<Button-4>',lambda e:self.palette.yview_scroll(-1,'units')); self.palette.bind('<Button-5>',lambda e:self.palette.yview_scroll(1,'units'))
        self.canvas=tk.Canvas(content,bg='#14282a' if game_model else '#141916',highlightthickness=0); self.canvas.pack(side='top' if game_model else 'left',fill='both',expand=True)
        self.content.bind('<Configure>',self._drawer_content_resize)
        self.canvas.bind('<Configure>',self.resize); self.canvas.bind('<ButtonPress-1>',self.scene_press); self.canvas.bind('<Button-3>',self.scene_remove)
        self.canvas.bind('<Motion>',self.hover)
        # Tk's implicit mouse grab delivers drag/release to the original canvas.
        for widget in (self.canvas,self.palette):
            widget.bind('<B1-Motion>',self.motion,add='+')
            widget.bind('<ButtonRelease-1>',self.release,add='+')
            widget.bind('<Escape>',lambda e:self.cancel(),add='+')
        self.root.bind('<Destroy>',self.on_destroy,add='+')
        self.status=tk.StringVar(value='Click and drag a free item onto its rack. Clicking alone never places stock.')
        ttk.Label(root,style="GiftShop.TLabel",textvariable=self.status,anchor='w',padding=8).pack(fill='x')
        self.draw_palette(); self.update_count(); self.resize()
        if game_model:
            self.clear_button.config(state='disabled')
            self.canvas.config(cursor='hand2')
            self.status.set('Browsing mode — click a displayed item to view its artwork or article. Open inventory to edit stock.')
    def sync_game(self, force=False):
        if not self.game_model: return
        e=self.model.economy; e.sync()
        signature=(tuple(sorted(self.model.stock.items())),tuple(sorted(e.visible(self.model.stock).items())))
        values=(tuple(sorted(e.owned.items())),tuple(sorted(e.reserve.items())),tuple(sorted(e.price.items())),e.day,e.revenue,e.visitors,tuple(sorted(e.sold.items())))
        if force or values!=getattr(self,'_live_values',None):
            self._live_values=values; self.update_count(); self.draw_register(); self.update_palette_stock()
        eligible=frozenset(e.available_names())
        if self.inventory_open and not self.drag and (force or eligible!=getattr(self,'_palette_eligible',None)):
            self.draw_palette()
        if force or signature!=getattr(self,'_live_signature',None):
            self._live_signature=signature
            if self.sales_refresh_job is None:
                self.sales_refresh_job=self.root.after(60,self.refresh_sales_scene)
    def toggle_inventory(self):
        # Overlay-only transition: do not redraw or resize the scene on toggle.
        if self.game_model:
            if self.ghost: self.ghost.destroy(); self.ghost=None
            self.drag=self.selected=self.browse_press=None
            self.canvas.delete('guide'); self.canvas.delete('target')
        else:
            self.cancel()
        self.browse_press=None
        self.inventory_open=not self.inventory_open
        if self.game_model:
            self.model.economy.sync()
            self._drawer_moving=True
            if self.inventory_open:
                self._drawer_panel_height=self._inventory_drawer_target()
                self._place_inventory()
            if self._drawer_job is None: self._animate_inventory_drawer()
        elif self.inventory_open:
            self.side.pack(side='right',fill='y',padx=(8,0),before=self.canvas)
        else:
            self.side.pack_forget()
        self.inventory_button.config(text='Close inventory' if self.inventory_open else ('Inventory' if self.game_model else 'Open inventory'))
        self.clear_button.config(state='normal' if self.inventory_open else 'disabled')
        self.status.set('Stocking mode — drag items to arrange shelves.' if self.inventory_open else 'Browsing mode — click a displayed item to view its artwork or article. Open inventory to edit stock.')
        self.canvas.config(cursor='' if self.inventory_open else 'hand2')
        if not self.game_model: self.resize()
    def _inventory_drawer_target(self):
        if not self.inventory_open: return 0
        # Same full-size transform as render(). Leave the lowest shelf and
        # its hit region visible; use the counter and bottom letterbox only.
        cw=max(1,self.canvas.winfo_width()); ch=max(1,self.canvas.winfo_height())
        scale=min(cw/W,ch/H)
        h=max(1,round(H*scale)); oy=(ch-h)/2
        shelf_bottom=max(MAGAZINE_RACK[3],max(slot.box[3] for slot in SLOTS))+10
        clearance=max(0,int(ch-(oy+shelf_bottom*scale)))
        return min(230,clearance)
    def _place_inventory(self):
        # Position the sibling drawer relative to the canvas without managing
        # its size. Tk clips it at the bottom of the content frame.
        self.side.place(in_=self.canvas,relx=0,rely=1,y=-self._drawer_height,
                        relwidth=1,height=max(1,self._drawer_panel_height),anchor='nw')
        self.side.lift()
    def _drawer_content_resize(self,event=None):
        if not self.game_model or self._drawer_moving or not self.inventory_open: return
        target=self._inventory_drawer_target()
        if target!=self._drawer_height:
            self._drawer_height=self._drawer_panel_height=target
            self._place_inventory()
            self.draw_palette()
    def _drawer_palette_resize(self,event):
        if not self.game_model:
            self.draw_palette(); return
        if event.width!=self._palette_width:
            self._palette_width=event.width
            if not self._drawer_moving: self.draw_palette()
        elif not self._drawer_moving:
            self.queue_palette_tiles()
    def _animate_inventory_drawer(self):
        self._drawer_job=None
        target=self._inventory_drawer_target()
        if self.inventory_open: self._drawer_panel_height=target
        delta=target-self._drawer_height
        self._drawer_height+=max(-18,min(18,delta))
        if self._drawer_height or self.inventory_open:
            self._place_inventory()
        else:
            self.side.place_forget()
        # No canvas move, render, composition or image resize on animation ticks.
        if self._drawer_height!=target:
            self._drawer_job=self.root.after(16,self._animate_inventory_drawer)
        else:
            self._drawer_moving=False
            if self.inventory_open:
                self.draw_palette()
    def update_count(self):
        visible=self.model.economy.visible(self.model.stock)
        self.count.config(text='  |  '.join(f'{c.split()[0]} {sum(BY_ID[k].category==c for k in visible)}/{sum(s.category==c for s in SLOTS)}' for c in CATEGORIES))
        e=self.model.economy; self.sales_total.set(f'Day {e.day} | {e.visitors} visitors | {sum(e.sold.values())} sold | {e.revenue:,.2f} cr today')
    def draw_palette(self):
        if self.inventory_open and not self._drawer_moving and self.side.winfo_ismapped(): self.draw_live_palette()
    def draw_live_palette(self):
        eligible=self.model.economy.available_names(); self._palette_eligible=frozenset(eligible)
        scroll=self.palette.yview()[0]
        self.palette.delete('all'); self.palette_refs=[]; self.palette_items={}; self._tile_rows=[]
        width=max(180,self.palette.winfo_width()); cols=max(1,width//155); cell=width/cols; i=0
        for cat in CATEGORIES:
            if self.category.get() not in ('All items',cat):continue
            for name,_ in ITEMS[cat]:
                if name not in eligible:continue
                if not all(term in name.casefold() for term in self.search.get().casefold().split()):continue
                x=(i%cols)*cell; y=(i//cols)*84; tag=f'item{i}';self.palette_items[tag]=name; i+=1
                self.palette.create_rectangle(x+2,y+2,x+cell-2,y+82,fill='#243f40',outline='#476d68',tags=(tag,))
                image_id=self.palette.create_image(x+25,y+32,tags=(tag,)); self._tile_rows.append((y,name,image_id))
                self.palette.create_text(x+50,y+10,text=name,anchor='nw',width=max(50,cell-54),fill='#fff3d6',font=('Arial',9),tags=(tag,))
                self.palette.create_text(x+5,y+72,text=self.model.economy.stock_label(name),anchor='w',fill='#a8c8a4',font=('Arial',8),tags=(tag,'stock_label'))
        if not i:self.palette.create_text(8,12,text='No available merchandise matches this filter.',anchor='nw',fill='#fff3d6',font=('Arial',10))
        self.palette.configure(scrollregion=(0,0,width,max(84,((i+cols-1)//cols)*84)));self.palette.yview_moveto(scroll);self.queue_palette_tiles()
    def queue_palette_tiles(self):
        if not self.game_model or not self.inventory_open or self._drawer_moving or self._tile_job is not None:return
        self._tile_job=self.root.after_idle(self.load_visible_tiles)
    def load_visible_tiles(self):
        self._tile_job=None
        if not self.inventory_open or self._drawer_moving or not self.side.winfo_ismapped():return
        top=self.palette.canvasy(0);bottom=top+self.palette.winfo_height()
        cold=0; more=False
        for y,name,image_id in self._tile_rows:
            if y+84<top or y>bottom:continue
            if name not in self._tile_cache:
                if cold>=2: more=True; continue
                self._tile_cache[name]=ImageTk.PhotoImage(self.art.fit(name,(42,53)),master=self.palette); cold+=1
            self._tile_cache.move_to_end(name)
            self.palette.itemconfigure(image_id,image=self._tile_cache[name])
        while len(self._tile_cache)>max(64,sum(y+84>=top and y<=bottom for y,_,_ in self._tile_rows)):self._tile_cache.popitem(last=False)
        if more: self._tile_job=self.root.after(1,self.load_visible_tiles)
    def resize(self,e=None):
        if self.render_job is not None: self.root.after_cancel(self.render_job)
        self.render_job=self.root.after(60,self.render)
    def render(self):
        if self.render_job is not None:
            self.root.after_cancel(self.render_job); self.render_job=None
        cw=max(1,self.canvas.winfo_width()); ch=max(1,self.canvas.winfo_height())
        if not self.canvas.winfo_ismapped() or min(cw,ch)<=1: return
        self.scale=min(cw/W,ch/H); w=max(1,round(W*self.scale)); h=max(1,round(H*self.scale))
        self.ox=(cw-w)/2; self.oy=(ch-h)/2; self._scene_height=h
        # The drawer geometry follows actual window resizing only, not render ticks.
        if self.game_model and self.inventory_open and not self._drawer_moving:
            target=self._inventory_drawer_target()
            if target!=self._drawer_height:
                self._drawer_height=self._drawer_panel_height=target
                self._place_inventory()
        # Paint the empty shop first, then decode cold merchandise images in
        # separate event-loop turns. Never compose a full-size scene at 1x1.
        pending=[name for name in dict.fromkeys(self.model.stock.values()) if name not in self.art.items]
        if pending:
            self._loading_scene=True
            if self.scene_ref is None:
                self.scene_ref=ImageTk.PhotoImage(self.art.background.resize((w,h),RESAMPLE),master=self.canvas)
                self.canvas.delete('all')
                self.canvas.create_image(self.ox,self.oy,image=self.scene_ref,anchor='nw')
                self.draw_register()
            if self._warm_job is None: self._warm_job=self.root.after(1,self._warm_scene_art)
            return
        self._loading_scene=False
        self.canvas.delete('all')
        stock_key=(tuple(sorted(self.model.stock.items())),tuple(sorted(self.model.economy.visible(self.model.stock).items())))
        if self._composite_key!=stock_key or self._composite is None:
            self._composite=self.art.compose(self.model)
            self._composite_key=stock_key; self._scene_photos.clear()
        signature=(stock_key,w,h)
        if signature not in self._scene_photos:
            self._scene_photos[signature]=ImageTk.PhotoImage(self._composite.resize((w,h),RESAMPLE),master=self.canvas)
        self._scene_photos.move_to_end(signature)
        self.scene_ref=self._scene_photos[signature]; self._scene_key=signature
        while len(self._scene_photos)>4: self._scene_photos.popitem(last=False)
        self.canvas.create_image(self.ox,self.oy,image=self.scene_ref,anchor='nw')
        if self.inventory_open and self.drag is not None:
            guide_slots=[replace(stack[0],box=stack_box(stack)) for stack in MAGAZINE_STACKS]+[s for s in SLOTS if s.category!='Magazines']
            for s in guide_slots:
                x1,y1,x2,y2=self.rect(s)
                active=self.drag is not None and CAT_OF.get(self.drag[0])==s.category
                self.canvas.create_rectangle(x1+1,y1+1,x2-1,y2-1,outline='#f7e4a1' if active else '#c6a372',dash=(3,4),width=1,tags=('guide',))
        self.draw_register()
        self.update_count()
    def _warm_scene_art(self):
        self._warm_job=None
        if not self.canvas.winfo_ismapped():
            self._loading_scene=False; return
        pending=next((n for n in dict.fromkeys(self.model.stock.values()) if n not in self.art.items),None)
        if pending is None:
            self.render(); return
        self.art.load(pending)
        self._warm_job=self.root.after(1,self._warm_scene_art)
    def rect(self,s):
        x1,y1,x2,y2=s.box; return (self.ox+x1*self.scale,self.oy+y1*self.scale,self.ox+x2*self.scale,self.oy+y2*self.scale)
    def scene_xy(self,rx,ry):
        x=rx-self.canvas.winfo_rootx(); y=ry-self.canvas.winfo_rooty()
        if self.game_model and not (0<=x<self.canvas.winfo_width() and 0<=y<self.canvas.winfo_height()-self._drawer_height):
            return (-1e6,-1e6)  # Never accept drops through the inventory panel.
        return ((x-self.ox)/self.scale,(y-self.oy)/self.scale)
    def slot_at(self,rx,ry):
        x,y=self.scene_xy(rx,ry)
        return next((s for s in SLOTS if s.box[0]<=x<s.box[2] and s.box[1]<=y<s.box[3]),None)
    def stocked_slot_at(self,rx,ry):
        x,y=self.scene_xy(rx,ry)
        if self.on_magazine_rack(rx,ry):
            # Hit-test actual visible cover layers, foremost first. This also
            # permits selecting the whole rear cover before a stack is filled.
            for s in reversed(MAGAZINE_ORDER):
                name=self.model.stock.get(s.id)
                if name:
                    im,left,top=self.art.sprite(name,self.model.display_slot(s))
                    if left<=x<left+im.width and top<=y<top+im.height:
                        return s
        return self.slot_at(rx,ry)
    def on_magazine_rack(self,rx,ry):
        x,y=self.scene_xy(rx,ry); x1,y1,x2,y2=MAGAZINE_RACK
        return x1<=x<x2 and y1<=y<y2
    def drop_target(self,name,source,rx,ry):
        if source is None and CAT_OF[name]=='Magazines' and self.on_magazine_rack(rx,ry):
            s=self.stocked_slot_at(rx,ry)
            if s and s.id in self.model.stock and s.id not in self.model.economy.visible(self.model.stock):
                return s  # explicit replacement of an unavailable cover
            return self.model.next_magazine(name)
        if source is not None and CAT_OF[name]=='Magazines' and self.on_magazine_rack(rx,ry):
            s=self.stocked_slot_at(rx,ry)
            if s and s.id in STACK_OF and s.id not in self.model.stock:
                return next((p for p in STACK_OF[s.id] if p.id not in self.model.stock),s)
            return s
        return self.slot_at(rx,ry)
    def palette_press(self,e):
        if self._drawer_job is not None or self._loading_scene: return
        if not self.inventory_open: return
        current=self.palette.find_withtag('current')
        if not current: return
        name=next((self.palette_items[t] for t in self.palette.gettags(current[0]) if t in self.palette_items),None)
        if name: self.begin(name,None,e)
    def scene_press(self,e):
        if self._drawer_job is not None or self._loading_scene: return
        self.canvas.focus_set()
        s=self.stocked_slot_at(e.x_root,e.y_root)
        if not self.inventory_open:
            self.browse_press=(s.id,e.x_root,e.y_root) if s and s.id in self.model.stock else None
            return
        if not s: return
        if s.id in self.model.stock: self.begin(self.model.stock[s.id],s.id,e)
    def begin(self,name,source,e):
        if not self.inventory_open: return
        if hasattr(e, "widget"): e.widget.focus_set()
        if self.game_model:
            self.model.economy.sync()
            if source is None and not self.model.economy.available(name):
                self.draw_palette();return
        self.selected=name; self.drag=(name,source,e.x_root,e.y_root); self.status.set(f'Selected: {name} — {CAT_OF[name]}'); self.draw_palette() if not self.game_model else None; self.render()
    def motion(self,e):
        if not self.drag: return
        name,source,x,y=self.drag
        if abs(e.x_root-x)+abs(e.y_root-y)<5 and self.ghost is None: return
        if self.ghost is None:
            self.ghost=tk.Toplevel(self.root); self.ghost.overrideredirect(True); self.ghost.attributes('-topmost',True)
            try: self.ghost.attributes('-alpha',0.83)
            except tk.TclError: pass
            self.ghost.pic=ImageTk.PhotoImage(self.art.fit(name,(85,85)))
            tk.Label(self.ghost,image=self.ghost.pic,bg='#243027',bd=1).pack()
        self.ghost.geometry(f'+{e.x_root+15}+{e.y_root+15}')
        self.canvas.delete('target')
        s=self.drop_target(name,source,e.x_root,e.y_root)
        if s:
            target=replace(s,box=stack_box(STACK_OF[s.id])) if s.id in STACK_OF else s
            valid=self.model.proposed(name,s.id,source) is not None
            self.canvas.create_rectangle(*self.rect(target),outline='#78f6a0' if valid else '#ff7466',width=3,tags=('target',))
        elif source is None and CAT_OF[name]=='Magazines' and self.on_magazine_rack(e.x_root,e.y_root):
            x1,y1,x2,y2=MAGAZINE_RACK
            self.canvas.create_rectangle(self.ox+x1*self.scale,self.oy+y1*self.scale,
                                         self.ox+x2*self.scale,self.oy+y2*self.scale,
                                         outline='#ff7466',width=3,tags=('target',))
    def release(self,e):
        if not self.inventory_open:
            press=self.browse_press; self.browse_press=None
            if press and abs(e.x_root-press[1])+abs(e.y_root-press[2])<5:
                s=self.stocked_slot_at(e.x_root,e.y_root)
                if s and s.id==press[0]: self.scene_preview(e)
            return
        if not self.drag: return
        name,source,x,y=self.drag; moved=self.ghost is not None or abs(e.x_root-x)+abs(e.y_root-y)>=5
        if self.ghost: self.ghost.destroy(); self.ghost=None
        self.drag=None; self.canvas.delete('target')
        if not moved:
            self.render(); return
        s=self.drop_target(name,source,e.x_root,e.y_root)
        if source is None and CAT_OF[name]=='Magazines' and self.on_magazine_rack(e.x_root,e.y_root) and s is None:
            self.status.set('No compatible magazine position — no stock changed.')
        elif s:
            if self.model.put(name,s.id,source): self.status.set(f'Placed {name}. Older issues of the same title stay in front.' if CAT_OF[name]=='Magazines' else f'Placed {name} in {s.id}.')
            else: self.status.set('Incompatible rack/stack or insufficient available stock — no stock changed.')
        elif source and self.palette.winfo_rootx()<=e.x_root<=self.palette.winfo_rootx()+self.palette.winfo_width() and self.palette.winfo_rooty()<=e.y_root<=self.palette.winfo_rooty()+self.palette.winfo_height():
            self.model.remove(source); self.status.set(f'Removed {name}.')
        else: self.status.set('Drop cancelled — no stock changed.')
        self.render()
    def cancel(self):
        if self.ghost: self.ghost.destroy(); self.ghost=None
        self.drag=None; self.selected=None; self.browse_press=None; self.canvas.delete('target'); self.draw_palette(); self.render()
    def scene_remove(self,e):
        if self._drawer_job is not None or self._loading_scene: return
        if not self.inventory_open: return
        s=self.stocked_slot_at(e.x_root,e.y_root)
        if s and s.id in self.model.stock:
            self.model.remove(s.id); self.status.set(f'Emptied {s.id}.'); self.render()
    def hover(self,e):
        if self.drag or self._loading_scene: return
        s=self.stocked_slot_at(e.x_root,e.y_root)
        if s:
            name=self.model.stock.get(s.id)
            suffix=' (out of stock — awaiting restock)' if name and s.id not in self.model.economy.visible(self.model.stock) else ''
            self.status.set(f'{s.category} / {s.id} — {name or "Empty slot"}{suffix}')
    def scene_preview(self,e):
        if self.inventory_open: return
        s=self.stocked_slot_at(e.x_root,e.y_root)
        if s and s.id in self.model.economy.visible(self.model.stock):
            self.selected=self.model.stock[s.id]
            self.open_preview(s.id)
    def open_preview(self,slot_id=None):
        if self.inventory_open:
            self.status.set('Close inventory before viewing displayed items.'); return
        if not self.selected: self.status.set('Select a merchandise item first.'); return
        # Read only this physical stack, front to back, starting at the clicked cover.
        if slot_id in STACK_OF and slot_id in self.model.stock:
            entries=[(s.id,self.model.stock[s.id]) for s in reversed(STACK_OF[slot_id]) if s.id in self.model.economy.visible(self.model.stock)]
        else:
            entries=[(None,self.selected)]
        if not entries:return
        selected_index=next((i for i,(sid,_) in enumerate(entries) if sid==slot_id),0)
        win=tk.Toplevel(self.root); win.configure(bg='#252d28'); win.geometry('920x740')
        header=ttk.Frame(win,style="GiftShop.TFrame",padding=8); header.pack(fill='x')
        title=ttk.Label(header,style="GiftShop.TLabel",font=('Segoe UI',14,'bold')); title.pack()
        stack_nav=ttk.Frame(header,style="GiftShop.TFrame"); stack_nav.pack(fill='x')
        stack_label=ttk.Label(stack_nav,style="GiftShop.TLabel"); stack_label.pack(side='top')
        previous_issue=ttk.Button(stack_nav,style="GiftShop.TButton",text='Previous magazine',command=lambda:change_issue(-1))
        next_issue=ttk.Button(stack_nav,style="GiftShop.TButton",text='Next magazine',command=lambda:change_issue(1))
        def update_stack_nav():
            previous_issue.pack_forget(); next_issue.pack_forget()
            if len(entries)>1:
                previous_issue.pack(side='left'); next_issue.pack(side='right')
        update_stack_nav()
        sort_note=ttk.Label(header,style="GiftShop.TLabel",text='',wraplength=760)
        if slot_id in STACK_OF:
            ttk.Button(header,style="GiftShop.TButton",text='Sort Magazines',command=lambda:sort_rack()).pack(pady=(4,0))
            sort_note.pack()
        body=ttk.Frame(win,style="GiftShop.TFrame",padding=8); body.pack(fill='both',expand=True)
        left=ttk.Frame(body,style="GiftShop.TFrame"); left.pack(side='left',fill='both',expand=True)
        pic=tk.Label(left,bg='#252d28'); pic.pack(fill='both',expand=True)
        nav=ttk.Frame(left,style="GiftShop.TFrame"); nav.pack(fill='x'); page_label=ttk.Label(nav,style="GiftShop.TLabel",text=''); page_label.pack(side='top')
        prev_page=ttk.Button(nav,style="GiftShop.TButton",text='Previous page',command=lambda:show(-1))
        next_page=ttk.Button(nav,style="GiftShop.TButton",text='Next page',command=lambda:show(1))
        right=ttk.Frame(body,style="GiftShop.TFrame",width=360); right.pack(side='right',fill='both',padx=8); right.pack_propagate(False)
        article_title=ttk.Label(right,style="GiftShop.TLabel",font=('Segoe UI',12,'bold')); article_title.pack(anchor='w')
        text=tk.Text(right,wrap='word',bg='#1d241f',fg='#fff1d8',font=('Segoe UI',11),padx=10,pady=10)
        bar=ttk.Scrollbar(right,command=text.yview); bar.pack(side='right',fill='y'); text.pack(fill='both',expand=True); text.configure(yscrollcommand=bar.set)
        gallery=[]; page_index=0; name=self.selected
        def show(step=0):
            nonlocal page_index
            page_index=(page_index+step)%len(gallery)
            p=gallery[page_index]
            try:
                if p:
                    with Image.open(p) as source: im=source.convert('RGBA')
                    im.thumbnail((440,535),RESAMPLE)
                else: im=self.art.fit(name,(440,535))
                pic.image=ImageTk.PhotoImage(im); pic.config(image=pic.image,text='')
            except (OSError,ValueError): pic.image=None; pic.config(image='',text='Page artwork unavailable')
            page_label.config(text='Cover / item' if p is None else f'{page_index}/{len(gallery)-1} · {p.stem}')
        def change_issue(step):
            nonlocal selected_index,name,gallery,page_index
            selected_index=(selected_index+step)%len(entries)
            name=entries[selected_index][1]
            win.title(name); title.config(text=name)
            stack_label.config(text=f'Magazine {selected_index+1} of {len(entries)} in this stack' if slot_id in STACK_OF else '')
            gallery=[None]+list(PAGES.get(name,[])); page_index=0
            prev_page.pack_forget(); next_page.pack_forget()
            if len(gallery)>1:
                prev_page.pack(side='left'); next_page.pack(side='right')
            is_mag=CAT_OF[name]=='Magazines'
            article_title.config(text='Article' if is_mag else 'Journal')
            article=ARTICLES.get(name)
            if article:
                try: content=article.read_text(encoding='utf-8-sig')
                except (OSError,UnicodeError): content='Article could not be read.'
            else: content=NOTES.get(key(name),'No article file found for this issue.' if is_mag else 'No matching journal entry found.')
            text.config(state='normal'); text.delete('1.0','end'); text.insert('1.0',content); text.yview_moveto(0); text.config(state='disabled')
            show()
        def sort_rack():
            nonlocal entries,selected_index,slot_id
            if self.inventory_open: return
            if self.game_model: self.model.economy.sync()
            result=self.model.sort_magazines()
            self.render()
            note=f"Sorted {result['placed']} magazine(s) by publication and issue."
            if result['duplicates_or_invalid']:
                note+=f" Removed {len(result['duplicates_or_invalid'])} duplicate/invalid display assignment(s)."
            if result['overflow']:
                note+=f" {len(result['overflow'])} issue(s) returned to inventory: rack full."
            self.status.set(note); sort_note.config(text=note)
            # Keep reading the same magazine even if it moved to another bay.
            slot_id=next((s.id for s in MAGAZINE_ORDER if self.model.stock.get(s.id)==name),None)
            visible=self.model.economy.visible(self.model.stock)
            if slot_id is None or slot_id not in visible:
                messagebox.showinfo('Sort Magazines',note,parent=win); win.destroy(); return
            entries=[(s.id,self.model.stock[s.id]) for s in reversed(STACK_OF[slot_id]) if s.id in visible]
            selected_index=next(i for i,(sid,_) in enumerate(entries) if sid==slot_id)
            update_stack_nav(); change_issue(0)
        change_issue(0)
        ttk.Button(win,style="GiftShop.TButton",text='Close',command=win.destroy).pack(pady=8)
    def draw_register(self):
        # Fixed coordinate overlay inside the original register's dark LCD.
        # The same aspect-ratio transform as the background keeps it aligned.
        self.canvas.delete('register_value')
        x1,y1,x2,y2=(917,626,1012,648)
        x1,x2=self.ox+x1*self.scale,self.ox+x2*self.scale
        y1,y2=self.oy+y1*self.scale,self.oy+y2*self.scale
        self.canvas.create_rectangle(x1,y1,x2,y2,fill='#152326',outline='',tags=('register_value',))
        amount=f'{self.model.economy.revenue:,.2f}'
        size=max(1,round(20*self.scale))
        f=tkfont.Font(root=self.root,family='TkFixedFont',size=-size,weight='bold')
        while size>1 and f.measure(amount)>max(1,x2-x1-3):
            size-=1; f.configure(size=-size)
        self.register_font=f  # keep the named font alive
        self.canvas.create_text(x2-2,(y1+y2)/2,text=amount,anchor='e',fill='#dcfca0',font=f,tags=('register_value',))
    def update_palette_stock(self):
        # Updating only existing text preserves scroll position and drag tags.
        for item in self.palette.find_withtag('stock_label'):
            name=next((self.palette_items[t] for t in self.palette.gettags(item) if t in self.palette_items),None)
            if name: self.palette.itemconfigure(item,text=self.model.economy.stock_label(name))
    def refresh_sales(self,scene_changed=False):
        self.update_count(); self.draw_register(); self.update_palette_stock()
        if scene_changed:
            if self.sales_refresh_job is not None: return
            self.refresh_sales_scene()
    def refresh_sales_scene(self):
        self.sales_refresh_job=None
        # Don't erase a drop highlight or move the artwork under a pressed mouse.
        if self.drag or self.browse_press:
            self.sales_refresh_job=self.root.after(100,self.refresh_sales_scene)
        else: self.render()
    def on_destroy(self,event):
        if event.widget is not self.root: return
        for attr in ('sales_refresh_job','render_job','_tile_job','_drawer_job','_warm_job'):
            job=getattr(self,attr,None)
            if job is not None:
                try: self.root.after_cancel(job)
                except tk.TclError: pass
                setattr(self,attr,None)
    def sales_report(self):
        e=self.model.economy
        if self.game_model:e.sync()
        win=tk.Toplevel(self.root); win.title('Gift Shop sales report'); win.geometry('590x490')
        ttk.Label(win,style="GiftShop.TLabel",text=f'Day {e.day}  |  {e.visitors} visitors  |  {sum(e.sold.values())} sales  |  {e.revenue:,.2f} cr',padding=8,font=('Segoe UI',13,'bold')).pack(fill='x')
        text=tk.Text(win,wrap='word',bg='#1d241f',fg='#fff1d8',padx=12,pady=10); text.pack(fill='both',expand=True)
        rows=[f'Recorded revenue ({"up to 30 completed days" if self.game_model else "all days"}): {e.lifetime_revenue:,.2f} cr', '\nCompleted days:']
        for day in e.history:
            rows.append(f"Day {day['day']}: {day['visitors']} visitors, {sum(day['sold'].values())} sales, {day['revenue']:,.2f} cr")
            rows.extend(f'    {n}: {qty} sold' for n,qty in sorted(day['sold'].items()))
        if not e.history: rows.append('None yet.')
        rows.append(f'\nDay {e.day} sales:')
        rows.extend(f'{n}: {qty} sold' for n,qty in e.sold.most_common())
        rows.append('\nCurrent stocked display weights:')
        rows.extend(f'{n}: {qty} visible placement(s)' for n,qty in e.weights(self.model.stock).most_common())
        rows.append('\nOut-of-stock display assignments:')
        v=e.visible(self.model.stock)
        rows.extend(f'{n}: {sid}' for sid,n in self.model.stock.items() if sid not in v)
        rows.append('\n5% purchase chance per visible placement, combined across the shop; at most one purchase per visitor. Gift and magazine sales do not consume their display copy. Produce reduces stored units.' + (' Credits are paid at the end of the game day.' if self.game_model else ''))
        if self.game_model:rows.append('\nGift Shop markup: '+ ' | '.join(f'{c}: {e.markup_for(c):+d}%' for c in CATEGORIES))
        text.insert('1.0','\n'.join(rows)); text.config(state='disabled')
        ttk.Button(win,style="GiftShop.TButton",text='Close',command=win.destroy).pack(pady=8)
    def auto_stock(self):
        if not self.game_model or not self.inventory_open:return
        self.cancel()
        added=self.model.auto_stock()
        self.sync_game(force=True)
        self.status.set(f'Auto Stock: {added} new display(s) added. Existing displays kept.' if added else 'Auto Stock: no new available items fit in unassigned slots.')
    def markup_dialog(self):
        if not self.game_model or not self.inventory_open:return
        from .live_shop import MARKUP_MIN,MARKUP_MAX,marked_price
        e=self.model.economy;e.sync()
        win=tk.Toplevel(self.root);win.title('Visitor Center Markup');win.transient(self.root.winfo_toplevel());win.configure(bg='#14282a');win.resizable(False,False)
        ttk.Label(win,style='GiftShop.TLabel',text='Visitor Center Markup',font=('Arial',14,'bold'),padding=10).pack(anchor='w')
        ttk.Label(win,style='GiftShop.TLabel',text='Set a markup or discount for each Gift Shop rack.\n0% = regular price. Normal farm and Lobby prices are unchanged.',padding=8,justify='left').pack(anchor='w')
        rows=ttk.Frame(win,style='GiftShop.TFrame',padding=8);rows.pack(fill='x')
        variables={}; examples={}
        for i,category in enumerate(CATEGORIES):
            ttk.Label(rows,style='GiftShop.TLabel',text=category).grid(row=i,column=0,sticky='w',padx=4,pady=5)
            v=variables[category]=tk.StringVar(win,value=str(e.markup_for(category)))
            tk.Spinbox(rows,from_=MARKUP_MIN,to=MARKUP_MAX,increment=5,textvariable=v,width=7).grid(row=i,column=1,padx=3)
            ttk.Label(rows,style='GiftShop.TLabel',text='%').grid(row=i,column=2)
            label=ttk.Label(rows,style='GiftShop.TLabel',text='',width=35);label.grid(row=i,column=3,padx=8,sticky='w')
            examples[category]=label
        def preview(*_):
            for category,v in variables.items():
                try:
                    n=int(v.get())
                    if not MARKUP_MIN<=n<=MARKUP_MAX:raise ValueError()
                    examples[category].config(text=f'10 cr → {marked_price(10,n):.2f} cr')
                except ValueError:examples[category].config(text='Enter a valid percentage')
        for v in variables.values():v.trace_add('write',preview)
        preview()
        buttons=ttk.Frame(win,style='GiftShop.TFrame',padding=8);buttons.pack(fill='x')
        def apply():
            try:e.set_markup({c:int(v.get()) for c,v in variables.items()})
            except ValueError as exc:messagebox.showerror('Invalid markup',str(exc),parent=win);return
            self.sync_game(force=True);self.status.set('Gift Shop prices updated. Previous sales unchanged.');win.destroy()
        ttk.Button(buttons,text='Reset to 0%',command=lambda:[v.set('0') for v in variables.values()]).pack(side='left')
        ttk.Button(buttons,text='Cancel',command=win.destroy).pack(side='right',padx=3)
        ttk.Button(buttons,text='Apply prices',command=apply).pack(side='right',padx=3)
        win.bind('<Escape>',lambda _:win.destroy());win.grab_set();win.focus_set()
    def clear(self):
        if not self.inventory_open: return
        self.model.stock.clear(); self.status.set('All shelves emptied.'); self.render()

