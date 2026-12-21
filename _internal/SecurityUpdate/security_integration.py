"""Security and Detainees integration for the normal game."""
from pathlib import Path
from copy import deepcopy
import functools, random, os, math, json, tkinter as tk
from tkinter import ttk,messagebox,simpledialog
from PIL import Image,ImageTk
import security_core as sc
HERE=Path(__file__).resolve().parent
RECIPE='Reconditioning TF Serum'
FORM='Cyborg'
TAG='Former Detainee'
BRAINWASHED_TAG='Brainwashed'
ASSETS=HERE.parent/'assets'
PORTRAITS=ASSETS/'Farmhand'/'Former Detainee'
BLANK_ICON='Upgrades/upgrade_blank.png'
SPECIAL_PORTRAITS={'alexander.png':'Manager/Human/manager_cyborg_human.png','robobimbo.png':'Manager/Animal/manager_cyborg_animal.png','detainee.png':'Farmhand/Detainee/detainee.png'}
CONFIG=json.loads((HERE/'config.json').read_text(encoding='utf-8'))

def event_art():
    for suffix in ('.png','.webp','.jpg','.jpeg'):
        p=ASSETS/'Events'/('event_intruders'+suffix)
        if p.is_file():return p
    return None

def wrap(C,name,fn):
    old=getattr(C,name,None)
    if old is None:return False
    @functools.wraps(old)
    def wrapped(self,*a,**kw):return fn(old,self,*a,**kw)
    setattr(C,name,wrapped);return True

def active(g,key):return key in getattr(g,'hired_managers',()) or getattr(g,'player_manager_species',None)==key

def level(g,key):return max(1,int(getattr(g,'manager_specialization_levels',{}).get(key,1))) if active(g,key) else 0

def eligible(g,m):return not getattr(m,'security_former',False) and not getattr(m,'is_manager',False) and m in g.farm_members

def contribution(g,m):return sc.guard_value(g.sec,m.form_name,g.get_member_happiness_multiplier(m),level(g,FORM),level(g,'Sheep Dog'),level(g,'Latex Wolf'))
def total(g):
    s=g.sec
    if s['override'] is not None:return max(0,float(s['override']))
    from magazine_balance import active as active_magazines
    base=sc.passive(s,level(g,FORM))+sum(contribution(g,m) for m in g.farm_members if eligible(g,m) and getattr(m,'security_guard',False))
    return base*(1+sum(i.get('security_percent',0) for i in active_magazines(g))/100)
def portrait_path(*parts):
    if len(parts)==1 and parts[0] in SPECIAL_PORTRAITS:return SPECIAL_PORTRAITS[parts[0]]
    return 'Farmhand/Former Detainee/'+'/'.join(parts)

def migrate_portrait(path):
    if not isinstance(path,str):return path
    normalized=path.replace(chr(92),'/')
    for prefix in ('SecurityTest/portraits/','SecurityUpdate/portraits/'):
        if prefix in normalized:
            return portrait_path(*normalized.split(prefix,1)[1].split('/'))
    return path


def photo(path,size=180):
    with Image.open(path) as im:
        im=im.convert('RGB');im.thumbnail((size,size));return ImageTk.PhotoImage(im)

def picture(parent,path,size=180):
    if not Path(path).is_file():return
    p=photo(path,size);w=tk.Label(parent,image=p,bg='#263846');w.image=p;w.pack(pady=5);return w

def center_window(w, root, width=None, height=None):
    w.update_idletasks()
    sw,sh=w.winfo_screenwidth(),w.winfo_screenheight()
    width=min(max(1,width or w.winfo_reqwidth()),max(1,sw-32))
    height=min(max(1,height or w.winfo_reqheight()),max(1,sh-80))
    x=root.winfo_rootx()+(root.winfo_width()-width)//2
    y=root.winfo_rooty()+(root.winfo_height()-height)//2
    x=max(0,min(x,sw-width));y=max(0,min(y,sh-height-45))
    w.geometry(f'{width}x{height}+{x}+{y}')
    w.lift()

def event(g,force=False,replay=False):
    if force and not g.sec['unlocked']:
        g.sec['unlocked']=True;g.sec['event_day']=g.current_day;sc.log(g.sec,g.current_day,'Intruders',forced=True)
    if not hasattr(g,'root'):return
    if replay or not getattr(g,'_sec_event_seen',False):
        g._sec_event_seen=True
        def show():
            w=tk.Toplevel(g.root);w.title('Intruders');w.configure(bg='#263846');w.transient(g.root)
            tk.Label(w,text='INTRUDERS',font=('Arial',20,'bold'),fg='#ffda80',bg='#263846').pack(pady=10)
            p=event_art()
            if p:picture(w,p,min(480,max(160,w.winfo_screenheight()-300)))
            tk.Label(w,text=event_narration(),fg='white',bg='#263846',justify='center',wraplength=460).pack(padx=14,pady=12)
            tk.Button(w,text='Open Security',command=lambda:(w.destroy(),g.show_center_page('Security'))).pack(pady=4)
            tk.Button(w,text='Continue',command=w.destroy).pack(pady=8)
            center_window(w,g.root)
        g.root.after_idle(show)
    sync(g)
    if hasattr(g,'manager_frame'):g.refresh_managers()

def earn(g,amount):
    if getattr(g,'_sec_loading',False):return
    if sc.revenue(g.sec,amount,g.current_day):event(g)

def rewards(g):
    for name,amount in sc.check_achievements(g.sec,g.current_day):g.credits+=amount

def unlock_cost(g,n):return max(0,int(g.test_price(n)))
def pay(g,n):
    n=unlock_cost(g,n)
    if g.credits<n:messagebox.showwarning('Security','Not enough Credits.',parent=g.root);return False
    g.credits-=n;return True

def buy_upgrade(g,n):
    if n not in g.sec['upgrades'] and pay(g,sc.UPGRADES[n][0]):g.sec['upgrades'].append(n);g.update_ui()

def upgrade_description(n):
    bonus=sc.UPGRADES[n][1]
    if n in sc.INFRA:return f'+{bonus:g} passive Security'
    if n=='Surveillance Network':return 'Nightly robbery chance reduced to 15%'
    if n in ('Efficient Patrols','Advanced Patrol Coordination'):return f'Guard productivity penalty reduced by {bonus} percentage points'
    return f'+{bonus}% Guard Security'

def security_upgrade_rows(g):
    """One source of prices, prerequisites and actions for the native upgrades menu."""
    s=g.sec
    def detention():
        level=s['detention']+1
        if level<=4 and pay(g,sc.CAP_COST[level]):s['detention']=level
    def facility():
        if s['detention'] and not s['facility'] and pay(g,10000):s['facility']=True
    def repeat(key,base,limit=None):
        if s['facility'] and (limit is None or s[key]<limit) and pay(g,int(base*1.5**s[key])):s[key]+=1
    def auto():
        if s['facility'] and not s['auto_unlocked'] and pay(g,2500):s['auto_unlocked']=True
    det=s['detention'];labels=['Basic Detention Center','Expanded Detention Center','Reinforced Detention Center','Maximum Security Center']
    rows=[('Detention Center',f'{labels[min(det,3)]} | Capacity {sc.CAP[det]} → {sc.CAP[min(det+1,4)]}',sc.CAP_COST[min(det+1,4)],det>=4,True,detention),('Reconditioning Facility','Unlock detainee transformations and serum supply',10000,s['facility'],bool(det),facility)]
    for n,(cost,_) in sc.UPGRADES.items():
        rows.append((n,upgrade_description(n),cost,n in s['upgrades'],True,lambda n=n:buy_upgrade(g,n)))
    rows.extend([('Efficient Manufacturing',f'Level {s["price_level"]} | Reduce serum cost by 100 cr',int(2500*1.5**s['price_level']),s['price_level']>=10,s['facility'],lambda:repeat('price_level',2500,10)),('Automated Serum Production',f'Level {s["production_level"]} | +1 serum/day',int(5000*1.5**s['production_level']),False,s['facility'],lambda:repeat('production_level',5000)),('Automatic Purchasing','Unlock automatic serum purchases',2500,s['auto_unlocked'],s['facility'],auto)])
    return rows

