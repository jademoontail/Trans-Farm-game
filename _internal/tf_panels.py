"""Inline shopping, storage, Journal and event views for the Live launcher."""
import tkinter as tk
from functools import wraps

def stack(g):
    if not hasattr(g,'_live_pages'):g._live_pages=[]
    return g._live_pages

def escape(g):
    pages=stack(g)
    if pages:
        pages[-1].dismiss()
        return 'break'

class Page(tk.Frame):
    def __init__(self,g,title,kind,small=False,close_text='Back'):
        self.game,self.kind,self.small=g,kind,small
        parent=g.center_page_host if small else g.game_shell
        c=g.colors
        super().__init__(parent,bg=c['panel_dark'],bd=0,highlightthickness=0)
        self.previous=g.root.focus_get()
        # Cheat-triggered events should be visible immediately in the game.
        cheat=getattr(g,'cheat_window',None)
        if (kind in ('event','preview','report') and isinstance(cheat,tk.Toplevel)
                and cheat.winfo_exists() and cheat.winfo_viewable()):
            g._live_hidden_cheat=cheat
            cheat.withdraw()
        stack(g).append(self)
        self.dismiss=self.destroy
        self.place(x=0,y=0,relwidth=1,relheight=1)
        self.lift()
        self.focus_set()
        self.bar=tk.Frame(self,bg=c['panel_dark'])
        self.bar.pack(fill='x',padx=8,pady=6)
        tk.Button(self.bar,text=close_text,command=lambda:self.dismiss(),bg=c['accent'],
                  fg='white',font=('Arial',10,'bold'),relief='flat',padx=10,pady=4).pack(side='right')
        tk.Label(self.bar,text=title,bg=c['panel_dark'],fg=c['gold'],anchor='w',
                 font=('Arial',13,'bold')).pack(fill='x',side='left',expand=True)

    def destroy(self):
        pages=stack(self.game)
        if self not in pages:return
        top=pages[-1] is self
        pages.remove(self)
        super().destroy()
        if top:
            try:
                if self.previous is not None and self.previous.winfo_exists() and self.previous.winfo_ismapped():
                    self.previous.focus_set()
                elif pages:pages[-1].focus_set()
                else:self.game.root.focus_set()
            except tk.TclError:pass
        if not any(not p.small for p in pages):
            cheat=getattr(self.game,'_live_hidden_cheat',None)
            if cheat is not None:
                self.game._live_hidden_cheat=None
                if cheat.winfo_exists():cheat.deiconify()

def notice(g,title,text,**kw):
    """A short-lived status line that doesn't block the next click."""
    label=getattr(g,'_live_notice',None)
    if label is not None and label.winfo_exists():label.destroy()
    c=g.colors
    label=g._live_notice=tk.Label(g.game_shell,text=str(text),bg=c['panel_dark'],fg=c['gold'],
        font=('Arial',10,'bold'),wraplength=360,highlightthickness=1,
        highlightbackground=c['gold'],padx=10,pady=6)
    label.place(relx=.5,y=40,anchor='n')
    label.lift()
    label.bind('<Button-1>',lambda e:label.destroy())
    label.after(2400,label.destroy)

def wheel(widget,cv):
    def scroll(e):
        up=getattr(e,'delta',0)>0 or getattr(e,'num',None)==4
        cv.yview_scroll(-3 if up else 3,'units')
        return 'break'
    for seq in ('<MouseWheel>','<Button-4>','<Button-5>'):widget.bind(seq,scroll)
    for child in widget.winfo_children():wheel(child,cv)

def close_seed_shop(g):
    page=getattr(g,'seed_shop_window',None)
    g.seed_shop_window=None
    g.seed_shop_count_labels={}
    if page is not None and page.winfo_exists():page.destroy()

