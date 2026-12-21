"""Presentation bridge for the existing Security core; never awards Credits itself."""
import functools
from pathlib import Path
import tkinter as tk
from tkinter import ttk
import security_core as sc
import security_integration as si

ROOT=Path(__file__).resolve().parent.parent
DATA=ROOT/'data'/'journal'
EVENTS=('Intruders','A call from Beyond','First Robbery Attempt')
ALIASES={'Second Chance':'Reassigned'}
SINGLE={'Reassigned','New Beginnings'}
SLUGS={'Not on My Watch':'not_on_my_watch','Caught Red-Handed':'caught_red_handed','Bounty Hunter':'bounty_hunter','Most Wanted':'most_wanted','Reassigned':'reassigned','New Beginnings':'new_beginnings','Fort Knox':'fort_knox','Maximum Security':'maximum_security','Untouchable':'untouchable',"Crime Doesn't Pay":'crime_doesnt_pay'}
EVENT_ART={'Intruders':'Events/event_intruders.png','A call from Beyond':'Events/event_call_from_beyond.png','First Robbery Attempt':'Events/event_first_robbery_attempt.png'}
CONDITIONS={'repelled':'Repel {n:,} intruder(s).','captured':'Capture {n:,} intruder(s).','bounties':'Turn in {n:,} criminals for bounties.','wanted_bounties':'Turn in {n:,} Wanted criminals for bounties.','transformed':'Recondition {n:,} detainee(s).','highest_security':'Reach {n:,} Security Points (recorded during night resolution).','safe_streak':'Complete {n:,} consecutive nights without an intruder getting through; nights with no robbery count.','bounty_revenue':'Collect {n:,} Credits in bounty payments.'}

def sections(filename):
    out={};key=None;buf=[]
    for raw in (DATA/filename).read_text(encoding='utf-8-sig').splitlines():
        line=raw.strip()
        if line.startswith('#'):continue
        if line.startswith('[') and line.endswith(']'):
            if key is not None:out[key]='\n'.join(buf).strip()
            key=line[1:-1];buf=[]
        elif key is not None:buf.append(raw)
    if key is not None:out[key]='\n'.join(buf).strip()
    return out

def display_name(name):return ALIASES.get(name,name)
def artwork(g,name,variant=None):
    if name in EVENT_ART:return EVENT_ART[name]
    name=display_name(name)
    if name not in SLUGS:return None
    if name in SINGLE:suffix=''
    else:
        if variant is None:variant='robobimbo' if 'Cyborg' in getattr(g,'hired_managers',()) else 'sheep_dog'
        suffix='_'+variant
    return 'Achievements/achievement_security_'+SLUGS[name]+suffix+'.png'

def definitions(g):
    text=sections('security_achievements.txt');out={}
    for internal,key,n,reward in sc.ACH:
        name=display_name(internal)
        requirement=CONDITIONS[key].format(n=n)
        reward_line=f'Reward: {reward:,} Credits.' if reward else 'No Credit reward is configured in this build.'
        out[name]={'description':text.get(name,requirement)+'\n\nRequirement: '+requirement+'\n'+reward_line,'image':artwork(g,name)}
    return out

def earned(g):
    s=getattr(g,'sec',{})
    return {display_name(n) for n in s.get('achievements',()) if display_name(n) in SLUGS}

def sync_native(g,notify=()):
    """Historical awards are copied silently; only newly earned core awards queue alerts."""
    if not hasattr(g,'unlocked_achievements'):return
    native=g.unlocked_achievements
    if 'Second Chance' in native:native.discard('Second Chance');native.add('Reassigned')
    new=earned(g)-native
    native.update(new)
    queue=getattr(g,'achievement_alert_queue',None)
    if queue is not None:
        for name in notify:
            name=display_name(name)
            if name in new and name not in queue:queue.append(name)
    if queue and not getattr(g,'achievement_alert_active',False) and notify and not getattr(g,'_sec_loading',False):
        g.show_next_achievement_alert()

def show_card(g,name,variant=None,preview=False,on_close=None):
    """Centered card with a scrollable description; preserve images at aspect ratio."""
    w=tk.Toplevel(g.root);w.title(('Preview — ' if preview else '')+name);w.transient(g.root)
    w.configure(bg='#263846');screen_h=w.winfo_screenheight();screen_w=w.winfo_screenwidth()
    width=min(700,max(340,screen_w-60));size=min(480,max(150,screen_h-400),width-40)
    tk.Label(w,text=name,font=('Arial',18,'bold'),bg='#263846',fg='#ffda80').pack(pady=(8,4))
    rel=artwork(g,name,variant)
    if rel and (ROOT/'assets'/rel).is_file():si.picture(w,ROOT/'assets'/rel,size)
    body=sections('security_events.txt').get(name,'') if name in EVENTS else definitions(g)[display_name(name)]['description']
    if name=='A call from Beyond':body+='\n\n'+sections('security_events.txt').get('Queen Xilarxia greeting','')
    frame=tk.Frame(w,bg='#263846');frame.pack(fill='both',expand=True,padx=12,pady=4)
    scroll=ttk.Scrollbar(frame);scroll.pack(side='right',fill='y')
    t=tk.Text(frame,wrap='word',height=8,width=60,font=('Arial',11),bg='#263846',fg='white',relief='flat',padx=8,pady=5,yscrollcommand=scroll.set);t.pack(side='left',fill='both',expand=True);scroll.configure(command=t.yview);t.insert('1.0',body);t.configure(state='disabled')
    def close():
        w.destroy()
        if on_close:on_close()
    row=ttk.Frame(w);row.pack(pady=8)
    if name=='Intruders' and not preview:
        def open_security():close();g.show_center_page('Security')
        ttk.Button(row,text='Open Security',command=open_security).pack(side='left',padx=5)
    ttk.Button(row,text='Continue',command=close).pack(side='left',padx=5)
    w.protocol('WM_DELETE_WINDOW',close);si.center_window(w,g.root,width,min(screen_h-80,size+300));return w

