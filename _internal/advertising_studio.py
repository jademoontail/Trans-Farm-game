import nova_beyond as nova
import json,random,tkinter as tk
from tkinter import messagebox
from pathlib import Path
try:
    from PIL import Image,ImageTk
except ImportError:
    Image=None

ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data/Advertising'
ART=ROOT/'assets/Advertising'
STUDIO=json.loads((DATA/'studio.json').read_text(encoding='utf-8-sig'))
COST=STUDIO['cost']
if type(COST)!=int or COST<0:raise ValueError('Check studio.json cost')
BG,PANEL,MID,VIOLET="#201d2a","#352e42","#493e58","#8c4ab0"
GOLD,CREAM,MINT,MUTED="#ffd172","#fff4df","#72efcc","#d6c8df"
ADS=[]
errors=[]
def read_ads():
    ids=set()
    for path in sorted((DATA/'campaigns').glob('*.json')):
        try:
            a=json.loads(path.read_text(encoding='utf-8-sig'))
            if not all(isinstance(a[k],str) and a[k] for k in ('id','title','image')) or a['id'] in ids:raise ValueError('Missing title, image or unique ID')
            if any(type(a[k])!=int or a[k]<0 for k in ('order','film_cost','run_cost')):raise ValueError('Use whole nonnegative prices and order')
            if a['duration'] not in ('weekly','permanent'):raise ValueError('Invalid duration')
            if not isinstance(a['requires'],list) or not all(isinstance(x,str) for x in a['requires']):raise ValueError('Invalid requires list')
            for field in ('image','alternate'):
                if field in a:
                    f=ART/'campaigns'/a[field]
                    if f.parent!=ART/'campaigns' or f.suffix.lower()!='.png' or not f.is_file():raise ValueError('Check '+field)
                    if Image:
                        with Image.open(f) as im:im.verify()
            e=a['effects']
            if not e or set(e)-{'product','price_bonus','form','form_points','changed_gender_only','extra_volunteers','gender_change_points'}:raise ValueError('Unknown effect')
            for k in ('price_bonus','extra_volunteers','form_points','gender_change_points'):
                if k in e and (type(e[k]) not in ((int,float) if k.endswith('points') else (int,)) or not 0<e[k]<=100000):raise ValueError(k)
            for k,v in [('product','price_bonus'),('form','form_points')]:
                if (k in e or v in e) and not (isinstance(e.get(k),str) and e[k] and v in e):raise ValueError(k+' requires '+v)
            if type(e.get('changed_gender_only',False))!=bool or not any(k in e for k in ('product','form','extra_volunteers','gender_change_points')):raise ValueError('Check effects')
            ids.add(a['id'])
            ADS.append(a)
        except Exception as ex:errors.append(path.name+' - '+str(ex))
    ADS.sort(key=lambda a:a['order'])
read_ads()
ADS.extend(nova.campaigns())

def unlocked(g,i):
    if ADS[i].get('nova_preview'):return nova.done(g)
    a=ADS[i]
    return all(x[8:] in getattr(g,'hired_managers',{}) if x.startswith('manager:') else bool(getattr(g,x,False)) for x in a['requires'])
def available(g):
    return tuple(i for i in range(len(ADS)) if unlocked(g,i))
def active(g,i):
    if ADS[i].get('nova_preview'):return nova.live(g,ADS[i]['nova_preview'])
    if not getattr(g,'studio_owned',False) or not unlocked(g,i):return False
    a=ADS[i]
    stage=g.studio_runs.get(a['id'])
    return stage==('live' if a['duration']=='permanent' else g.get_current_week())
def effects(g):
    if getattr(g,'studio_owned',False):
        for i,a in enumerate(ADS):
            if a['id'] in g.studio_runs and active(g,i):yield a['effects']
def price_bonus(g,key):
    return sum(e['price_bonus'] for e in effects(g) if e.get('product')==key)
class Prices(dict):
    def __init__(self,g):
        super().__init__(g.resource_prices)
        self.game=g
    def __getitem__(self,key):return super().__getitem__(key)+price_bonus(self.game,key)
    def get(self,key,default=None):return self[key] if key in self else default
    def items(self):return ((key,self[key]) for key in self)