def open_seed_shop(g):
    if getattr(g,'seed_shop_window',None) is not None:
        g.refresh_seed_shop()
        return
    c=g.colors
    page=g.seed_shop_window=Page(g,'Seed Shop','seeds',True,'Back to plots')
    page.dismiss=g.close_seed_shop
    page.rows={}
    page.prices={}
    page.sig=None
    g.seed_shop_count_labels={}
    g.seed_shop_credit_label=tk.Label(page,bg=c['panel_dark'],fg=c['cream'],font=('Arial',11,'bold'))
    g.seed_shop_credit_label.pack(fill='x',pady=(0,6))
    cv=tk.Canvas(page,width=1,height=1,bg=c['panel_dark'],highlightthickness=0,yscrollincrement=16)
    sb=tk.Scrollbar(page,command=cv.yview)
    sb.pack(side='right',fill='y')
    cv.config(yscrollcommand=sb.set)
    cv.pack(fill='both',expand=True)
    holder=tk.Frame(cv,bg=c['panel_dark'])
    item=cv.create_window(0,0,window=holder,anchor='nw')
    holder.bind('<Configure>',lambda e:cv.configure(scrollregion=cv.bbox('all')))
    cv.bind('<Configure>',lambda e:cv.itemconfigure(item,width=e.width))
    holder.grid_columnconfigure(0,weight=1)
    for i,name in enumerate(g.crop_definitions):
        row=page.rows[name]=tk.Frame(holder,bg=c['panel'])
        row.grid(row=i,column=0,sticky='ew',pady=3,padx=4)
        tk.Label(row,image=g.crop_shop_seed_images[name],bg=c['panel']).pack(side='left',padx=4,pady=4)
        for n,color in [(5,'blue'),(1,'green')]:
            btn=tk.Button(row,command=lambda k=name,a=n:g.buy_crop_seeds(k,a),
                          width=9,bg=c[color],fg='white',relief='flat',pady=4)
            btn.pack(side='right',padx=3)
            page.prices[name,n]=btn
        label=g.seed_shop_count_labels[name]=tk.Label(row,bg=c['panel'],fg=c['cream'],
                    anchor='w',justify='left',font=('Arial',10,'bold'),wraplength=165)
        label.pack(fill='both',expand=True,padx=4)
    wheel(cv,cv)
    g.refresh_seed_shop()

def refresh_seed_shop(g):
    page=getattr(g,'seed_shop_window',None)
    if page is None or not page.winfo_exists():return
    credits=g.format_number(g.credits)
    if page.sig!=credits:
        g.seed_shop_credit_label.config(text=f'{credits} credits available')
        page.sig=credits
    for name,row in page.rows.items():
        price=int(g.crop_definitions[name]['seed_price'])
        owned=g.crop_seed_inventory.get(name,0)
        costs=[g.test_price(price*n) for n in (1,5)]
        sig=(g.is_crop_unlocked(name),owned,costs,[g.credits>=cost for cost in costs])
        if getattr(row,'_live_sig',None)==sig:continue
        row._live_sig=sig
        if not sig[0]:
            row.grid_remove()
            continue
        row.grid()
        g.seed_shop_count_labels[name].config(text=f'{name}\nOwned: {owned}')
        for n,cost in zip((1,5),costs):
            page.prices[name,n].config(text=f'Buy {n}\n{cost:,} Cr',
                          state='normal' if g.credits>=cost else 'disabled')

def open_resource_store(g,resource):
    if resource not in g.resources:
        notice(g,'Stores',f'{resource} cannot be reserved.')
        return
    old=getattr(g,'_live_store',None)
    if old is not None and old.winfo_exists():old.destroy()
    page=g._live_store=Page(g,f'{resource} Stores','stores',True,'Cancel')
    c=g.colors
    def line(text,fg='text'):
        w=tk.Label(page,text=text,bg=c['panel_dark'],fg=c[fg],font=('Arial',11),
                   wraplength=350,justify='center')
        w.pack(padx=6,pady=6)
        return w
    stock=line('','gold')
    def update():
        stock.config(text=f'Current stock: {int(g.resources.get(resource,0)):,}')
        page.after(500,update)
    update()
    line('How many whole units should selling leave in storage? Enter 0 to clear the reserve.')
    entry=tk.Entry(page,justify='center',font=('Arial',14),width=15)
    entry.pack(pady=5)
    entry.insert(0,str(int(g.resource_stores.get(resource,0))))
    entry.select_range(0,'end')
    entry.focus_set()
    hint=line('','gold')
    def save(event=None):
        try:
            value=int(entry.get().strip())
            if value<0:raise ValueError
        except ValueError:
            hint.config(text='Enter a whole number of 0 or more.')
            entry.focus_set()
            return 'break'
        g.resource_stores[resource]=value
        page.destroy()
        g.update_ui()
        return 'break'
    entry.bind('<Return>',save)
    entry.bind('<KP_Enter>',save)
    tk.Button(page,text='Save Stores',command=save,bg=c['green'],fg='white',
              font=('Arial',11,'bold'),pady=6).pack(fill='x',padx=16,pady=3)

