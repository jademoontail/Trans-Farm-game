"""Live 1.9. Keep native lists, search and grants. Replace duplicate plugin controls."""
import tkinter as tk
from tkinter import ttk
import random
import math
import re
import tf_panels


def positive(value,limit=None):
    try:n=int(str(value).strip())
    except ValueError:n=0
    if n<1 or limit is not None and n>limit:
        raise ValueError(f'Enter a whole number from 1 to {limit}.' if limit else 'Enter a whole number of at least 1.')
    return n

def visitors(g):
    if not g.visitor_owned:
        import visitor_center
        g.visitor_owned=True
        visitor_center.sync(g)
        g.update_ui()

def require(g,keys):
    keys=set(keys)
    if keys & {'reading_material','man_milker','demon_touch','man_milk','job::Protein Blending'} and not g.man_milk_unlocked:
        g.man_milk_unlocked=True
        g.resource_prices['Man Milk']=10
        g.unlock_man_milk_ui()
    if keys & {'livestream_cameras','pretty_uniforms','job::Livestreamer'}:
        g.livestream_cameras_unlocked=True
        g.researched_jobs.add('Livestreamer')
    if 'pretty_uniforms' in keys:g.pretty_uniforms_unlocked=True
    if keys & {'form::Latex Drone','lactation::Latex Drone','drone_warehouse','farm_drone'}:g.farm_drone_unlocked=True
    if keys & {'form::Sheep Dog','lactation::Sheep Dog','sheep_dogs'}:g.sheep_dogs_unlocked=True
    if keys & {'form::Honey Bee','hive','honey_production'}:
        g.honey_production_unlocked=True
        g.set_header_resource_visible('Honey',True)
    if 'job::Harvesting' in keys and not g.farm_plot_unlocked:
        g.farm_plot_unlocked=True
        g.farm_plot_research_level=max(1,g.farm_plot_research_level)
        g.crop_plots_owned=max(1,g.crop_plots_owned)
        g.ensure_crop_plot_capacity(g.crop_plots_owned)
        g.researched_jobs.add('Harvesting')
        g.refresh_farm_plot_unlock_ui()
    if 'job::Fabricator Operator' in keys and not g.fabricator['unlocked']:
        import fabricator
        g.fabricator.update(unlocked=True,uses_remaining=fabricator.DAILY_USES,uses_day=g.current_day)
    for k in keys:
        if k.startswith('lactation::'):
            form=k.split('::',1)[1]
            if form=='Human':g.human_lactation_unlocked=True
            elif form in g.lactation_unlocks:g.lactation_unlocks[form]=True
    g.refresh_honey_bee_form_menu()

def items(g,selected,milks,cheeses):
    needs=set()
    resources=set()
    for key in selected:
        cat,name=key.split('::',1)
        if cat=='resource':resources.add(name)
        elif g.get_gift_item_definitions().get(name,{}).get('requires_pretty_uniforms'):
            needs.add('pretty_uniforms')
    for source,product in cheeses.values():
        if product in resources:
            needs.add('job::Cheesemaking')
            resources.add(source)
    for form,name in milks.items():
        if name in resources and form!='Cow':needs.add('lactation::'+form)
    if 'Honey' in resources:needs.add('honey_production')
    if 'Man Milk' in resources:needs.add('man_milk')
    for job,data in g.job_definitions.items():
        if data.get('product') in resources:needs.add('job::'+job)
    import fabricator
    jars=resources.intersection(getattr(fabricator,'JAR_PRODUCTS',{}))
    if jars:
        f=g.fabricator
        if not f['unlocked']:
            f.update(unlocked=True,uses_remaining=fabricator.DAILY_USES,uses_day=g.current_day)
        f['jarring']=True
        for jar in sorted(jars):
            if jar not in f.setdefault('jar_discovered',[]):f['jar_discovered'].append(jar)
    for crop,data in g.crop_definitions.items():
        product=data.get('harvest_name',crop) if isinstance(data,dict) else crop
        if product not in resources:continue
        needs.add('job::Harvesting')
        field={'Vegetable Lamb':'vegetable_lamb','Bimberry':'bimberry','Mutato':'mutato'}.get(crop)
        if field:setattr(g,field+'_unlocked',True)
    if needs:
        require(g,needs)
        g.researched_jobs.update(k[5:] for k in needs if k.startswith('job::'))
        g.sync_lactation_production()
        g.refresh_lactation_resource_ui()
        g.refresh_job_unlock_ui()
        g.refresh_cheese_unlock_ui()
        g.refresh_managers()

def stock(g,name):
    if name=='Credits':return g.credits
    if name=='TF Serum':return g.tf_serum
    if name not in g.resources:raise ValueError('Choose a resource first.')
    return g.resources[name]