def adjust(g,v):
    live=list(effects(g))
    if not live:return
    desired=getattr(v,'desired_gender',None)
    changed=desired!=v.gender if desired else v.is_trans
    if not changed and random.random()<sum(e.get('gender_change_points',0) for e in live)/50:
        changed=True
        if desired:v.desired_gender='Male' if v.gender=='Female' else 'Female'
        else:v.is_trans=True
    female=(v.gender=='Female')!=changed
    if not female and v.therian_animal in ('Bimbosian','Honey Bee'):
        v.therian_animal=None
        v.is_therian=False
    if v.is_therian:return
    choices=[e for e in live if 'form' in e and (changed or not e.get('changed_gender_only')) and (female or e['form'] not in ('Honey Bee','Bimbosian'))]
    roll=random.random()*max(50,sum(e['form_points'] for e in choices))
    for e in choices:
        roll-=e['form_points']
        if roll<0:
            v.therian_animal=e['form']
            v.is_therian=True
            break

def extras(game,count):
    from copy import copy
    from unittest.mock import Mock
    batch=copy(game)
    for field in ("rename_variable male_variable female_variable volunteer_canvas "
                  "selected_volunteer_label volunteer_detail_canvas ensure_volunteer_button_count "
                  "refresh_volunteer_buttons update_volunteer_pool_ui update_form_description").split():
        setattr(batch,field,Mock())
    used={v.name for v in game.volunteers}
    batch.get_daily_volunteer_pool_size=lambda:len(used)+count
    batch.generate_volunteers()
    return [v for v in batch.volunteers if v.name not in used][:count]

def studio_price(g,amount):
    from testing_tools import discounted_price
    return discounted_price(amount,getattr(g,'test_discount_percent',0))

def pay(g,i):
    if ADS[i].get('nova_preview'):return nova.switch(g,ADS[i]['nova_preview'],False)
    if not g.studio_owned or not unlocked(g,i) or active(g,i):raise ValueError('Unavailable or already active')
    a=ADS[i]
    if a['duration']=='permanent' and g.studio_runs.get(a['id'])=='off':
        g.studio_runs[a['id']]='live'
        return
    filmed=a['id'] in g.studio_runs
    cost=studio_price(g,a['run_cost' if filmed else 'film_cost'])
    if g.credits<cost:raise ValueError(f'Need {cost:,} credits')
    count=a['effects'].get('extra_volunteers',0)
    more=extras(g,count) if filmed and count else []
    g.credits-=cost
    g.studio_runs[a['id']]=('live' if a['duration']=='permanent' else g.get_current_week()) if filmed else 'filmed'
    if more:
        g.volunteers.extend(more)
        g.ensure_volunteer_button_count(len(g.volunteers))
        g.refresh_volunteer_buttons()
        g.update_volunteer_pool_ui()
def toggle_campaign(g,i):
    a=ADS[i]
    if a['duration']=='permanent' and active(g,i):
        g.studio_runs[a['id']]='off'
    else:
        pay(g,i)

def describe(a):
    if a.get('nova_preview'):return list(nova.LINES[a['nova_preview']-1])
    e=a['effects']
    lines=[]
    if 'product' in e:lines.append(f"{e['product']} +{e['price_bonus']} credits each")
    if 'form' in e:lines.append(f"{e['form']} +{e['form_points']} pts"+(' (trans)' if e.get('changed_gender_only') else ''))
    if 'extra_volunteers' in e:lines.append(f"+{e['extra_volunteers']} volunteers per day")
    if 'gender_change_points' in e:lines.append(f"Different desired gender +{e['gender_change_points']} pts")
    return lines