def install(C,security,archive):
    _install_upgrade_layout(C)
    C.open_seed_shop=open_seed_shop
    C.refresh_seed_shop=refresh_seed_shop
    C.close_seed_shop=close_seed_shop
    C.open_resource_store=open_resource_store
    original=C.show_center_page
    @wraps(original)
    def show(g,name,*args,**kw):
        for p in reversed(stack(g)[:]):
            if p.small:p.dismiss()
        return original(g,name,*args,**kw)
    C.show_center_page=show
    research=C.confirm_research_with_art
    @wraps(research)
    def purchase(g,filename,source_button,purchase_command,repeatable=False):
        return purchase_command()
    C.confirm_research_with_art=purchase

    def event(g,name,variant=None,preview=False,on_close=None):
        path=security.artwork(g,name,variant)
        if name in security.EVENTS:
            sections=security.sections('security_events.txt')
            body=sections.get(name,'')
            if name=='A call from Beyond':body+='\n\n'+sections.get('Queen Xilarxia greeting','')
        else:body=security.definitions(g)[security.display_name(name)]['description']
        page=Page(g,('Preview  •  ' if preview else '')+name,'event',close_text='Continue')
        def close():
            if not page.winfo_exists():return
            page.destroy()
            if on_close:on_close()
        page.dismiss=close
        if name=='Intruders' and not preview:
            def open_security():
                close()
                for p in reversed(stack(g)[:]):
                    if p.kind in ('journal','zoom','cheats'):p.dismiss()
                g.show_center_page('Security')
            tk.Button(page.bar,text='Open Security',command=open_security,bg=g.colors['green'],
                      fg='white',pady=4).pack(side='right',padx=8)
        width=max(400,g.game_shell.winfo_width())
        height=max(350,g.game_shell.winfo_height())
        content=tk.Frame(page,bg=g.colors['panel'])
        content.pack(fill='both',expand=True,padx=14,pady=12)
        if path:
            try:
                photo=g.load_screen_fit_photo(path,int(width*.55),max(120,height-115))
                pic=tk.Label(content,image=photo,bg=g.colors['panel_dark'])
                pic.image=photo
                pic.pack(side='left',fill='y')
            except Exception as exc:print('Event art unavailable:',exc)
        sb=tk.Scrollbar(content)
        sb.pack(side='right',fill='y')
        text=tk.Text(content,wrap='word',font=('Arial',13),height=1,width=1,
                     bg=g.colors['panel'],fg=g.colors['text'],relief='flat',
                     padx=20,pady=24,spacing3=6,yscrollcommand=sb.set)
        text.pack(fill='both',expand=True)
        sb.config(command=text.yview)
        text.insert('end',body)
        text.config(state='disabled')
        return page
    security.show_card=event

    def preview_menu(g):
        from tkinter import ttk
        page=Page(g,'Security artwork previews','preview',close_text='Back')
        names=tuple(security.EVENTS)+tuple(security.SLUGS)
        tk.Label(page,text='Preview only. Progress and rewards stay unchanged.',
                 bg=g.colors['panel_dark'],fg='white').pack(pady=20)
        name=ttk.Combobox(page,values=names,state='readonly',width=40)
        name.current(0)
        name.pack(pady=6)
        variants=('current','sheep_dog','robobimbo')
        variant=ttk.Combobox(page,values=variants,state='readonly',width=40)
        variant.current(0)
        variant.pack(pady=6)
        def preview():
            v=variant.get()
            event(g,name.get(),None if v=='current' else v,True)
        ttk.Button(page,text='Preview',command=preview).pack(pady=10)
    security.preview_menu=preview_menu

    old_zoom=archive.zoom
    def zoom(parent,name):
        w=parent
        while w is not None and not isinstance(w,Page):w=getattr(w,'master',None)
        if w is None:return old_zoom(parent,name)
        g=w.game
        photo=archive.art(w,name,max(80,min(g.game_shell.winfo_height()-90,g.game_shell.winfo_width()-30)))
        page=Page(g,'Advertising','zoom',close_text='Back to Journal')
        label=tk.Label(page,image=photo,bg='black',cursor='hand2')
        label.image=photo
        label.pack(fill='both',expand=True)
        label.bind('<Button-1>',lambda e:page.destroy())
    archive.zoom=zoom

class Reader(tk.Frame):
    """Scrollable Journal body with the game's text-update interface."""
    def __init__(self,master,c):
        super().__init__(master,bg=c['cream'])
        self.content=tk.Text(self,wrap='word',bd=0,highlightthickness=0,
            height=1,width=1,bg=c['cream'],fg=c['dark_text'],font=('Arial',11),spacing3=4)
        bar=tk.Scrollbar(self,command=self.content.yview)
        self.content.config(yscrollcommand=bar.set)
        bar.pack(side='right',fill='y')
        self.content.pack(side='left',fill='both',expand=True)
    def config(self,**kw):
        if 'text' in kw:
            self.content.config(state='normal')
            self.content.delete('1.0','end')
            self.content.insert('1.0',kw.pop('text'))
            self.content.yview_moveto(0)
            self.content.config(state='disabled')
        if kw:super().config(**kw)