def set_stock(g,name,raw,milks,cheeses):
    before=stock(g,name)
    text=raw.strip()
    if not re.fullmatch(r'(?:[0-9]+(?:[.][0-9]*)?|[.][0-9]+)',text):
        raise ValueError('Enter zero or a positive amount using digits and an optional decimal point.')
    amount=float(text)
    if not math.isfinite(amount) or (amount==0 and re.search('[1-9]',text)):
        raise ValueError('That amount is outside the game’s numeric range.')
    if name=='TF Serum':
        if not text.isdigit():raise ValueError('TF Serum requires a whole number.')
        amount=int(text.lstrip('0') or '0')
        g.tf_serum=amount
    elif name=='Credits':g.credits=amount
    else:
        if amount>before:
            items(g,['resource::'+name],milks,cheeses)
        g.resources[name]=amount
    g.update_ui()
    return before,amount

def display(value):
    if isinstance(value,int):return f'{value:,}'
    return f'{value:,}'.removesuffix('.0')

def security_action(g,action,value):
    import security_core as sc
    import security_integration as si
    s=g.sec
    if action=='robbery':
        amount=random.randint(*sc.THREATS[s['threat']][1:]) if value is None else positive(value,50)
    else:
        room=sc.CAP[-1]-len(s['detainees'])
        if room<=0:raise ValueError('Detention is full. Process a detainee first.')
        amount=positive(value,room)
    if not s['unlocked']:
        s.update(unlocked=True,event_day=g.current_day)
        sc.log(s,g.current_day,'Intruders',forced=True)
        g._sec_event_seen=True
        g.refresh_managers()
    if action=='robbery':
        s.update(forced=amount,forced_outcome=None,event_day=min(g.current_day-1,s['event_day'] or 0))
        result=f'Next robbery queued for the next eligible night • {amount} intruder(s)'
    else:
        target=len(s['detainees'])+amount
        s['detention']=max(s['detention'],next(i for i,n in enumerate(sc.CAP) if n>=target))
        s['detainees'].extend(sc.detainee(s) for _ in range(amount))
        s['unread']=True
        if getattr(g,'left_recruitment_tab',None)=='Detainees':si.detainee_page(g)
        result=f'Added {amount} random detainee(s) • {target}/{sc.capacity(s)} spaces in use'
    g.update_ui()
    return result

def generate_farmhands(g,game,species,gender,count,traits):
    count=positive(count,1000)
    forms=game['FORMS']
    if species!='Random' and species not in forms:raise ValueError('Choose a species.')
    if gender not in ('Random','Male','Female'):raise ValueError('Choose a gender.')
    # Look up each portrait pool once per batch. Exclude incompatible pairs.
    pools={}
    for form in forms if species=='Random' else [species]:
        choices={}
        for sex in ('Female','Male'):
            if gender not in ('Random',sex):continue
            if sex=='Male' and forms[form].get('female_only'):continue
            photos=(game['discover_human_farmhand_portraits'](sex) if form=='Human'
                    else game['ANIMAL_PORTRAITS'].get((form,sex)))
            if photos:choices[sex]=photos
        if choices:pools[form]=choices
    if not pools:raise ValueError('No matching portraits. Choose another species or gender.')
    used={m.current_name.casefold() for m in g.farm_members}
    if g.player_member:used.add(g.player_member.current_name.casefold())
    suffix={}
    batch=[]
    available=list(pools)
    for _ in range(count):
        form=random.choice(available)
        sex=random.choice(list(pools[form]))
        portrait=random.choice(pools[form][sex])
        base=g.random_farmhand_name(form,sex,g.random_name())
        name=base
        while name.casefold() in used:
            n=suffix.get(base,2)
            suffix[base]=n+1
            name=f'{base} {n}'
        used.add(name.casefold())
        change=bool(traits and random.getrandbits(1))
        desired=bool(traits and random.getrandbits(1))
        original=('Female' if sex=='Male' else 'Male') if change else sex
        identity=game['Volunteer'](name,original,'',desired_gender=sex if change else None,
                                  is_therian=desired,therian_animal=form if desired else None)
        batch.append(game['FarmMember'](name,name,original,form,sex,
            g.get_production_for_form(form,sex),portrait,
            transformation_happiness_bonus=identity.gender_bonus(sex),
            therian_happiness_bonus=50 if desired else 0,is_trans=identity.is_trans,
            is_therian=desired,therian_animal=identity.therian_animal,
            backstory=g.generate_backstory(identity)))
    chosen={m.form_name for m in batch}
    require(g,{'form::'+form for form in chosen})
    # Refresh production after granting any newly available species bonuses.
    for m in batch:m.production=g.get_production_for_form(m.form_name,m.current_gender)
    g.farm_members.extend(batch)
    added=max(0,g.get_apartment_occupancy()-g.get_farmhand_capacity())
    g.comfortable_barn_level+=added
    g.refresh_farm_members()
    g.refresh_apartment_summary()
    g.refresh_managers()
    g.update_ui()
    g.check_achievements()
    label=batch[0].current_name if count==1 else f'{count:,} farmhands'
    return f'Added {label} • {added:,} free apartment slots added'

