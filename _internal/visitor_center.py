import nova_beyond as nova
import wool
import visitor_notices as notices
import visitor_recruit_tags as recruit_tags  # Visitor Results test
import concerts
import farm_rack_effects as sin_bonus
import farm_commissions as commissions
import sys, random, json, os, math

from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox
from types import SimpleNamespace
from copy import deepcopy
ROOT=Path(__file__).resolve().parent
ART=ROOT/'assets'/'VisitorCenter'
DATA=ROOT/'data'/'VisitorCenter'
COST=max(0,int(json.loads((DATA/'settings.json').read_text(encoding='utf8'))['cost']))
BOOKS=sorted((ART/'Covers').glob('*.png'))
ROWS=json.loads((DATA/'attractions.json').read_text(encoding='utf8'))
ICONS=json.loads((DATA/'attraction-art.json').read_text(encoding='utf8'))
def attraction_art(name):
    return ART/'Attractions'/ICONS.get(name,'farm-walk.png')
def inspect_art(parent,name):
    win=tk.Toplevel(parent)
    win.title(name)
    win.configure(bg=BG)
    label(win,name,GOLD)
    size=min(440,win.winfo_screenwidth()-40,win.winfo_screenheight()-135)
    win.picture=photo(attraction_art(name),size,size)
    pic=tk.Label(win,image=win.picture,bg=BG,cursor='hand2')
    pic.pack(padx=8,pady=4)
    pic.bind('<Button-1>',lambda e:win.destroy())
    tk.Button(win,text='Back to attractions',command=win.destroy,bg=GREEN,fg=FG,relief='flat',pady=6).pack(fill='x',padx=8,pady=6)
    win.bind('<Escape>',lambda e:win.destroy())
    win.focus_set()
TAG='Visitor Center Volunteer'
TAB='Visitor Center'
BG='#14282a'; FG='#fff3d6'; GOLD='#ffcd79'; GREEN='#176c60'; DARK='#243f40'
def fresh():
    return dict(version=3,pending={},open=False,fees=[25,100],access={},visits={},sales={},forms={},tickets=[0,0],earned=0,total=0,recruits=0,clock=0,day=0,last='',yesterday={})
def staff_types(g):
    staff={m.form_name for m in g.farm_members}
    staff.add(getattr(getattr(g,'player_member',None),'form_name',None))
    for key in getattr(g,'hired_managers',()):
        staff.add(managers.get(key,{}).get('form') or key)
    return staff
managers={}
def visible(g):
    types=staff_types(g)
    return [r for r in ROWS if not r[1] or r[1] in types]
def needs(g,row):
    _,species,_,_,flag=row
    staff=staff_types(g)
    return ', '.join(x for x in (species if species and species not in staff else '',flag.replace('_unlocked','').replace('_',' ') if flag and not getattr(g,flag,False) else '') if x)
def mode(g,row):
    return g.vc['access'].get(row[0],'Buy' if row[3] else 'Public')
def products(value):
    """Accept both older single-product rows and lists."""
    return tuple(dict.fromkeys(k for k in ([value] if isinstance(value,str) else value) if k))
def available(g):
    return [r for r in ROWS if not needs(g,r) and mode(g,r) in ('Public','VIP')]
def status(g):
    s=g.vc
    if not s['open']:return 'Closed • Press Open center to admit guests'
    if not available(g):return 'No open attractions • Set an attraction to Public or VIP'
    if getattr(g,'game_paused',False):return 'Paused • Resume the game to admit guests'
    return f"Open • Next group in {max(1,math.ceil(25-s['clock']))}s   |   {s['last'] or 'Waiting for the first group'}"
