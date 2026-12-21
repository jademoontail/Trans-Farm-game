"""One manager per page; leave production, saves, and specializations untouched."""
import tkinter as tk
from tkinter import messagebox
import manager_specializations as specs


def available(g, managers):
    return [s for s in managers if not (
        (s == 'Sheep Dog' and not g.sheep_dogs_unlocked) or
        (s == 'Honey Bee' and not g.honey_production_unlocked) or
        (s == 'Bimbosian' and not g.bimbosian_contact_unlocked))]


def recipient(g, species):
    if g.is_player_manager_species(species):
        return g.player_member
    return next((m for m in g.farm_members
                 if getattr(m, 'is_manager', False) and
                 g.get_manager_species_for_member(m) == species), None)


def give(g, species):
    member = recipient(g, species)
    if member is not None:
        g.open_give_items_window(member)


def stats(g, species):
    count = g.manager_lifetime_items_sold.get(species, 0)
    earned = g.manager_lifetime_credits_earned.get(species, 0)
    rows = [f'Items sold: {g.format_number(count)}',
            f'Credits earned: {g.format_number(earned)}',
            f'Last activity: {g.manager_last_activity.get(species, "—")}', '',
            'All unlocked sellable products. Storage reserves are protected.']
    messagebox.showinfo('Manager performance', '\n'.join(rows), parent=g.root)


def move(g, direction):
    keys = g._mp_keys
    if not keys: return
    i = keys.index(g._mp_species) if g._mp_species in keys else 0
    g._mp_species = keys[max(0, min(len(keys)-1, i+direction))]
    g.refresh_managers()


def wheel(g, event):
    # No page changes from the wheel, ever. Slow fallback for tiny windows.
    delta = getattr(event, 'delta', 0)
    if delta or getattr(event, 'num', 0) in (4, 5):
        direction = -1 if delta > 0 or getattr(event,'num',0)==4 else 1
        g.manager_canvas.yview_scroll(direction, 'units')
    return 'break'


def bind_wheel(g, widget):
    for sequence in ('<MouseWheel>', '<Button-4>', '<Button-5>'):
        widget.bind(sequence, lambda e: wheel(g,e))
    for child in widget.winfo_children(): bind_wheel(g, child)


def prepare(g):
    if getattr(g, '_mp_nav', None) is not None and g._mp_nav.winfo_exists(): return
    c=g.colors; canvas=g.manager_canvas; holder=canvas.master
    # The old Enter/Leave bindings register a global wheel handler that jumps cards.
    canvas.unbind('<Enter>'); canvas.unbind('<Leave>')
    canvas.configure(yscrollincrement=16)
    for child in g.managers_tab.winfo_children():
        if isinstance(child, tk.Label) and 'Managers cost' in str(child.cget('text')):
            child.pack_forget()
    bar=g._mp_nav=tk.Frame(g.managers_tab,bg=c['panel'],padx=5,pady=1)
    bar.pack(fill='x',before=holder)
    def button(text, command):
        return tk.Button(bar,text=text,command=command,bg=c['accent'],fg='white',font=('Arial',8,'bold'),padx=4,pady=1)
    g._mp_prev=button('◀ Previous',lambda:move(g,-1));g._mp_prev.pack(side='left')
    g._mp_next=button('Next ▶',lambda:move(g,1));g._mp_next.pack(side='right')
    g._mp_count=tk.Label(bar,bg=c['panel'],fg=c['text'],font=('Arial',8,'bold'));g._mp_count.pack(side='left',expand=True,fill='x')
    scrollbar=next((w for w in holder.winfo_children() if isinstance(w,tk.Scrollbar)),None)
    if scrollbar is not None:
        # Keep width stable to avoid resize oscillations. Disable the thumb if no overflow.
        # An empty/fully visible scrollbar can be removed by hiding it; reserve no width.
        def scroll(first,last):
            scrollbar.set(first,last)
            if float(first)<=0 and float(last)>=0.999:
                if scrollbar.winfo_manager(): scrollbar.pack_forget()
            elif not scrollbar.winfo_manager():
                scrollbar.pack(side='right',fill='y',before=canvas)
        canvas.configure(yscrollcommand=scroll)
    bind_wheel(g,canvas)