def matching(query,selected):
    result=[]
    for i,a in enumerate(ADS):
        e=a['effects']
        kinds=set()
        if a.get('nova_preview'):kinds.update(({0,1,2},{3},{0,2},{3},{0},{0,3})[a['nova_preview']-1])
        if 'product' in e:kinds.add(3)
        if 'form' in e:kinds.add(2 if e.get('changed_gender_only') else 1)
        if 'extra_volunteers' in e or 'gender_change_points' in e:kinds.add(0)
        text=' '.join([a['title'],a['id'],a['duration'],*describe(a),*a['requires'],*(TYPES[n] for n in kinds)]).lower().replace('_','').replace(' ','')
        if (not selected or selected & kinds) and all(q in text for q in query.lower().split()):result.append(i)
    return result

def label(parent,text="",size=10,color=CREAM,bold=False,**kw):
    return tk.Label(parent,text=text,font=("Segoe UI",size,"bold" if bold else "normal"),
                    bg=parent["bg"],fg=color,bd=0,anchor="w",**kw)

def btn(p,text,cmd,color=VIOLET):
    return tk.Button(p,text=text,command=cmd,bg=color,fg="white",activebackground="#ad67c8",
                     activeforeground="white",disabledforeground=MUTED,relief="flat",bd=0,
                     font=("Segoe UI",10,"bold"),cursor="hand2",padx=10,pady=6)

