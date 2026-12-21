"""Trans-Farm Fabricator test build. Provisional crafting balance."""
import copy
from testing_tools import discounted_price, valid_discount
from fabricator_settings import BASIC_RESEARCH_CREDITS, DAILY_USES, BIMBOSIAN_UPGRADE_MAN_MILK
import math
import os
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk

"""Tk Canvas overlay for the Bimbosian panel.png sprite."""
def draw_charge(canvas, charge, x, y, width, height):
    tag = 'bimbosian_charge'
    canvas.delete(tag)
    sx, sy = width / 1145, height / 1374
    q = max(0., float(charge))
    value = f'{q:.1f}'.rstrip('0').rstrip('.') if q < 100000 else f'{q:.2e}'
    for label, cy, size in [('CHARGE',421,21),(value,456,min(38,140/len(value)))]:
        canvas.create_text(x+701*sx,y+cy*sy,text=label,angle=-5.71,
            font=('Consolas',-max(1,round(size*sy)),'bold'),fill='#aaffff',tags=tag)
    for i in range(5):
        fraction = min(1., max(0., q/48-i))
        for left,top,w,h,slope in [(658+18*i,481+1.8*i,14,24,.1),(847+17*i,830-8*i,12,31,-.47)]:
            for amount,color in [(1,'#193346'),(fraction,'#65ffff')]:
                if not amount: continue
                pts=[]
                for u,v in [(0,1-amount),(1,1-amount),(1,1),(0,1)]:
                    pts.extend((x+(left+w*u)*sx,y+(top+w*u*slope+h*v)*sy))
                canvas.create_polygon(*pts,fill=color,outline='',tags=tag)

PARTS={'Glass Tube':25,'Needle':15,'TF Form-Choosing Circuitry':60}
RECIPES={n:({},c,6) for n,c in PARTS.items()}
RECIPES.update({'Empty Injector':({n:1 for n in PARTS},40,12),'Transformation Serum':({'Empty Injector':1,'Man Milk':2,'Mutato':1},100,12)})
# Jarring update v1: charge and recipe balance are deliberately editable.
JARRING_COST=1000
JAR_PRODUCTS={
    'Strawberry Jam':('Strawberries','strawberry_jam',28),
    'Cloudberry Jam':('Cloudberries','cloudberry_jam',44),
    'Bimberry Jam':('Bimberries','bimberry_jam',56),
    'Succuberry Jam':('Succuberries','succuberry_jam',56),
    'Dragon Pepper Jam':('Dragon Peppers','dragon_pepper_jam',48),
    'Pickled Corn':('Corn','pickled_corn',24),
    'Pickled Pumpkin':('Pumpkins','pickled_pumpkin',40),
    'Pickled Carrots':('Carrots','pickled_carrots',20),
}
JAR_STAGES={'Empty Jar':'empty_jar',**{n:d[1] for n,d in JAR_PRODUCTS.items()}}
RECIPES['Empty Jar']=({},10,6)
RECIPES.update({n:({'Empty Jar':1,d[0]:3},20 if n.endswith('Jam') else 15,12) for n,d in JAR_PRODUCTS.items()})
CROP_RECIPES={d[0]:n for n,d in JAR_PRODUCTS.items()}
RESOURCE_ITEMS={'Man Milk':'Man Milk','Mutato':'Mutatoes',**{n:n for n in CROP_RECIPES}}
CHOICES=['Empty',*PARTS,'Empty Injector','Man Milk','Mutato','Empty Jar',*CROP_RECIPES]
def fresh(): return dict(schema_version=2,upgraded=False,uses_remaining=DAILY_USES,uses_day=None,unlocked=False,charge=0.,inventory={},slots=['Empty']*3,job=None,last=None,pending=None,recipe='Glass Tube',charge_level=0,jarring=False,jar_discovered=[])
def restore(raw):
    f=fresh()
    if not isinstance(raw,dict):return f
    f['unlocked']=raw.get('unlocked') is True
    # Existing saves had only the advanced machine. Preserve their investment.
    f['upgraded']=f['unlocked'] and (raw.get('upgraded') is True if 'schema_version' in raw else True)
    try:f['uses_remaining']=max(0,min(DAILY_USES,int(raw.get('uses_remaining',DAILY_USES))))
    except (ValueError,TypeError,OverflowError):f['uses_remaining']=0
    try:f['uses_day']=max(1,int(raw['uses_day'])) if raw.get('uses_day') is not None else None
    except (ValueError,TypeError,OverflowError):f['uses_day']=None
    f['jarring']=f['unlocked'] and raw.get('jarring') is True
    found=raw.get('jar_discovered',[])
    f['jar_discovered']=[n for n in found if n in JAR_PRODUCTS] if isinstance(found,list) else []
    def number(x):
        try:
            n=float(x);return max(0.,n) if math.isfinite(n) else 0.
        except (TypeError,ValueError):return 0.
    f['charge']=number(raw.get('charge',0))
    f['charge_level']=int(number(raw.get('charge_level',0)))
    inv=raw.get('inventory',{})
    if isinstance(inv,dict):f['inventory']={n:int(number(inv.get(n,0))) for n in [*PARTS,'Empty Injector','Empty Jar']}
    slots=raw.get('slots',[])
    if isinstance(slots,list) and len(slots)==3:f['slots']=[x if x in CHOICES else 'Empty' for x in slots]
    j=raw.get('job')
    if isinstance(j,dict) and j.get('name') in RECIPES and f['unlocked'] and (j['name'] not in JAR_STAGES or f['jarring']):
        f['job']={'name':j['name'],'elapsed':number(j.get('elapsed',0)),'inputs':list(f['slots']) if RECIPES[j['name']][0] else ['Empty']*3}
    # Legacy last items were already credited; never turn them into pending loot.
    if raw.get('pending') in RECIPES and not f['job'] and (raw['pending'] not in JAR_STAGES or f['jarring']):f['pending']=raw['pending'];f['last']=raw['pending']
    if raw.get('recipe') in RECIPES:f['recipe']=raw['recipe']
    return f