def exclusive_upgrade_rows(g):
    rows=[];s=g.sec
    for key,spec in CONFIG['exclusive_species'].items():
        flags=spec.get('requires_flags',[]);cost=spec['research_credits'];owned=key in s['exclusive'];ready=s['facility'] and all(bool(getattr(g,f,False)) for f in flags)
        def research(key=key,cost=cost,flags=flags):
            if s['facility'] and key not in s['exclusive'] and all(bool(getattr(g,f,False)) for f in flags) and pay(g,cost):s['exclusive'].append(key)
        desc=f'Detainee-exclusive form | Shares {spec.get("production_parent", "existing species")} production'
        if not ready and not owned:desc+='\nRequires Reconditioning Facility and '+', '.join(f.replace('_unlocked','').replace('_',' ').title() for f in flags)
        rows.append((key,desc,cost,owned,ready,research))
    return rows

def build_upgrade_menu(g):
    if not hasattr(g,'upgrade_section_frames') or 'Farmhands' not in g.upgrade_section_frames:return
    frame=tk.Frame(g.upgrades_content,bg=g.colors['panel']);g.upgrade_section_frames['Security']=frame;g._sec_upgrade_frame=frame
    if 'Security' not in g.upgrade_category_names:g.upgrade_category_names.append('Security')
    b=tk.Button(g.upgrade_category_bar,text='Security',command=lambda:g.show_upgrade_section('Security'),bg=g.colors['panel_dark'],fg='white',relief='flat',font=('Arial',8,'bold'),padx=2,pady=4);g.upgrade_category_buttons['Security']=b;g._sec_upgrade_button=b
    g._sec_exclusive_frame=tk.Frame(g.upgrade_section_frames['Farmhands'],bg=g.colors['panel']);g._sec_upgrade_sig=None
    icon=ASSETS/BLANK_ICON
    g._sec_blank_icon=None
    if icon.is_file():
        if hasattr(g,'load_photo'):
            g._sec_blank_icon=g.load_photo(BLANK_ICON,subsample=2)
        else:g._sec_blank_icon=photo(icon,160)
    sync_upgrades(g)

def sync_upgrades(g):
    if not hasattr(g,'_sec_upgrade_frame'):return
    s=g.sec;b=g._sec_upgrade_button;frame=g._sec_upgrade_frame;exclusive=g._sec_exclusive_frame
    if not s['unlocked']:
        if frame.winfo_manager():g.show_upgrade_section('Productivity')
        b.pack_forget();exclusive.pack_forget();g._sec_upgrade_sig=None;return
    if not b.winfo_manager():b.pack(side='left',fill='x',expand=True,padx=1)
    if not exclusive.winfo_manager():exclusive.pack(fill='x')
    rows=security_upgrade_rows(g);forms=exclusive_upgrade_rows(g)
    signature=tuple((n,desc,unlock_cost(g,c),owned,ready) for n,desc,c,owned,ready,_ in rows+forms)
    if signature==g._sec_upgrade_sig:return
    g._sec_upgrade_sig=signature
    def render(parent,title,rows,form=False):
        # Native repeatable research dialogs retain a reference to their source
        # button, so update existing buttons rather than destroying them.
        if not hasattr(parent,'_sec_cards'):
            parent._sec_cards={}
            tk.Label(parent,text=title,bg=g.colors['panel_dark'],fg='white',font=('Arial',10,'bold'),anchor='w',padx=8,pady=4).pack(fill='x',padx=12,pady=(10,2))
        for n,desc,cost,owned,ready,action in rows:
            label=f'{n}\n{desc}\n'+('Purchased' if owned else f'{unlock_cost(g,cost):,} Credits')
            if not ready and not owned and not form:label+=' · Requires '+('Detention Center' if n=='Reconditioning Facility' else 'Reconditioning Facility')
            opts=dict(text=label,state='normal' if ready and not owned else 'disabled',bg=g.colors['cream'],fg=g.colors['dark_text'],anchor='w',justify='left',wraplength=175,padx=8,pady=7,font=('Arial',9,'bold'))
            art=BLANK_ICON if form and n=='Blank' else None
            if art and g._sec_blank_icon:opts.update(image=g._sec_blank_icon,compound='left')
            button=parent._sec_cards.get(n)
            if button is None:
                button=tk.Button(parent,**opts);button.pack(fill='x',padx=12,pady=5);parent._sec_cards[n]=button
            else:button.configure(**opts)
            # Look up the latest action/conditions when confirming: a save may
            # have been loaded or a previous repeat purchase may have changed the price.
            def purchase(n=n,form=form):
                fresh=exclusive_upgrade_rows(g) if form else security_upgrade_rows(g)
                row=next((r for r in fresh if r[0]==n),None)
                if row and g.sec['unlocked'] and not row[3] and row[4]:
                    row[5]();g.update_ui()
                    page=getattr(g,'_sec_page',None)
                    if page and page.winfo_exists() and getattr(g,'current_center_page',None)=='Security':page.show(page.section)
            def open_confirmation(b=button,art=art,n=n,purchase=purchase):
                native=getattr(g,'confirm_research_with_art',None)
                if native:
                    native(art,b,purchase,repeatable=n in ('Detention Center','Efficient Manufacturing','Automated Serum Production'))
                else:purchase()
            button.configure(command=open_confirmation)

    render(frame,'SECURITY',rows);render(exclusive,'EXCLUSIVE DETAINEE FORMS',forms,True)

def open_upgrades(g,section='Security'):
    g.show_tab('Upgrades');g.show_upgrade_section(section)

def targets(g):
    s=g.sec;d={n:sc.UPGRADES[n][0] for n in sc.INFRA if n in s['upgrades']}
    f=getattr(g,'fabricator',{})
    if f.get('unlocked'):d['Fabricator']=max(1000,1000*(1+f.get('charge_level',0)))
    if getattr(g,'visitor_owned',False):
        try:import visitor_center;d['Visitor Center']=visitor_center.COST
        except Exception:d['Visitor Center']=10000
    return d

def finish_night(g,day):
    s=g.sec
    if not s['unlocked']:s['revenue']=0;return
    if s['facility']:s['serums']+=s['production_level']
    result=sc.night(s,day,total(g),g.credits,g.resources,targets(g))
    s['revenue']=0
    if result:
        g.credits,rec=result
        if rec['intruders'] and s['notifications']['popup']:messagebox.showinfo('Security report',summary(rec),parent=g.root)
    rewards(g)