def finish_crops(g):
    count=harvested=0
    for index,plot in enumerate(g.crop_plots[:g.crop_plots_owned]):
        crop=plot.get('crop')
        if plot.get('ready') or crop not in g.crop_definitions:continue
        plot.update(elapsed=float(g.crop_definitions[crop]['duration']),ready=True)
        count+=1
        if g.has_harvester() and g.harvest_crop_plot(index,automatic=True):
            harvested+=1
    if count:g.update_crop_ui(force=True)
    return f'Crops ready {count-harvested} • Auto-harvested {harvested}'

def finish_machine(g):
    f=g.fabricator
    if f.get('pending'):return 'Fabricator • awaiting collection'
    job=f.get('job')
    if not job:return 'Fabricator idle'
    import fabricator
    name=job['name']
    if name not in fabricator.RECIPES or not f.get('unlocked'):
        return 'Fabricator recipe unavailable'
    # A running recipe was paid for at start. Advance its timer alone.
    job['elapsed']=fabricator.RECIPES[name][2]
    g.fab_tick(0.0)
    g.fab_refresh()
    return name+(' ready to collect' if f.get('pending') else ' completed')

def finish_jobs(g):
    workers=list(g.farm_members)
    player=getattr(g,'player_member',None)
    if player is not None and all(m is not player for m in workers):workers.append(player)
    active=[m for m in workers if getattr(m,'job',None) in g.job_definitions]
    missing={m.job for m in active}-g.researched_jobs
    if missing:
        require(g,['job::'+name for name in missing])
        g.researched_jobs.update(missing)
        g.refresh_job_unlock_ui()
        g.refresh_cheese_unlock_ui()
    done=0
    for member in active:
        # Offer exactly one unit of effort, keeping accumulated work on failure.
        prior=getattr(member,'job_progress',0.0)
        member.job_progress=1.0
        try:
            g._live_craft_step(member,{},0.0)
            if member.job_progress==0:
                done+=1
                prior=max(0.0,prior-1.0)
        finally:
            member.job_progress=prior
    return f'Batches finished {done} • Missing ingredients {len(active)-done}'

def complete(g,selection):
    results=[]
    for key,fn in [('crops',finish_crops),('machine',finish_machine),('jobs',finish_jobs)]:
        if selection in (key,'all'):results.append(fn(g))
    g.update_ui()
    g.check_achievements()
    return '   |   '.join(results)

def settle(g):
    """One normal midnight. Capture just this report, never replace the morning hooks."""
    before=g.current_day
    previous=vars(g).get('show_end_of_day_report')
    report=[]
    try:
        g.show_end_of_day_report=lambda *a,**kw:report.append((a,kw))
        length=max(1,int(g.day_length_seconds.get()))
        g.day_elapsed_seconds=length-.000001
        g.advance_day_clock(length-g.day_elapsed_seconds)
    finally:
        if previous is None:del g.show_end_of_day_report
        else:g.show_end_of_day_report=previous
    if g.current_day!=before+1:raise ValueError('Resolve the pending day-end event before skipping again.')
    return report[-1] if report else None

