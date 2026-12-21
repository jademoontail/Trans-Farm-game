"""Editable security dialogue, using the native game's line-per-option convention."""
import random
from pathlib import Path
DATA=Path(__file__).resolve().parent.parent/'data'/'dialogue'

def slug(value):return value.lower().replace(' ','_')

def lines(*parts):
    try:
        return [line.strip() for line in DATA.joinpath(*parts).read_text(encoding='utf-8-sig').splitlines() if line.strip() and not line.lstrip().startswith('#')]
    except OSError:return []

def nonrepeat(options,last=''):
    choices=list(dict.fromkeys(x.strip() for x in options if isinstance(x,str) and x.strip()))
    return random.choice([x for x in choices if x!=last] or choices or ['...'])

def dialogue_enabled(g,form):
    fn=getattr(g,'is_lactation_dialogue_enabled_for_form',None)
    return bool(fn(form) if fn else g.is_lactation_unlocked(form))

def former_pool(g,m):
    form=m.form_name;gender=m.current_gender.lower();folder=('species',slug(form),'former_detainee')
    options=lines(*folder,'general','base.txt')+lines(*folder,'general',gender+'.txt')
    if dialogue_enabled(g,'Latex Drone' if form=='Blank' else form):options+=lines(*folder,'lactation',gender+'.txt')
    if getattr(g,'man_milk_unlocked',False) and gender=='male':
        # An explicitly present empty species file disables the shared pool.
        specific=DATA.joinpath(*folder,'man_milk','male.txt')
        options+=lines(*folder,'man_milk','male.txt') if specific.is_file() else lines('all','former_detainee','man_milk','male.txt')
    job=getattr(m,'job',None)
    if job and job in getattr(g,'researched_jobs',()):options+=lines('all','former_detainee','jobs',slug(job)+'.txt')
    return options

def former_line(g,m):return nonrepeat(former_pool(g,m),getattr(m,'last_comment',''))

def guard_line(m):
    options=lines('species',slug(m.form_name),'security','guard.txt') or lines('all','security','guard.txt')
    choices=[x for x in options if x!=getattr(m,'last_comment','')]
    return random.choice(choices) if choices else None

def event_narration():return '\n'.join(lines('all','security','intruders_event.txt'))

def manager_pool(g):
    folder=('species','cyborg','manager');options=lines(*folder,'general.txt')
    if dialogue_enabled(g,'Human'):options+=lines(*folder,'lactation.txt')
    members=getattr(g,'farm_members',[]);sec=getattr(g,'sec',{})
    flags={'sheep_dog':any(getattr(m,'form_name','')=='Sheep Dog' for m in members),'drone':any(getattr(m,'form_name','') in ('Latex Drone','Blank') for m in members),'rain':'Latex Wolf' in getattr(g,'hired_managers',()) or any(getattr(m,'current_name','')=='Rain' and getattr(m,'is_manager',False) for m in members),'guards':any(getattr(m,'security_guard',False) for m in members),'damage':bool(sec.get('damage')),'detainees':bool(sec.get('detainees')),'upgrades':bool(sec.get('upgrades'))}
    for key,enabled in flags.items():
        if enabled:options+=lines(*folder,key+'.txt')
    return options

def manager_line(g):
    history=getattr(g,'manager_chat_comments',{})
    line=nonrepeat(manager_pool(g),getattr(g,'_sec_last_chief_line','') or history.get('Cyborg',''))
    g._sec_last_chief_line=line;return line
