"""Visitor Center tests and the in-game Security page."""
import tkinter as tk
from tkinter import ttk
import textwrap
from time import perf_counter


def add_recruits(g,vc,n):
    used={v.name.casefold() for v in g.volunteers}
    created=[]
    serial=2
    for _ in range(n):
        name=g.random_name()
        for attempt in range(10):
            if name.casefold() not in used:break
            name=g.random_name()
        base=name
        while name.casefold() in used:
            name=f'{base} {serial}'
            serial+=1
        used.add(name.casefold())
        try:v=g._live_center_volunteer(name)
        except IndexError:raise ValueError('No matching volunteer portraits were found.')
        vc.preference(g,v,True)
        vc.nova.preferences(g,v)
        if v.desired_gender==v.gender:v.desired_gender=None
        v.backstory=g.generate_backstory(v)
        vc.recruit_tags.mark(v)
        created.append(v)
    g.volunteers.extend(created)
    g.vc['recruits']+=len(created)
    g.ensure_volunteer_button_count(len(g.volunteers))
    g.refresh_volunteer_buttons()
    g.update_volunteer_pool_ui()
    g.update_ui()
    return len(created)

def admissions(g,vc,security,amount):
    # The Security hook can turn away guests when the center is damaged.
    # Count actual tickets, not attempts. Yield between bursts on large farms.
    state=g.vc
    day=g.current_day
    count=vip=attempts=0
    income=0
    while count<amount:
        if state is not g.vc or g.current_day!=day or not g.visitor_owned:
            raise ValueError(f'Stopped at {count:,} guests because the farm or day changed.')
        opened=state['open']
        access=state['access']
        original=access.get('Farm walk')
        fallback=not vc.available(g)
        before=g.credits
        start=perf_counter()
        try:
            state['open']=True
            if fallback:
                access['Farm walk']='Public'
                if not vc.available(g):raise ValueError('No attractions available. Open an attraction first.')
            for _ in range(50):
                prev=sum(state['tickets'])
                premium=state['tickets'][1]
                vc.arrive(g)
                attempts+=1
                count+=sum(state['tickets'])-prev
                vip+=state['tickets'][1]-premium
                if attempts>amount*10+100 and count<amount:
                    raise ValueError(f'Only {count:,} admitted. Check Visitor Center access and repairs.')
                if count>=amount or perf_counter()-start>.015:break
        finally:
            state['open']=opened
            if fallback:
                if original is None:access.pop('Farm walk',None)
                else:access['Farm walk']=original
            gain=max(0,g.credits-before)
            income+=gain
            if gain:security.earn(g,gain)
        yield count,vip,income

def controls(menu,parent,unlock,positive):
    import visitor_center as vc
    import security_integration as security
    g=menu.game
    box=menu.box(parent,'Generate Visitors','Add guests to today’s totals with normal tickets, VIP chances and magazine sales. The center unlocks for free. If all attractions are closed, guests take the Farm walk.')
    row=menu.row(box)
    number=menu.number(row,10)
    progress=tk.Label(row,bg=menu.c['panel'],fg=menu.c['gold'])
    def start():
        amount=positive(number.get(),10000)
        unlock(g)
        batch=admissions(g,vc,security,amount)
        button.config(state='disabled')
        def run():
            done=True
            try:
                count,vip,income=next(batch)
                if menu.winfo_exists():progress.config(text=f'{count:,}/{amount:,} guests • {vip:,} VIP • +{income:,} cr')
                if count<amount:
                    g.root.after(5,run)
                    done=False
                elif menu.winfo_exists():menu.status.config(text=f'Added {count:,} visitors to day {g.current_day}.')
            except ValueError as exc:
                if menu.winfo_exists():menu.status.config(text=str(exc))
            finally:
                if done:
                    if menu.winfo_exists():button.config(state='normal')
                    g.update_ui()
        run()
    button=menu.button(row,'Generate Visitors',start)
    progress.pack(side='left',padx=6)
    box2=menu.box(parent,'Visitor Center volunteers','Add tagged recruits to today’s volunteer list immediately. They receive +10% happiness after transformation. Existing volunteers stay in place.')
    row=menu.row(box2)
    recruits=menu.number(row,1)
    def recruit():
        amount=positive(recruits.get(),500)
        unlock(g)
        n=add_recruits(g,vc,amount)
        menu.status.config(text=f'Added {n:,} Visitor Center recruits. Open Volunteers to see them.')
    menu.button(row,'Generate Volunteers',recruit)