class Menu(tf_panels.Page):
    security_button=security_art_preview_button=end_day_added=True
    def __init__(self,g):
        super().__init__(g,'Cheat Mode','cheats',close_text='Back to farm')
        self.c=g.colors
        self.job=None
        self.pending=None
        self.nav=tk.Frame(self,bg=self.c['panel_dark'])
        self.nav.pack(fill='x',padx=12,pady=(0,6))
        self.status=tk.Label(self,bg=self.c['panel_dark'],fg=self.c['gold'],
                     anchor='w',justify='left',wraplength=760,padx=14,pady=6)
        self.status.pack(side='bottom',fill='x')
        self.buttons={}
        self.frames={}

    def showinfo(self,title,message,**kw):
        self.status.configure(text=str(message).replace('\n',' '))
    showwarning=showerror=showinfo

    def sections(self,holder,canvas):
        self.canvas=canvas
        for i,key in enumerate(('Time','Supplies','People','Research','Visitors','Security','Events & QA')):
            self.nav.columnconfigure(i,weight=1)
            btn=tk.Button(self.nav,text=key,command=lambda k=key:self.select(k),
                relief='flat',pady=7,font=('Arial',10,'bold'))
            btn.grid(row=0,column=i,sticky='ew',padx=2)
            self.buttons[key]=btn
            self.frames[key]=tk.Frame(holder,bg=self.c['panel'])
        return self.frames

    def select(self,key):
        for name,frame in self.frames.items():
            self.buttons[name].config(bg=self.c['gold' if name==key else 'accent'],
                                      fg=self.c['dark_text'] if name==key else 'white')
            frame.pack_forget()
        self.frames[key].pack(fill='x',pady=10)
        self.canvas.yview_moveto(0)
        self.status.config(text='')
        self.refresh_day()

    def box(self,parent,title,hint):
        box=tk.LabelFrame(parent,text=' '+title+' ',bg=self.c['panel'],fg=self.c['gold'],
            font=('Arial',11,'bold'),padx=12,pady=10)
        box.pack(fill='x',padx=18,pady=7)
        tk.Label(box,text=hint,bg=self.c['panel'],fg=self.c['text'],anchor='w',
                 wraplength=650,justify='left').pack(fill='x',pady=(0,8))
        return box

    def button(self,parent,title,fn):
        def run():
            try:fn()
            except ValueError as err:self.status.config(text=str(err))
        b=tk.Button(parent,text=title,bg=self.c['accent'],fg='white',relief='flat',
                    font=('Arial',10,'bold'),padx=10,pady=6,command=run)
        b.pack(side='left',padx=(0,6),pady=3)
        return b

    def row(self,parent):
        frame=tk.Frame(parent,bg=self.c['panel'])
        frame.pack(fill='x')
        return frame

    def number(self,parent,value=1):
        v=tk.StringVar(master=self,value=str(value))
        tk.Entry(parent,textvariable=v,width=10,font=('Arial',11)).pack(side='left',padx=(0,8))
        return v

    def resource_editor(self,parent,milks,cheeses):
        g=self.game
        box=self.box(parent,'Resource Editor','Set the exact amount on hand, including zero. Production and sales continue while the game is running.')
        row=self.row(box)
        name=tk.StringVar(master=self,value='Credits')
        picker=ttk.Combobox(row,state='readonly',textvariable=name,width=26)
        def choices():
            picker.configure(values=['Credits','TF Serum',*sorted(g.resources,key=str.casefold)])
        choices()
        picker.config(postcommand=choices)
        picker.pack(side='left',padx=(0,12))
        current=tk.Label(row,bg=self.c['panel'],fg=self.c['gold'],font=('Arial',10,'bold'),anchor='w')
        current.pack(side='left',fill='x',expand=True)
        row=self.row(box)
        tk.Label(row,text='New amount',bg=self.c['panel'],fg=self.c['text']).pack(side='left',padx=(0,8))
        value=tk.StringVar(master=self,value='')
        entry=tk.Entry(row,textvariable=value,width=18,font=('Arial',11))
        entry.pack(side='left',padx=(0,8))
        def refresh():
            try:label='On hand   '+display(stock(g,name.get()))
            except ValueError:label='Choose another resource'
            if label!=current.cget('text'):current.config(text=label)
        def changed(event):
            value.set('')
            self.status.config(text='')
            refresh()
            entry.focus_set()
        def apply():
            key=name.get()
            old,new=set_stock(g,key,value.get(),milks,cheeses)
            refresh()
            self.status.config(text=f'{key}   {display(old)} → {display(new)}')
            value.set('')
        picker.bind('<<ComboboxSelected>>',changed)
        button=self.button(row,'Set amount',apply)
        entry.bind('<Return>',lambda event:button.invoke())
        timer=None
        def tick(event=None):
            nonlocal timer
            if event is not None and timer is not None:box.after_cancel(timer)
            timer=None
            if box.winfo_ismapped():
                refresh()
                timer=box.after(300,tick)
        box.bind('<Map>',tick)
        box.bind('<Unmap>',tick)

    def farmhands(self,parent,game):
        box=self.box(parent,'Farmhand Generator','Add directly to the roster. No volunteers or serum are spent. Required species upgrades and extra apartment slots are free.')
        row=self.row(box)
        def label(text):
            tk.Label(row,text=text,bg=self.c['panel'],fg=self.c['text']).pack(side='left',padx=(0,5))
        label('Species')
        species=ttk.Combobox(row,state='readonly',values=['Random',*game['FORMS']],width=17)
        species.set('Cow')
        species.pack(side='left',padx=(0,12))
        label('Gender')
        gender=ttk.Combobox(row,state='readonly',values=['Random','Male','Female'],width=10)
        gender.set('Random')
        gender.pack(side='left',padx=(0,12))
        def restrict(event):
            fixed=game['FORMS'].get(species.get(),{}).get('female_only',False)
            if fixed:
                gender.set('Female')
                gender.configure(state='disabled')
            elif str(gender.cget('state'))=='disabled':
                gender.configure(state='readonly')
                gender.set('Random')
        species.bind('<<ComboboxSelected>>',restrict)
        label('Count (1–1,000)')
        count=self.number(row)
        row=self.row(box)
        traits=tk.BooleanVar(master=box,value=False)
        ttk.Checkbutton(row,text='Random traits (desired gender and form)',variable=traits).pack(side='left',padx=(0,12))
        def create():
            result=generate_farmhands(self.game,game,species.get(),gender.get(),count.get(),traits.get())
            self.status.config(text=result)
        self.button(row,'Generate Farmhands',create)
        row=self.row(box)
        self.button(row,'Bulk Job Assignment',lambda:BulkJobs(self.game))
        self.button(row,'Bulk Gift Distribution',lambda:BulkJobs(self.game,gifts=True))

    def security(self,parent):
        import security_core as sc
        box=self.box(parent,'Force Next Robbery','Random follows the current threat level. A fixed count accepts 1–50. A new choice replaces the queued robbery.')
        row=self.row(box)
        random_mode=tk.BooleanVar(master=self,value=True)
        switch=ttk.Checkbutton(row,text='Random intruders',variable=random_mode)
        switch.pack(side='left',padx=(0,10))
        count=ttk.Spinbox(row,from_=1,to=50,width=6)
        count.set(1)
        count.pack(side='left',padx=(0,10))
        def toggle():count.config(state='disabled' if random_mode.get() else 'normal')
        switch.configure(command=toggle)
        toggle()
        def apply(kind,n):
            self.status.config(text=security_action(self.game,kind,n))
        self.button(row,'Force Next Robbery',lambda:apply('robbery',None if random_mode.get() else count.get()))
        box=self.box(parent,'Random detainees',f'Security and the required detention space unlock for free. The farm holds up to {sc.CAP[-1]} detainees.')
        row=self.row(box)
        quantity=self.number(row)
        self.button(row,'Give Random Detainees',lambda:apply('detainee',quantity.get()))

    def visitors(self,parent):
        import cover_recruits
        cover_recruits.controls(self,parent)
        import tf_visits
        tf_visits.controls(self,parent,visitors,positive)
        import farm_commissions as jobs
        box=self.box(parent,'Visitor Center','The Visitor Center unlocks for free. Commission staff and story requirements still apply.')
        def line(keys,title,action,label):
            keys=list(keys)
            row=self.row(box)
            choice=ttk.Combobox(row,values=[title(k) for k in keys],state='readonly')
            choice.pack(side='left',fill='x',expand=True,padx=(0,8))
            if keys:choice.current(0)
            def apply():
                if choice.current()<0:return
                key=keys[choice.current()]
                if action is jobs.offer and not jobs.staff_ok(self.game,key):
                    raise ValueError('Hire the Queen and wait the configured delay from contact.' if key==jobs.nova.JOB else 'Requires a Sheep farmhand.')
                visitors(self.game)
                if not action(self.game,key):raise ValueError('Already requested, completed or owned.')
                page=getattr(self.game,'vc_page',None)
                if page and page.winfo_exists() and page.view in ('Lobby','Commissions'):page.page(page.view)
                self.game.update_ui()
                self.status.config(text='Added '+choice.get())
            self.button(row,label,apply)
        line(jobs.JOBS,lambda k:jobs.read_scene(k,'before')[0],jobs.offer,'Start commission')
        line(jobs.MAGAZINES,jobs.magazine_title,jobs.grant_issue,'Grant magazine')

    def time_controls(self,parent):
        import tf_controls
        tf_controls.speed_controls(self,parent)
        g=self.game
        box=self.box(parent,'End days','Run daily resets, nightly events and visitor settlements. Skipped hours do not produce extra resources. Only the last report opens.')
        self.progress=tk.Label(box,bg=self.c['panel'],fg=self.c['gold'],anchor='w',font=('Arial',11,'bold'))
        self.progress.pack(fill='x')
        row=self.row(box)
        days=self.number(row)
        self.actions=[self.button(row,'Skip days',lambda:self.begin(positive(days.get())))]
        self.stop=self.button(row,'Stop',self.finish)
        self.stop.config(state='disabled')
        row=self.row(box)
        for title,n in [('Next day',1),('Skip a week',7),('Next magazine drop','drop')]:
            self.actions.append(self.button(row,title,lambda n=n:self.begin(n)))
        box=self.box(parent,'Instant Completion','Finish growing crops, the current Fabricator recipe or one batch per assigned crafter. Recipes still need their ingredients.')
        row=self.row(box)
        for label,key in [('Crops','crops'),('Fabricator','machine'),('Crafting jobs','jobs'),('Finish all','all')]:
            self.actions.append(self.button(row,label,lambda k=key:self.status.config(text=complete(g,k))))
        box=self.box(parent,'Jump to a date','Change the calendar immediately. These shortcuts skip all daily processing.')
        row=self.row(box)
        self.date=self.number(row,g.current_day)
        for title,fn in [('Set current day',lambda:self.jump(positive(self.date.get()))),
                         ('Day 100',lambda:self.jump(100)),('+100 Days',lambda:self.jump(g.current_day+100))]:
            self.actions.append(self.button(row,title,fn))
        import security_artwork
        self.button(self.row(self.frames['Events & QA']),'Preview event and achievement art',lambda:security_artwork.preview_menu(g))

    def refresh_day(self):
        self.progress.config(text=f'Day {self.game.current_day:,}')

    def jump(self,day):
        g=self.game
        g.current_day=g.volunteer_pool_day=day
        g.day_elapsed_seconds=0.
        g.refresh_existing_volunteer_pool()
        g.ensure_volunteer_button_count(len(g.volunteers))
        g.refresh_volunteer_buttons()
        g.update_volunteer_pool_ui()
        g.update_day_display()
        g.update_ui()
        self.date.set(str(day))
        self.refresh_day()
        self.status.config(text=f'Calendar set to day {day:,}')

    def begin(self,n):
        g=self.game
        if getattr(g,'_skip_active',False):return
        try:import end_day_cheat
        except ModuleNotFoundError:
            if n=='drop':raise ValueError('The magazine schedule needs end_day_cheat.py in the game folder.')
            self.dates={}
        else:
            if n=='drop':visitors(g)
            self.dates=end_day_cheat.schedule(g)
        self.start=g.current_day
        if n=='drop':
            if not self.dates:raise ValueError('No magazine drop scheduled. Check commissions and previously acquired issues.')
            n=min(self.dates)-self.start
        self.target=self.start+n
        self.initial=g.vc.get('fashion_lifetime',0)
        g._skip_active=True
        for btn in [*self.actions,*self.buttons.values()]:btn.config(state='disabled')
        self.stop.config(state='normal')
        self.status.config(text='Processing days…')
        self.job=self.after(1,self.step)

    def step(self):
        self.job=None
        g=self.game
        if tf_panels.stack(g)[-1] is not self:
            self.job=self.after(100,self.step)
            return
        try:
            old=g.current_day
            report=settle(g)
            if self.pending:getattr(g,'vc_reports',{}).pop(old-1,None)
            self.pending=report
            g.update_ui()
            self.progress.config(text=f'Day {g.current_day:,} of {self.target:,}')
        except Exception as err:
            self.finish('Stopped • '+str(err))
            return
        if g.current_day>=self.target:self.finish()
        else:self.job=self.after(5,self.step)

    def finish(self,error=None):
        g=self.game
        if not getattr(g,'_skip_active',False):return
        g._skip_active=False
        if self.job is not None:self.after_cancel(self.job)
        self.job=None
        for btn in [*self.actions,*self.buttons.values()]:btn.config(state='normal')
        self.stop.config(state='disabled')
        self.date.set(str(g.current_day))
        self.refresh_day()
        releases=[name for d in sorted(self.dates) if d<=g.current_day for name in self.dates[d]]
        note=f'Day {self.start:,} → {g.current_day:,}   •   Clothing royalties +{g.vc.get("fashion_lifetime",0)-self.initial:,} cr'
        if releases:note+='   •   '+', '.join(releases)
        self.status.config(text=error or note)
        report,self.pending=self.pending,None
        if report:g.show_end_of_day_report(*report[0],**report[1])

    def destroy(self):
        self.finish()
        self.game.cheat_window=None
        super().destroy()