def summary(r):return f"Day {r['day']} · Security {r.get('points',0):g}\n{r.get('intruders',0)} intruders | {r.get('captured',0)} captured | {r.get('repelled',0)} repelled | {r.get('escaped',0)} got through\n"+'\n'.join(r.get('losses',[]))

def sync(g):
    sync_upgrades(g)
    s=g.sec;b=getattr(g,'_sec_button',None)
    if b is not None and b.winfo_exists():
        if s['unlocked'] and not b.winfo_manager():b.grid(row=0,column=g._sec_col,sticky='ew',padx=2);b.master.grid_columnconfigure(g._sec_col,weight=1)
        if not s['unlocked'] and b.winfo_manager():b.grid_remove();b.master.grid_columnconfigure(g._sec_col,weight=0)
        b.config(text='Security'+(' !' if s['damage'] and s['notifications']['damage'] else ''),fg='#ff7777' if s['damage'] and s['notifications']['damage'] else 'white')
    d=getattr(g,'_sec_dbutton',None)
    if d is not None and d.winfo_exists():
        if s['detention'] and not d.winfo_manager():d.pack(side='left',fill='x',expand=True,padx=2,pady=4)
        if not s['detention'] and d.winfo_manager():d.pack_forget()
        d.config(text='Detainees'+(' !' if s['unread'] and s['notifications']['detainee'] else ''),fg='#ff7777' if s['unread'] and s['notifications']['detainee'] else 'white')
    page=getattr(g,'_sec_page',None)
    if page and page.winfo_exists() and g.current_center_page=='Security':page.refresh_status()

def purchase_serum(g,kind='reconditioning',count=1):
    if count<=0:return True
    if kind=='reconditioning' and not g.sec['facility']:return False
    price=sc.serum_price(g.sec) if kind=='reconditioning' else g.serum_cost()
    if not pay(g,price*count):return False
    if kind=='reconditioning':g.sec['serums']+=count
    else:g.tf_serum+=count;g.serums_purchased+=count
    return True

def need_serums(g,standard,recond,parent=None):
    parent=parent or g.root
    a=max(0,standard-g.tf_serum);b=max(0,recond-g.sec['serums'])
    if not a and not b:return True
    price=unlock_cost(g,g.serum_cost())*a+unlock_cost(g,sc.serum_price(g.sec))*b
    if g.credits<price:messagebox.showwarning('No serum',f'Need {price:,} Credits for missing serum.',parent=parent);return False
    if b and not g.sec['facility']:messagebox.showwarning('No serum','Purchase the Reconditioning Facility first.',parent=parent);return False
    if not messagebox.askyesno('No serum available',f'Purchase {a} TF Serum and {b} Reconditioning TF Serum for {price:,} Credits and apply?',parent=parent):return False
    g.credits-=price;g.tf_serum+=a;g.serums_purchased+=a;g.sec['serums']+=b;return True

def available_forms(g):
    options=[x for x in g.get_available_transformation_forms() if x!='Human' and (PORTRAITS/x).is_dir()]
    for key, spec in CONFIG['exclusive_species'].items():
        if key in g.sec['exclusive'] and all(bool(getattr(g,flag,False)) for flag in spec.get('requires_flags',[])) and (PORTRAITS/key).is_dir():options.append(key)
    return options

def origin(m):return bool(getattr(m,'security_former',False))
def generated_name(g,form,gender,original,previous=''):
    used={m.current_name.casefold() for m in g.farm_members}
    player=getattr(g,'player_member',None)
    if player:used.add(player.current_name.casefold())
    used.add(previous.casefold())
    if form in ('Blank','Latex Drone'):
        for _ in range(100):
            candidate=f'{form}-{random.randint(1,9999):04d}'
            if candidate.casefold() not in used:return candidate
        return f"{form}-{max(10000,g.sec['serial']+1):05d}"
    for _ in range(20):
        try:candidate=g.random_farmhand_name(form,gender,original)
        except Exception:candidate=random.choice(['Alex','Morgan','Taylor','Casey'])
        if candidate and candidate.casefold() not in used:return candidate
    candidate='Alex' if gender=='Male' else 'Morgan'
    n=2
    while f'{candidate} {n}'.casefold() in used:n+=1
    return f'{candidate} {n}'

def transform_blocker(g,d,form,gender,name,choices):
    if d not in g.sec['detainees']:return 'This detainee has already been processed.'
    if not g.sec['facility']:return 'Purchase the Reconditioning Facility first.'
    if form not in available_forms(g):return 'Research this species first.'
    if not choices:return 'No portraits are available for this species and gender.'
    if not name.strip():return 'Enter a new name or click Reshuffle Name.'
    base='Latex Drone' if form=='Blank' else form
    needed=g.get_apartment_occupancy_after_adding(base);capacity=g.get_farmhand_capacity()
    if needed>capacity:return f'Housing full: {needed} Apartment slots needed, {capacity} available. Purchase housing in Upgrades → Housing.'
    return ''