class Fabricator:
    def test_price(self,amount):
        return discounted_price(amount,getattr(self,'test_discount_percent',0))
    def fab_sync_day(self):
        if getattr(self,'_fab_loading',False):return
        f=self.fabricator
        day=max(1,int(getattr(self,'current_day',1)))
        if f['uses_day'] is None:
            f['uses_day']=day
        elif day>f['uses_day']:
            f['uses_day']=day
            f['uses_remaining']=DAILY_USES
    def fab_has_power(self,cost):
        self.fab_sync_day()
        f=self.fabricator
        return f['charge']>=cost if f['upgraded'] else f['uses_remaining']>0
    def fab_bimbosian_upgrade(self):
        f=self.fabricator
        if (not f['unlocked'] or f['upgraded'] or
                not getattr(self,'bimbosian_contact_unlocked',False) or
                'Bimbosian' not in self.hired_managers or
                self.fab_owned('Man Milk')<self.test_price(BIMBOSIAN_UPGRADE_MAN_MILK)):return False
        self.resources['Man Milk']-=self.test_price(BIMBOSIAN_UPGRADE_MAN_MILK)
        f['upgraded']=True
        f['charge']+=240
        self.fab_key=None
        self.update_ui()
        return True
    def fab_jarring_research(self):
        f=self.fabricator
        if not f['unlocked'] or f.get('jarring') or self.credits<self.test_price(JARRING_COST):return False
        self.credits-=self.test_price(JARRING_COST);f['jarring']=True
        self.update_ui();return True
    def fab_recipe_unlocked(self,name):
        return name in RECIPES and (name not in JAR_STAGES or self.fabricator.get('jarring',False))
    def fab_rate(self):
        return (5+10*self.fabricator.get('charge_level',0)) if self.fabricator.get('upgraded') else 0
    def fab_upgrade(self):
        cost=self.test_price(1000)
        if not self.fabricator['upgraded'] or self.fab_owned('Man Milk')<cost:return False
        self.resources['Man Milk']-=cost
        self.fabricator['charge_level']=self.fabricator.get('charge_level',0)+1
        self.fab_refresh();return True
    def fab_choose_item(self,name):
        name=CROP_RECIPES.get(name,name)
        f=self.fabricator
        if not self.fab_recipe_unlocked(name):return False
        if f['job'] or f.get('pending') or name not in RECIPES:return False
        req=RECIPES[name][0]
        if any(self.fab_owned(n)<q for n,q in req.items()):return False
        f['slots']=(list(req)+['Empty']*3)[:3]
        f['recipe']=name
        if hasattr(self,'fab_search_var'):self.fab_search_var.set('')
        self.fab_refresh();return True
    def fab_owned(self,n):
        return self.resources.get(RESOURCE_ITEMS[n],0) if n in RESOURCE_ITEMS else self.fabricator['inventory'].get(n,0)
    def fab_research(self):
        f=self.fabricator
        if f['unlocked'] or self.credits<self.test_price(BASIC_RESEARCH_CREDITS):return False
        self.credits-=self.test_price(BASIC_RESEARCH_CREDITS)
        f['unlocked']=True;f['uses_remaining']=DAILY_USES;f['uses_day']=self.current_day
        self.update_ui();return True
    def fab_available(self):
        # Slots preview a recipe; inventory determines which recipes are available.
        return [n for n,(req,_,__) in RECIPES.items()
                if self.fab_recipe_unlocked(n) and all(self.fab_owned(k)>=q for k,q in req.items())]
    def fab_filtered_recipes(self):
        search=getattr(self,'fab_search_var',None)
        terms=search.get().casefold().split() if search is not None else []
        return [n for n in self.fab_available()
                if all(t in (n+' '+' '.join(RECIPES[n][0])).casefold() for t in terms)]
    def fab_recipe(self):
        choices=self.fab_filtered_recipes()
        selected=self.fabricator.get('recipe')
        if selected in choices:return selected
        slots=sorted(n for n in self.fabricator['slots'] if n!='Empty')
        return next((n for n in choices if sorted(RECIPES[n][0])==slots),choices[0] if choices else None)
    def fab_collect(self):
        f=self.fabricator;n=f.get('pending')
        if not n:return False
        f['pending']=None;f['last']=None
        if n=='Transformation Serum':self.tf_serum+=1
        elif n in JAR_PRODUCTS:
            self.resources[n]=self.resources.get(n,0)+1
            if n not in f['jar_discovered']:f['jar_discovered'].append(n)
        else:f['inventory'][n]=f['inventory'].get(n,0)+1
        self.update_ui();return True
    def fab_place(self,name,index,source=None):
        f=self.fabricator
        if f['job'] or f.get('pending') or name not in CHOICES[1:]:return False
        if name in ['Empty Jar',*CROP_RECIPES] and not f.get('jarring'):return False
        if index is not None and not 0<=index<3:return False
        if source is not None and (not 0<=source<3 or f['slots'][source]!=name):return False
        if source is None and self.fab_owned(name)<1:return False
        if index is None:
            if source is None:return False
            f['slots'][source]='Empty'
        elif source is not None:
            f['slots'][source],f['slots'][index]=f['slots'][index],name
        else:
            # A slot selects a resource stack; duplicate stack selections are not needed.
            if name in f['slots'] and f['slots'][index]!=name:return False
            f['slots'][index]=name
        slots=sorted(n for n in f['slots'] if n!='Empty')
        match=next((n for n in self.fab_available() if sorted(RECIPES[n][0])==slots),None)
        if match:
            f['recipe']=match
            if hasattr(self,'fab_search_var'):self.fab_search_var.set('')
        self.fab_refresh();return True
    def fab_drag_start(self,event,name,source=None):
        if self.fabricator['job'] or self.fabricator.get('pending') or name=='Empty':return
        self.fab_drag=(name,source,event.widget)
        self.fab_press=(event.x_root,event.y_root);self.fab_moved=False
        event.widget.grab_set()
    def fab_drag_motion(self,event):
        drag=getattr(self,'fab_drag',None)
        if not drag:return
        name,source,widget=drag
        if source is None and self.fab_owned(name)<1:return
        if not self.fab_moved and abs(event.x_root-self.fab_press[0])+abs(event.y_root-self.fab_press[1])<6:return
        if not self.fab_moved:
            self.fab_moved=True;widget.config(cursor='hand2')
            self.fab_ghost=tk.Toplevel(self.root)
            self.fab_ghost.overrideredirect(True);self.fab_ghost.attributes('-topmost',True)
            # Show the complete item without the inventory label or frame.
            im=(self.fab_stages[1] if name=='Empty Injector' else self.fab_images[name]).copy()
            bounds=im.getchannel('A').point(lambda a:255 if a>16 else 0).getbbox()
            if bounds:im=im.crop(bounds)
            im.thumbnail((64,64),Image.Resampling.NEAREST)
            self.fab_drag_image=ImageTk.PhotoImage(im)
            key='#010203'
            self.fab_ghost.configure(bg=key)
            try:self.fab_ghost.attributes('-transparentcolor',key)
            except tk.TclError:pass
            ghost=tk.Label(self.fab_ghost,image=self.fab_drag_image,bg=key,borderwidth=0,highlightthickness=0,padx=6,pady=6)
            ghost.pack();self.fab_ghost.update_idletasks()
            for slot in self.fab_slot_widgets:slot.config(highlightbackground=self.colors['accent_light'])
        self.fab_ghost.geometry(f'+{event.x_root+16}+{event.y_root+16}')
    def fab_cancel_drag(self,event=None):
        drag=getattr(self,'fab_drag',None)
        if drag:
            drag[2].grab_release();drag[2].config(cursor='')
        self.fab_drag=None
        ghost=getattr(self,'fab_ghost',None)
        if ghost is not None:ghost.destroy();self.fab_ghost=None
        self.fab_drag_image=None
        for slot in getattr(self,'fab_slot_widgets',[]):slot.config(highlightbackground=self.colors['accent'])
    def fab_drag_end(self,event):
        drag=getattr(self,'fab_drag',None)
        if not drag:return
        name,source,widget=drag
        moved=self.fab_moved
        self.fab_cancel_drag()
        if not moved:
            self.fab_choose_item(name);return
        x,y=event.x_root,event.y_root
        def inside(w):return w.winfo_rootx()<=x<w.winfo_rootx()+w.winfo_width() and w.winfo_rooty()<=y<w.winfo_rooty()+w.winfo_height()
        target=next((i for i,w in enumerate(self.fab_slot_widgets) if inside(w)),None)
        if target is None and inside(self.fab_canvas):
            cx,cy=x-self.fab_canvas.winfo_rootx(),y-self.fab_canvas.winfo_rooty()
            target=next((i for i,(l,t,r,b) in enumerate(getattr(self,'fab_machine_slots',[])) if l<=cx<=r and t<=cy<=b),None)
        if target is not None:self.fab_place(name,target,source)
        elif inside(self.fab_inventory):self.fab_place(name,None,source)
        for slot in self.fab_slot_widgets:slot.config(highlightbackground=self.colors['accent'])
    def fab_click_machine(self,event):
        if not self.fabricator.get('pending'):return
        l,t,r,b=getattr(self,'fab_output_box',(0,0,0,0))
        if l<=event.x<=r and t<=event.y<=b:self.fab_collect()
    def fab_icon(self,c,name,size=28):
        c.delete('all');c.icon_ref=None;cx=max(1,c.winfo_width())/2;cy=22
        if name in getattr(self,'fab_images',{}):
            im=self.fab_images[name]
        elif name=='Empty Injector':im=self.fab_stages[1]
        else:im=None
        if im is not None:
            im=im.copy();im.thumbnail((size,size),Image.Resampling.NEAREST);c.icon_ref=ImageTk.PhotoImage(im);c.create_image(cx,cy,image=c.icon_ref)
        elif name=='Glass Tube':c.create_rectangle(cx-6,cy-13,cx+6,cy+13,fill='#a2dbe5',outline='white',width=2)
        elif name=='Needle':c.create_line(cx-8,cy+13,cx+8,cy-13,fill='white',width=3)
        elif name=='TF Form-Choosing Circuitry':
            c.create_rectangle(cx-14,cy-12,cx+14,cy+12,fill='#9457bd',outline='#d7a940',width=2);c.create_text(cx,cy,text='TF',fill='white')
        label={'TF Form-Choosing Circuitry':'TF Circuitry','Empty Injector':'Injector'}.get(name,name)
        c.create_text(cx,51,text=label,fill=self.colors['text'],font=('Arial',8),width=max(50,c.winfo_width()-4))
    def fab_start(self,n):
        f=self.fabricator
        if not self.fab_recipe_unlocked(n) or not f['unlocked'] or f['job'] or f.get('pending'):return False
        req,cost,duration=RECIPES[n]
        if n not in self.fab_available() or not self.fab_has_power(cost) or any(self.fab_owned(k)<q for k,q in req.items()):return False
        f['slots']=(list(req)+['Empty']*3)[:3]
        for k,q in req.items():
            if k in RESOURCE_ITEMS:self.resources[RESOURCE_ITEMS[k]]-=q
            else:f['inventory'][k]-=q
        if f['upgraded']:f['charge']-=cost
        else:f['uses_remaining']-=1
        f['job']={'name':n,'elapsed':0.,'inputs':list(f['slots']) if req else ['Empty']*3};f['last']=None
        self.fab_refresh();return True
    def fab_tick(self,dt):
        f=self.fabricator
        if not f['unlocked']:return
        self.fab_sync_day()
        dt=max(0.,dt)
        if f['upgraded']:f['charge']+=dt*self.fab_rate()/60
        j=f['job']
        if j:
            j['elapsed']+=dt
            if j['elapsed']>=RECIPES[j['name']][2]:
                n=j['name']
                f['job']=None;f['last']=n;f['pending']=n
                if RECIPES[n][0]:f['slots']=['Empty']*3
    def fab_build(self):
        col=self.colors;bar=self.center_tab_buttons['Farm Plots'].master;bar.grid_columnconfigure(2,weight=1)
        for i in range(3):bar.grid_columnconfigure(i,weight=1,uniform='center_tabs')
        self.center_tab_buttons['Fabricator']=tk.Button(bar,text='Fabricator',command=lambda:self.show_center_page('Fabricator'),bg=col['panel'],fg='white',relief='flat',font=self.center_tab_buttons['Farmhands'].cget('font'),pady=self.center_tab_buttons['Farmhands'].cget('pady'),activebackground=col['accent_light'],activeforeground='white')
        self.fab_page=tk.Frame(self.center_page_host,bg=col['panel']);self.fab_page.grid(row=0,column=0,sticky='nsew');self.center_farmhands_page.tkraise()
        self.fab_status=tk.Label(self.fab_page,bg=col['accent'],fg='white',font=('Arial',11,'bold'));self.fab_status.pack(fill='x',padx=5,pady=4)
        self.fab_canvas=tk.Canvas(self.fab_page,bg=col['panel_dark'],height=300,highlightthickness=0);self.fab_canvas.pack(fill='both',expand=True,padx=5,pady=4)
        self.fab_slot_widgets=[]
        row=tk.Frame(self.fab_page,bg=col['panel']);row.pack(fill='x',padx=5)
        for i in range(3):
            c=tk.Canvas(row,height=70,width=90,bg=col['panel_dark'],highlightthickness=2,highlightbackground=col['accent'])
            c.pack(side='left',fill='x',expand=True,padx=2);self.fab_slot_widgets.append(c)
            c.bind('<ButtonPress-1>',lambda e,i=i:self.fab_drag_start(e,self.fabricator['slots'][i],i))
            c.bind('<B1-Motion>',self.fab_drag_motion)
            c.bind('<Escape>',self.fab_cancel_drag)
            c.bind('<ButtonRelease-1>',self.fab_drag_end)
        tk.Label(self.fab_page,text='Click an item for its recipe. Drag to load slots; drag back to remove.',bg=col['panel'],fg=col['text']).pack()
        inventory_host=tk.Frame(self.fab_page,bg=col['panel_dark']);inventory_host.pack(fill='x',padx=5)
        self.fab_inventory_scroll=tk.Canvas(inventory_host,height=88,bg=col['panel_dark'],highlightthickness=0)
        self.fab_inventory_scroll.pack(fill='x')
        scroll=ttk.Scrollbar(inventory_host,orient='horizontal',command=self.fab_inventory_scroll.xview);scroll.pack(fill='x')
        self.fab_inventory_scroll.configure(xscrollcommand=scroll.set)
        self.fab_inventory=tk.Frame(self.fab_inventory_scroll,bg=col['panel_dark'])
        self.fab_inventory_scroll.create_window((0,0),window=self.fab_inventory,anchor='nw')
        self.fab_inventory.bind('<Configure>',lambda e:self.fab_inventory_scroll.configure(scrollregion=self.fab_inventory_scroll.bbox('all')))
        self.fab_inventory_widgets={}
        for i,n in enumerate(CHOICES[1:]):
            self.fab_inventory.grid_columnconfigure(i,weight=0)
            c=tk.Canvas(self.fab_inventory,width=104,height=88,bg=col['panel_dark'],highlightthickness=0)
            c.grid(row=0,column=i,sticky='ew');self.fab_inventory_widgets[n]=c
            c.bind('<ButtonPress-1>',lambda e,n=n:self.fab_drag_start(e,n))
            c.bind('<B1-Motion>',self.fab_drag_motion)
            c.bind('<Escape>',self.fab_cancel_drag)
            c.bind('<ButtonRelease-1>',self.fab_drag_end)
        row=tk.Frame(self.fab_page,bg=col['panel']);row.pack(fill='x',padx=5,pady=4)
        tk.Label(row,text='Recipe',bg=col['panel'],fg=col['text']).pack(side='left')
        self.fab_search_var=tk.StringVar()
        tk.Label(row,text='Search',bg=col['panel'],fg=col['text']).pack(side='left',padx=(8,2))
        self.fab_search_entry=ttk.Entry(row,textvariable=self.fab_search_var,width=18)
        self.fab_search_entry.pack(side='left')
        ttk.Button(row,text='Clear',width=5,command=lambda:self.fab_search_var.set('')).pack(side='left',padx=3)
        self.fab_recipe_var=tk.StringVar()
        self.fab_recipe_menu=ttk.Combobox(row,textvariable=self.fab_recipe_var,state='readonly')
        self.fab_recipe_menu.pack(side='left',fill='x',expand=True,padx=5)
        self.fab_recipe_menu.bind('<<ComboboxSelected>>',lambda e:self.fab_select())
        self.fab_info=tk.Label(self.fab_page,bg=col['cream'],fg=col['dark_text'],wraplength=450,justify='left');self.fab_info.pack(fill='x',padx=5,pady=4)
        self.fab_action=tk.Button(self.fab_page,command=lambda:self.fab_start(self.fab_recipe()),bg=col['green'],fg='white');self.fab_action.pack(fill='x',padx=5,pady=(0,5))
        base=os.path.join(os.path.dirname(__file__),'assets')
        self.fab_images={}
        self.fab_sprite_dir=os.path.join(base,'Fabricator')
        self.fab_display_panel=Image.open(os.path.join(self.fab_sprite_dir,'panel.png')).convert('RGBA')
        self.fab_basic_state=None
        for n,p in {'machine':'Fabricator/machine_bimbosian.png','machine_basic':'Fabricator/machine_basic.png','Man Milk':'Items/product_man_milk.png','Mutato':'Farm/mutato_harvest.png'}.items():self.fab_images[n]=Image.open(os.path.join(base,p)).convert('RGBA')
        self.fab_part_stages={}
        for name,slug in {'TF Form-Choosing Circuitry':'tf_circuitry','Glass Tube':'glass_tube','Needle':'needle'}.items():
            self.fab_part_stages[name]=[Image.open(os.path.join(base,'Fabricator',f'{slug}_stage_{i}.png')).convert('RGBA') for i in range(1,4)]
            self.fab_images[name]=self.fab_part_stages[name][-1]
        for name,slug in JAR_STAGES.items():
            self.fab_part_stages[name]=[Image.open(os.path.join(base,'Fabricator',f'{slug}_stage_{i}.png')).convert('RGBA') for i in range(1,4)]
            self.fab_images[name]=self.fab_part_stages[name][-1]
        for resource in CROP_RECIPES:
            definition=next(d for d in self.crop_definitions.values() if d['harvest_name']==resource)
            self.fab_images[resource]=Image.open(os.path.join(base,'Farm',definition['slug']+'_harvest.png')).convert('RGBA')
        sheet=Image.open(os.path.join(base,'Fabricator/serum_stages.png')).convert('RGBA');w,h=sheet.size
        self.fab_stages=[sheet.crop((i*w//4,0,(i+1)*w//4,h)) for i in range(4)]
        self.fab_search_var.trace_add('write',lambda *_:self.fab_refresh())
        self.fab_key=None;self.fab_canvas.bind('<Configure>',lambda e:self.fab_refresh())
        self.fab_canvas.bind('<ButtonRelease-1>',self.fab_click_machine)
        self.fab_refresh()
    def fab_select(self):
        self.fab_choose_item(self.fab_recipe_var.get())
    def fab_draw(self):
        if not hasattr(self,'fab_images'):return
        f=self.fabricator;j=f['job'];c=self.fab_canvas;w=max(1,c.winfo_width());h=max(1,c.winfo_height())
        stage=min(3,int(j['elapsed']/RECIPES[j['name']][2]*4)) if j else 3
        part_stage=min(2,int(j['elapsed']/RECIPES[j['name']][2]*3)) if j else 2
        key=(w,h,stage,part_stage,j['name'] if j else f['last'],tuple(f['slots']),f['upgraded'],f['uses_remaining'])
        if key==self.fab_key:
            if f['upgraded'] and self.fab_reading != round(f['charge'],1):
                draw_charge(c,f['charge'],*self.fab_panel_bounds)
                self.fab_reading=round(f['charge'],1)
            return
        self.fab_key=key;c.delete('all');self.fab_refs=[]
        if f['upgraded']:
            im=self.fab_display_panel
        else:
            level=max(0,min(5,round(5*f['uses_remaining']/DAILY_USES)))
            if self.fab_basic_state!=level:
                self.fab_basic_sprite=Image.open(os.path.join(self.fab_sprite_dir,f'machine_basic_{level}.png')).convert('RGBA')
                self.fab_basic_state=level
            im=self.fab_basic_sprite
        scale=min(w/im.width,h/im.height);mw=im.width*scale;mh=im.height*scale;x=(w-mw)/2;y=(h-mh)/2
        def photo(im,cx,cy,ww,hh):
            p=ImageTk.PhotoImage(im.resize((max(1,int(ww)),max(1,int(hh))),Image.Resampling.NEAREST));self.fab_refs.append(p);c.create_image(cx,cy,image=p)
        photo(im,w/2,h/2,mw,mh)
        if f['upgraded']:
            self.fab_panel_bounds=(x,y,mw,mh)
            self.fab_reading=round(f['charge'],1)
            draw_charge(c,f['charge'],x,y,mw,mh)
        self.fab_output_box=(x+mw*.27,y+mh*.29,x+mw*.52,y+mh*.53)
        self.fab_machine_slots=[(x+mw*(.205+i*.102),y+mh*(.575+i*.012),x+mw*(.295+i*.102),y+mh*(.635+i*.012)) for i in range(3)]
        def part(n,cx,cy,s):
            if n in self.fab_images:photo(self.fab_images[n],cx,cy,s,s)
            elif n in ('Empty Injector','Transformation Serum'):
                photo(self.fab_stages[1 if n=='Empty Injector' else 3],cx,cy,s,s*1.33)
            elif n=='Glass Tube':c.create_rectangle(cx-s*.18,cy-s*.4,cx+s*.18,cy+s*.4,fill='#a2dbe5',outline='white',width=2)
            elif n=='Needle':c.create_line(cx-s*.3,cy+s*.4,cx+s*.3,cy-s*.4,fill='#eeeeee',width=3)
            elif n in PARTS:
                c.create_rectangle(cx-s*.4,cy-s*.35,cx+s*.4,cy+s*.35,fill='#9457bd',outline='#d7a940',width=2);c.create_text(cx,cy,text='TF',fill='white',font=('Arial',max(6,int(s*.23))))
        n=j['name'] if j else f['last']
        if n:
            if n in self.fab_part_stages:
                sprite=self.fab_part_stages[n][part_stage]
                pw=mw*.29;ph=pw*sprite.height/sprite.width
                photo(sprite,x+mw*.395,y+mh*.51-ph/2,pw,ph)
            else:
                idx=(0,1,1,1)[stage] if n=='Empty Injector' else (1,2,2,3)[stage]
                photo(self.fab_stages[idx],x+mw*.395,y+mh*.43,mw*.23,mh*.24)
        for i,n in enumerate(j['inputs'] if j else f['slots']):
            if n!='Empty':part(n,x+mw*(.25+i*.102),y+mh*(.603+i*.012),mw*.075*(1-.25*stage if j else 1))
    def fab_refresh(self):
        self.fab_sync_day()
        f=self.fabricator;b=getattr(self,'fab_research_button',None)
        if b:
            b.config(image=self.fab_upgrade_icon if f['unlocked'] else self.fab_basic_icon)
            if not b.winfo_manager():b.pack(fill='x',padx=12,pady=5)
            if not f['unlocked']:
                b.config(text=f"Research Basic Fabricator\n{self.test_price(BASIC_RESEARCH_CREDITS):,} Credits · {DAILY_USES} uses/day",
                         command=self.fab_research,state='normal' if self.credits>=self.test_price(BASIC_RESEARCH_CREDITS) else 'disabled')
            elif not f['upgraded']:
                eligible=getattr(self,'bimbosian_contact_unlocked',False) and 'Bimbosian' in self.hired_managers
                b.config(text=f"Bimbosian Fabricator Upgrade\n{self.test_price(BIMBOSIAN_UPGRADE_MAN_MILK):,} Man Milk"+
                         ("" if eligible else "\nEncounter Bimbosians and hire their Queen"),
                         command=self.fab_bimbosian_upgrade,
                         state='normal' if eligible and self.fab_owned('Man Milk')>=self.test_price(BIMBOSIAN_UPGRADE_MAN_MILK) else 'disabled')
                if not eligible:b.pack_forget()
            else:
                b.config(text=f"Fabricator Charge Rate — Level {f.get('charge_level',0)}\n{self.fab_rate()} → {self.fab_rate()+10} Charge/min\nCost: {self.test_price(1000):,} Man Milk",command=self.fab_upgrade,state='normal' if self.fab_owned('Man Milk')>=self.test_price(1000) else 'disabled')
        jb=getattr(self,'fab_jarring_button',None)
        if jb is not None:
            if f['unlocked']:
                if not jb.winfo_manager():jb.pack(fill='x',padx=12,pady=5)
                jb.config(text='Jarring — RESEARCHED' if f.get('jarring') else f'Research Jarring\n{self.test_price(JARRING_COST):,} Credits · One-time unlock\nJars, jams and pickled crops',state='normal' if not f.get('jarring') and self.credits>=self.test_price(JARRING_COST) else 'disabled')
            else:jb.pack_forget()
        for product in JAR_PRODUCTS:
            button=getattr(self,'sell_resource_buttons',{}).get(product)
            if button is not None:
                if f.get('jarring') and (product in f.get('jar_discovered',[]) or self.resources.get(product,0)>0):
                    if not button.winfo_manager():button.pack(fill='x',padx=12,pady=5)
                else:button.pack_forget()
        if not hasattr(self,'fab_page'):return
        for name,c in self.fab_inventory_widgets.items():
            if name in ['Empty Jar',*CROP_RECIPES] and not f.get('jarring'):c.grid_remove()
            else:c.grid()
        b=self.center_tab_buttons['Fabricator']
        if f['unlocked']:b.grid(row=0,column=2,sticky='ew',padx=3)
        else:
            b.grid_remove()
            if getattr(self,'current_center_page','')=='Fabricator':self.show_center_page('Farmhands')
        if getattr(self,'current_center_page','')!='Fabricator':return
        self.fab_status.config(text=(f"Bimbosian Fabricator | Charge: {f['charge']:,.1f} | +{self.fab_rate()}/min | Unlimited storage"
            if f['upgraded'] else f"Basic Fabricator | {f['uses_remaining']}/{DAILY_USES} uses left today | Resets next day"))
        j=f['job'];n=self.fab_recipe();r=RECIPES.get(n)
        busy=bool(j or f.get('pending'))
        for i,c in enumerate(self.fab_slot_widgets):self.fab_icon(c,f['slots'][i])
        for name,c in self.fab_inventory_widgets.items():
            self.fab_icon(c,name)
            c.create_text(max(1,c.winfo_width())/2,76,text=f'{self.fab_owned(name):g}',fill=self.colors['gold'],font=('Arial',9))
        choices=self.fab_filtered_recipes()
        if tuple(self.fab_recipe_menu.cget('values'))!=tuple(choices):self.fab_recipe_menu.config(values=choices)
        if self.fab_recipe_var.get()!=(n or ''):self.fab_recipe_var.set(n or '')
        self.fab_recipe_menu.config(state='disabled' if busy or not choices else 'readonly')
        if j:text=f"Building {j['name']} — {int(j['elapsed']/RECIPES[j['name']][2]*100)}%\nMaterials and power deducted at start."
        elif f.get('pending'):text=f['pending']+' is ready. Click the item in the chamber to collect it.'
        elif r:text=n+' · '+(str(r[1])+' Charge' if f['upgraded'] else '1 daily use')+'\n'+' | '.join(f'{k}: {self.fab_owned(k):g}/{q}' for k,q in r[0].items())
        elif f['last']:text=f['last']+' added to inventory.\nSelect ingredients in any order for the next recipe.'
        else:text='No available recipes match your search.' if self.fab_search_var.get().strip() else 'No available recipes. Gather the required ingredients.'
        self.fab_info.config(text=text)
        ready=r and not busy and self.fab_has_power(r[1]) and all(self.fab_owned(k)>=q for k,q in r[0].items())
        self.fab_action.config(text='Collect finished item from chamber' if f.get('pending') else ('Out of daily uses — wait until next day' if not f['upgraded'] and f['uses_remaining']==0 else ('Craft '+n if n else 'No matching recipe')),state='normal' if ready else 'disabled');self.fab_draw()

def install(cls):
    cls.test_price=Fabricator.test_price
    for n,fn in Fabricator.__dict__.items():
        if n.startswith('fab_'):setattr(cls,n,fn)
    old_init=cls.__init__
    def init(self,*a,**kw):self.fabricator=fresh();old_init(self,*a,**kw)
    cls.__init__=init
    old_center=cls.build_center_panel
    def center(self):old_center(self);self.fab_build()
    cls.build_center_panel=center
    old_right=cls.build_right_panel
    def right(self):
        old_right(self)
        im=self.fab_images['machine_basic'].copy();im.thumbnail((72,88),Image.Resampling.NEAREST)
        self.fab_basic_icon=ImageTk.PhotoImage(im)
        im=self.fab_images['machine'].copy();im.thumbnail((72,88),Image.Resampling.NEAREST)
        self.fab_upgrade_icon=ImageTk.PhotoImage(im)
        self.fab_research_button=tk.Button(self.farm_plot_research_button.master,command=self.fab_research,bg=self.colors['cream'],fg=self.colors['dark_text'],wraplength=185,image=self.fab_upgrade_icon,compound='left',anchor='w',justify='left',font=('Arial',9,'bold'),padx=8,pady=7)
        jar=self.fab_images['Empty Jar'].copy();jar.thumbnail((72,88),Image.Resampling.NEAREST)
        self.fab_jarring_icon=ImageTk.PhotoImage(jar)
        self.fab_jarring_button=tk.Button(self.farm_plot_research_button.master,command=self.fab_jarring_research,bg=self.colors['cream'],fg=self.colors['dark_text'],wraplength=185,image=self.fab_jarring_icon,compound='left',anchor='w',justify='left',font=('Arial',9,'bold'),padx=8,pady=7)
        self.fab_refresh()
    cls.build_right_panel=right
    old_show=cls.show_center_page
    def show(self,n):
        self.fab_cancel_drag()
        if n!='Fabricator' or not self.fabricator['unlocked']:return old_show(self,n)
        self.current_center_page=n;self.fab_page.tkraise()
        for name,b in self.center_tab_buttons.items():b.config(bg=self.colors['accent'] if name==n else self.colors['panel'])
        self.fab_refresh()
    cls.show_center_page=show
    old_save=cls.build_save_data
    def save(self):
        d=old_save(self);d['fabricator']=copy.deepcopy(self.fabricator)
        d['test_price_discount_percent']=valid_discount(getattr(self,'test_discount_percent',0));return d
    cls.build_save_data=save
    old_load=cls.apply_loaded_save_data
    def load(self,d):
        self.test_discount_percent=valid_discount(d.get('test_price_discount_percent',0))
        for name in JAR_PRODUCTS:self.resources[name]=0
        self.fabricator=restore(d.get('fabricator'))
        self._fab_loading=True
        try:old_load(self,d)
        finally:self._fab_loading=False
        self.fab_key=None;self.fab_refresh()
    cls.apply_loaded_save_data=load
    old_growth=cls.process_crop_growth
    def growth(self,dt):old_growth(self,dt);self.fab_tick(dt)
    cls.process_crop_growth=growth
    old_ui=cls.update_ui
    def ui(self):old_ui(self);self.fab_refresh()
    cls.update_ui=ui

    old_entries=cls.load_journal_entries
    def entries(self,filename):
        data=old_entries(self,filename)
        if filename=='research.txt':
            data.pop('Fabricator',None)
            data['Basic Fabricator']=('A strange new technology that synthesizes inorganic matter and combines it with organic materials '
                'to create almost everything you need on the farm. Its power supply is limited to five charges per day, '
                'with illuminated panels showing how many remain. Each fabrication uses one charge. Charges reset each new day. '
                'Drag materials into the three input boxes, choose a recipe, and collect the finished item from the chamber.')
            data['Bimbosian Fabricator Upgrade']=('The advanced technology of the Bimbosian Empire lifts the basic Fabricator’s '
                'five-charge daily limit! By converting farm waste into energy, this upgraded machine continually builds up a stored '
                'power reserve. That energy carries over between days, allowing you to keep fabricating for as long as sufficient '
                'power remains. Charge generation starts at 5 per minute and has no storage cap. Each 1,000-Man-Milk charge-rate '
                'upgrade adds 10 Charge per minute.')
            data['Jarring']='Preserve crops using fabricated glass jars. Combine one jar with three matching crops and collect the preserve. Each fabrication uses one daily charge on the basic model; the upgraded model uses stored energy.'
        if filename=='products.txt' and self.fabricator.get('jarring'):
            for name,(crop,slug,price) in JAR_PRODUCTS.items():data[name]=f'{name}, made from three {crop.lower()} and an empty jar. Sell price: {price} Credits.'
        return data
    cls.load_journal_entries=entries
    old_discovered=cls.get_discovered_journal_entries
    def discovered(self):
        data=old_discovered(self)
        data['Research'].discard('Fabricator')
        data['Research'].discard('Basic Fabricator')
        data['Research'].discard('Bimbosian Fabricator Upgrade')
        if self.fabricator['unlocked']:data['Research'].add('Basic Fabricator')
        if self.fabricator['upgraded']:data['Research'].add('Bimbosian Fabricator Upgrade')
        if self.fabricator.get('jarring'):data['Research'].add('Jarring')
        for name in JAR_PRODUCTS:
            if name not in self.fabricator.get('jar_discovered',[]):data['Products'].discard(name)
        return data
    cls.get_discovered_journal_entries=discovered
    old_image=cls.get_journal_image
    def journal_image(self,category,name):
        if category=='Research' and name=='Basic Fabricator':return 'Fabricator/machine_basic.png'
        if category=='Research' and name in ('Fabricator','Bimbosian Fabricator Upgrade'):return 'Fabricator/machine_bimbosian.png'
        if category=='Research' and name=='Jarring':return 'Fabricator/empty_jar_stage_3.png'
        if category=='Products' and name in JAR_PRODUCTS:return 'Fabricator/'+JAR_PRODUCTS[name][1]+'_stage_3.png'
        return old_image(self,category,name)
    cls.get_journal_image=journal_image

    from fabricator_operator import install as install_operator
    install_operator(cls)