# Bulk job assignments keep references to the selected members. A roster
# refresh can reorder indices, and different farmhands can share a name.
class JobSelection:
    def __init__(self,g):
        self.g=g
        self.checked={}
        self.matches=[]
        self.filters=('All species','All genders','All jobs',False)

    def jobs(self):
        g=self.g
        return sorted(set(g.job_definitions)|set(g.researched_jobs)|
                      {'Harvesting','Livestreamer','Fabricator Operator'})

    def roster(self):
        return [m for m in self.g.farm_members
                if m is not getattr(self.g,'player_member',None) and not m.is_manager]

    def filter(self,species,gender,job,unemployed):
        self.filters=species,gender,job,unemployed
        self.matches=[m for m in self.roster()
                      if (species=='All species' or m.form_name==species)
                      and (gender=='All genders' or m.current_gender==gender)
                      and (not m.job if unemployed else job=='All jobs' or m.job==job)]
        self.checked={id(m):m for m in self.matches if id(m) in self.checked}

    def select_all(self):
        self.checked={id(m):m for m in self.matches}

    def toggle(self,m,enabled):
        if enabled:self.checked[id(m)]=m
        else:self.checked.pop(id(m),None)

    def validate_selection(self):
        previous=len(self.checked)
        self.filter(*self.filters)
        if previous!=len(self.checked):
            raise ValueError('The roster changed. Review the remaining selections and try again.')
        if not self.checked:raise ValueError('Check at least one farmhand.')

    def apply(self,target):
        g=self.g
        if target!='No Job' and target not in self.jobs():
            raise ValueError('Choose a new job.')
        self.validate_selection()
        job=None if target=='No Job' else target
        changes=[m for m in self.checked.values() if m.job!=job]
        if not changes:raise ValueError('Everyone checked already has that assignment.')
        if job:
            require(g,['job::'+job])
            g.researched_jobs.add(job)
            g.refresh_job_unlock_ui()
            if job=='Cheesemaking':g.refresh_cheese_unlock_ui()
        for m in changes:
            m.job=job
            m.job_progress=0.0
            if job=='Cheesemaking' and not getattr(m,'cheese_types',None):
                m.cheese_types=['Cow Cheese']
                m.cheese_recipe_index=0
        self.checked.clear()
        self.filter(*self.filters)
        g.refresh_farm_members()
        g.refresh_managers()
        g.update_crop_ui(force=True)
        g.update_ui()
        return len(changes)