def transform(g,d):
    if not g.sec['facility']:messagebox.showinfo('Reconditioning','Purchase the Reconditioning Facility in Upgrades → Security first.',parent=g.root);return
    forms=available_forms(g)
    if not forms:messagebox.showinfo('Reconditioning','No researched forms with portraits are available.',parent=g.root);return
    existing=getattr(g,'_sec_transform_window',None)
    if existing is not None and existing.winfo_exists():existing.lift();return
    w=tk.Toplevel(g.root);g._sec_transform_window=w;w.title('Detainee transformation');w.transient(g.root)
    form=tk.StringVar(master=w,value=forms[0]);gender=tk.StringVar(master=w,value='Female');name=tk.StringVar(master=w);index=tk.IntVar(master=w,value=0)
    # Fixed footer is packed FIRST so it cannot be clipped by the portrait or screen size.
    footer=ttk.Frame(w,padding=8);footer.pack(side='bottom',fill='x')
    status=ttk.Label(footer,wraplength=440,justify='center',foreground='#a02020');status.pack(fill='x',pady=3)
    confirm=ttk.Button(footer,text='Confirm Transformation / Purchase and Apply');confirm.pack(fill='x',pady=3)
    ttk.Button(footer,text='Cancel',command=w.destroy).pack(fill='x')
    host=ttk.Frame(w);host.pack(fill='both',expand=True)
    canvas=tk.Canvas(host,highlightthickness=0);scroll=ttk.Scrollbar(host,orient='vertical',command=canvas.yview);scroll.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True);canvas.configure(yscrollcommand=scroll.set)
    body=ttk.Frame(canvas,padding=8);win=canvas.create_window(0,0,window=body,anchor='nw');body.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')));canvas.bind('<Configure>',lambda e:canvas.itemconfigure(win,width=e.width))
    def wheel(e):canvas.yview_scroll(-1 if e.delta>0 else 1,'units');return 'break'
    w.bind('<MouseWheel>',wheel)
    ttk.Label(body,text=d['name']+' → Former Detainee',font=('Arial',15,'bold')).pack(pady=4)
    ttk.Combobox(body,textvariable=form,values=forms,state='readonly').pack(fill='x',padx=8)
    genders=ttk.Combobox(body,textvariable=gender,state='readonly');genders.pack(fill='x',padx=8,pady=4)
    row=ttk.Frame(body);row.pack(fill='x',padx=8);ttk.Entry(row,textvariable=name).pack(side='left',fill='x',expand=True)
    def rename():name.set(generated_name(g,form.get(),gender.get(),d['name'],name.get()))
    ttk.Button(row,text='Reshuffle Name',command=rename).pack(side='right',padx=(5,0))
    pic=tk.Label(body);pic.pack(pady=4);info=ttk.Label(body,justify='center',wraplength=440);info.pack(pady=4)
    def portraits():return sorted((PORTRAITS/form.get()/gender.get()).glob('*.png'))
    def check(*_):
        reason=transform_blocker(g,d,form.get(),gender.get(),name.get(),portraits());status.config(text=reason or 'Ready to transform. Missing serum can be purchased on confirmation.');return reason
    def refresh(*_,reset=False):
        f=form.get();valid=[x for x in ('Male','Female') if list((PORTRAITS/f/x).glob('*.png'))];genders.config(values=valid)
        if not valid:check();return
        if gender.get() not in valid:gender.set(valid[0])
        choices=portraits()
        if reset:index.set(random.randrange(len(choices)));rename()
        p=choices[index.get()%len(choices)];im=photo(p,min(240,max(140,w.winfo_screenheight()-400)));pic.config(image=im);pic.image=im
        base='Latex Drone' if f=='Blank' else f
        room=g.get_apartment_occupancy_after_adding(base)<=g.get_farmhand_capacity()
        prod=g.get_production_for_form(f,gender.get());cost=0 if f=='Blank' else 1
        info.config(text=f'{f} / {gender.get()}  ·  Portrait {index.get()%len(choices)+1}/{len(choices)}\nHappiness: 200 · No Security duty\nBase: '+', '.join(f'{k} +{v:g}' for k,v in prod.items())+f'\nCost: {cost} TF + 1 Reconditioning serum\nInventory: {g.tf_serum} TF / {g.sec["serums"]} Reconditioning\nHousing: '+('Available' if room else 'Full'))
        check()
    def apply():
        reason=check()
        if reason:messagebox.showwarning('Cannot transform',reason,parent=w);return
        f=form.get();sex=gender.get();choices=portraits();p=choices[index.get()%len(choices)];standard=0 if f=='Blank' else 1
        # Construct before charging or consuming inventory; keep the detainee on failure.
        try:m=g._sec_game.FarmMember(d['name'],name.get().strip(),'Male',f,sex,g.get_production_for_form(f,sex),portrait_path(f,sex,p.name),transformation_happiness_bonus=0,therian_happiness_bonus=0,backstory=TAG)
        except Exception as error:messagebox.showerror('Transformation error',str(error),parent=w);return
        if not need_serums(g,standard,1,parent=w):return
        m.security_former=True;m.brainwashed=True;m.security_guard=False
        g.tf_serum-=standard;g.sec['serums']-=1;g.farm_members.append(m);g.sec['detainees'].remove(d);sc.inc(g.sec,'transformed');sc.log(g.sec,g.current_day,'Transformation',name=d['name'],form=f,gender=sex,new_name=m.current_name);rewards(g)
        w.destroy();g.refresh_farm_members();g.update_ui();detainee_page(g)
    nav=ttk.Frame(body);nav.pack();ttk.Button(nav,text='Previous portrait',command=lambda:(index.set(index.get()-1),refresh())).pack(side='left');ttk.Button(nav,text='Next portrait',command=lambda:(index.set(index.get()+1),refresh())).pack(side='left')
    confirm.config(command=apply)
    form.trace_add('write',lambda *_:refresh(reset=True));genders.bind('<<ComboboxSelected>>',lambda _:refresh(reset=True));name.trace_add('write',check);refresh(reset=True)
    center_window(w,g.root,520,min(690,w.winfo_screenheight()-80))

def detainee_page(g):
    s=g.sec;frame=g._sec_dframe
    for w in frame.winfo_children():w.destroy()
    g.volunteer_tab_frame.pack_forget();g.bimbosian_hire_tab_frame.pack_forget();frame.pack(fill='both',expand=True);g.left_recruitment_tab='Detainees';s['unread']=False;sync(g)
    ttk.Label(frame,text=f'Detainees: {len(s["detainees"])}/{sc.capacity(s)}').pack(pady=6)
    lb=tk.Listbox(frame,height=8,exportselection=False);lb.pack(fill='x',padx=5)
    for d in s['detainees']:lb.insert('end',d['name']+(' · Wanted' if d['wanted'] else ''))
    picture(frame,ASSETS/portrait_path('detainee.png'),120)
    report=ttk.Label(frame,text='Select a detainee',justify='left',wraplength=270);report.pack(pady=5)
    def selected():
        sel=lb.curselection();return s['detainees'][sel[0]] if sel and sel[0]<len(s['detainees']) else None
    def change(_=None):
        d=selected()
        if d:report.config(text=f"Criminal Report\nName: {d['name']}\nWanted: {'Yes' if d['wanted'] else 'No'}\nLast known location: {d['location']}\nTurn-in bounty: {d['bounty']:,} Credits")
    def bounty():
        d=selected()
        if not d:return
        from magazine_balance import active as active_magazines
        payout=round(d['bounty']*(1+sum(i.get('bounty_percent',0) for i in active_magazines(g))/100))
        g.credits+=payout;s['detainees'].remove(d);sc.inc(s,'bounties');sc.inc(s,'wanted_bounties',int(d['wanted']));sc.inc(s,'bounty_revenue',payout);sc.log(s,g.current_day,'Bounty',name=d['name'],credits=payout);rewards(g);g.update_ui();detainee_page(g)
    lb.bind('<<ListboxSelect>>',change)
    ttk.Button(frame,text='Turn In Bounty',command=bounty).pack(fill='x',padx=5,pady=3);ttk.Button(frame,text='Recondition and Transform',command=lambda:transform(g,selected()) if selected() else None).pack(fill='x',padx=5,pady=3)
    if s['detainees']:lb.selection_set(0);change()

