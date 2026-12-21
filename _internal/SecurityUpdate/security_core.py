"""Independent balance and state; no game imports."""
import random, uuid, math
from copy import deepcopy
DEFAULT_INTRUDERS_THRESHOLD=1000
THREATS=[(100000,1,2),(250000,1,3),(500000,2,4),(1000000,2,5),(5000000,3,6),(10000000,4,8)]
CAP=[0,2,4,8,16]; CAP_COST=[0,2500,5000,15000,30000]
BASE={'Sheep Dog':150,'Latex Drone':200,'Dragon':175,'Demon':125,'Bimbosian':125}
UPGRADES={'Security Uniforms':(1000,25),'Advanced Security Equipment':(2500,50),'Security Training':(5000,25),'Perimeter Fencing':(5000,25),'Security Cameras':(10000,50),'Automated Security System':(25000,100),'Surveillance Network':(15000,0),'Efficient Patrols':(5000,10),'Advanced Patrol Coordination':(10000,10)}
INFRA=('Perimeter Fencing','Security Cameras','Automated Security System')
ACH=[('Not on My Watch','repelled',1,1000),('Caught Red-Handed','captured',1,2500),('Bounty Hunter','bounties',10,5000),('Most Wanted','wanted_bounties',10,15000),('Second Chance','transformed',1,2500),('New Beginnings','transformed',50,0),('Fort Knox','highest_security',1000,10000),('Maximum Security','highest_security',5000,50000),('Untouchable','safe_streak',30,25000),("Crime Doesn't Pay",'bounty_revenue',100000,20000)]
NAMES=['Daniel','Victor','James','Liam','Noah','Ethan','Caleb','Lucas','Owen','Mason','Felix','Adam','Henry','Miles','Nathan']; SURNAMES=['Mercer','Hayes','Brooks','Reed','Hart','Cole','Shaw','Bennett','Morgan','Wells','Parker','Stone']

def fresh():
    return dict(version=1,intruders_threshold=DEFAULT_INTRUDERS_THRESHOLD,unlocked=False,event_day=None,revenue=0.,peak=0.,threat=0,policy='Balanced',detention=0,detainees=[],unread=False,facility=False,serums=0,upgrades=[],damage={},history=[],nights=[],stats={},achievements=[],exclusive=[],price_level=0,production_level=0,auto_unlocked=False,automation={'standard':{'target':0,'craft':False,'buy':False,'reserve':0,'priority':'Normal'},'reconditioning':{'target':0,'craft':False,'buy':False,'reserve':0,'priority':'Normal'}},notifications={'end_report':True,'damage':True,'detainee':True,'popup':False},override=None,disable_robberies=False,forced=None,forced_outcome=None,serial=0)

def restore(raw):
    s=fresh();raw=deepcopy(raw or {});s.update(raw)
    value=s['intruders_threshold']
    if type(value) is not int or value<1:s['intruders_threshold']=DEFAULT_INTRUDERS_THRESHOLD
    return s

def log(s,day,kind,**fields):
    rec=dict(day=day,kind=kind,**fields);s['history'].append(rec);return rec

def inc(s,key,n=1):s['stats'][key]=s['stats'].get(key,0)+n

def capacity(s):return CAP[max(0,min(4,int(s['detention'])))]
def free(s):return max(0,capacity(s)-len(s['detainees']))
def effective_policy(s):return s['policy'] if free(s)>0 else 'Defensive'
def chance(s):return .15 if 'Surveillance Network' in s['upgrades'] else .25

def revenue(s,amount,day):
    if amount<=0:return False
    s['revenue']+=amount;s['peak']=max(s['peak'],s['revenue'])
    s['threat']=max(s['threat'],max((i for i,t in enumerate(THREATS) if s['peak']>=t[0]),default=0))
    return check_intruders(s,day)

def check_intruders(s,day):
    if not s['unlocked'] and s['revenue']>=s['intruders_threshold']:
        s['unlocked']=True;s['event_day']=day;log(s,day,'Intruders',revenue=s['revenue']);return True
    return False

def set_intruders_threshold(s,amount,day):
    if type(amount) is not int or amount<1:raise ValueError('Enter a positive whole number of Credits.')
    s['intruders_threshold']=amount
    return check_intruders(s,day)

def detainee(s,rng=random,wanted=None,name=None,location=None,bounty=None):
    wanted=rng.random()<.2 if wanted is None else bool(wanted)
    location=location or rng.choices(['Same Town','Same State','Out of State'],weights=[20,30,50] if wanted else [60,30,10])[0]
    s['serial']+=1
    return dict(id=uuid.uuid4().hex,name=name or f'{rng.choice(NAMES)} {rng.choice(SURNAMES)}',gender='Male',wanted=wanted,location=location,bounty=int(bounty if bounty is not None else rng.randint(1000,5000)*(2 if wanted else 1)))