def arrive(g):
    s=g.vc
    if not g.visitor_owned or not s['open']:return
    pool=available(g)
    if not pool:return
    vip=[r for r in pool if mode(g,r)=='VIP']
    public=[r for r in pool if mode(g,r)=='Public']
    premium=bool(vip) and random.random()<min(1,min(.85,38/s['fees'][1])*(1.25 if nova.live(g,5) else 1))
    if not public:premium=True
    options=pool if premium else public
    name,form,item,*_=random.choice(options)
    amount=wool.revenue(g,s['fees'][int(premium)])
    s['tickets'][int(premium)]+=1
    s['earned']+=amount;s['total']+=amount;g.credits+=amount
    s['last']=('VIP' if premium else 'Standard')+' · '+name+'  +'+str(amount)
    commissions.on_guest(g)
    on_rack = commissions.displayed(g)
    if on_rack and random.random() < commissions.SALE_CHANCE:
        sold = random.choice(on_rack)
        s.setdefault('issue_sales', {})[sold] = s.get('issue_sales', {}).get(sold, 0) + 1
        copy_price = wool.revenue(g,10)
        g.credits += copy_price
        income=s.setdefault("issue_income",{})
        income[sold]=income.get(sold,10*(s['issue_sales'][sold]-1))+copy_price
        s['last'] += ' · ' + commissions.magazine_title(sold) + f' +{copy_price} cr'
    for key in products(item):s['pending'][key]=s['pending'].get(key,0)+1
    for field,key in [('visits',name),('forms',form)]:
        if key:s[field][key]=s[field].get(key,0)+1
def tick(g,seconds):
    s=g.vc
    if not s['open'] or getattr(g,'game_paused',False) or not available(g):return
    s['clock']+=seconds
    while s['clock']>=25-1e-9:
        s['clock']=max(0,s['clock']-25)
        concerts.booking(g)
        group_size = random.randint(1,5)
        extra = sin_bonus.extra_guests(g)
        whole = int(extra)
        group_size += whole
        if extra > whole and random.random() < round(extra - whole, 8):
            group_size += 1
        if nova.live(g,5):group_size+=3
        for _ in range(group_size):arrive(g)

def report(g,day):
    s=g.vc
    lines=[f"{sum(s['tickets'])} guests   •   {s['tickets'][1]} VIP   •   {s['earned']:,} credits   •   {s['recruits']} new volunteers",
           "Attractions visited", "   ·   ".join(f"{k} × {v}" for k,v in sorted(s['visits'].items())) or "None",
           f"Day {day+1} sale price bonuses", "   ·   ".join(f"{k} +{v:g}%" for k,v in sorted(s['sales'].items())) or "None"]
    if wool.complete(g):
        lines.insert(1, f"Clothing Brand Royalties   •   {wool.BRAND}   +{s['fashion_last']:,} cr")
        lines.insert(2, f"Visitor revenue bonuses included in sales and tickets   +{s.get('fashion_extra',0):,} cr")
    for issue, copies in s.get('issue_sales', {}).items():
        lines.append(f'{commissions.magazine_title(issue)} · {copies} copies · {s.get("issue_income",{}).get(issue,10*copies)} credits')
    if s.get('concert_day') == day:
        lines.append(s['concert_note'])
    return '\n'.join(lines)

def ledger(g,parent,day):
    text=getattr(g,'vc_reports',{}).pop(day,None)
    if not text:return
    box=tk.Frame(parent,bg=DARK,padx=10,pady=8)
    box.pack(fill='x',padx=8,pady=6)
    tk.Label(box,text="VISITOR CENTER",bg=DARK,fg=GOLD,font=('Arial',12,'bold')).pack(anchor='w')
    body=tk.Label(box,text=text,bg=DARK,fg=FG,justify='left',anchor='w',wraplength=460,font=('Arial',10))
    body.pack(fill='x')
    box.bind('<Configure>',lambda e:body.config(wraplength=max(100,e.width-24)))
def rollover(g):
    s=g.vc
    if s['day']==g.current_day:return
    s['day']=g.current_day
    s['yesterday']=dict(s['forms'])
    s['recruits']=nova.recruits(g,random.randint(1,5)) if sum(s['tickets']) else 0
    s['sales']={k:min(100,n) for k,n in s['pending'].items()}
    if not hasattr(g,'vc_reports'):g.vc_reports={}
    wool.settle(g,g.current_day-1)
    g.vc_reports[g.current_day-1]=report(g,g.current_day-1)
    s.update(issue_income={},fashion_extra=0,issue_sales={},pending={},visits={},tickets=[0,0],earned=0,last='',sin_extra_guests=0)
    s['forms']={p:round(v*.9,2) for p,v in s['forms'].items() if v>=.1}
def boost(g,key,field='sales'):return min(100,g.vc[field].get(key,0))
def preference(g,v,visitor):
    weights=dict(g.vc['forms'])
    if visitor:weights.update(g.vc['yesterday'])
    eligible={k:n for k,n in weights.items() if n and (k not in ('Honey Bee','Bimbosian') or (v.desired_gender or v.gender)=='Female') and (k!='Bimbosian' or 'Bimbosian' in g.hired_managers)}
    if eligible and random.random() < (0.85 if visitor else min(.7,sum(eligible.values())/100)):
        v.is_therian=True
        v.therian_animal=random.choices(list(eligible),weights=list(eligible.values()))[0]
    sin_bonus.apply_shelf_preferences(g,v)