class SecurityPage(tk.Frame):
    def __init__(self,parent,g):
        super().__init__(parent,bg='#243746');self.g=g;self.section='Overview'
        self.status=tk.Label(self,bg='#243746',fg='#ffe0a0',font=('Arial',11,'bold'),pady=6);self.status.pack(fill='x')
        nav=tk.Frame(self,bg='#243746');nav.pack(fill='x')
        for n in ('Overview','Personnel','Infrastructure','Detention','Reconditioning','Incident Reports'):
            tk.Button(nav,text=n,command=lambda n=n:self.show(n)).pack(side='left',expand=True,fill='x')
        self.canvas=tk.Canvas(self,bg='#243746',highlightthickness=0);scroll=ttk.Scrollbar(self,command=self.canvas.yview);self.canvas.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');self.canvas.pack(fill='both',expand=True)
        self.body=tk.Frame(self.canvas,bg='#243746');self.win=self.canvas.create_window(0,0,window=self.body,anchor='nw');self.body.bind('<Configure>',lambda _:self.canvas.config(scrollregion=self.canvas.bbox('all')));self.canvas.bind('<Configure>',lambda e:self.canvas.itemconfigure(self.win,width=e.width));self.canvas.bind('<Enter>',lambda _:self.canvas.bind_all('<MouseWheel>',self.wheel));self.canvas.bind('<Leave>',lambda _:self.canvas.unbind_all('<MouseWheel>'));self.bind('<Unmap>',lambda _:self.canvas.unbind_all('<MouseWheel>'));self.show('Overview')
    def wheel(self,e):self.canvas.yview_scroll(-1 if e.delta>0 else 1,'units')
    def refresh_status(self):
        g=self.g;s=g.sec;self.status.config(text=f'Security {total(g):,.0f}  |  Guards {sum(eligible(g,m) and getattr(m,"security_guard",False) for m in g.farm_members)}  |  Detention {len(s["detainees"])}/{sc.capacity(s)}  |  Policy {sc.effective_policy(s)}')
    def label(self,text,bold=False):tk.Label(self.body,text=text,bg='#243746',fg='#fff2d5',font=('Arial',11,'bold' if bold else 'normal'),wraplength=700,justify='center').pack(fill='x',padx=6,pady=4)
    def button(self,text,func,enabled=True):ttk.Button(self.body,text=text,command=func,state='normal' if enabled else 'disabled').pack(fill='x',padx=12,pady=3)
    def action(self,fn):fn();self.g.update_ui();self.show(self.section)
    def show(self,n):
        self.section=n;g=self.g;s=g.sec
        for child in self.body.winfo_children():child.destroy()
        self.canvas.yview_moveto(0);self.refresh_status()
        self.label(n,True)
        if n=='Overview':
            t=sc.THREATS[s['threat']];self.label(f'Highest daily business revenue: {s["peak"]:,.0f} Credits\nToday: {s["revenue"]:,.0f} Credits\nNightly robbery chance: {sc.chance(s):.0%} · {t[1]}–{t[2]} intruders\nSelected policy: {s["policy"]} · Effective: {sc.effective_policy(s)}')
            if g.current_day<=s['event_day']+1:self.label('Preparation period: no natural robbery on the event day.')
            for p in ('Defensive','Balanced','Apprehension'):self.button(p+(' ✓' if s['policy']==p else ''),lambda p=p:self.action(lambda:s.update(policy=p)))
            self.label('Security visitor bonuses: '+str(visitor_bonus(g)))
            for k,v in s['notifications'].items():
                var=tk.BooleanVar(value=v);tk.Checkbutton(self.body,text=k.replace('_',' ').title(),variable=var,command=lambda k=k,var=var:(s['notifications'].__setitem__(k,var.get()),sync(g)),bg='#243746',fg='white',selectcolor='#243746',activebackground='#243746',activeforeground='white').pack()
        elif n=='Personnel':
            self.label('Security is a secondary assignment. Existing jobs remain unchanged.')
            people=[m for m in g.farm_members if not getattr(m,'is_manager',False)]
            filt=tk.StringVar(value='All');sort=tk.StringVar(value='Potential Security');holder=tk.Frame(self.body,bg='#243746');holder.pack(fill='x')
            ttk.Combobox(holder,textvariable=filt,values=['All','Assigned','Unassigned',*sorted(set(m.form_name for m in people))],state='readonly').pack(side='left',expand=True,fill='x');ttk.Combobox(holder,textvariable=sort,values=['Potential Security','Name'],state='readonly').pack(side='left',expand=True,fill='x')
            rows=tk.Frame(self.body,bg='#243746');rows.pack(fill='both',expand=True)
            def selected():return [m for m in people if filt.get()=='All' or filt.get()==m.form_name or (filt.get()=='Assigned' and getattr(m,'security_guard',False)) or (filt.get()=='Unassigned' and not getattr(m,'security_guard',False))]
            def bulk(flag):
                for m in selected():
                    if eligible(g,m):m.security_guard=flag
                g.refresh_farm_members();g.update_ui();draw()
            bar=tk.Frame(self.body,bg='#243746');bar.pack(fill='x',before=rows);ttk.Button(bar,text='Assign filtered',command=lambda:bulk(True)).pack(side='left',expand=True);ttk.Button(bar,text='Remove filtered',command=lambda:bulk(False)).pack(side='left',expand=True)
            def draw(*_):
                for w in rows.winfo_children():w.destroy()
                members=sorted(selected(),key=lambda m:-contribution(g,m) if sort.get()=='Potential Security' else m.current_name.lower())
                for m in members:
                    allowed=eligible(g,m);v=tk.BooleanVar(value=allowed and getattr(m,'security_guard',False))
                    def setguard(m=m,v=v):m.security_guard=v.get() if eligible(g,m) else False;g.refresh_farm_members();g.update_ui()
                    tk.Checkbutton(rows,text=f'{m.current_name} · {m.form_name} · '+(f'{contribution(g,m):.0f} Security | {100*(1-sc.penalty(s,m.form_name,active(g,FORM))):.0f}% productivity' if allowed else 'Former Detainee — ineligible'),variable=v,command=setguard,state='normal' if allowed else 'disabled',bg='#243746',fg='white',selectcolor='#243746',anchor='w').pack(fill='x',padx=4)
            filt.trace_add('write',draw);sort.trace_add('write',draw);draw()
        elif n=='Infrastructure':
            self.label('Purchase Security equipment, training and infrastructure in Upgrades → Security.')
            self.button('Open Security Upgrades',lambda:open_upgrades(g))
            for k in s['upgrades']:self.label(k+' · '+upgrade_description(k))
            for k,cost in s['damage'].items():
                def repair(k=k,cost=cost):
                    if pay(g,cost):s['damage'].pop(k);sc.inc(s,'repair_credits',unlock_cost(g,cost));sc.log(s,g.current_day,'Repair',facility=k,credits=unlock_cost(g,cost))
                self.button(f'REPAIR REQUIRED: {k} · {unlock_cost(g,cost):,} cr',lambda repair=repair:self.action(repair))
        elif n=='Detention':
            self.label(f'Holding capacity: {len(s["detainees"])}/{sc.capacity(s)}. No escapes or upkeep.')
            self.button('Purchase / expand detention in Upgrades',lambda:open_upgrades(g))
            self.button('Open Detainees list',lambda:detainee_page(g),bool(s['detention']))
        elif n=='Reconditioning':
            self.button('Facility upgrades → Security',lambda:open_upgrades(g))
            self.button('Exclusive species research → Farmhands',lambda:open_upgrades(g,'Farmhands'))
            if not s['facility']:
                self.label('Purchase the Reconditioning Facility in Upgrades → Security.');return
            self.label(f'Reconditioning TF Serum: {s["serums"]} · {unlock_cost(g,sc.serum_price(s)):,} cr each')
            self.button('Purchase serum',lambda:self.action(lambda:purchase_serum(g)))
            self.button(f'Purchase 10 serums · {unlock_cost(g,sc.serum_price(s)*10):,} cr',lambda:self.action(lambda:purchase_serum(g,count=10)))
            for kind in ('standard','reconditioning'):
                cfg=s['automation'][kind];self.label(kind.title()+' serum automation',True)
                f=tk.Frame(self.body,bg='#243746');f.pack(fill='x');target=tk.StringVar(value=str(cfg['target']));reserve=tk.StringVar(value=str(cfg['reserve']));buy=tk.BooleanVar(value=cfg['buy']);craft=tk.BooleanVar(value=cfg['craft']);priority=tk.StringVar(value=cfg['priority'])
                for lab,var in [('Target stock',target),('Credit reserve',reserve)]:ttk.Label(f,text=lab).pack(side='left');ttk.Entry(f,textvariable=var,width=8).pack(side='left')
                ttk.Checkbutton(f,text='Craft',variable=craft).pack(side='left');ttk.Checkbutton(f,text='Buy',variable=buy).pack(side='left');ttk.Combobox(f,textvariable=priority,values=['Urgent','High','Normal','Low'],state='readonly',width=8).pack(side='left')
                def apply(cfg=cfg,target=target,reserve=reserve,buy=buy,craft=craft,priority=priority):
                    try:cfg.update(target=max(0,int(target.get())),reserve=max(0,int(reserve.get())),buy=buy.get(),craft=craft.get(),priority=priority.get())
                    except ValueError:messagebox.showwarning('Automation','Enter whole numbers.')
                self.button('Apply '+kind+' settings',apply)
        else:
            stats=s['stats'];self.label('Lifetime: '+ ' · '.join(f'{k.replace("_"," ")}: {v:g}' for k,v in stats.items()) if stats else 'No statistics yet')
            kind=tk.StringVar(value='All');order=tk.StringVar(value='Newest first');search=tk.StringVar();bar=tk.Frame(self.body,bg='#243746');bar.pack(fill='x');ttk.Combobox(bar,textvariable=kind,values=['All',*sorted(set(r['kind'] for r in s['history']))],state='readonly').pack(side='left');ttk.Combobox(bar,textvariable=order,values=['Newest first','Oldest first'],state='readonly').pack(side='left');ttk.Entry(bar,textvariable=search).pack(side='left',expand=True,fill='x');box=tk.Text(self.body,height=18,wrap='word');box.pack(fill='both',expand=True,padx=8)
            def render(*_):
                box.config(state='normal');box.delete('1.0','end');records=s['history'] if order.get()=='Oldest first' else reversed(s['history'])
                for r in records:
                    line=summary(r) if r['kind']=='Night' else f"Day {r['day']} · {r['kind']} · "+', '.join(f'{k}: {v}' for k,v in r.items() if k not in ('day','kind'))
                    if (kind.get()=='All' or r['kind']==kind.get()) and search.get().lower() in line.lower():box.insert('end',line+'\n\n')
                box.config(state='disabled')
            for v in (kind,order,search):v.trace_add('write',render)
            render()

