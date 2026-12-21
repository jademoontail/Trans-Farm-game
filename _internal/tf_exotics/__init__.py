"""Erotiarbor integration for Trans-Farm."""
import tkinter as tk
from tkinter import ttk
from copy import deepcopy
import random
from . import orchard as o

TITLE='Exotics Green House'
COST=1000
def owned(g):
    return bool(getattr(g,'farm_plot_unlocked',False) and g.grove['unlocked'])

def match(v):
    return bool(getattr(v,'is_therian',False) and getattr(v,'therian_animal',None)=='Erotiarbor')

def roll(g,v):
    if getattr(v,'_tree_checked',False):return
    v._tree_checked=True
    if owned(g) and random.random()<o.CHANCE:
        v.is_therian=True
        v.therian_animal='Erotiarbor'

def roster(g):
    return ([('Volunteer',v) for v in g.volunteers]+
            [('Detainee',d) for d in g.sec['detainees']])

def who(role,p):
    return p['name'] if role=='Detainee' else p.name

ICON='Items/item_reconditioning_serum.png'

def quote(g,role):
    if role!='Detainee' or not g.sec['facility'] or g.sec['serums']>=1:return None
    import security_integration as sec
    return sec.unlock_cost(g,sec.sc.serum_price(g.sec))

def check(g,role,p):
    if not owned(g):return 'Unlock Farm Plots and the Exotics Green House first.'
    if not any(r==role and obj is p for r,obj in roster(g)):return 'This person is no longer available.'
    if role=='Detainee':
        if not g.sec['facility']:return 'Purchase the Reconditioning Facility first.'
        price=quote(g,role)
        if price is not None and g.credits<price:return f'Need {price:,} credits for Reconditioning Serum.'
    if g.tf_serum<1:return 'You need one TF Serum from Supply.'
    return ''

def convert(g,role,p,kind,name,approved=None):
    error=check(g,role,p)
    if error:return error
    if kind not in o.TYPES:return 'Choose a tree variety.'
    price=quote(g,role)
    if price is not None and price!=approved:return 'Serum cost changed. Review the new price.'
    pool=g.volunteers if role=='Volunteer' else g.sec['detainees']
    idx=next(i for i,item in enumerate(pool) if item is p)
    source=who(role,p)
    if not o.plant(g.grove,source,role=='Volunteer',role!='Detainee' and match(p),kind,name):
        return 'Transformation unavailable.'
    t=o.current(g.grove)
    t['role']=role
    pool.pop(idx)
    g.tf_serum-=1
    g.first_serum_available_for_player=False
    if role=='Volunteer':
        g.selected_volunteer_index=None
        g.rename_variable.set('')
        g.male_variable.set(False)
        g.female_variable.set(False)
        g.selected_volunteer_label.config(text='No volunteer selected.')
        g.ensure_volunteer_button_count(len(g.volunteers))
        g.refresh_volunteer_buttons()
        g.update_volunteer_pool_ui()
        g.update_form_description()
    else:
        import security_integration as sec
        if price is None:g.sec['serums']-=1
        else:g.credits-=price
        window=getattr(g,'_sec_transform_window',None)
        if window is not None and window.winfo_exists():window.destroy()
        sec.sc.inc(g.sec,'transformed')
        sec.sc.log(g.sec,g.current_day,'Transformation',name=source,form='Erotiarbor',gender='—',new_name=t['name'])
        sec.rewards(g)
        if g.left_recruitment_tab=='Detainees':sec.detainee_page(g)
    g.update_ui()
    return ''

def notify(g,msg):
    import tf_panels
    tf_panels.notice(g,TITLE,msg)

def choose(g,entry=None):
    import tf_panels
    if not owned(g):return
    entries=[entry] if entry else roster(g)
    if not entries:return notify(g,'No volunteers or detainees available.')
    state=g.grove
    page=tf_panels.Page(g,'Erotiarbor','exotics',small=True,close_text='Cancel')
    c=g.colors
    def label(text,color='text'):
        a=tk.Label(page,text=text,bg=c['panel_dark'],fg=c[color],font=('Arial',10,'bold'),wraplength=340)
        a.pack(fill='x',padx=8,pady=4)
        return a
    label('Choose a person')
    names=[('♥ ' if match(p) else '')+r+'  •  '+who(r,p)+f'  ({i+1})' for i,(r,p) in enumerate(entries)]
    source=ttk.Combobox(page,values=names,state='readonly')
    source.pack(fill='x',padx=16);source.current(0)
    label('Tree variety')
    variety=ttk.Combobox(page,values=list(o.TYPES.values()),state='readonly')
    variety.pack(fill='x',padx=16);variety.current(0)
    label('Tree name (optional)')
    name=ttk.Entry(page);name.pack(fill='x',padx=16)
    summary=label('','gold')
    error=label('','accent_light')
    approved=None
    def explain(event=None):
        nonlocal approved
        role,p=entries[source.current()]
        approved=quote(g,role)
        cost='Permanent • 1 TF Serum'
        icon=''
        if role=='Detainee':
            icon=g.load_photo(ICON,target_size=44)
            cost+='\n'+('Buy and use 1 Reconditioning Serum' if approved is not None else '+ 1 Reconditioning Serum')
            if approved is not None:cost+=f'\n{approved:,} credits'
        if match(p):cost+='\n♥ Desired Form • 50% faster production'
        summary.config(text=cost,image=icon,compound='left')
        apply.config(text='Buy serum and transform' if approved is not None else 'Confirm permanent transformation')
        error.config(text=check(g,role,p))
    def confirm():
        if state is not g.grove:return page.dismiss()
        role,p=entries[source.current()]
        kind=list(o.TYPES)[variety.current()]
        msg=convert(g,role,p,kind,name.get(),approved)
        if msg:
            explain()
            error.config(text=msg)
            return
        page.dismiss()
        if getattr(g,'grove_ui',None):g.grove_ui.changed()
        notify(g,who(role,p)+' took root as '+o.current(state)['name']+'.')
    source.bind('<<ComboboxSelected>>',explain)
    apply=tk.Button(page,bg=c['green'],fg='white',command=confirm)
    apply.pack(fill='x',padx=16,pady=5)
    explain()