def sync_equipment(member):
    member.equipped_collar=member.equipped_items.get('collar')
    member.has_personal_massager=member.equipped_items.get('personal_massager')=='Personal Massager'

class GiftSelection(JobSelection):
    def classify(self,m,item,slot):
        g=self.g
        if not g.member_can_equip_item(m,item):return 'ineligible',None
        g.sync_legacy_item_state(m)
        old=m.equipped_items.get(slot)
        if old==item:return 'equipped',old
        return ('replace' if old else 'give'),old

    def plan(self,item):
        g=self.g
        if item not in g.get_gift_item_definitions():raise ValueError('Choose a gift.')
        slot=g.get_item_slot(item)
        changes=[]
        counts=dict(give=0,replace=0,equipped=0,ineligible=0)
        for m in self.checked.values():
            state,old=self.classify(m,item,slot)
            counts[state]+=1
            if state in ('give','replace'):changes.append((m,old))
        return slot,changes,counts

    def apply(self,item):
        self.validate_selection()
        g=self.g
        slot,changes,counts=self.plan(item)
        if not changes:raise ValueError('No eligible changes. Choose a different gift or selection.')
        if g.get_gift_item_definitions()[item].get('requires_pretty_uniforms'):
            require(g,['pretty_uniforms'])
        for m,old in changes:
            if old:g.item_inventory[old]=g.item_inventory.get(old,0)+1
            m.equipped_items[slot]=item
            sync_equipment(m)
        # Refresh once per batch, including an individual gift panel left open.
        g.render_player_card()
        g.refresh_farm_members()
        g.refresh_managers()
        g.update_ui()
        detail=getattr(getattr(g,'_tf_grid',None),'detail',None)
        if detail and detail.mode=='gifts' and detail.member is not None:
            detail.gifts(detail.member)
        return f"Given {len(changes):,} • Returned {counts['replace']:,} • Skipped {counts['ineligible']+counts['equipped']:,}"

