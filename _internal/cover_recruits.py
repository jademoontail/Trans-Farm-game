"""Commission farmhands and release schedules. First hire dates live in the visitor center save."""
import random
import farm_commissions as jobs

PEOPLE = {
    'daisy': ('Martin Butterfield','Daisy Butterfield','Cow','Female'),
    'amber': ('Daniel Whitmore','Amber Honeywell','Honey Bee','Female'),
    'bear': ('Benjamin Walker','Bear Walker','Sheep Dog','Male'),
    'valeria': ('Matthew Bennett','Valeria Goldscale','Dragon','Female'),
}
def portrait(key):
    return 'VisitorCenter/Commissions/'+key+'-icon.png'

HIRES={
    '10-Metal':('Goat',None),
    '03-SIN':('Demon','Female'),
    '09-WOOL':('Sheep',None),
    **{k:(v[2],'Female' if k=='daisy' else None) for k,v in PEOPLE.items()}
}
LABELS={'10-Metal':'Can Crushers','03-SIN':'Choir Boy','09-WOOL':'A Wool New Me',
        'tour':'Can Crushers: The Whole Band','request-beyond':'Request from Beyond'}
BASE={'06-Science-2':'Bimbocop recruitment (Science! Issue 01 unlocked)', '01-Mister-To-Miss':'Visitor Center purchase','05-Conspiracy':'over 500 Man Milk in storage',
      '06-Science':'Farm Drone unlocked and Latex Drone present'}

def delay(g,kind,key,default):
    return g.vc.get('release_delays',{}).get(kind,{}).get(key,default)

def commission_days(g,key):
    return delay(g,'jobs',key,3)

def default_days(key):
    issue=jobs.MAGAZINES[key]
    return issue.get('unlock',{}).get('contact_delay',issue.get('delay',0 if key in BASE else 1))

def issue_days(g,key):
    return delay(g,'issues',key,default_days(key))

def first_ready(g,key):
    if not g.visitor_owned:return None
    from magazine_balance import eligible
    if key=='06-Science-2':
        if not eligible(g,key):return None
        return g.vc.get('bimbocop_hire_day')
    if not eligible(g,key):return None
    return g.vc.setdefault('magazine_first_ready',{}).setdefault(key,g.current_day)

def track(g):
    if getattr(g,'_cover_loading',False) or not hasattr(g,'vc') or not hasattr(g,'current_day'):
        return
    if 'Cyborg' in getattr(g,'hired_managers',()):
        g.vc.setdefault('bimbocop_hire_day',g.current_day)
    dates=g.vc.setdefault('cover_first_hire',{})
    for k,(species,sex) in HIRES.items():
        if k not in dates and any(m.form_name==species and not m.is_manager and
                (not sex or m.current_gender==sex) for m in getattr(g,'farm_members',())):
            dates[k]=g.current_day
        if k in dates and g.current_day>=dates[k]+commission_days(g,k) and g.visitor_owned:
            jobs.offer(g,k)
    if g.visitor_owned:
        for key in BASE:
            if key not in g.vc.get('magazine_first_ready',{}):first_ready(g,key)