def visitor_bonus(g):
    p=total(g) if g.sec['unlocked'] else 0
    return (int(p>=100)+int(p>=1000),.05*int(p>=250)+.05*int(p>=1000))

from security_dialogue import former_line, manager_line, guard_line, event_narration

def former_dialogue(m,g):return former_line(g,m)

def chief_line(g):return manager_line(g)

def decorate_cards(g,host):
    def labels(w):
        if isinstance(w,tk.Label):yield w
        for child in w.winfo_children():yield from labels(child)
    cards=host.winfo_children()
    members=g.farm_members
    if len(cards)!=len(members):return
    for card,m in zip(cards,members):
        if getattr(m,'is_manager',False):continue
        form='Native Bimbosian' if getattr(m,'is_native_bimbosian',False) else m.form_name
        title=f'{m.current_name} — {form} ({m.current_gender})'
        name=next((w for w in labels(card) if str(w.cget('text')) in (title,m.current_name)),None)
        if name is None:continue
        if origin(m) or getattr(m,'brainwashed',False):
            tags=' · '.join(([TAG] if origin(m) else [])+[BRAINWASHED_TAG])
            name.configure(text=title+'\n'+tags,bg='#594578',fg='white',justify='left')
            # Put tags on the existing origin row when available, so fixed
            # native card height and the chat/actions are not displaced.
            original=next((w for w in labels(card) if str(w.cget('text')).startswith('Original: ')),None)
            if original is not None:
                name.configure(text=title)
                original.configure(text=str(original.cget('text'))+'  |  '+tags,fg='#594578')
                background=next((w for w in labels(card) if str(w.cget('text'))=='Background: '+TAG),None)
                if background is not None:background.pack_forget()
            continue
        if not g.sec['unlocked']:continue
        v=tk.BooleanVar(value=bool(getattr(m,'security_guard',False)))
        def toggle(member=m,var=v):
            member.security_guard=var.get();g.refresh_farm_members();g.update_ui()
        if v.get():name.config(text='⛨ '+title+' · Security Guard',bg='#294a75',fg='white')
        cb=tk.Checkbutton(name.master,text='Security duty',variable=v,command=toggle,font=('Arial',8),bg=g.colors['cream']);cb._sec_var=v;cb.pack(fill='x')

