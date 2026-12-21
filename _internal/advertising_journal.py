import nova_beyond as nova
import math
import tkinter as tk
import advertising_studio as ads

TAB='Advertising'
BG='#251f30'
GOLD='#ffcf72'
CREAM='#fff3d7'
PURPLE='#8445a6'
GREEN='#337451'
def records(g):
    return [(i,a) for i,a in enumerate(ads.ADS) if a['id'] in g.studio_runs or (g.studio_owned and ads.unlocked(g,i))]
def status(g,i,a):
    if a.get('nova_preview'):return nova.status(g,a['nova_preview'])
    if a['id'] not in g.studio_runs:return 'Unfilmed'
    if not g.studio_owned or not ads.unlocked(g,i):return 'Archived'
    if ads.active(g,i):return 'On air' if a['duration']=='weekly' else 'Permanent • On air'
    return 'Expired' if type(g.studio_runs[a['id']]) is int else 'Filmed'
def label(p,s,size=11,color=CREAM,**kw):
    return tk.Label(p,text=s,bg=p['bg'],fg=color,font=('Arial',size,'bold'),**kw)
def button(p,s,cmd,color=PURPLE):
    return tk.Button(p,text=s,command=cmd,relief='flat',bg=color,fg='white',activebackground='#a765c4',activeforeground='white',font=('Arial',10,'bold'),padx=8,pady=5)
def art(p,name,size):
    path=ads.ART/'campaigns'/name
    if ads.Image:
        with ads.Image.open(path) as src:
            im=src.convert('RGBA')
            ratio=size/max(im.size)
            return ads.ImageTk.PhotoImage(im.resize(tuple(max(1,round(x*ratio)) for x in im.size),getattr(ads.Image,'Resampling',ads.Image).LANCZOS),master=p)
    im=tk.PhotoImage(master=p,file=str(path))
    return im.subsample(max(1,math.ceil(max(im.width(),im.height())/size)))
def zoom(parent,name):
    w=tk.Toplevel(parent)
    w.configure(bg='black')
    w.attributes('-fullscreen',True)
    photo=art(w,name,min(w.winfo_screenwidth(),w.winfo_screenheight()))
    panel=tk.Label(w,bg='black',image=photo,cursor='hand2')
    panel.image=photo
    panel.pack(fill='both',expand=True)
    w.bind('<Escape>',lambda e:w.destroy())
    panel.bind('<Button-1>',lambda e:w.destroy())
    w.focus_set()