def upgrade_notices(studio,visitor,security):
    # Only these menu functions use their own message boxes. Leave the modules'
    # other dialogs, especially hiring and transformation confirmations, intact.
    import inspect, textwrap
    for module,name in ((studio,'buy_studio'),(visitor,'buy'),(security,'pay')):
        func=getattr(module,name)
        source=textwrap.dedent(inspect.getsource(func))
        patched=source.replace('messagebox.showwarning(', '_live_notice(g,').replace(
            'messagebox.showinfo(', '_live_notice(g,')
        if source==patched:continue
        namespace={}
        module._live_notice=notice
        exec(compile(patched,'<inline upgrade notice>','exec'),vars(module),namespace)
        setattr(module,name,namespace[name])


# Trans-Farm 1.9.1 adaptive upgrade tabs
def _tab_plan(labels, available, measure):
    from functools import lru_cache
    @lru_cache(None)
    def width(size, start, end):
        return sum(measure(size, label) for label in labels[start:end])

    # Prefer fewer rows, then the largest readable type and balanced rows.
    count = len(labels)
    for rows in range(1, count + 1):
        groups = [(i * count // rows, (i + 1) * count // rows) for i in range(rows)]
        for size in (10, 9, 8):
            if all(width(size, a, b) <= available for a, b in groups):
                return size, groups
    return 8, [(i, i + 1) for i in range(count)]


class _UpgradeLayout:
    def __init__(self, game):
        from tkinter.font import Font
        self.bar = game.upgrade_category_bar
        self.buttons = game.upgrade_category_buttons
        self.fonts = {s: Font(root=self.bar, family='Arial', size=s, weight='bold')
                      for s in (10, 9, 8)}
        self.rows = []
        self.last = None
        self.pending = False
        self.bar.bind('<Configure>', self.request, add='+')
        self.bar.bind('<Map>', self.request, add='+')
        self.request()

    def request(self, event=None):
        if not self.pending:
            self.pending = True
            self.bar.after_idle(self.layout)

    def layout(self):
        self.pending = False
        bar = self.bar
        if not bar.winfo_exists() or bar.winfo_width() <= 1:
            return
        buttons = [b for b in self.buttons.values() if b.winfo_manager() == 'pack']
        labels = tuple(b.cget('text') for b in buttons)
        available = bar.winfo_width() - 2 * bar.winfo_pixels(bar.cget('padx'))
        # Allow for the selected border, padding, focus ring and outer margins.
        def measure(size, label):
            return self.fonts[size].measure(label) + 14
        size, groups = _tab_plan(labels, available, measure)
        key = (tuple(buttons), labels, size, groups)
        if key == self.last:
            return
        self.last = key
        for button in buttons:
            button.pack_forget()
        for row in self.rows:
            row.pack_forget()
        while len(self.rows) < len(groups):
            self.rows.append(tk.Frame(bar, bg=bar.cget('bg')))
        for row, (a, b) in zip(self.rows, groups):
            row.pack(fill='x')
            for button in buttons[a:b]:
                button.configure(font=self.fonts[size], padx=1, highlightthickness=1,
                                 default='disabled', wraplength=max(1, available-14) if b-a==1 else 0)
                button.pack(in_=row, side='left', expand=True, fill='both', padx=1)
                button.lift()


def _install_upgrade_layout(cls):
    import security_integration as security
    build = cls.build_right_panel
    @wraps(build)
    def build_right(game, *args, **kwargs):
        game._upgrade_layout = None
        result = build(game, *args, **kwargs)
        game._upgrade_layout = _UpgradeLayout(game)
        return result
    cls.build_right_panel = build_right

    def watch(func, name):
        @wraps(func)
        def sync(game, *args, **kwargs):
            layout = getattr(game, '_upgrade_layout', None)
            button = layout.buttons.get(name) if layout else None
            before = button.winfo_manager() if button is not None else None
            result = func(game, *args, **kwargs)
            if button is not None and before != button.winfo_manager():
                layout.last = None
                layout.request()
            return result
        return sync
    cls.refresh_seed_upgrade_tab_visibility = watch(cls.refresh_seed_upgrade_tab_visibility, 'Seeds')
    security.sync_upgrades = watch(security.sync_upgrades, 'Security')