def install(game):
    C=game.TransFarmGame
    if getattr(C,'_security_release_installed',False):return C
    C._security_release_installed=True
    # This modifies in-memory module definitions only. Never write base assets/configs.
    # Keep the normal game save directory and standard save dialogs.
    game.MANAGERS[FORM]={'human_name':'Alexander Steele','human_gender':'Male','animal_name':'RoboBimbo','animal_gender':'Female','form':FORM,'is_trans':True,'is_therian':True,'manager_only':True,'human_portrait':portrait_path('alexander.png'),'animal_portrait':portrait_path('robobimbo.png'),'auto_sell':['Labor','Human Milk']}
    try:
        import manager_specializations as specs
        specs.CONFIG['managers'][FORM]={'title':'Chief of Security','upgrade_base':500,'effects':[{'kind':'security','base':25,'step':5,'label':'Guard Security'},{'kind':'security_passive','base':100,'step':25,'label':'Passive Security Points'}]}
        # Expose security additions on existing manager cards. Mechanical effects use level().
        for key,kind in [('Sheep Dog','sheep_dog_security'),('Latex Wolf','drone_security')]:
            if key in specs.CONFIG['managers']:specs.CONFIG['managers'][key]['effects'].append({'kind':kind,'base':15,'step':5,'label':'Species Guard Security'})
    except ImportError:specs=None
    try:
        import manager_paging as paging
        available=paging.available
        paging.available=lambda g,c:[s for s in available(g,c) if s!=FORM or g.sec['unlocked'] or active(g,FORM)]
    except ImportError:pass
    def initialize(old,g,*a,**kw):
        g.sec=sc.fresh();g._sec_game=game;g._sec_event_seen=False;g._sec_loading=False;g._sec_live_seen=0.;g._sec_auto_clock=0.;return old(g,*a,**kw)
    wrap(C,'__init__',initialize)
    def saving(old,g,*a,**kw):
        d=old(g,*a,**kw);d['security_test']=deepcopy(g.sec);return d
    wrap(C,'build_save_data',saving)
    def loading(old,g,d,*a,**kw):
        g.sec=sc.restore(d.get('security_test'));g._sec_event_seen=g.sec['unlocked'];g._sec_loading=True;g._sec_last_chief_line=''
        try:return old(g,d,*a,**kw)
        finally:
            g._sec_loading=False;g._sec_live_seen=getattr(g,'lifetime_livestream_credits',0);sync(g)
    wrap(C,'apply_loaded_save_data',loading)
    def serialize(old,g,m):
        d=old(g,m);d['security_guard']=bool(getattr(m,'security_guard',False));d['security_former']=origin(m);d['brainwashed']=bool(origin(m) or getattr(m,'brainwashed',False));return d
    wrap(C,'serialize_member',serialize)
    def deserialize(old,g,d):
        # Old test/release saves remain readable without rewriting files on disk.
        if isinstance(d.get('portrait'),str):d=dict(d,portrait=migrate_portrait(d['portrait']))
        m=old(g,d)
        m.security_former=bool(d.get('security_former',False) or str(d.get('backstory','')).startswith(TAG))
        m.brainwashed=bool(m.security_former or d.get('brainwashed',False))
        m.security_guard=bool(d.get('security_guard',False)) and not m.security_former
        return m
    wrap(C,'deserialize_member',deserialize)
    wrap(C,'get_member_happiness',lambda old,g,m:200 if origin(m) else old(g,m))
    wrap(C,'is_lactation_unlocked',lambda old,g,f:old(g,{'Blank':'Latex Drone',FORM:'Human'}.get(f,f)))
    wrap(C,'get_production_for_form',lambda old,g,f,gender:old(g,{'Blank':'Latex Drone',FORM:'Human'}.get(f,f),gender))
    def sync_lact(old,g,forms=None):
        if forms is not None:
            forms=set(forms)
            if 'Human' in forms:forms.add(FORM)
            if 'Latex Drone' in forms:forms.add('Blank')
        return old(g,forms)
    wrap(C,'sync_lactation_production',sync_lact)
    wrap(C,'get_species_farmhand_count',lambda old,g,f:old(g,f)+(old(g,'Blank') if f=='Latex Drone' else 0))
    def rates(old,g,m):
        # Inherit existing Drone production modifiers, including installed magazine/manager patches.
        f=m.form_name
        if f=='Blank':m.form_name='Latex Drone'
        elif f==FORM:m.form_name='Human'
        try:r=old(g,m)
        finally:m.form_name=f
        if getattr(m,'security_guard',False) and eligible(g,m):r={k:v*(1-sc.penalty(g.sec,f,active(g,FORM))) for k,v in r.items()}
        return r
    wrap(C,'get_member_raw_rates',rates)
    def comment(old,g,m):
        if origin(m):line=former_dialogue(m,g)
        elif m.form_name==FORM:line=chief_line(g)
        elif getattr(m,'security_guard',False) and random.random()<.4:
            line=guard_line(m)
            if not line:return old(g,m)
        else:return old(g,m)
        m.last_comment=line;return line
    wrap(C,'get_member_comment',comment);wrap(C,'get_manager_comment',lambda old,g,s:chief_line(g) if s==FORM else old(g,s))
    wrap(C,'manager_credit_cost',lambda old,g,s:10000 if s==FORM else old(g,s))
    def hire(old,g,s):
        if s==FORM and not g.sec['unlocked']:return messagebox.showinfo('Manager locked','Security unlocks after Intruders.')
        return old(g,s)
    wrap(C,'hire_manager',hire)
    wrap(C,'create_player_from_manager',lambda old,g,s,*a,**kw:None if s==FORM else old(g,s,*a,**kw))
    def record_sale(old,g,r,amount):
        result=old(g,r,amount);earn(g,max(0,amount)*g.resource_prices.get(r,0));return result
    wrap(C,'record_resource_sale',record_sale)
    def clock(old,g,dt):
        n=getattr(g,'lifetime_livestream_credits',0);earn(g,max(0,n-g._sec_live_seen));g._sec_live_seen=n
        return old(g,dt)
    wrap(C,'advance_day_clock',clock)
    def morning(old,g,*a,**kw):
        finish_night(g,g.current_day-1);result=old(g,*a,**kw);sync(g)
        if getattr(g,'left_recruitment_tab',None)=='Detainees':detainee_page(g)
        return result
    wrap(C,'start_new_volunteer_day',morning)
    def center(old,g,*a,**kw):
        result=old(g,*a,**kw);bar=g.center_tab_buttons['Farmhands'].master;g._sec_col=max(3,bar.grid_size()[0],getattr(g,'studio_col',2)+1,getattr(g,'vc_col',2)+1);g._sec_button=tk.Button(bar,text='Security',command=lambda:g.show_center_page('Security'),bg=g.colors['panel'],fg='white',relief='flat',pady=5);g.center_tab_buttons['Security']=g._sec_button;sync(g);return result
    wrap(C,'build_center_panel',center)
    def right(old,g,*a,**kw):
        result=old(g,*a,**kw);build_upgrade_menu(g);return result
    wrap(C,'build_right_panel',right)
    def show(old,g,n):
        p=getattr(g,'_sec_page',None)
        if n!='Security' or not g.sec['unlocked']:
            if p and p.winfo_exists():p.place_forget()
            return old(g,'Farmhands' if n=='Security' else n)
        old(g,'Farmhands') # close any other page overlays first
        if not p or not p.winfo_exists():p=g._sec_page=SecurityPage(g.center_page_host,g)
        g.current_center_page='Security';p.place(relx=0,rely=0,relwidth=1,relheight=1);p.lift();p.show(p.section);g._sec_button.config(bg=g.colors['accent'])
    wrap(C,'show_center_page',show)
    def left(old,g,*a,**kw):
        result=old(g,*a,**kw);g._sec_dbutton=tk.Button(g.volunteer_left_tab_button.master,text='Detainees',command=lambda:detainee_page(g),bg=g.colors['panel_dark'],fg='white',relief='flat');g._sec_dframe=tk.Frame(g.volunteer_tab_frame.master,bg=g.colors['panel']);sync(g);return result
    wrap(C,'build_left_panel',left)
    def switch_left(old,g,n):
        if n=='Detainees' and g.sec['detention']:return detainee_page(g)
        if hasattr(g,'_sec_dframe'):g._sec_dframe.pack_forget()
        return old(g,n)
    wrap(C,'show_left_recruitment_tab',switch_left)
    def ui(old,g,*a,**kw):
        result=old(g,*a,**kw);sync(g);return result
    wrap(C,'update_ui',ui)
    # Native cards are emitted in farm_members order. Match their actual full
    # title (not the bare name), so duplicate names cannot hide origin tags.
    def farm_cards(old,g,*a,**kw):
        result=old(g,*a,**kw)
        host=getattr(g,'member_scroll_frame',None)
        if host is not None:decorate_cards(g,host)
        return result
    wrap(C,'refresh_farm_members',farm_cards)
    # Add report to existing Visitor Center ledger without opening another mandatory popup.
    try:
        import visitor_center as vc
        old_ledger=vc.ledger
        def ledger(g,parent,day):
            old_ledger(g,parent,day)
            if g.sec['notifications']['end_report']:
                rec=next((r for r in reversed(g.sec['history']) if r['day']==day and r['kind']=='Night'),None)
                if rec:tk.Label(parent,text='SECURITY REPORT\n'+summary(rec),bg=g.colors['panel'],fg=g.colors['gold'],wraplength=650,justify='center').pack(fill='x',pady=5)
        vc.ledger=ledger
        old_tick=vc.tick
        def tick(g,dt):
            before=g.credits;result=old_tick(g,dt);earn(g,max(0,g.credits-before));return result
        vc.tick=tick
        old_extra=vc.sin_bonus.extra_guests
        vc.sin_bonus.extra_guests=lambda g:old_extra(g)+visitor_bonus(g)[0]
        old_arrive=vc.arrive
        def arrive(g):
            if 'Visitor Center' in g.sec['damage'] and random.random()<.5:return
            # Proxy only this module's random reference and only first VIP roll.
            bonus=visitor_bonus(g)[1];original=vc.random
            class Proxy:
                used=False
                def random(self):
                    x=original.random()
                    if not self.used:self.used=True;return max(0,x-bonus)
                    return x
                def __getattr__(self,k):return getattr(original,k)
            if bonus:vc.random=Proxy()
            try:return old_arrive(g)
            finally:vc.random=original
        vc.arrive=arrive
        demo=['Security Demonstrations',None,[],0,None];vc.ROWS.append(demo)
        for method in ('visible','available'):
            previous=getattr(vc,method)
            setattr(vc,method,lambda g,previous=previous:[r for r in previous(g) if r[0]!='Security Demonstrations' or (g.sec['unlocked'] and total(g)>=500)])
    except (ImportError,AttributeError):pass
    wrap(C,'fab_rate',lambda old,g,*a,**kw:old(g,*a,**kw)*(.5 if 'Fabricator' in g.sec['damage'] else 1))
    setup_fabricator(C)
    def entries(old,g,filename):
        d=old(g,filename)
        if filename=='events.txt':d['Intruders']=f"After the farm earns {g.sec['intruders_threshold']:,} Credits in one day, its Security Department opens. Prepare defenses before nightly incidents begin."
        if filename=='research.txt':
            d.update({'Security Guard':'Secondary farmhand assignment. Guards contribute Security at the cost of reduced productivity.','Detention Center':'Holds captured intruders until they are processed.','Reconditioning Facility':'Unlocks the detainee transformation system and Reconditioning TF Serum.'})
            d.update({k:'A permanent Security Department upgrade.' for k in sc.UPGRADES})
            d['Blank']='Exclusive detainee form. Uses Latex Drone production and housing. Research requires the Reconditioning Facility and Farm Drone.'
        return d
    wrap(C,'load_journal_entries',entries)
    def discovered(old,g):
        d=old(g)
        if g.sec['unlocked']:
            d.setdefault('Events',set()).add('Intruders');d.setdefault('Research',set()).add('Security Guard');d['Research'].update(g.sec['upgrades'])
            if g.sec['detention']:d['Research'].add('Detention Center')
            if g.sec['facility']:d['Research'].add('Reconditioning Facility')
            d['Research'].update(g.sec['exclusive'])
        return d
    wrap(C,'get_discovered_journal_entries',discovered)
    def journal_image(old,g,category,name):
        if category=='Research' and name=='Blank':return BLANK_ICON
        if category=='Events' and name=='Intruders':
            p=event_art()
            if p:return os.path.relpath(p,game.ASSET_DIR).replace(os.sep,'/')
        return old(g,category,name)
    wrap(C,'get_journal_image',journal_image)
    # Existing standard volunteer flow uses native selection and confirmation. Offer a purchase first.
    def standard_tf(old,g,*a,**kw):
        if g.tf_serum<1 and getattr(g,'selected_volunteer_index',None) is not None:
            if not need_serums(g,1,0):return
        return old(g,*a,**kw)
    wrap(C,'transform_selected_volunteer',standard_tf)
    return C