def controls(menu,parent):
    import tkinter as tk
    from tkinter import ttk
    g=menu.game
    box=menu.box(parent,'Commission and magazine delays',
        'Days after the listed event. Zero allows same-day release. Changes apply to this save. Existing requests and owned issues stay unlocked.')
    labels={**LABELS,**{k:jobs.read_scene(k,'before')[0] for k in PEOPLE}}
    def editor(kind,keys,titles):
        tk.Label(box,text='Commission' if kind=='jobs' else 'Magazine release',bg=menu.c['panel'],
                 fg=menu.c['gold'],anchor='w',font=('Arial',10,'bold')).pack(fill='x')
        row=menu.row(box)
        picker=ttk.Combobox(row,state='readonly',values=titles,width=26)
        picker.pack(side='left',expand=True,fill='x',padx=(0,8))
        picker.current(0)
        value=menu.number(row)
        hint=tk.Label(box,bg=menu.c['panel'],fg=menu.c['text'],anchor='w',wraplength=620,justify='left')
        hint.pack(fill='x',pady=(0,8))
        def refresh(event=None):
            key=keys[picker.current()]
            if kind=='jobs':
                default=3
                if key in HIRES:
                    species,sex=HIRES[key]
                    event='first '+('female ' if sex else '')+species+' hire'
                elif key=='tour':event='both Can Crushers and Choir Boy completed (guest draw)'
                else:event='first Bimbosian contact (Queen hire also required)'
            else:
                default=default_days(key)
                event=BASE.get(key) or ('first Bimbosian contact' if key=='05-Conspiracy-2' else
                       'completion of '+', '.join(labels[k] for k in jobs.MAGAZINES[key]['requires_commissions']))
            value.set(str(delay(g,kind,key,default)))
            hint.config(text=f'Days after {event}   •   Default {default}')
        def save(reset=False):
            key=keys[picker.current()]
            raw=value.get().strip()
            if not reset and (not raw.isascii() or not raw.isdecimal() or len(raw)>9):
                raise ValueError('Enter a whole number of days from 0 to 999999999.')
            settings=g.vc.setdefault('release_delays',{}).setdefault(kind,{})
            if reset:settings.pop(key,None)
            else:settings[key]=int(raw)
            refresh()
            g.update_ui()
            menu.status.config(text=picker.get()+'  •  '+value.get()+' days')
        picker.bind('<<ComboboxSelected>>',refresh)
        menu.button(row,'Apply',save)
        menu.button(row,'Reset',lambda:save(True))
        refresh()
    editor('jobs',list(labels),list(labels.values()))
    issues=[k for k,v in jobs.MAGAZINES.items() if not v.get('cover_only_test')]
    editor('issues',issues,[jobs.magazine_title(k) for k in issues])

def recruit(g,k):
    original,name,species,gender=PEOPLE[k]
    if any(m.portrait==portrait(k) for m in g.farm_members):
        return None
    return Member(original,name,'Male',species,gender,g.get_production_for_form(species,gender),
        portrait(k),is_trans=gender!='Male',is_therian=True,therian_animal=species,
        transformation_happiness_bonus=50 if gender!='Male' else 0,therian_happiness_bonus=50,
        backstory=jobs.read_scene(k,'before')[0]+' — '+jobs.read_scene(k,'after')[1])

def install(C,member,security):
    global Member
    Member=member
    old_update=C.update_ui
    def update(g,*args,**kw):
        track(g)
        return old_update(g,*args,**kw)
    C.update_ui=update
    old_load=C.apply_loaded_save_data
    def load(g,*args,**kw):
        g._cover_loading=True
        try:
            result=old_load(g,*args,**kw)
        finally:
            g._cover_loading=False
        track(g)
        return result
    C.apply_loaded_save_data=load
    old_guard=security.contribution
    def guard(g,m):
        return old_guard(g,m)*(1.25 if m.portrait==portrait('bear') else 1)
    security.contribution=guard
    old_happy=C.get_member_happiness
    def happy(g,member):
        base=old_happy(g,member)
        if member.form_name=='Latex Drone' or getattr(member,'security_former',False):
            return base
        if member.form_name=='Sheep' and any(m.portrait==portrait('bear') and
                getattr(m,'security_guard',False) for m in g.farm_members):
            base+=5
        if 'valeria' in g.vc.get('commissions',{}).get('finished',{}) and any(
                m.portrait==portrait('valeria') for m in g.farm_members):
            base+=5
            if g.current_day%7==0 and g.get_time_of_day_name()=='Evening':
                base+=5
        return base
    C.get_member_happiness=happy
    old_rates=C.get_member_raw_rates
    def rates(g,member):
        result=old_rates(g,member)
        if member.portrait==portrait('valeria'):
            return {k:v*1.10 for k,v in result.items()}
        return result
    C.get_member_raw_rates=rates
    old_chat=C.get_member_comment
    def chat(g,member):
        if member.portrait==portrait('bear'):
            member.last_comment=random.choice(['Ear scratches? Give me a moment to finish my patrol!',
                'That tennis ball rolled under the fence. I was just retrieving evidence.',
                'You think I did a good job? Ignore the tail. It does that.'])
            return member.last_comment
        return old_chat(g,member)
    C.get_member_comment=chat