def photo(path,w,h):
    try:
        from PIL import Image,ImageTk
        with Image.open(path) as im:
            im.thumbnail((w,h),getattr(Image,'Resampling',Image).LANCZOS)
            return ImageTk.PhotoImage(im)
    except ImportError:
        im=tk.PhotoImage(file=str(path))
        return im.subsample(max(1,math.ceil(max(im.width()/w,im.height()/h))))
def book(parent,i):
    win=tk.Toplevel(parent);win.configure(bg=BG);win.geometry('%dx%d'%(int(win.winfo_screenwidth()*.8),int(win.winfo_screenheight()*.82)))
    bar=tk.Frame(win,bg=BG);bar.pack(fill='x')
    cv=tk.Canvas(win,bg='#10191c',highlightthickness=0,cursor='fleur');cv.pack(fill='both',expand=True)
    def show(step=0,zoom=False):
        nonlocal i
        i=(i+step)%10
        win.title(BOOKS[i].stem[3:].replace('-',' '))
        w,h=cv.winfo_width(),cv.winfo_height()
        cv.img=photo(BOOKS[i],*( (4096,4096) if zoom else (max(1,w),max(1,h))))
        cv.delete('all');cv.create_image(max(w,cv.img.width())//2,max(h,cv.img.height())//2,image=cv.img)
        cv.config(scrollregion=(0,0,max(w,cv.img.width()),max(h,cv.img.height())))
        cv.xview_moveto(0);cv.yview_moveto(0)
    for t,f in [('‹ Back',lambda:show(-1)),('Fit',show),('100% · drag to pan',lambda:show(0,True)),('Next ›',lambda:show(1)),('Close',win.destroy)]:btn(bar,t,f)
    cv.bind('<ButtonPress-1>',lambda e:cv.scan_mark(e.x,e.y));cv.bind('<B1-Motion>',lambda e:cv.scan_dragto(e.x,e.y,gain=1))
    win.bind('<Escape>',lambda e:win.destroy());cv.bind('<Configure>',lambda e:show())
def btn(p,t,cmd,color=GREEN):
    b=tk.Button(p,text=t,command=cmd,bg=color,fg=FG,activebackground=GOLD,relief='flat',font=('Arial',10,'bold'),padx=6,pady=5,cursor='hand2')
    b.pack(side='left',padx=2,pady=2);return b
def label(p,t,color=FG):
    l=tk.Label(p,text=t,bg=BG,fg=color,font=('Arial',10,'bold'),pady=3);l.pack();return l
class Center(tk.Frame):
    def __init__(self,p,g,demo=False):
        super().__init__(p,bg=BG);self.g=g;self.demo=demo;self.thumbs={};self.view='Lobby'
        top=tk.Frame(self,bg=BG);top.pack()
        self.b=btn(top,'Open',self.toggle)
        self.back=btn(top,'Lobby',lambda:self.page('Lobby'),DARK)
        self.back.config(width=7)
        for t in ['Attractions','Tickets','Results']:btn(top,t,lambda x=t:self.page(x),DARK)
        self.commissions_button = btn(top, commissions.tab_title(g), lambda: self.page('Commissions'), DARK)
        self.update_commission_notice()
        if not demo:
            btn(top, 'Back to farm', lambda: g.show_center_page('Farmhands'), DARK)
        self.info=label(self,'',GOLD)
        self.arrivals=label(self,'',FG)
        self.body=tk.Frame(self,bg=BG);self.body.pack(fill='both',expand=True)
        self.page('Lobby');self.refresh()
    def toggle(self):
        s=self.g.vc;s['open']=not s['open'];self.refresh_info()
    def update_commission_notice(self):
        pending = commissions.state(self.g)['pending'] if self.g.visitor_owned else []
        notices.mark(self.commissions_button, notices.update(self.g, 'commissions', pending, self.view == 'Commissions'))

    def refresh_info(self):
        g=self.g;s=g.vc
        self.b.config(text='Close center' if s['open'] else 'Open center',bg='#9b483b' if s['open'] else GREEN)
        self.update_commission_notice()
        if self.view == 'Lobby':
            self.rack.update_notice()
        title = commissions.tab_title(g)
        if self.commissions_button.cget('text') != title:
            self.commissions_button.config(text=title)
            if self.view == 'Commissions':
                self.page('Commissions')
        if self.view == 'Request':
            commissions.refresh_quote(self)
        self.arrivals.config(text=status(g))
        self.info.config(text=f"Day {g.current_day}   •   {g.credits:,.0f} cr   |   {sum(s['tickets'])} guests   +{s['earned']} cr   |   {s['recruits']} recruits")
    def refresh(self):
        if self.winfo_ismapped():
            self.refresh_info()
            self.sync_view()
        self.after(850,self.refresh)
    def sync_view(self):
        g=self.g;s=g.vc
        if self.view=='Lobby' and self.rack.drawer:
            listed = tuple(key for key in commissions.MAGAZINES if commissions.for_sale(g,key))
            if getattr(self.rack, 'listed_issues', None) != listed:
                self.rack.listed_issues = listed
                self.rack.draw()
        if self.view=='Attractions':
            if [r for r,_,_ in self.lines]!=visible(g):
                self.view=None
                return self.page('Attractions',True)
            for row,b,caption in self.lines:
                name,_,item,cost,_=row
                missing=needs(g,row);m=mode(g,row)
                cost=price(g,cost) if m=='Buy' else 0
                state=(missing,m,cost)
                if getattr(b,'last_state',None)!=state:
                    b.config(text='Locked' if missing else f'Buy {cost}' if m=='Buy' else m,
                             bg='#79548c' if m=='VIP' else GREEN,state='disabled' if missing else 'normal')
                    b.last_state=state
                text=name+'\n'+('Needs '+missing if missing else str(s['visits'].get(name,0))+' visits')
                if item:text+='\n'+' · '.join(products(item))
                if caption.cget('text')!=text:caption.config(text=text)
        elif self.view=='Results':
            for widget,read in self.results:
                text=read(s)
                if widget.cget('text')!=text:widget.config(text=text)
    def page(self,t,keep=False):
        y=self.scroll.yview()[0] if keep and hasattr(self,'scroll') and self.scroll.winfo_exists() else 0
        if self.view==t and t in ('Results','Attractions'):
            self.sync_view()
            return
        self.back.config(text='Lobby' if t=='Lobby' else '‹ Back')
        self.lines=[];self.results=[]
        self.view=t;g=self.g;s=g.vc
        for w in self.body.winfo_children():w.destroy()
        if t in ('Request','Receipt'):
            commissions.detail(self,t=='Receipt',photo)
            return
        if t=='Commissions':
            self.update_commission_notice()
            commissions.menu(self)
            return
        if t=='Lobby':
            from farm_commission_rack import Rack
            self.rack = Rack(self, ART, photo)
            return
        if t=='Tickets':
            label(self.body,'Admission  •  lower prices draw more visitors',GOLD)
            for i,name in enumerate(['Standard','VIP']):
                bar=tk.Frame(self.body,bg=BG);bar.pack(pady=8)
                def change(d,k=i):
                    s['fees'][k]=max(5 if k==0 else s['fees'][0]+5,min(s['fees'][1]-5 if k==0 else 500,s['fees'][k]+d));self.page('Tickets')
                btn(bar,'−',lambda f=change:f(-5));tk.Label(bar,text=f"{name}   {s['fees'][i]} cr",width=21,bg=BG,fg=FG).pack(side='left');btn(bar,'+',lambda f=change:f(5))
            label(self.body,'VIP tickets are offered when a VIP attraction is open. VIP guests can visit all open attractions.')
            return
        cv=self.scroll=tk.Canvas(self.body,bg=BG,highlightthickness=0)
        sb=ttk.Scrollbar(self.body,command=cv.yview);sb.pack(side='right',fill='y');cv.config(yscrollcommand=sb.set);cv.pack(fill='both',expand=True)
        p=tk.Frame(cv,bg=BG);wid=cv.create_window(0,0,window=p,anchor='nw')
        cv.bind('<Configure>',lambda e:cv.itemconfig(wid,width=e.width))
        p.bind('<Configure>',lambda e:cv.configure(scrollregion=cv.bbox('all')))
        if t=='Attractions':
            if concerts.acts(g):
                label(p, concerts.VENUE, GOLD)
                label(p, 'Eligible: ' + ' / '.join(concerts.acts(g)))
            label(p,'Click image to enlarge   •   Public  →  VIP  →  Closed',GOLD)
            for r in visible(g):
                line=tk.Frame(p,bg=DARK);line.pack(fill='x',padx=6,pady=2)
                name=r[0]
                if name not in self.thumbs:
                    self.thumbs[name]=photo(attraction_art(name),80,80)
                tile=tk.Button(line,image=self.thumbs[name],command=lambda key=name:inspect_art(self,key),
                               bg=DARK,activebackground=GOLD,relief='flat',bd=0,highlightthickness=0,cursor='hand2')
                tile.pack(side='left',padx=4,pady=4)
                def action(row=r):
                    key=row[0];state=mode(g,row)
                    if needs(g,row):return
                    if state=='Buy':
                        if not buy_attraction(g,row):return messagebox.showinfo('Attraction',f'Need {price(g,row[3]):,} credits.',parent=self)
                    s['access'][key]={'Buy':'Public','Public':'VIP','VIP':'Closed','Closed':'Public'}[state]
                    self.sync_view();self.refresh_info()
                b=btn(line,'',action);b.config(width=9);b.pack_configure(side='right')
                caption=tk.Label(line,bg=DARK,fg=FG,justify='left',anchor='w',wraplength=235)
                caption.pack(side='left',fill='x',expand=True)
                caption.bind('<Configure>',lambda e:e.widget.config(wraplength=max(60,e.width-6)) if e.width>66 and int(e.widget.cget('wraplength'))!=e.width-6 else None)
                self.lines.append((r,b,caption))
        else:
            def live(read,color=FG):
                self.results.append((label(p,'',color),read))
            live(lambda d:wool.summary(g),GOLD)
            live(lambda d:'Today  •  Standard %d    VIP %d'%tuple(d['tickets']),GOLD)
            live(lambda d: d.get('concert_note','Awaiting a concert booking') if d.get('concert_day') == g.current_day else 'No booking yet today')
            live(lambda d:'Magazine sales today: '+str(sum(d.get('issue_income',{}).get(k,n*10) for k,n in d.get('issue_sales',{}).items()))+' cr')
            label(p,'Active magazine modifiers — front issues only',GOLD)
            modifiers = tk.Label(p, bg=BG, fg=FG, justify='center', anchor='center', font=('Arial',10), padx=8, pady=4, wraplength=340)
            modifiers.pack(fill='x', padx=8)
            modifiers.bind('<Configure>', lambda e: e.widget.config(wraplength=max(80,e.width-16)) if int(e.widget.cget('wraplength')) != max(80,e.width-16) else None)
            self.results.append((modifiers, lambda d:recruit_tags.magazine_summary(g, commissions, sin_bonus)))
            live(lambda d:d['last'] or 'Awaiting guests')
            live(lambda d:f"Lifetime ticket income   {d['total']:,} cr")
            label(p,recruit_tags.TAG+'   •   +10% happiness after transformation',GOLD)
            label(p,'1–5 new volunteers after a day with guests.')
            for field,title in [('sales','Today’s sale prices'),('pending','Tomorrow’s sale prices'),('forms','Desired form interest')]:
                label(p,title+'   /   100% cap'+(', 10% daily decay' if field=='forms' else ''),GOLD)
                live(lambda d,k=field:'\n'.join(f'{key}   +{boost(g,key,k):g}%' for key in sorted(d[k])) or '—')

        self.sync_view()
        def wheel(w):
            w.bind('<MouseWheel>',lambda e:cv.yview_scroll(-1 if e.delta>0 else 1,'units'))
            for c in w.winfo_children():wheel(c)
        wheel(p);cv.after_idle(lambda:cv.winfo_exists() and cv.yview_moveto(y))

def price(g,cost):
    return g.test_price(cost)

def buy(g):
    if g.visitor_owned:return False
    amount=price(g,COST)
    if g.credits<amount:
        messagebox.showwarning(TAB,f"Need {amount:,} credits.",parent=g.root)
        return False
    g.credits-=amount
    g.visitor_owned=True
    sync(g)
    g.update_ui()
    return True

def buy_attraction(g,row):
    if not g.visitor_owned or needs(g,row) or mode(g,row)!='Buy':return False
    amount=price(g,row[3])
    if g.credits<amount:return False
    g.credits-=amount
    g.vc['access'][row[0]]='Public'
    return True

def sync(g):
    nova.schedule(g)
    owned=g.visitor_owned
    if owned and not getattr(g,'vc_was_owned',False):g.vc['open']=True
    g.vc_was_owned=owned
    if not owned:g.vc['open']=False
    if hasattr(g,'visitor_upgrade'):
        cost=price(g,COST)
        state=(owned,cost)
        if getattr(g,'vc_button_state',None)!=state:
            g.visitor_upgrade.config(text=TAB+'\n'+('Purchased' if owned else f'{cost:,} Credits\nWelcome guests, promote products and recruit volunteers.'),
                state='disabled' if owned else 'normal')
            g.vc_button_state=state
    if not hasattr(g,'vc_tab'):return
    if g.vc_visible!=owned:
        g.vc_visible=owned
        if owned:g.vc_tab.grid(row=0,column=g.vc_col,sticky='ew',padx=2)
        else:
            g.vc_tab.grid_remove()
            if getattr(g,'current_center_page',None)==TAB:g.show_center_page('Farmhands')
        g.vc_tab.master.grid_columnconfigure(g.vc_col,weight=int(owned))
    if not owned:g.vc['open']=False

def connect(game):
    managers.update(getattr(game,"MANAGERS",{}))
    C=game.TransFarmGame
    if (ROOT/'end_day_cheat.py').is_file() and hasattr(C,'open_cheat_menu'):
        import end_day_cheat
        end_day_cheat.install(C)
    init,build,show=C.__init__,C.build_center_panel,C.show_center_page
    save,load=C.build_save_data,C.apply_loaded_save_data
    clock,new,pool,gen,happy=C.advance_day_clock,C.start_new_volunteer_day,C.get_daily_volunteer_pool_size,C.generate_volunteers,C.get_member_happiness
    ui=C.update_ui
    def update(g,*a,**kw):
        sync(g)
        return ui(g,*a,**kw)
    class Prices(dict):
        def __init__(self,g):
            self.g=g
            super().__init__((k,dict.__getitem__(g.resource_prices,k)) for k in g.resource_prices)
        def __getitem__(self,k):
            val=super().__getitem__(k)
            if hasattr(game,'advertising_studio'):val+=game.advertising_studio.price_bonus(self.g,k)
            val*=nova.prices(self.g,k)
            if not self.g.visitor_owned:return val
            import magazine_balance
            return round(val*(1+(boost(self.g,k)+(wool.wool_percent(self.g) if k=='Wool' else 0))/100)*magazine_balance.concert_multiplier(self.g,k)*(magazine_balance.magazine_sale_multiplier(self.g,k) if k=='Man Milk' else 1),4)
        def get(self,k,default=None):return self[k] if k in self else default
        def items(self):return ((k,self[k]) for k in self)
    def setup(g,*a,**kw):
        g.visitor_owned=False;g.vc=fresh();init(g,*a,**kw);g.resource_prices=Prices(g);sync(g)
    def panel(g,*a,**kw):
        result=build(g,*a,**kw)
        ref=g.center_tab_buttons['Farmhands'];bar=ref.master
        col=max(bar.grid_size()[0],getattr(g,'studio_col',3)+1)
        b=tk.Button(bar,text=TAB,command=lambda:g.show_center_page(TAB),bg=g.colors['panel'],fg='white',relief='flat',font=ref.cget('font'),pady=5)
        g.center_tab_buttons[TAB]=g.vc_tab=b
        g.vc_col=col;g.vc_visible=False
        sync(g)
        return result
    def switch(g,name):
        page = getattr(g, 'vc_page', None)
        if name != TAB or not g.visitor_owned:
            if page is not None and page.winfo_exists():
                page.place_forget()
            return show(g, 'Farmhands' if name == TAB else name)
        if hasattr(g,'fab_cancel_drag'):g.fab_cancel_drag()
        host = g.center_page_host
        shell = g.game_shell
        if page is None or not page.winfo_exists():
            page = g.vc_page = Center(shell, g)

            def fit(event=None):
                if g.current_center_page != TAB or not page.winfo_exists():
                    return
                sw, sh = shell.winfo_width(), shell.winfo_height()
                hw, hh = host.winfo_width(), host.winfo_height()
                width, height = min(sw, round(hw * 1.5)), min(sh, round(hh * 1.5))
                left = host.winfo_rootx() - shell.winfo_rootx() - (width - hw) // 2
                top = host.winfo_rooty() - shell.winfo_rooty() - (height - hh) // 2
                page.place(x=max(0, min(left, sw-width)), y=max(0, min(top, sh-height)),
                           width=width, height=height)
            page.fit_to_host = fit
            host.bind('<Configure>', fit, add='+')
            host.bind('<Destroy>', lambda e: page.destroy() if page.winfo_exists() else None, add='+')
        g.current_center_page=TAB
        page.fit_to_host()
        page.tkraise()
        for n,b in g.center_tab_buttons.items():b.config(bg=g.colors['accent' if n==TAB else 'panel'],fg='white')
    def remember_contact(g):
        if getattr(g,'bimbosian_contact_unlocked',False):
            g.vc.setdefault('first_bimbosian_contact_day',g.current_day)

    if hasattr(C,'show_bimbosian_contact_event'):
        present_contact=C.show_bimbosian_contact_event
        def contact(g,*args,**kwargs):
            remember_contact(g)
            return present_contact(g,*args,**kwargs)
        C.show_bimbosian_contact_event=contact

    def advance(g,delta_time):
        remember_contact(g)
        remaining=max(0,float(delta_time))
        if not g.visitor_owned:return clock(g,remaining)
        while remaining>0:
            left=max(1,int(g.day_length_seconds.get()))-g.day_elapsed_seconds
            if left<=0:
                clock(g,0)
                continue
            step=min(left,remaining)
            tick(g,step)
            clock(g,step)
            remaining-=step
    def morning(g):
        if g.visitor_owned:rollover(g)
        return new(g)
    def generate(g):
        if nova.live(g,3) and 'get_daily_volunteer_pool_size' not in vars(g):g.vc['nova_pool_day']=g.current_day
        gen(g)
        if not g.visitor_owned:return
        for i,v in enumerate(g.volunteers):
            extra='get_daily_volunteer_pool_size' not in vars(g) and i>=len(g.volunteers)-g.vc['recruits']
            before=(v.therian_animal,v.desired_gender)
            preference(g,v,extra)
            nova.preferences(g,v)
            if before!=(v.therian_animal,v.desired_gender):v.backstory=g.generate_backstory(v)
            if extra:recruit_tags.mark(v)
        g.refresh_volunteer_buttons()
    def data(g,*a,**kw):
        remember_contact(g)
        d=save(g,*a,**kw);d['visitor_center']={'owned':g.visitor_owned,'state':deepcopy(g.vc)};return d
    def restore(g,data,*a,**kw):
        record=data.get('visitor_center') or {}
        g.visitor_owned=bool(record.get('owned',data.get('farm_tours_level',0)>0 or 'visitor_test' in data))
        g.vc={**fresh(),**deepcopy(record.get('state',data.get('visitor_test',{})))}
        g.vc_reports={}
        saved=record.get('state') or data.get('visitor_test') or {}
        if saved.get('version',0)<3 and g.visitor_owned:g.vc['open']=True
        g.vc['version']=3
        g.vc_was_owned=g.visitor_owned
        if 'version' not in (record.get('state') or data.get('visitor_test') or {}):
            g.vc['clock']=0
            for name,_,items,*_ in ROWS:
                n=g.vc['visits'].get(name,0)
                if n:
                    for k in products(items):g.vc['pending'][k]=g.vc['pending'].get(k,0)+n
        if not g.visitor_owned:g.vc['open']=False
        g.vc['sales'].pop('Meat',None)  # Remove obsolete v1.7 tourism bonus only.
        result=load(g,data,*a,**kw)
        remember_contact(g)
        g.resource_prices=Prices(g)
        sync(g)
        if hasattr(g,'vc_page') and g.vc_page.winfo_exists():g.vc_page.page('Lobby')
        return result
    C.update_ui=update
    C.__init__,C.build_center_panel,C.show_center_page=setup,panel,switch
    C.advance_day_clock,C.start_new_volunteer_day=advance,morning
    C.get_daily_volunteer_pool_size=lambda g:pool(g)+(g.vc['recruits'] if g.visitor_owned else 0)
    C.generate_volunteers=generate
    C.get_member_happiness=lambda g,member:happy(g,member)*(1.1 if recruit_tags.has_recruit(member) else 1)
    C.build_save_data,C.apply_loaded_save_data=data,restore
    recruit_tags.install(C)
    return Prices
