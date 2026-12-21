"""Single-plot view inside the existing Farm Plots panel."""
import tkinter as tk
from tkinter import ttk
from PIL import ImageTk
import time,math
from . import orchard as o, choose
from .orchard import current, points, interact, phases, render, resize, asset, OUTLETS, TYPES, PRODUCTS
DARK='#211d28'; INK='#fff7ff'; LIGHT='#bd83df'
class Room:
    def __init__(self,g):
        self.game=g
        self.s=g.grove
        self.root=root=tk.Frame(g.center_crops_page,bg=DARK)
        self.fx=0;self.key=self.room_size=None;self.nextui=0
        c=g.colors
        def bar():
            f=tk.Frame(root,bg=c['panel'])
            f.pack(fill='x')
            return f
        def btn(parent,title,cmd,color='blue'):
            b=tk.Button(parent,text=title,command=cmd,bg=c[color],fg='white',font=('Arial',9,'bold'),relief='flat',pady=4)
            b.pack(side='left',padx=2,pady=2)
            return b
        self.tools=bar()
        self.plant=btn(self.tools,'Transform',lambda:choose(g),'green')
        self.buy_btn=btn(self.tools,'Tap • 25',self.buy,'orange')
        self.stock=tk.Label(self.tools,bg=c['panel'],fg=c['gold'],font=('Arial',9,'bold'))
        self.stock.pack(side='right',padx=3)
        row=bar()
        self.back=btn(row,'◀',lambda:self.move(-1))
        self.forward=btn(row,'▶',lambda:self.move(1))
        self.list=ttk.Combobox(row,width=12,state='readonly')
        self.list.pack(side='left',fill='x',expand=True,padx=4)
        self.list.bind('<<ComboboxSelected>>',lambda e:self.select(self.list.current()))
        self.notice=tk.Label(root,bg=DARK,fg=c['gold'],font=('Arial',9,'bold'),pady=3)
        self.notice.pack(side='bottom',fill='x')
        self.info=tk.Label(root,bg=c['panel'],fg=INK,font=('Arial',9),pady=2)
        self.info.pack(side='bottom',fill='x')
        self.canvas=tk.Canvas(root,bg=DARK,highlightthickness=0,width=1,height=1)
        self.canvas.pack(fill='both',expand=True)
        self.canvas.bind('<Button-1>',self.hit)
        self.changed()
        self.loop()
    def changed(self):
        trees=self.s['trees']
        self.list['values']=[f"{i+1}. "+('♥ ' if t['desired'] else '')+t['name']+' • '+t['source'] for i,t in enumerate(trees)]
        if trees:self.list.current(self.s['selected'])
        else:self.list.set('Empty plot')
        for b in (self.back,self.forward):b.config(state='normal' if len(trees)>1 else 'disabled')
        self.fx=0
        t=current(self.s)
        self.refresh('Select Transform to plant a tree.' if not t else 'Install a tap on a + spot.' if t['kind']=='Maple' and None in t['slots'] else 'Click a dripping tap.' if t['kind']=='Maple' else 'Pick gold-edged fruit.')
    def select(self,i):
        if 0<=i<len(self.s['trees']):
            self.s['selected']=i
            self.changed()
    def move(self,d):
        if self.s['trees']:self.select((self.s['selected']+d)%len(self.s['trees']))
    def buy(self):
        t=current(self.s)
        if not t or t['kind']!='Maple' or self.game.credits<o.PRICE:return
        self.game.credits-=o.PRICE
        self.s['stock']+=1
        self.game.update_ui()
        self.refresh('Tap purchased. Click a + spot.')
    def sync(self):
        self.last=time.monotonic()
    def refresh(self,msg):
        self.notice.config(text=msg)
        self.key=None
        self.status()
    def status(self):
        s=self.s;t=current(s)
        self.stock.config(text=f"{s['stock']} taps")
        maple=t and t['kind']=='Maple'
        self.buy_btn.config(state='normal' if maple and self.game.credits>=o.PRICE and None in t['slots'] else 'disabled')
        if not t:
            self.info.config(text='Exotics Green House')
            return
        times=[x for x in t['slots'] if x is not None and x>s['time']]
        nxt=f" • {math.ceil(min(times)-s['time'])}s" if times else ''
        boost='♥ +50% • ' if t['desired'] else ''
        self.info.config(text=f"{boost}{TYPES[t['kind']]} • {o.ready(s,t)}/{len(t['slots'])} ready{nxt} • {t['total']} picked")
    def hit(self,e):
        t=current(self.s)
        if not t or self.key is None:return
        self.sync();k=t['kind'];pts=points(k)
        distances=[math.hypot(e.x-self.x-x*self.scale,e.y-self.y-y*self.scale) for x,y in pts]
        i=min(range(len(pts)),key=distances.__getitem__)
        if distances[i]>max(18,90*self.scale):return
        result=interact(self.s,i,self.game.resources)
        if result=='harvest':self.game.update_ui()
        if result=='buy':self.notice.config(text='Buy a spare tap first.');return
        if result=='waiting':self.notice.config(text='Still filling.' if k=='Maple' else 'Still growing.');return
        self.feedback(t,i)
        self.refresh('Tap installed.' if result=='installed' else '+1 bucket of Raw Maple Syrup' if k=='Maple' else '+1 '+PRODUCTS[k])
    def automatic(self,t,i,count):
        if not self.root.winfo_ismapped():return
        self.feedback(t,i)
        self.refresh(f"Harvesting • +{count} {PRODUCTS[t['kind']]}")
    def feedback(self,t,i):
        self.fx=time.monotonic();self.at=points(t['kind'])[i];self.word='♥ Muffled Moan ♥' if t['desired'] else 'Muffled Moan'
    def loop(self):
        if not self.root.winfo_ismapped() or self.game.current_center_page!='Farm Plots':
            self.root.after(200,self.loop)
            return
        self.sync();now=self.last;c=self.canvas;s=self.s;t=current(s)
        if now>=self.nextui:self.status();self.nextui=now+.2
        w,h=c.winfo_width(),c.winfo_height()
        if w>24 and h>24:
            k=t['kind'] if t else None
            stages=phases(s,t) if t else ()
            key=(w,h,k,stages,bool(s['stock']))
            if key!=self.key:
                self.key=key;c.delete('all');self.scale=min((w-12)/1536,.87*h/1872)
                self.x=(w-1536*self.scale)/2;self.y=.904*h-1872*self.scale
                if self.room_size!=(w,h):
                    self.room=ImageTk.PhotoImage(resize(asset('room.png'),w,h))
                    self.room_size=(w,h)
                c.create_image(0,0,anchor='nw',image=self.room)
                if t:
                    self.photo=ImageTk.PhotoImage(resize(render(k,stages,s['stock']),max(1,round(1536*self.scale)),max(1,round(1872*self.scale))))
                    self.sprite=c.create_image(self.x,self.y,anchor='nw',image=self.photo)
                    if k=='Maple' and self.drop_size!=self.scale:
                        self.drop_size=self.scale;sheet=asset('drip.png')
                        self.drips=[ImageTk.PhotoImage(resize(sheet.crop((i%8*32,i//8*192,i%8*32+32,i//8*192+192)),max(6,round(32*self.scale)),max(36,round(192*self.scale)))) for i in range(40)]
                else:
                    c.create_rectangle(w/2-135,h*.49-34,w/2+135,h*.49+34,fill=DARK,outline=LIGHT,width=2)
                    c.create_text(w/2,h*.49,text='Choose Transform to plant\nyour first Erotiarbor.',justify='center',fill=INK,font=('Arial',11,'bold'))
            c.delete('motion')
            if t:
                dt=now-self.fx if self.fx else 9
                shake=math.sin(dt*32)*10*max(0,1-dt/.65)
                c.coords(self.sprite,self.x+shake,self.y)
                if k=='Maple':
                    for i,(x,y) in enumerate(OUTLETS):
                        if stages[i]==5:
                            c.create_image(self.x+shake+x*self.scale,self.y+(y-4)*self.scale,anchor='n',image=self.drips[(int(s['time']*25)+13*i)%40],tags='motion')
                if dt<1.35:
                    x=min(w-85,max(85,self.x+self.at[0]*self.scale));y=max(22,self.y+self.at[1]*self.scale-30-dt*37)
                    c.create_rectangle(x-84,y-16,x+84,y+16,fill=DARK,outline=LIGHT,width=2,tags='motion')
                    c.create_text(x,y,text=self.word,fill='#ff98c7' if t['desired'] else INK,font=('Arial',11,'bold italic'),tags='motion')
        self.root.after(40,self.loop)
    drop_size=None