SECTIONS=('Overview','Personnel','Infrastructure','Detention','Reconditioning','Incident Reports')
BG='#243746'
BODY=('Segoe UI',11)
BOLD=('Segoe UI',11,'bold')
GOLD='#ffe0a0'
RED='#ff8888'

def alerts(s):
    result={}
    if s['damage'] and s['notifications']['damage']:
        result['Infrastructure']=f"Infrastructure  •  Repair all damaged facilities ({len(s['damage'])}) to clear !"
    if s['unread'] and s['notifications']['detainee']:
        result['Detention']='Detention  •  Open Detainees list to clear !'
    return result

def install(si):
    if getattr(si.SecurityPage,'_live18',False):return
    # The outer tab uses the same compact sizing as the other center tabs.
    if hasattr(si,'sync'):
        original_sync=si.sync
        def sync(g):
            original_sync(g)
            tab=getattr(g,'_sec_button',None)
            if tab is not None and not getattr(tab,'_live_font',False):
                tab.config(font=getattr(g,'center_tab_font',('Segoe UI',10,'bold')))
                tab._live_font=True
        si.sync=sync
    class SecurityPage(si.SecurityPage):
        _live18=True
        def __init__(self,parent,g):
            tk.Frame.__init__(self,parent,bg=BG)
            self.g=g
            self.section='Overview'
            self.signature=None
            self.rendered=None
            self.width=480
            self.style=ttk.Style(self)
            self.style.configure('FarmSec.TButton',font=BODY,padding=(4,5))
            self.style.configure('FarmSec.TLabel',font=BODY)
            self.style.configure('FarmSec.TCheckbutton',font=BODY)
            self.status=tk.Label(self,bg=BG,fg=GOLD,font=BOLD,pady=5,wraplength=450)
            self.status.pack(fill='x')
            nav=tk.Frame(self,bg=BG)
            nav.pack(fill='x',padx=4)
            self.tabs={}
            self.notices={}
            for i,name in enumerate(SECTIONS):
                nav.columnconfigure(i%3,weight=1,uniform='sections')
                btn=tk.Button(nav,text=name,command=lambda key=name:self.show(key),
                              font=('Segoe UI',10,'bold'),relief='flat',bd=0,pady=5,
                              activebackground=g.colors['accent'],activeforeground='white')
                btn.grid(row=i//3,column=i%3,padx=2,pady=2,sticky='ew')
                self.tabs[name]=btn
            self.bar=tk.Frame(self,bg=BG)
            self.bar.pack(fill='x')
            for key in ('Infrastructure','Detention'):
                self.notices[key]=tk.Button(self.bar,command=lambda k=key:self.show(k),
                    font=('Segoe UI',10,'bold'),bg='#592d37',fg='#ffe3df',relief='flat',
                    activebackground='#743d47',activeforeground='white',wraplength=440,pady=3)
            self.canvas=tk.Canvas(self,bg=BG,highlightthickness=0)
            sc=ttk.Scrollbar(self,command=self.canvas.yview)
            self.canvas.configure(yscrollcommand=sc.set)
            sc.pack(side='right',fill='y')
            self.canvas.pack(fill='both',expand=True)
            self.body=tk.Frame(self.canvas,bg=BG)
            self.win=self.canvas.create_window(0,0,window=self.body,anchor='nw')
            self.canvas.bind('<Configure>',self.resize)
            self.body.bind('<Configure>',self.body_changed)
            self.show('Overview')

        def body_changed(self,event):
            self.canvas.config(scrollregion=self.canvas.bbox('all'))
            if self.section=='Personnel':
                for row in self.body.winfo_children():
                    if isinstance(row,tk.Frame):
                        for child in row.winfo_children():
                            if isinstance(child,tk.Checkbutton) and not getattr(child,'_live_font',False):
                                child.config(font=BODY,wraplength=max(100,self.width-36),justify='left')
                                child._live_font=True

        def button(self,text,func,enabled=True):
            tk.Button(self.body,text=text,command=func,font=BOLD if text.startswith('REPAIR REQUIRED') else BODY,
                      state='normal' if enabled else 'disabled',relief='flat',pady=5,
                      wraplength=max(100,self.width-48),fg='white',disabledforeground='#bbc5cb',
                      bg='#8a3641' if text.startswith('REPAIR REQUIRED') else '#38586b',
                      activebackground=self.g.colors['accent'],activeforeground='white').pack(fill='x',padx=12,pady=3)

        def resize(self,e):
            self.canvas.itemconfigure(self.win,width=e.width)
            if self.width==e.width:return
            self.width=e.width
            self.status.config(wraplength=max(100,e.width-10))
            for btn in self.notices.values():btn.config(wraplength=max(100,e.width-20))
            for btn in self.tabs.values():btn.config(wraplength=max(75,e.width//3-14))
            for widget in self.body.winfo_children():
                if isinstance(widget,(tk.Label,tk.Button,tk.Checkbutton)):widget.config(wraplength=max(100,e.width-48))

        def refresh_status(self):
            super().refresh_status()
            s=self.g.sec
            messages=alerts(s)
            sig=self.section,tuple(messages.items())
            if sig!=self.signature:
                self.signature=sig
                for name,b in self.tabs.items():
                    active=name==self.section
                    b.config(text=name+(' !' if name in messages else ''),
                             bg=('#742c39' if name in messages else self.g.colors['accent'] if active else '#355263'),
                             fg=('#ffb0ae' if name in messages else 'white'),
                             relief='sunken' if active else 'flat')
                for name,b in self.notices.items():
                    if name in messages:
                        b.config(text=messages[name])
                        b.pack(fill='x',padx=6,pady=1)
                    else:b.pack_forget()
            # Keep repair actions current if a new incident happens on this page.
            if self.section=='Infrastructure' and self.rendered!=tuple(s['damage'].items()):
                self.show(self.section)

        def label(self,text,bold=False):
            font=('Segoe UI',14,'bold') if text==self.section else BOLD if bold else BODY
            tk.Label(self.body,text=text,bg=BG,fg=GOLD if bold else '#fff2d5',
                     font=font,wraplength=max(100,self.width-32),justify='left',
                     anchor='w').pack(fill='x',padx=12,pady=5)

        def show(self,n):
            self.rendered=tuple(self.g.sec['damage'].items())
            super().show(n)
            self.format_widgets(self.body)
            if n=='Infrastructure':
                children=self.body.pack_slaves()
                for w in children:
                    if isinstance(w,tk.Button) and str(w.cget('text')).startswith('REPAIR REQUIRED'):
                        w.pack_forget()
                        w.pack(before=children[1],fill='x',padx=12,pady=3)

        def format_widgets(self,parent):
            for w in parent.winfo_children():
                if isinstance(w,ttk.Button):w.config(style='FarmSec.TButton')
                elif isinstance(w,ttk.Checkbutton):w.config(style='FarmSec.TCheckbutton')
                elif isinstance(w,ttk.Label):w.config(style='FarmSec.TLabel')
                elif isinstance(w,(tk.Text,ttk.Entry,ttk.Combobox)):
                    w.config(font=BODY)
                    if isinstance(w,ttk.Combobox):w.config(width=14)
                elif isinstance(w,tk.Checkbutton):
                    w.config(font=BODY,wraplength=max(100,self.width-36),justify='left')
                    w._live_font=True
                elif isinstance(w,tk.Frame):
                    children=w.winfo_children()
                    if self.section=='Reconditioning' and len(children)==7:
                        for child in children:child.pack_forget()
                        for i,child in enumerate(children):
                            child.grid(row=i//4,column=i%4,columnspan=2 if i==6 else 1,sticky='ew',padx=2,pady=2)
                        for i in (1,3):w.columnconfigure(i,weight=1)
                    elif self.section=='Incident Reports' and len(children)==3:
                        for child in children:child.pack_forget()
                        children[-1].pack(side='bottom',fill='x',padx=6,pady=3)
                        for child in children[:2]:child.pack(side='left',fill='x',expand=True,padx=6)
                    self.format_widgets(w)
    si.SecurityPage=SecurityPage
