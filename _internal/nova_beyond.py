"""Request from Beyond. Persistent progress uses existing save dictionaries."""
import random
from nova_framing import FRAMES

JOB='request-beyond'
ISSUE='05-Conspiracy-3'
MILK='Alien Milk'
CHEESE='Alien Cheese'
ADVANCE=1500

def done(g):
    return JOB in getattr(g,'vc',{}).get('commissions',{}).get('finished',{})

def ready(g):
    if not getattr(g,'bimbosian_contact_unlocked',False):return False
    first=g.vc.setdefault('first_bimbosian_contact_day',g.current_day)
    from cover_recruits import commission_days
    return 'Bimbosian' in getattr(g,'hired_managers',{}) and g.current_day>=first+commission_days(g,JOB)

def schedule(g):
    if getattr(g,'visitor_owned',False) and not done(g) and ready(g):
        import farm_commissions as jobs
        jobs.offer(g,JOB)

def deposit(g,state):
    if not state.get('nova_deposit'):
        g.credits+=ADVANCE
        state['nova_deposit']=True

LINES=[
    ('Bimbosian preference +50%', 'Male to female +50%'),
    ('Milk price +25%', 'Milk demand +50%'),
    ('+3 daily volunteers', 'Different gender +50%'),
    ('Milk price +20%', 'Cheese price +35%'),
    ('+3 guests per group', 'VIP chance +25%'),
    ('Visitor revenue +25%', 'Volunteer conversion +50%')]
def campaigns():
    for n,(name,*_) in enumerate(FRAMES,1):
        yield dict(id=f'nova_{n}',title=name+('!' if n in (1,6) else ''),nova_preview=n,
           image=f'../NovaPreviews/{n}-full.png',order=500+n,duration='weekly',
           requires=[],run_cost=0,film_cost=0,effects={'extra_volunteers':3} if n==3 else {})

def missing(g,n):
    if not done(g):return 'Request from Beyond'
    if n==1 and 'Bimbosian' not in g.get_available_transformation_forms():return 'Bimbosian form'
    if n in (2,4):
        needs=[]
        if not g.is_milk_resource_unlocked(MILK):needs.append('Alien Milk')
        if n==4 and not g.is_cheese_unlocked(CHEESE):needs.append('Alien Cheese')
        return ' + '.join(needs)
    if n in (5,6) and not g.visitor_owned:return 'Visitor Center'
    if n==3 and not callable(getattr(g,'generate_volunteers',None)):return 'Recruitment'
    return ''

def live(g,n):
    if not getattr(g,'studio_owned',False):return False
    run=g.studio_runs.get(f'nova_{n}')
    return (run=='live' or (type(run)==int and run>=g.current_day)) and not missing(g,n)

def status(g,n):
    if missing(g,n):return 'Locked'
    run=g.studio_runs.get(f'nova_{n}')
    if live(g,n):return 'Permanent' if run=='live' else f'On air through day {run}'
    return 'Off air' if run=='off' else 'Ready'

def switch(g,n,permanent):
    if not getattr(g,'studio_owned',False) or missing(g,n):return
    key=f'nova_{n}'
    if live(g,n):
        if g.studio_runs[key]=='live':g.studio_runs[key]='off'
        return
    g.studio_runs[key]='live' if permanent else g.current_day+6
    if hasattr(g,'archive_dates'):
        g.archive_dates.setdefault(key,dict(day=g.current_day,paid=0))
    if n==3 and g.vc.get('nova_pool_day')!=g.current_day and hasattr(g,'volunteers'):
        import advertising_studio as ads
        additional=ads.extras(g,3)
        g.vc['nova_pool_day']=g.current_day
        g.volunteers.extend(additional)
        g.ensure_volunteer_button_count(len(g.volunteers))
        g.refresh_volunteer_buttons()
        g.update_volunteer_pool_ui()

def configure(o,a):
    n=a['nova_preview']
    g=o.game
    lock=missing(g,n)
    on=live(g,n)
    stop=on and g.studio_runs[a['id']]=='live'
    o.title.configure(fg='#a7a2ad' if lock else '#ffd172')
    o.odds.configure(text=LINES[n-1][0])
    o.price.configure(text=LINES[n-1][1]+'  •  Free')
    o.status.configure(text=('Needs '+lock) if lock else status(g,n)+'  •  Click art to enlarge')
    o.action.configure(text='Locked' if lock else 'Take off air' if stop else 'Running' if on else 'Run for 7 days',
        state='disabled' if lock or (on and not stop) else 'normal',bg='#625e69' if lock else '#984539' if stop else '#38795d')

def run_button(o,permanent=False):
    if not o.matches:return
    a=__import__('advertising_studio').ADS[o.index]
    n=a.get('nova_preview')
    if not n:return o.swap() if permanent else o.buy(o.index)
    switch(o.game,n,permanent)
    o.refresh()
    o.game.update_ui()

def details(g,n):
    lines=list(LINES[n-1])
    if n==2:lines.append('Demand increases manager auto-sales of Alien Milk, respecting reserves.')
    if missing(g,n):lines.append('Requires '+missing(g,n))
    return '\n'.join(lines+['Free for seven days or permanently until taken off air.','Click the portrait to open the full poster.'])

def preferences(g,v):
    if live(g,3) and random.random()<.5:
        v.desired_gender='Female' if v.gender=='Male' else 'Male'
    if live(g,1):
        if v.gender=='Male' and random.random()<.5:v.desired_gender='Female'
        if (v.desired_gender or v.gender)=='Female' and random.random()<.5:
            v.therian_animal='Bimbosian'
            v.is_therian=True
    if (v.desired_gender or v.gender)=='Male' and v.therian_animal in ('Honey Bee','Bimbosian'):
        v.is_therian=False
        v.therian_animal=None

def prices(g,k):
    if k==MILK:return 1+.25*live(g,2)+.20*live(g,4)
    if k==CHEESE and live(g,4):return 1.35
    return 1

def demand(g,k,rate):
    if k!=MILK or not live(g,2):return int(rate)
    result,g.vc['nova_demand_half']=divmod(3*int(rate)+g.vc.get('nova_demand_half',0),2)
    return result

def revenue(g):
    import farm_commissions as jobs
    return 25*live(g,6)+15*(ISSUE in jobs.displayed(g))

def recruits(g,base):
    if not live(g,6):return base
    total,g.vc['nova_recruit_half']=divmod(3*base+g.vc.get('nova_recruit_half',0),2)
    return total