def volunteer(g):
    i=g.selected_volunteer_index
    if i is None or not 0<=i<len(g.volunteers):return notify(g,'Select a volunteer first.')
    choose(g,('Volunteer',g.volunteers[i]))

def purchase(g):
    if not g.farm_plot_unlocked:return notify(g,'Unlock Farm Plots first.')
    if owned(g):return
    price=g.test_price(COST)
    if g.credits<price:return notify(g,f'You need {price:,} credits.')
    g.credits-=price
    set_research(g,True)
    g.update_ui()
    notify(g,'Exotics unlocked. Open Farm Plots → Exotics.')

def grant(g,enabled):
    if enabled:
        import tf_cheats
        tf_cheats.require(g,['job::Harvesting'])
        g.researched_jobs.add('Harvesting')
        g.refresh_harvesting_job_ui()
    set_research(g,enabled)

def set_research(g,enabled):
    g.grove['unlocked']=bool(enabled)
    links(g)
    g.refresh_honey_bee_form_menu()
    g.refresh_farm_members()
    if g.left_recruitment_tab=='Detainees':
        import security_integration
        security_integration.detainee_page(g)

def links(g):
    on=owned(g)
    upgrade_status(g)
    if hasattr(g,'tree_volunteer'):
        b=g.tree_volunteer
        if on and not b.winfo_manager():
            first=next(iter(g.volunteer_tab_frame.pack_slaves()),None)
            b.pack(fill='x',padx=5,pady=2,**({'before':first} if first else {}))
        elif not on:b.pack_forget()
    if hasattr(g,'grove_tab'):
        if not on:
            crops(g)
        if g.farm_plot_unlocked:
            if not g.grove_tabs.winfo_manager():
                g.grove_tabs.pack(before=g.grove_outer,fill='x')
        else:
            g.grove_tabs.pack_forget()

def exotics_action(g):
    if owned(g):
        show(g)
    else:
        purchase(g)

def tabs(g,parent,outer):
    g.grove_outer=outer
    bar=g.grove_tabs=tk.Frame(parent,bg=g.colors['panel_dark'])
    def tab(title,fn):
        b=tk.Button(bar,text=title,bg=g.colors['panel'],fg='white',relief='flat',font=('Arial',10,'bold'),command=fn)
        b.pack(side='left',fill='x',expand=True,padx=2)
        return b
    g.grove_plots=tab('Farm Plots',lambda:crops(g))
    g.grove_tab=tab('Exotics',lambda:exotics_action(g))
    g.grove_ui=None
    links(g)

def crops(g):
    if g.grove_ui:g.grove_ui.root.pack_forget()
    if not g.grove_outer.winfo_manager():g.grove_outer.pack(fill='both',expand=True,padx=8,pady=4)
    g.grove_plots.config(bg=g.colors['accent'])
    g.grove_tab.config(bg=g.colors['panel'])

def show(g,tutorial=True):
    if not owned(g):return
    from .room import Room
    if g.current_center_page!='Farm Plots':g.show_center_page('Farm Plots')
    if not g.grove_ui:g.grove_ui=Room(g)
    g.grove_outer.pack_forget()
    ui=g.grove_ui
    ui.root.pack(fill='both',expand=True)
    g.grove_plots.config(bg=g.colors['panel'])
    g.grove_tab.config(bg=g.colors['accent'])
    ui.changed()
    if tutorial:
        import upgrade_tours
        def intro():
            if ui.root.winfo_exists() and ui.root.winfo_ismapped() and g.current_center_page=='Farm Plots':
                upgrade_tours.start(g,TITLE)
        ui.root.after(100,intro)