def install(C, managers, queen_cost):
    def refresh(g):
        if not hasattr(g,'manager_frame'): return
        g.sync_player_manager_identity()
        prepare(g)
        keys=g._mp_keys=available(g,managers)
        prior=getattr(g,'_mp_species',None)
        if prior not in keys:
            prior=keys[min(max(0,getattr(g,'manager_scroll_index',0)),len(keys)-1)] if keys else None
        g._mp_species=prior
        for child in g.manager_frame.winfo_children(): child.destroy()
        g.manager_cards=[]
        if prior is None:
            g._mp_count.config(text='No managers');g._mp_prev.config(state='disabled');g._mp_next.config(state='disabled');return
        idx=keys.index(prior);g.manager_scroll_index=idx
        g._mp_count.config(text=f'{idx+1} / {len(keys)} · {prior}')
        g._mp_prev.config(state='normal' if idx else 'disabled')
        g._mp_next.config(state='normal' if idx+1<len(keys) else 'disabled')
        m=managers[prior]; c=g.colors; hired=specs.active(g,prior); player=g.is_player_manager_species(prior)
        auto_locked=player and not g.player_manager_autosell_unlocked
        card=tk.Frame(g.manager_frame,bg=c['cream'],padx=5,pady=3,highlightthickness=1,highlightbackground=c['gold'])
        card.pack(fill='x',padx=5,pady=2);g.manager_cards=[card]
        portraits=tk.Frame(card,bg=c['cream']);portraits.pack(fill='x')
        center=tk.Frame(portraits,bg=c['cream']);center.pack(anchor='center')
        def portrait(path):
            img=g.load_photo(path,target_size=131)
            label=tk.Label(center,image=img,bg=c['cream'],bd=1,relief='ridge');label.image=img;label.pack(side='left',padx=2)
        if not m.get('pretransformed',False): portrait(m['human_portrait'])
        if not m.get('human_only',False):
            if not m.get('pretransformed',False):tk.Label(center,text='→',font=('Arial',11,'bold'),bg=c['cream'],fg=c['dark_text']).pack(side='left')
            portrait(m['animal_portrait'])
        name=m['human_name'] if m.get('human_only') else m['animal_name']
        identity=f"{name} ({m['human_gender'] if m.get('human_only') else m['animal_gender']} {m['form']})"
        if not m.get('pretransformed') and not m.get('human_only'):
            identity=f"{m['human_name']} ({m['human_gender']}) → {identity}"
        title=tk.Label(card,text=identity,bg=c['accent'],fg='white',font=('Arial',8,'bold'),wraplength=320,justify='center');title.pack(fill='x',pady=(2,1))
        title.bind('<Configure>',lambda e:title.config(wraplength=max(1,e.width-8)) if str(title.cget('wraplength'))!=str(max(1,e.width-8)) else None)
        rate=g.get_manager_sell_rate(prior); sell_level=g.get_manager_sell_level(prior)
        if auto_locked: auto_text='Auto-Sell OFF · activate below'
        else: auto_text=f'All unlocked products · {rate}/resource/sec · Lv {sell_level}'
        tk.Label(card,text=auto_text,bg=c['cream'],fg=c['dark_text'],font=('Arial',8)).pack(fill='x')
        actions=tk.Frame(card,bg=c['cream']);actions.pack(fill='x',pady=2)
        for i in range(3):actions.grid_columnconfigure(i,weight=1)
        def action(col,text,command,enabled=True,bg=None):
            w=tk.Button(actions,text=text,command=command,state='normal' if enabled else 'disabled',bg=bg or c['accent'],fg='white',font=('Arial',8,'bold'),padx=2,pady=1,justify='center');w.grid(row=0,column=col,sticky='nsew',padx=1)
            w.bind('<Configure>',lambda e,w=w:w.config(wraplength=max(1,e.width-8)) if str(w.cget('wraplength'))!=str(max(1,e.width-8)) else None)
            return w
        cost=g.test_price(g.manager_credit_cost(prior))
        if player: hire_text='Player'; enabled=False
        elif hired:hire_text='Hired';enabled=False
        elif m.get('pretransformed'):hire_text=f'Hire\n{(g.test_price(queen_cost) if prior=="Bimbosian" else cost):,} '+('Man Milk' if prior=='Bimbosian' else 'cr');enabled=True
        elif m.get('human_only'):hire_text=f'Hire\n{cost:,} cr';enabled=True
        else:hire_text=f'Hire\n1 serum + {cost:,} cr';enabled=True
        action(0,hire_text,lambda:g.hire_manager(prior),enabled)
        if auto_locked:
            action(1,f'Activate Auto-Sell\n{g.test_price(g.player_manager_autosell_cost(prior)):,} cr',lambda:g.unlock_player_manager_autosell(prior),True,c['blue'])
        else:
            action(1,f'Auto-Sell +5/sec\n{g.test_price(g.manager_sell_upgrade_cost(prior)):,} cr',lambda:g.upgrade_manager_sell_speed(prior),hired,c['blue'])
        action(2,'Give',lambda:give(g,prior),recipient(g,prior) is not None,c['green'])
        spec=specs.CONFIG['managers'].get(prior)
        if spec:
            bg=c['panel_dark'];panel=tk.Frame(card,bg=bg,padx=4,pady=2);panel.pack(fill='x',pady=(1,0))
            lvl=specs.level(g,prior)
            tk.Label(panel,text=f"{spec['title']} · {'Lv '+str(lvl) if hired else 'Preview'}",bg=bg,fg=c['gold'],font=('Arial',8,'bold')).pack(fill='x')
            effects=tk.Frame(panel,bg=bg);effects.pack(fill='x')
            # Full wording in tooltips is unnecessary: keep every effect on a compact line.
            short={'Base Man Milk per male Farmhand':'Base Man Milk / male','Honey production with a Hive built':'Honey with Hive','Honey ingredient recipes':'Honey recipes','All non-Drone Happiness':'Non-Drone happiness','Sheep Dog Happiness':'Dog happiness','Bimberry harvest yield':'Bimberry yield','Fabricator recharge':'Fab. recharge'}
            for i,e in enumerate(spec['effects']):
                v=e['base']+(lvl-1)*e.get('step',0); suffix='' if e['kind'] in ('happiness','man_milk') else '%'
                label=short.get(e['label'],e['label'].replace(' production',''))
                t=f'{label}: +{v:g}{suffix}'
                w=tk.Label(effects,text=t,bg=bg,fg=c['text'],font=('Arial',8),anchor='w',justify='left');w.grid(row=i//2,column=i%2,sticky='ew',padx=2)
                w.bind('<Configure>',lambda event,w=w:w.config(wraplength=max(1,event.width-4)) if str(w.cget('wraplength'))!=str(max(1,event.width-4)) else None)
            for i in range(2): effects.grid_columnconfigure(i,weight=1,uniform='effects')
            tk.Button(panel,text=f'Upgrade specialization · {g.test_price(specs.upgrade_cost(g,prior)):,} cr',command=lambda:specs.upgrade(g,prior),state='normal' if hired and lvl<1000 else 'disabled',bg=c['blue'],fg='white',font=('Arial',8,'bold'),pady=1).pack(fill='x',pady=(2,0))
        tk.Button(card,text='Performance details',command=lambda:stats(g,prior),state='normal' if hired else 'disabled',bg=c['cream'],fg=c['dark_text'],font=('Arial',7),pady=0,relief='flat').pack(fill='x')
        bind_wheel(g,card)
        g.manager_canvas.yview_moveto(0)
        g.refresh_bimbosian_hire_tab_visibility()
    def resize(g,event):
        try:g.manager_canvas.itemconfigure(g.manager_window,width=event.width)
        except tk.TclError:return
    def scroll_to(g,index):
        # Compatibility with the game's player-manager selection, which supplies
        # an index into the full MANAGERS dict rather than filtered pages.
        keys=list(managers); available_keys=available(g,managers)
        if not available_keys:return
        chosen=keys[max(0,min(len(keys)-1,index))]
        if chosen not in available_keys:chosen=available_keys[min(max(0,index),len(available_keys)-1)]
        g._mp_species=chosen;g.refresh_managers()
    C.refresh_managers=refresh;C.on_manager_canvas_configure=resize;C.scroll_to_manager_index=scroll_to