def allocation(points,n,slots,policy,rng=random):
    points=max(0,int(points));n=max(0,int(n));slots=max(0,int(slots))
    possible=[]
    for c in range(min(n,slots)+1):
        for r in range(n-c+1):
            if 50*c+25*r<=points:possible.append((c,r))
    if policy=='Balanced':policy=rng.choice(['Defensive','Apprehension'])
    if policy=='Apprehension':c,r=max(possible,key=lambda a:(a[0],sum(a)))
    else:c,r=max(possible,key=lambda a:(sum(a),a[0]))
    return c,r,n-c-r

def penalty(s,form,chief=False):
    reduction=sum(UPGRADES[n][1] for n in ('Efficient Patrols','Advanced Patrol Coordination') if n in s['upgrades'])+{'Sheep Dog':5,'Latex Drone':10}.get(form,0)+(5 if chief else 0)
    return max(.15,.5-reduction/100)

def guard_value(s,form,happiness_multiplier,chief_level=0,dog_level=0,rain_level=0):
    bonus=sum(UPGRADES[n][1] for n in ('Security Uniforms','Advanced Security Equipment','Security Training') if n in s['upgrades'])
    bonus+=(25+5*(chief_level-1)) if chief_level else 0
    if form=='Sheep Dog' and dog_level:bonus+=15+5*(dog_level-1)
    if form=='Latex Drone' and rain_level:bonus+=15+5*(rain_level-1)
    return BASE.get(form,100)*max(0,happiness_multiplier)*(1+bonus/100)

def passive(s,chief_level=0):
    return sum(UPGRADES[n][1]*(.5 if n in s['damage'] else 1) for n in INFRA if n in s['upgrades'])+(100+25*(chief_level-1) if chief_level else 0)

def serum_price(s):return max(500,1500-100*s['price_level'])

def check_achievements(s,day):
    rewards=[]
    for name,key,threshold,credits in ACH:
        if name not in s['achievements'] and s['stats'].get(key,0)>=threshold:
            s['achievements'].append(name);log(s,day,'Achievement',name=name,credits=credits);rewards.append((name,credits))
    return rewards

def night(s,day,points,credits,resources,targets,rng=random):
    if not s['unlocked'] or day<=s['event_day'] or day in s['nights']:return None
    s['nights'].append(day);s['stats']['highest_security']=max(s['stats'].get('highest_security',0),points)
    forced=s.pop('forced',None);s['forced']=None
    n=max(0,int(forced)) if forced is not None else (rng.randint(*THREATS[s['threat']][1:]) if not s['disable_robberies'] and rng.random()<chance(s) else 0)
    c,r,e=allocation(points,n,free(s),effective_policy(s),rng)
    outcome=s.pop('forced_outcome',None);s['forced_outcome']=None
    if n and outcome=='capture':c=min(n,free(s));r=n-c;e=0
    elif n and outcome=='repel':c=0;r=n;e=0
    elif n and outcome in ('credit','product','sabotage'):c=r=0;e=n
    for _ in range(c):s['detainees'].append(detainee(s,rng));s['unread']=True
    inc(s,'attempts',int(n>0));inc(s,'captured',c);inc(s,'repelled',r);inc(s,'escaped',e)
    losses=[]
    for _ in range(e):
        kind=outcome if outcome in ('credit','product','sabotage') else rng.choice(['credit','product','sabotage'])
        available=[k for k in targets if k not in s['damage']]
        products=[k for k,v in resources.items() if v>=1 and k!='Labor']
        if kind=='sabotage' and not available:kind=rng.choice(['credit','product'])
        if kind=='product' and not products:kind='credit'
        if kind=='credit':
            loss=min(25000,int(max(0,credits)*rng.uniform(.01,.05)));credits-=loss;inc(s,'credits_stolen',loss);losses.append(f'{loss:,} Credits stolen')
        elif kind=='product':
            k=rng.choice(products);loss=min(resources[k],max(1,int(resources[k]*rng.uniform(.05,.15))));resources[k]-=loss;inc(s,'products_stolen',loss);losses.append(f'{loss:g} {k} stolen')
        else:
            k=rng.choice(available);s['damage'][k]=max(1,math.ceil(targets[k]*.1));losses.append(f'{k} damaged')
    s['stats']['safe_streak']=0 if e else s['stats'].get('safe_streak',0)+1
    rec=log(s,day,'Night',points=round(points,1),intruders=n,captured=c,repelled=r,escaped=e,losses=losses,policy=effective_policy(s));return credits,rec