class BulkJobs(tf_panels.Page):
    """In-window checklist with one reusable checkbutton per visible row."""
    def __init__(self,g,gifts=False):
        super().__init__(g,'Bulk Gift Distribution' if gifts else 'Bulk Job Assignment',
                         'bulk_gifts' if gifts else 'bulk_jobs',close_text='Back to People')
        self.gifts=gifts
        self.model=GiftSelection(g) if gifts else JobSelection(g)
        c=self.c=g.colors
        def bar():
            f=tk.Frame(self,bg=c['panel'])
            f.pack(fill='x',padx=14,pady=3)
            return f
        def text(parent,title):
            w=tk.Label(parent,text=title,bg=c['panel'],fg=c['text'],anchor='w')
            w.pack(side='left',padx=8,pady=6)
            return w
        def combo(parent,values,width):
            field=ttk.Combobox(parent,values=values,state='readonly',width=width)
            field.current(0)
            field.pack(side='left',padx=6,pady=8)
            return field
        def button(parent,title,fn):
            w=tk.Button(parent,text=title,command=fn,bg=c['accent'],fg='white',
                        font=('Arial',10,'bold'),relief='flat',padx=9,pady=5)
            w.pack(side='left',padx=6,pady=5)
            return w
        roster=self.model.roster()
        filters=bar()
        self.species=combo(filters,['All species',*sorted({m.form_name for m in roster})],18)
        self.gender=combo(filters,['All genders',*sorted({m.current_gender for m in roster})],12)
        self.job=combo(filters,['All jobs',*sorted({m.job for m in roster if m.job})],22)
        self.unemployed=tk.BooleanVar(master=self,value=False)
        ttk.Checkbutton(filters,text='Unemployed only',variable=self.unemployed,
                        command=self.filter).pack(side='left',padx=6)
        for field in (self.species,self.gender,self.job):
            field.bind('<<ComboboxSelected>>',self.filter)
        actions=bar()
        button(actions,'Select All Matching',self.all)
        button(actions,'Clear Selection',self.clear)
        self.counter=text(actions,'')
        hint=tk.Label(self,text=('Gifts are free. Replaced items return to inventory. Checked farmhands stay selected for the next gift.'
                     if gifts else 'Changing jobs resets crafting progress. Required research is free. Existing cheese choices are kept.'),
                      bg=c['panel_dark'],fg=c['text'],anchor='w',wraplength=800,justify='left')
        hint.pack(side='bottom',fill='x',padx=16,pady=5)
        footer=tk.Frame(self,bg=c['panel'])
        footer.pack(side='bottom',fill='x',padx=14,pady=4)
        text(footer,'Gift' if gifts else 'New job')
        options=(['Choose a gift',*sorted(g.get_gift_item_definitions(),key=str.casefold)] if gifts
                 else ['Choose a job',*self.model.jobs(),'No Job'])
        self.target=combo(footer,options,29 if gifts else 23)
        self.apply_button=button(footer,'Give to Checked' if gifts else 'Apply to Checked',self.apply)
        self.target.bind('<<ComboboxSelected>>',self.change_target)
        if gifts:
            self.preview=tk.Label(self,bg=c['panel_dark'],fg=c['gold'],anchor='w')
            self.preview.pack(side='bottom',fill='x',padx=16,pady=3)
        self.status=text(footer,'')
        self.status.config(fg=c['gold'],wraplength=350,justify='left')
        body=tk.Frame(self,bg=c['panel_dark'])
        body.pack(fill='both',expand=True,padx=14,pady=4)
        self.height=max(34,int(self.winfo_fpixels('1i')*.34))
        cv=self.cv=tk.Canvas(body,bg=c['panel_dark'],highlightthickness=0,
                             bd=0,yscrollincrement=self.height)
        self.scroll=ttk.Scrollbar(body,orient='vertical',command=cv.yview)
        self.scroll.pack(side='right',fill='y')
        cv.pack(fill='both',expand=True)
        self.pool=[]
        self.drawn=None
        cv.configure(yscrollcommand=self.scrolled)
        cv.bind('<Configure>',self.resize)
        self.filter()

    def scrolled(self,first,last):
        self.scroll.set(first,last)
        self.paint()

    def filter(self,event=None):
        idle=self.unemployed.get()
        self.job.configure(state='disabled' if idle else 'readonly')
        if idle:self.job.current(0)
        self.model.filter(self.species.get(),self.gender.get(),self.job.get(),idle)
        self.status.config(text='')
        self.refresh()

    def resize(self,event=None):
        # Round the last scroll position up to a whole row so the final
        # checkbox remains reachable at every window height.
        h=self.cv.winfo_height()
        total=len(self.model.matches)*self.height
        bottom=h+max(0,(total-h+self.height-1)//self.height)*self.height
        self.cv.configure(scrollregion=(0,0,1,bottom))
        self.paint()

    def refresh(self):
        self.resize()
        self.cv.yview_moveto(0)
        self.paint(True)
        self.count()

    def change_target(self,event=None):
        self.status.config(text='')
        self.paint(True)
        self.count()

    def count(self):
        n=len(self.model.checked)
        total=len(self.model.matches)
        self.counter.config(text=f'{n:,} checked  /  {total:,} matching' if total else 'No matching farmhands')
        ready=n and self.target.current()>0
        if self.gifts:
            note='Choose a gift and check the recipients.'
            if ready:
                _,changes,counts=self.model.plan(self.target.get())
                ready=bool(changes)
                note=(f"Will give {len(changes):,}  •  Replacing {counts['replace']:,}  •  "
                      f"Already equipped {counts['equipped']:,}  •  Ineligible {counts['ineligible']:,}")
            self.preview.config(text=note)
        self.apply_button.config(state='normal' if ready else 'disabled')

    def all(self):
        self.model.select_all()
        self.paint(True)
        self.count()

    def clear(self):
        self.model.checked.clear()
        self.paint(True)
        self.count()

    def toggle(self,index):
        row=self.pool[index]
        if row['member'] is not None:
            self.model.toggle(row['member'],row['value'].get())
            self.count()

    def paint(self,force=False):
        cv=self.cv
        w,h=cv.winfo_width(),cv.winfo_height()
        start=max(0,int(cv.canvasy(0)//self.height))
        if not force and self.drawn==(start,w,h):return
        self.drawn=(start,w,h)
        shown=self.model.matches[start:start+h//self.height+2]
        while len(self.pool)<len(shown):
            idx=len(self.pool)
            v=tk.BooleanVar(master=cv)
            b=tk.Checkbutton(cv,variable=v,command=lambda i=idx:self.toggle(i),
                anchor='w',padx=8,bd=0,highlightthickness=0,font=('Arial',10),
                fg=self.c['text'],activeforeground='white',activebackground=self.c['accent'],
                selectcolor=self.c['panel_dark'])
            item=cv.create_window(0,0,anchor='nw',window=b,height=self.height-1)
            self.pool.append(dict(item=item,widget=b,value=v,member=None))
        for i,row in enumerate(self.pool):
            if i>=len(shown):
                row['member']=None
                cv.itemconfigure(row['item'],state='hidden')
                continue
            m=row['member']=shown[i]
            row['value'].set(id(m) in self.model.checked)
            suffix=''
            if self.gifts and self.target.current()>0:
                item=self.target.get()
                state,old=self.model.classify(m,item,self.game.get_item_slot(item))
                suffix='    •    '+dict(ineligible='Ineligible',equipped='Already equipped',
                                        replace=f'Returns {old}',give='Free slot')[state]
            row['widget'].config(text=f"{start+i+1}.  {m.current_name}    •    {m.form_name}    •    {m.current_gender}    •    {m.job or 'No Job'}{suffix}",
                                  bg=self.c['panel' if (start+i)%2==0 else 'panel_dark'])
            cv.coords(row['item'],0,(start+i)*self.height)
            cv.itemconfigure(row['item'],state='normal',width=max(1,w))

    def apply(self):
        try:
            job=self.target.get()
            n=self.model.apply(job)
            message=n if self.gifts else f'{n:,} updated • {job}'
        except ValueError as err:
            message=str(err)
        if self.gifts:
            self.resize()
            self.paint(True)
            self.count()
        else:self.refresh()
        self.status.config(text=message)