def setup_fabricator(C):
    try:import fabricator as fab
    except ImportError:return
    # Existing game calls the mutagen ingredients Man Milk and Mutato; use
    # its existing three-slot injector rather than inventing nonexistent items.
    fab.RECIPES[RECIPE]=({'Empty Injector':1,'Man Milk':4,'Mutato':2},100,12)
    wrap(C,'fab_recipe_unlocked',lambda old,g,n:bool(g.sec['facility']) if n==RECIPE else old(g,n))
    def collect(old,g,*a,**kw):
        pending=g.fabricator.get('pending');before=g.fabricator.get('inventory',{}).get(RECIPE,0)
        result=old(g,*a,**kw)
        if pending==RECIPE:
            inv=g.fabricator['inventory'];added=max(0,inv.get(RECIPE,0)-before)
            if added:g.sec['serums']+=added;inv.pop(RECIPE,None)
        return result
    wrap(C,'fab_collect',collect)
    rank={'Urgent':0,'High':1,'Normal':2,'Low':3}
    def priorities(g):return g.sec.setdefault('queue_priorities',{})
    def add(old,g,recipe,quantity,*a,**kw):
        ident=old(g,recipe,quantity,*a,**kw);priorities(g).setdefault(str(ident),'Normal');return ident
    wrap(C,'fab_queue_add',add)
    def next_order(old,g,*a,**kw):
        state=g.fabricator_operator
        if not state.get('active') and not g.fabricator.get('job') and not g.fabricator.get('pending'):
            state['orders'].sort(key=lambda o:(rank.get(priorities(g).get(str(o['id']),'Normal'),2),o['id']))
        return old(g,*a,**kw)
    wrap(C,'fab_queue_start_next',next_order)
    def queue_ui(old,g,*a,**kw):
        result=old(g,*a,**kw);w=getattr(g,'fab_queue_window',None)
        if w and w.winfo_exists() and not getattr(w,'security_priority_ui',False):
            w.security_priority_ui=True;f=ttk.Frame(w);f.pack(fill='x',padx=10,pady=5);var=tk.StringVar(value='Normal');ttk.Label(f,text='Selected order priority:').pack(side='left');ttk.Combobox(f,textvariable=var,values=list(rank),state='readonly',width=10).pack(side='left')
            def set_priority():
                for ident in g.fab_queue_tree.selection():priorities(g)[str(ident)]=var.get()
                g.fab_queue_cache=None;g.fab_queue_refresh_window(force=True)
            ttk.Button(f,text='Apply',command=set_priority).pack(side='left');ttk.Button(f,text='Show priorities',command=lambda:messagebox.showinfo('Order priorities','\n'.join(f"#{o['id']} {o['recipe']}: {priorities(g).get(str(o['id']),'Normal')}" for o in g.fabricator_operator['orders']) or 'No orders',parent=w)).pack(side='left')
        return result
    wrap(C,'fab_queue_open',queue_ui)
    def automate(g,dt):
        g._sec_auto_clock+=max(0,dt)
        if g._sec_auto_clock<1 or not g.sec['facility']:return
        g._sec_auto_clock=0
        s=g.sec
        for kind,recipe in [('standard','Transformation Serum'),('reconditioning',RECIPE)]:
            cfg=s['automation'][kind];stock=g.tf_serum if kind=='standard' else s['serums'];needed=max(0,cfg['target']-stock)
            if not needed:continue
            orders=getattr(g,'fabricator_operator',{}).get('orders',[])
            pending=sum(max(0,o['quantity']-o['completed']) for o in orders if o['recipe']==recipe)
            if g.fabricator.get('pending')==recipe and not pending:pending+=1
            if pending>=needed:continue
            if cfg['craft'] and hasattr(g,'fab_queue_add') and g.fab_operator_ready() and g.fab_operator_count():
                try:
                    ident=g.fab_queue_add(recipe,min(needed-pending,999));priorities(g)[str(ident)]=cfg['priority'];continue
                except (ValueError,OverflowError):pass
            if cfg['buy'] and s['auto_unlocked']:
                price=unlock_cost(g,g.serum_cost() if kind=='standard' else sc.serum_price(s));can=needed-pending if not price else min(needed-pending,max(0,int((g.credits-cfg['reserve'])//price)))
                if can>0:
                    g.credits-=can*price
                    if kind=='standard':g.tf_serum+=can;g.serums_purchased+=can
                    else:s['serums']+=can
    def tick(old,g,dt):
        result=old(g,dt)
        if not getattr(g,'_sec_loading',False):automate(g,dt)
        return result
    wrap(C,'fab_tick',tick)