def install(C,sec,tours):
    from .guide import register
    register(tours)
    from . import goods
    goods.install(C)
    gate_security(sec)
    build_left=C.build_left_panel
    def build(g,*a,**kw):
        result=build_left(g,*a,**kw)
        g.tree_volunteer=tk.Button(g.volunteer_tab_frame,text='Transform into Erotiarbor',
            command=lambda:volunteer(g),bg=g.colors['green'],fg='white')
        links(g)
        return result
    C.build_left_panel=build
    original_label=sec.SecurityPage.label
    def label(page,text,bold=False):
        if isinstance(text,str) and text.startswith('Reconditioning TF Serum:'):
            image=page.g.load_photo(ICON,target_size=56)
            widget=tk.Label(page.body,text=text,image=image,compound='left',bg='#243746',fg='#ffe0a0',font=('Arial',11,'bold'),wraplength=360)
            widget.image=image
            widget.pack(fill='x',pady=4)
            return
        return original_label(page,text,bold)
    sec.SecurityPage.label=label
    save,load=C.build_save_data,C.apply_loaded_save_data
    def saving(g,*a,**kw):
        data=save(g,*a,**kw)
        data['exotics']=deepcopy(g.grove)
        return data
    def loading(g,data,*a,**kw):
        if getattr(g,'grove_ui',None):
            crops(g)
            g.grove_ui.root.destroy()
            g.grove_ui=None
        g.grove=deepcopy(data.get('exotics') or data.get('exotics_test') or o.fresh())
        data=goods.migrate(g.grove,data)
        result=load(g,data,*a,**kw)
        links(g)
        g.refresh_honey_bee_form_menu()
        return result
    C.build_save_data=saving
    C.apply_loaded_save_data=loading
    old=sec.detainee_page
    def page(g):
        result=old(g)
        if owned(g):
            frame=g._sec_dframe
            box=next((w for w in frame.winfo_children() if isinstance(w,tk.Listbox)),None)
            people=list(g.sec['detainees'])
            def select():
                if box and box.curselection():choose(g,('Detainee',people[box.curselection()[0]]))
                else:notify(g,'Select a detainee first.')
            if box:tk.Button(frame,text='Transform into Erotiarbor',command=select,bg=g.colors['green'],fg='white').pack(before=box,fill='x',padx=5)
        return result
    sec.detainee_page=page
    previous_transform=sec.transform
    def transform(g,d):
        previous=getattr(g,'_sec_transform_window',None)
        result=previous_transform(g,d)
        w=getattr(g,'_sec_transform_window',None)
        if owned(g) and w is not None and w is not previous and w.winfo_exists():
            footer=next((child for child in w.winfo_children()
                         if child.winfo_manager()=='pack' and child.pack_info().get('side')=='bottom'),None)
            if footer is not None:
                def tree():
                    w.destroy()
                    choose(g,('Detainee',d))
                ttk.Button(footer,text='Erotiarbor • Choose a tree',command=tree).pack(fill='x',pady=3)
        return result
    sec.transform=transform

def upgrade_status(g):
    price=g.test_price(COST)
    plots,done,afford=bool(g.farm_plot_unlocked),owned(g),g.credits>=price
    state=(plots,done,afford,price)
    card=getattr(g,'grove_upgrade',None)
    if card is not None:
        if not plots:
            if card.winfo_manager():card.pack_forget()
        elif not card.winfo_manager():
            card.pack(before=g.milking_upgrade_button,fill='x',padx=12,pady=5)
        if getattr(card,'_exo_state',None)!=state:
            detail='RESEARCHED' if done else f'Cost {price:,} Credits' if plots else 'Requires Farm Plots'
            card.config(text=TITLE+' Research\n'+detail,
                        state='normal' if plots and afford and not done else 'disabled')
            card._exo_state=state
    tab=getattr(g,'grove_tab',None)
    if tab is not None and getattr(tab,'_exo_state',None)!=state:
        tab.config(text='Exotics' if done else f'Research Exotics · {price:,} cr',
                   state='normal' if done or (plots and afford) else 'disabled')
        tab._exo_state=state

def gate_security(sec):
    """Use Security's eligibility flags, including when switching saves."""
    sync=sec.sync_upgrades
    def refresh(g):
        result=sync(g)
        signature=getattr(g,'_sec_upgrade_sig',None)
        if not signature or getattr(g,'_exo_security_sig',None) is signature:
            return result
        for frame,rows in ((g._sec_upgrade_frame,sec.security_upgrade_rows(g)),
                           (g._sec_exclusive_frame,sec.exclusive_upgrade_rows(g))):
            cards=getattr(frame,'_sec_cards',{})
            for button in cards.values():
                button.pack_forget()
            shown=False
            for name,_,_,purchased,ready,_ in rows:
                if (purchased or ready) and name in cards:
                    cards[name].pack(fill='x',padx=12,pady=5)
                    shown=True
            if frame is g._sec_exclusive_frame:
                if not shown:frame.pack_forget()
                elif not frame.winfo_manager():frame.pack(fill='x')
        g._exo_security_sig=signature
        return result
    sec.sync_upgrades=refresh