def preview_menu(g):
    w=tk.Toplevel(g.root);w.title('Security artwork previews');w.transient(g.root)
    ttk.Label(w,text='Preview any reviewed card. No progress, rewards or hires are changed.',wraplength=420).pack(padx=12,pady=10)
    name=tk.StringVar(value=EVENTS[0]);variant=tk.StringVar(value='current')
    ttk.Combobox(w,textvariable=name,values=EVENTS+tuple(SLUGS),state='readonly',width=30).pack(pady=5)
    ttk.Combobox(w,textvariable=variant,values=('current','sheep_dog','robobimbo'),state='readonly',width=30).pack(pady=5)
    ttk.Button(w,text='Preview',command=lambda:show_card(g,name.get(),None if variant.get()=='current' else variant.get(),True)).pack(pady=10)
    si.center_window(w,g.root)

def install(game):
    C=game.TransFarmGame
    if getattr(C,'_security_artwork_installed',False):return
    C._security_artwork_installed=True
    # The previously installed Security layer retains all mechanical rules.
    old_rewards=si.rewards
    @functools.wraps(old_rewards)
    def rewards(g):
        before=set(g.sec['achievements']);result=old_rewards(g)
        fresh=[n for n in g.sec['achievements'] if n not in before]
        sync_native(g,fresh);return result
    si.rewards=rewards
    old_night=si.finish_night
    @functools.wraps(old_night)
    def night(g,day):
        before=g.sec['stats'].get('attempts',0);result=old_night(g,day)
        if not before and g.sec['stats'].get('attempts',0)>0 and not getattr(g,'_sec_loading',False):
            g.root.after_idle(lambda:show_card(g,'First Robbery Attempt'))
        return result
    si.finish_night=night
    # Preserve the original event unlock, replay, sync, and manager refresh behavior.
    def intruders(g,force=False,replay=False):
        if force and not g.sec['unlocked']:
            g.sec['unlocked']=True;g.sec['event_day']=g.current_day;sc.log(g.sec,g.current_day,'Intruders',forced=True)
        if not hasattr(g,'root'):return
        if replay or not getattr(g,'_sec_event_seen',False):
            g._sec_event_seen=True;g.root.after_idle(lambda:show_card(g,'Intruders'))
        si.sync(g)
        if hasattr(g,'manager_frame'):g.refresh_managers()
    si.event=intruders
    def defs(old,g):
        d=old(g);d.update(definitions(g));return d
    si.wrap(C,'get_achievement_definitions',defs)
    def check(old,g,*a,**kw):
        sync_native(g);return old(g,*a,**kw)
    si.wrap(C,'check_achievements',check)
    def loaded(old,g,*a,**kw):
        result=old(g,*a,**kw);sync_native(g);return result
    si.wrap(C,'apply_loaded_save_data',loaded)
    def saved(old,g,*a,**kw):
        sync_native(g);return old(g,*a,**kw)
    si.wrap(C,'build_save_data',saved)
    def journal(old,g,filename):
        d=old(g,filename)
        if filename=='achievements.txt':d.update({n:v['description'] for n,v in definitions(g).items()})
        elif filename=='events.txt':d.update({n:v for n,v in sections('security_events.txt').items() if n in EVENTS})
        return d
    si.wrap(C,'load_journal_entries',journal)
    def discovered(old,g):
        sync_native(g);d=old(g);d.setdefault('Achievements',set()).update(earned(g));d['Achievements'].discard('Second Chance')
        if getattr(g,'sec',{}).get('stats',{}).get('attempts',0)>0:d.setdefault('Events',set()).add('First Robbery Attempt')
        return d
    si.wrap(C,'get_discovered_journal_entries',discovered)
    def image(old,g,category,name):
        if category=='Events' and name in EVENTS or category=='Achievements' and display_name(name) in SLUGS:return artwork(g,name)
        return old(g,category,name)
    si.wrap(C,'get_journal_image',image)
    def contact(old,g):
        w=getattr(g,'bimbosian_event_window',None)
        if w is not None and w.winfo_exists():w.lift();return
        def close():g.bimbosian_event_window=None;g.refresh_managers()
        g.bimbosian_event_window=show_card(g,'A call from Beyond',on_close=close)
    si.wrap(C,'show_bimbosian_contact_event',contact)
    def cheats(old,g,*a,**kw):
        result=old(g,*a,**kw);w=getattr(g,'cheat_window',None)
        if w is not None and w.winfo_exists() and not getattr(w,'security_art_preview_button',False):
            w.security_art_preview_button=True;ttk.Button(w,text='Preview Security Events & Achievements',command=lambda:preview_menu(g)).pack(side='top',fill='x',padx=8,pady=4)
        return result
    si.wrap(C,'open_cheat_menu',cheats)