def poster_size(space):
    # Keep small panels readable and leave breathing room on larger ones.
    return min(440,space-max(0,min(40,(space-260)//4)))

def geometry(w,h):
    # Reserve header and navigation before fitting the poster and controls.
    available=h-102
    if w>=570 and available>=210 and w-286>available-96:
        size=poster_size(min(available,w-286))
        iw=min(420,w-size-22)
        ix=(w-size-iw-12)//2
        rw=min(iw,(available-102)*4//3)
        rh=rw*3//4
        iy=58+(available-rh-100)//2+rh+8
        return ix+iw+12,58+(available-size)//2,size,ix,iy,iw,(rw,rh)
    size=poster_size(max(1,min(w-10,available-96)))
    y=58+(available-size-96)//2
    iw=min(480,w-10)
    return (w-size)//2,y,size,(w-iw)//2,y+size+4,iw,None

TYPES=("Pool","Desired form","Trans form","Sales")

class Office:
    def __init__(self,r,game):
        self.game=game
        self.last_state=None
        self.r=r
        if isinstance(r,(tk.Tk,tk.Toplevel)):
            r.title("Trans-Farm | Advertising Office")
            r.geometry(f"{min(1080,max(410,r.winfo_screenwidth()-830))}x{min(760,max(340,r.winfo_screenheight()-320))}")
            r.minsize(360,280)
        r.configure(bg=BG)
        
        self.pic=Image.open(ART/"office.png") if Image else tk.PhotoImage(file=str(ART/"office.png"))
        self.index=next(iter(available(game)),0)
        self.alt=False
        self.pending=None
        self.last=None
        self.office_size=None
        def button(title,command,color=VIOLET):
            widget=btn(r,title,command,color)
            widget.configure(font=("Segoe UI",-14,"bold"),padx=2,pady=1)
            return widget
        self.balance=label(r,"",-14,GOLD,True)
        self.test=button("Details",self.sample,"#38795d")
        self.reset_button=button("Live",self.reset,MID)
        self.back=button("‹ Back",lambda:self.move(-1))
        self.next=button("Next ›",lambda:self.move(1))
        self.count=label(r,"",-14,MUTED,True)
        self.count.configure(anchor="center")
        self.title=label(r,"",-17,GOLD,True)
        self.title.configure(anchor="center")
        self.art=tk.Label(r,bg=BG,bd=0,padx=0,pady=0)
        self.office=tk.Label(r,bg=BG,bd=0,padx=0,pady=0)
        self.odds=label(r,"",-14,MINT,True)
        self.price=label(r,"",-14,CREAM)
        self.status=label(r,"",-13,MUTED)
        for item in (self.odds,self.price,self.status):item.configure(anchor="center")
        self.action=button("",lambda:nova.run_button(self))
        self.switch=button("Alt art",lambda:nova.run_button(self,True),MID)
        self.matches=list(available(game))
        self.query=tk.StringVar(master=r)
        self.search_label=label(r,"Search",-13,MUTED,True)
        self.search=tk.Entry(r,textvariable=self.query,font=("Segoe UI",-14),bg=CREAM,fg=BG,relief="flat")
        self.clear=button("Clear",self.clear_filters,MID)
        self.flags=[tk.BooleanVar(master=r) for _ in TYPES]
        self.checks=[tk.Checkbutton(r,text=t,variable=v,command=self.apply_filters,
                     font=("Segoe UI",-12),bg=PANEL,fg=CREAM,selectcolor=VIOLET,
                     activebackground=MID,activeforeground="white",bd=0,padx=0,
                     highlightthickness=0,cursor="hand2") for t,v in zip(TYPES,self.flags)]
        self.query.trace_add("write",self.apply_filters)
        self.search.bind("<Escape>",lambda e:self.clear_filters())
        self.search.bind("<Return>",lambda e:r.focus_set())
        self.refresh()
        r.bind("<Configure>",self.resize,add="+")
        r.bind("<Left>",lambda e:self.move(-1),add="+")
        r.bind("<Right>",lambda e:self.move(1),add="+")

        # Keep wheel events local, even when another game panel uses bind_all.
        self.wheel_total=0
        self.wheel_reset=None
        self.wheel_unit=1 if r.tk.call("tk","windowingsystem")=="aqua" else 120
        for widget in (r,*r.winfo_children()):
            for event in ("<MouseWheel>","<Button-4>","<Button-5>"):
                widget.bind(event,self.scroll_campaign,add="+")

    def clear_wheel(self):
        self.wheel_total=0
        self.wheel_reset=None

    def scroll_campaign(self,event):
        number=getattr(event,"num",None)
        delta={4:120,5:-120}.get(number,getattr(event,"delta",0))
        if not delta:return "break"
        if self.wheel_reset is not None:self.r.after_cancel(self.wheel_reset)
        if self.wheel_total*delta<0:self.wheel_total=0
        self.wheel_total+=delta
        self.wheel_reset=self.r.after(250,self.clear_wheel)
        if abs(self.wheel_total)>=self.wheel_unit:
            self.wheel_total=0
            self.move(-1 if delta>0 else 1)
        return "break"

    def clear_filters(self):
        for flag in self.flags:flag.set(False)
        self.query.set("")
        self.r.focus_set()

    def apply_filters(self,*_):
        selected={n for n,v in enumerate(self.flags) if v.get()}
        self.matches=[i for i in matching(self.query.get(),selected) if unlocked(self.game,i)]
        if self.matches and self.index not in self.matches:self.index=self.matches[0]
        self.refresh()

    def move(self,step):
        if len(self.matches)<2:return
        self.index=self.matches[(self.matches.index(self.index)+step)%len(self.matches)]
        self.refresh()

    def swap(self):
        self.alt=not self.alt
        self.layout()

    def resize(self,event):
        if event.widget is not self.r:return
        if self.pending is not None:self.r.after_cancel(self.pending)
        self.pending=self.r.after_idle(self.finish_resize)

    def finish_resize(self):
        self.pending=None
        self.layout()

    def layout(self):
        w,h=self.r.winfo_width(),self.r.winfo_height()
        if w<100 or h<120:return
        def put(widget,x,y,width,height):
            widget.place(x=x,y=y,width=width,height=height)
        put(self.balance,7,2,w-181,28)
        put(self.test,w-170,2,99,28)
        put(self.reset_button,w-66,2,61,28)
        put(self.back,5,h-37,86,33)
        put(self.next,w-91,h-37,86,33)
        put(self.count,92,h-37,w-184,33)
        wide=w>=720
        extra=32 if wide else 62
        end=w-425 if wide else w
        put(self.search_label,6,34,52,26)
        put(self.search,60,34,end-129,26)
        put(self.clear,end-64,34,59,26)
        span=425 if wide else w
        for n,check in enumerate(self.checks):
            bounds=[0,.18,.50,.79,1]
            put(check,w-span+int(span*bounds[n])+1,34 if wide else 64,int(span*(bounds[n+1]-bounds[n]))-2,26)
        put(self.title,3,32+extra,w-6,25)
        if not self.matches:
            for widget in (self.office,self.art,self.price,self.status,self.action,self.switch,self.odds):
                widget.place_forget()
            return
        x,y,size,ix,iy,iw,room=geometry(w,h-extra)
        y+=extra
        iy+=extra
        put(self.art,x,y,size,size)
        if room:
            rw,rh=room
            put(self.office,ix+(iw-rw)//2,iy-rh-8,rw,rh)
            if room!=self.office_size:
                if Image:
                    self.scene=ImageTk.PhotoImage(self.pic.resize(room,getattr(Image,"Resampling",Image).LANCZOS),master=self.r)
                else:
                    import math
                    self.scene=self.pic.subsample(max(1,math.ceil(max(self.pic.width()/rw,self.pic.height()/rh))))
                self.office.configure(image=self.scene)
                self.office_size=room
        else:self.office.place_forget()
        put(self.odds,ix,iy,iw,20)
        put(self.price,ix,iy+20,iw,20)
        put(self.status,ix,iy+40,iw,19)
        a=ADS[self.index]
        poster=a["image"]
        alternate="alternate" in a
        import nova_beyond as campaigns
        number=a.get('nova_preview')
        if number:
            locked=bool(campaigns.missing(self.game,number))
            self.switch.configure(text='Permanent',state='disabled' if locked or campaigns.live(self.game,number) else 'normal')
            put(self.switch,ix,iy+61,96,31)
        elif alternate:
            self.switch.configure(text="Alt art",state='normal')
            put(self.switch,ix,iy+61,68,31)
            if self.alt:poster=a["alternate"]
        else:self.switch.place_forget()
        gap=100 if number else 73 if alternate else 0
        put(self.action,ix+gap,iy+61,iw-gap,31)
        # Nova Studio viewport v2
        from nova_framing import frame_for, viewport
        nova = frame_for(a)
        focus = nova
        cache_key = (poster,size,focus,nova,locked if number else False)
        if cache_key == self.last:return

        def toggle_view(event):
            from nova_framing import show_poster
            a = ADS[self.index]
            nova = frame_for(a)
            show_poster(self.r, ART/'NovaPreviews'/f'{nova}-full.png', a['title'])
        self.art.configure(cursor='hand2' if nova else '')
        if nova:
            if not getattr(self,"_nova_bound",False):self.art.bind('<Button-1>',toggle_view)
        elif getattr(self,'_nova_bound',False):
            self.art.unbind('<Button-1>')
        self._nova_bound = bool(nova)
        source = ART/'campaigns'/poster
        if focus:
            clean = ART/'NovaPreviews'/f'{focus}.png'
            if clean.is_file():
                source = clean
        if Image:
            with Image.open(source) as src:
                picture=src.convert("RGB")
                if focus:
                    left,top,side=viewport(focus,*picture.size)
                    picture=picture.crop((left,top,left+side,top+side))
                    if number and locked:picture=picture.convert('L').convert('RGB')
                picture.thumbnail((size,size),getattr(Image,"Resampling",Image).LANCZOS)
                self.photo=ImageTk.PhotoImage(picture,master=self.r)
        else:
            src=tk.PhotoImage(master=self.r,file=str(source))
            if focus:
                left,top,side=viewport(focus,src.width(),src.height())
                square=tk.PhotoImage(master=self.r,width=side,height=side)
                self.r.tk.call(str(square),'copy',str(src),'-from',left,top,left+side,top+side)
                src=square
            elif nova:
                edge=max(src.width(),src.height())
                square=tk.PhotoImage(master=self.r,width=edge,height=edge)
                self.r.tk.call(str(square),'copy',str(src),'-to',(edge-src.width())//2,(edge-src.height())//2)
                src=square
            # Nearest-neighbor fit for standard Tk installations without Pillow.
            temp=tk.PhotoImage(master=self.r,width=size,height=src.height())
            self.photo=tk.PhotoImage(master=self.r,width=size,height=size)
            for dest in range(size):
                col=dest*src.width()//size
                self.r.tk.call(str(temp),"copy",str(src),"-from",col,0,col+1,src.height(),"-to",dest,0)
            for dest in range(size):
                row=dest*src.height()//size
                self.r.tk.call(str(self.photo),"copy",str(temp),"-from",0,row,size,row+1,"-to",0,dest)
        self.art.configure(image=self.photo)
        self.last=cache_key

    def refresh(self):
        g=self.game
        self.balance.configure(text=f"{int(g.credits):,} farm credits")
        for b in (self.next,self.back):b.configure(state='normal' if len(self.matches)>1 else 'disabled')
        self.test.configure(state='normal' if self.matches else 'disabled')
        if not self.matches:
            self.title.configure(text="No matches • Clear filters to see all")
            self.count.configure(text="0 matches")
            self.layout()
            return
        i=self.index
        a=ADS[i]
        on=active(g,i)
        weekly=a['duration']=='weekly'
        filmed=a['id'] in g.studio_runs
        self.title.configure(text=a['title'],fg=GOLD)
        self.count.configure(text=f"{self.matches.index(i)+1} / {len(self.matches)}   •   {sum(active(g,j) for j in available(g))} on air")
        lines=describe(a)
        self.odds.configure(text=lines[0])
        if a.get('nova_preview'):
            nova.configure(self,a)
            self.layout()
            return
        self.price.configure(text=f"Film {studio_price(g,a['film_cost']):,}   •   {'Weekly run' if weekly else 'Launch'} {studio_price(g,a['run_cost']):,}")
        off=not weekly and g.studio_runs.get(a['id'])=='off'
        status=('Through day '+str(g.get_current_week()*7) if weekly else
                'On air' if on else 'Off air • Bonus inactive' if off else 'Permanent')
        self.status.configure(text=status+(' • '+lines[1] if len(lines)>1 else ''))
        if on:action=f'On air • Next run week {g.get_current_week()+1}' if weekly else 'Take off air'
        elif off:action='Resume • Free'
        elif filmed:action=f"Run • {studio_price(g,a['run_cost']):,}"
        else:action=f"Film • {studio_price(g,a['film_cost']):,}"
        self.action.configure(text=action,state='disabled' if on and weekly else 'normal',
                              bg='#984539' if on and not weekly else '#38795d' if filmed else VIOLET)
        self.layout()
    def sample(self):
        if self.matches and ADS[self.index].get('nova_preview'):
            a=ADS[self.index]
            return messagebox.showinfo(a['title'],nova.details(self.game,a['nova_preview']),parent=self.r)
        a=ADS[self.index]
        lines=describe(a)
        if 'form' in a['effects']:lines.append('Points apply to eligible new volunteers.')
        if 'product' in a['effects']:
            p=a['effects']['product']
            lines.append(f"Current price per unit: {self.game.resource_prices.get(p,0)}")
        lines.append('Film once. '+('Run once each week until the week ends.' if a['duration']=='weekly' else 'Pay once to launch. Take off air to stop the bonus. Resume for free whenever you like.'))
        messagebox.showinfo(a['title'],'\n'.join(lines),parent=self.r)
    def reset(self):
        messagebox.showinfo('Active campaigns','\n'.join(a['title'] for i,a in enumerate(ADS) if active(self.game,i)) or 'No campaigns running.',parent=self.r)
    def buy(self,i):
        if i not in self.matches:return
        try:toggle_campaign(self.game,i)
        except ValueError as ex:self.status.configure(text=str(ex));return
        self.refresh()
        self.game.update_ui()
    def sync(self):
        g=self.game
        state=(getattr(g,"test_discount_percent",0),available(g),g.get_current_week(),int(g.credits),tuple(g.studio_runs.items()))
        if nova.done(g):state+=(g.current_day,tuple(nova.missing(g,n) for n in (1,2,4,5)))
        if self.last_state!=state:
            self.last_state=state
            self.apply_filters()

def buy_studio(g):
    if g.studio_owned:return
    cost=studio_price(g,COST)
    if g.credits<cost:
        messagebox.showinfo(STUDIO['name'],f'Need {cost:,} credits.',parent=g.root)
        return
    g.credits-=cost
    g.studio_owned=True
    g.update_ui()

def sync(g):
    owned=getattr(g,'studio_owned',False)
    if hasattr(g,'studio_upgrade'):
        g.studio_upgrade.config(text=STUDIO['name']+'\n'+('Purchased' if owned else f'{studio_price(g,COST):,} credits\nUnlock recruitment and sales campaigns'),state='disabled' if owned else 'normal')
    if not hasattr(g,'studio_tab'):return
    if g.studio_visible!=owned:
        g.studio_visible=owned
        if owned:g.studio_tab.grid(row=0,column=g.studio_col,sticky='ew',padx=2)
        else:
            g.studio_tab.grid_remove()
            if getattr(g,'current_center_page','')=='Advertising':g.show_center_page('Farmhands')
        g.studio_tab.master.grid_columnconfigure(g.studio_col,weight=int(owned))
    if owned and getattr(g,'current_center_page','')=='Advertising' and hasattr(g,'studio_office'):g.studio_office.sync()

def install(cls):
    save,load,ui=cls.build_save_data,cls.apply_loaded_save_data,cls.update_ui
    build,show,pool=cls.build_center_panel,cls.show_center_page,cls.get_daily_volunteer_pool_size
    init=cls.__init__
    def start(g,*args,**kw):
        g.studio_owned=False
        g.studio_runs={}
        init(g,*args,**kw)
        sync(g)
    def save_game(g,*args,**kw):
        data=save(g,*args,**kw)
        data['advertising_studio']=dict(owned=g.studio_owned,runs=dict(g.studio_runs))
        return data
    def load_game(g,data,*args,**kw):
        raw=data.get('advertising_studio') or {}
        if not isinstance(raw,dict):raw={}
        g.studio_owned=raw.get('owned') is True
        runs=raw.get('runs')
        g.studio_runs={k:v for k,v in runs.items() if v in ('live','filmed','off') or (type(v)==int and v>0)} if isinstance(runs,dict) else {}
        result=load(g,data,*args,**kw)
        if not isinstance(g.resource_prices,Prices):g.resource_prices=Prices(g)
        sync(g)
        if hasattr(g,'studio_office'):g.studio_office.apply_filters()
        return result
    def update(g,*args,**kw):
        result=ui(g,*args,**kw)
        sync(g)
        return result
    def build_panel(g,*args,**kw):
        result=build(g,*args,**kw)
        if not isinstance(g.resource_prices,Prices):g.resource_prices=Prices(g)
        ref=g.center_tab_buttons['Farmhands']
        bar=ref.master
        g.studio_col=max(3,bar.grid_size()[0])
        g.studio_visible=False
        g.studio_tab=tk.Button(bar,text='Advertising',command=lambda:g.show_center_page('Advertising'),bg=g.colors['panel'],fg='white',relief='flat',font=ref.cget('font'),pady=5)
        g.center_tab_buttons['Advertising']=g.studio_tab
        sync(g)
        return result
    def show_page(g,name):
        if name!='Advertising' or not g.studio_owned:return show(g,'Farmhands' if name=='Advertising' else name)
        if hasattr(g,'fab_cancel_drag'):g.fab_cancel_drag()
        if not hasattr(g,'studio_office'):
            if errors:messagebox.showwarning('Skipped campaign files','\n'.join(errors),parent=g.root)
            page=tk.Frame(g.center_page_host,bg=BG)
            g.studio_office=Office(page,g)
            page.grid(row=0,column=0,sticky='nsew')
        g.current_center_page=name
        g.studio_office.apply_filters()
        g.studio_office.r.tkraise()
        for k,b in g.center_tab_buttons.items():b.config(bg=g.colors['accent' if k==name else 'panel'],fg='white')
    cls.__init__=start
    cls.build_save_data=save_game
    cls.apply_loaded_save_data=load_game
    cls.update_ui=update
    cls.build_center_panel=build_panel
    cls.show_center_page=show_page
    cls.get_daily_volunteer_pool_size=lambda g:pool(g)+sum(e.get('extra_volunteers',0) for e in effects(g))

    if (ROOT/'end_day_cheat.py').is_file() and hasattr(cls,'open_cheat_menu'):
        import end_day_cheat
        end_day_cheat.install(cls)