class Archive:
    def __init__(self,g,window,body,state,counter):
        self.g,self.state,self.counter=g,state,counter
        self.frame=tk.Frame(body,bg=BG)
        self.group=0
        self.detail=False
        self.alt=False
        self.last=None
        self.cache={}
        self.frame.after(200,self.watch)
    def watch(self):
        if self.state['category']==TAB:
            sig=(self.frame.winfo_width(),self.frame.winfo_height(),self.g.get_current_week(),self.g.studio_owned,tuple(self.g.studio_runs.items()),tuple(i for i,a in records(self.g)),repr(self.g.archive_dates),getattr(self.g,'test_discount_percent',0))
            if sig!=self.last:
                self.last=sig
                self.draw()
        self.frame.after(350,self.watch)
    def route(self):
        if self.state['category']!=TAB:
            self.frame.place_forget()
            self.detail=False
            self.alt=False
            return False
        self.frame.place(x=0,y=0,relwidth=1,relheight=1)
        self.frame.tkraise()
        self.alt=False
        self.draw()
        return True
    def choose(self,n):
        self.group=n
        self.gallery()
    def gallery(self):
        self.detail=False
        self.state['index']=getattr(self,'page',0) if self.group==getattr(self,'oldgroup',-1) else 0
        self.draw()
    def open(self,k):
        self.state['index']=k
        self.detail=True
        self.alt=False
        self.draw()
    def swap(self):
        self.alt=not self.alt
        self.draw()
    def draw(self):
        f,g=self.frame,self.g
        for w in f.winfo_children():w.destroy()
        w=max(580,f.winfo_width())
        h=max(285,f.winfo_height())
        rows=[]
        for i,a in records(g):
            e=a['effects']
            if [True,a.get('nova_preview')==1 or 'form' in e or 'gender_change_points' in e,'product' in e or a.get('nova_preview') in (2,4),'extra_volunteers' in e or a.get('nova_preview') in (5,6)][self.group]:rows.append((i,a))
        known=[r for r in rows if r[1]['id'] in g.studio_runs]
        bar=tk.Frame(f,bg=BG)
        bar.pack(fill='x',padx=5,pady=5)
        for n,title in enumerate(('All ads','Recruitment','Sales','Events')):
            button(bar,title,lambda n=n:self.choose(n),PURPLE if self.group==n else '#493857').pack(side='left',padx=2)
        label(bar,f'{len(known)} / {len(rows)} filmed',11,GOLD).pack(side='right',padx=6)
        if not rows:
            self.counter.config(text='0 filmed')
            label(f,'No campaigns available' if g.studio_owned else 'Unlock Advertising Studio under Upgrades → Productivity.',12,wraplength=w-40).pack(expand=True)
            return
        if not known:self.detail=False
        if self.detail:
            k=self.state['index']%len(known)
            self.state['index']=k
            i,a=known[k]
            self.counter.config(text=f'{k+1} / {len(known)} filmed')
            name=a.get('alternate',a['image']) if self.alt else a['image']
            pic=art(f,name,max(100,min(w-290,h-65)))
            image=tk.Label(f,image=pic,bg=BG,cursor='hand2')
            image.image=pic
            image.pack(side='left',padx=6)
            image.bind('<Button-1>',lambda e:zoom(f,name))
            right=tk.Frame(f,bg=BG)
            right.pack(side='left',fill='both',expand=True,padx=6)
            options=tk.Frame(right,bg=BG)
            options.pack(side='bottom',fill='x',pady=5)
            button(options,'Gallery',self.gallery).pack(side='left')
            button(options,'Full screen',lambda:zoom(f,name)).pack(side='left',padx=3)
            if 'alternate' in a:button(options,'Alt art',self.swap).pack(side='left')
            date=g.archive_dates.get(a['id'],{})
            day=date.get('day')
            stamp=f"Day {day}  •  Week {(day-1)//7+1}" if day else 'Filming date unknown'
            price=f"Paid {date['paid']:,} credits" if 'paid' in date else f"Film cost {ads.studio_price(g,a['film_cost']):,}"
            wrap=max(224,w-pic.width()-46)
            label(right,a['title'],14,GOLD,wraplength=wrap).pack(pady=4)
            label(right,status(g,i,a)+'  /  '+('7 days or permanent' if a.get('nova_preview') else a['duration'].title()),10,'#93eac0').pack()
            label(right,'\n'.join([stamp,price,'Run cost '+str(ads.studio_price(g,a['run_cost'])),*ads.describe(a)]),10,wraplength=wrap).pack(pady=5)
            return
        cols=4 if w>=850 else 3
        nr=2 if h>=410 else 1
        per=cols*nr
        pages=math.ceil(len(rows)/per)
        self.page=self.state['index']%pages
        self.oldgroup=self.group
        self.state['index']=self.page
        self.counter.config(text=f'Gallery {self.page+1} / {pages}')
        grid=tk.Frame(f,bg=BG)
        grid.pack(fill='both',expand=True,padx=6,pady=4)
        for j in range(cols):grid.columnconfigure(j,weight=1,uniform='cards')
        for j in range(nr):grid.rowconfigure(j,weight=1,uniform='rows')
        size=max(65,min(w//cols-26,(h-58)//nr-64))
        if len(self.cache)>65:self.cache.clear()
        for j,(i,a) in enumerate(rows[self.page*per:(self.page+1)*per]):
            seen=a['id'] in g.studio_runs
            card=tk.Frame(grid,bg='#393045',highlightthickness=2,highlightbackground=GOLD if ads.active(g,i) else '#645271')
            card.grid(row=j//cols,column=j%cols,sticky='nsew',padx=3,pady=3)
            label(card,status(g,i,a),9,'#92e6b2' if ads.active(g,i) else '#d6badf').pack(side='bottom')
            label(card,a['title'],9,wraplength=w//cols-24).pack(side='bottom')
            if seen:
                key=(a['image'],size)
                if key not in self.cache:self.cache[key]=art(f,*key)
                b=tk.Button(card,image=self.cache[key],bg=card['bg'],relief='flat',bd=0,cursor='hand2',command=lambda k=known.index((i,a)):self.open(k))
                b.pack(expand=True)
            else:label(card,'?',34,'#a691b6').pack(expand=True)

def install(cls):
    init,save,load=cls.__init__,cls.build_save_data,cls.apply_loaded_save_data
    pay=ads.pay
    def start(g,*args,**kw):
        g.archive_dates={}
        init(g,*args,**kw)
    def record(g,i):
        a=ads.ADS[i]
        first=a['id'] not in g.studio_runs
        before=g.credits
        pay(g,i)
        if first and a['id'] in g.studio_runs:
            g.archive_dates[a['id']]={'day':g.current_day,'paid':int(before-g.credits)}
            notice=tk.Label(g.root,text='New Journal entry  •  '+a['title'],bg=GREEN,fg='white',font=('Arial',12,'bold'),padx=16,pady=9)
            notice.place(relx=.5,rely=.12,anchor='n')
            notice.after(2800,notice.destroy)
    def build(g,*args,**kw):
        data=save(g,*args,**kw)
        data['journal_ad_dates']={k:dict(v) for k,v in g.archive_dates.items()}
        return data
    def restore(g,data,*args,**kw):
        raw=data.get('journal_ad_dates',data.get('preview_ad_dates'))
        g.archive_dates={k:dict(v) for k,v in raw.items() if isinstance(v,dict) and 'day' in v and 'paid' in v} if isinstance(raw,dict) else {}
        return load(g,data,*args,**kw)
    cls.__init__,cls.build_save_data,cls.apply_loaded_save_data=start,build,restore
    ads.pay=record
