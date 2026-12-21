import nova_beyond as nova
"""Data-driven magazine effects. Uses the active front issues only."""
import random
import wool
import farm_commissions as commissions
import farm_rack_effects as effects


def queen(g):
    return bool(getattr(g,'bimbosian_contact_unlocked',False)) and ('Bimbosian' in getattr(g,'hired_managers',()) or getattr(g,'player_manager_species',None)=='Bimbosian')


def contact_release(g,issue):
    if not getattr(g,'bimbosian_contact_unlocked',False):
        return None
    day=g.vc.setdefault('first_bimbosian_contact_day',g.current_day)
    from cover_recruits import issue_days
    return day+issue_days(g,'05-Conspiracy-2')


def eligible(g, key):
    rule=commissions.MAGAZINES[key].get('unlock',{})
    if rule.get('bimbocop'):
        return ('Cyborg' in getattr(g,'hired_managers',()) and
                ('06-Science' in commissions.state(g)['owned'] or eligible(g,'06-Science')))
    if 'contact_delay' in rule:
        release=contact_release(g,commissions.MAGAZINES[key])
        return release is not None and g.current_day>=release
    if 'stored_man_milk_over' in rule and g.resources.get('Man Milk',0)<=rule['stored_man_milk_over']:
        return False
    species=rule.get('resident')
    if species:
        if not any(getattr(m,'form_name',None)==species for m in getattr(g,'farm_members',())) and not (species in getattr(g,'hired_managers',()) or getattr(g,'player_manager_species',None)==species):
            return False
    research=rule.get('research')
    return not research or bool(getattr(g,research,False))


def enabled(g, issue):
    return not issue.get('queen_required_for_species_production') or queen(g)


def active(g):
    return [commissions.MAGAZINES[k] for k in commissions.displayed(g)]


def production_multiplier(g, product, species=None, raw=False, ingredients=()):
    bonus=0
    if product in (nova.MILK,nova.CHEESE) and nova.ISSUE in commissions.displayed(g) and queen(g):
        if (raw and product==nova.MILK and species=='Bimbosian') or (not raw and product==nova.CHEESE):bonus+=15
    for issue in active(g):
        p=issue.get('production',{})
        if enabled(g,issue) and (product in p.get('raw' if raw else 'crafted',[]) or (not raw and p.get('species')=='Honey Bee' and 'Honey' in ingredients)) and (not raw or p.get('all_species') or species==p.get('species')):
            bonus+=p.get('percent',0)
    return 1+bonus/100


def magazine_sale_multiplier(g, product):
    return 1 + sum(issue.get('sale_percent',{}).get(product,0) for issue in active(g))/100


def concert_multiplier(g, product):
    v=g.vc
    if not g.visitor_owned or not v.get('open') or v.get('concert_day')!=g.current_day:
        return 1
    artists=v.get('concert_artists',[])
    # Migrate today's pre-patch booking from the original note, if present.
    if not artists:
        parts=v.get('concert_note','').split(' · ')
        artists=parts[1].split(' + ') if len(parts)>=3 else []
    return 1+sum(i.get('concert_sale_percent',0) for i in active(g) if i.get('performer') in artists and product in i.get('concert_products',[]))/100


def preferences(g,v):
    forms=[]
    issues=[commissions.MAGAZINES[k] for k in commissions.displayed(g) if k not in wool.ISSUES]
    if wool.rates(g):
        issues.append(dict(bonuses=dict(wool.rates(g),species='Sheep')))
    for issue in issues:
        b=issue.get('bonuses',{})
        if b.get('opposite_gender_chance',0)>0 and random.random()<b['opposite_gender_chance']:
            v.desired_gender='Female' if v.gender=='Male' else 'Male'
        if v.gender=='Male' and random.random()<b.get('female_chance',0):
            v.desired_gender='Female'
        species=b.get('species')
        if species and enabled(g,issue) and random.random()<b.get('species_chance',0):
            forms.append(species)
    unlocked=set(g.get_available_transformation_forms())
    forms=[f for f in forms if f in unlocked and (f not in ('Honey Bee','Bimbosian') or (v.desired_gender or v.gender)=='Female')]
    if forms:
        v.is_therian=True;v.therian_animal=random.choice(forms)


def details(issue, g=None):
    p=issue.get('production',{}); b=issue.get('bonuses',{}); out=[]
    if issue is commissions.MAGAZINES.get(nova.ISSUE):out.append('Martian Mania • +15% Alien Milk and Alien Cheese production with Queen')
    for product,percent in issue.get('sale_percent',{}).items():
        out.append(f"+{percent}% sale price: {product}")
    if b.get('opposite_gender_chance'):out.append(f"{b['opposite_gender_chance']*100:g}% opposite gender preference roll")
    if b.get('daily_volunteers'):out.append(f"+{b['daily_volunteers']} daily volunteer(s)")
    if issue.get('metal_guest_roll'):
        guests = b.get('guests', 0)
        whole = int(guests)
        chance = round((guests - whole)*100, 8)
        out.append(f"{whole} guaranteed extra guests plus a {chance:g}% chance of one more per group ({guests:g} average).")
    if p:
        pending=issue.get('queen_required_for_species_production') and (g is None or not queen(g))
        out.append(f"+{p['percent']}% production: " + ', '.join(p.get('raw',[])+p.get('crafted',[])) + (' (requires Queen)' if pending else ''))
    if issue.get('security_percent'):out.append(f"+{issue['security_percent']}% total farm security")
    if issue.get('bounty_percent'):out.append(f"+{issue['bounty_percent']}% intruder bounty payments")
    if issue.get('concert_sale_percent'):
        running=g is not None and any(concert_multiplier(g,r)>1 for r in issue.get('concert_products',[]))
        out.append(f"+{issue['concert_sale_percent']}% sale value during {issue['performer']} concert day" + (' (active now)' if running else ' (not currently active)' if g is not None else ''))
    return out


def summary(g, *_):
    rows=[]
    for key in commissions.displayed(g):
        i=commissions.MAGAZINES[key];b=i.get('bonuses',{}); lines=[]
        if b.get('guests'):lines.append(f"+{b['guests']} guests/group")
        if b.get('female_chance'):lines.append(f"{b['female_chance']*100:g}% male-to-female preference roll")
        if b.get('species_chance'):lines.append(f"{b['species_chance']*100:g}% {b['species']} preference roll"+(' (requires Queen)' if not enabled(g,i) else ''))
        for field,label in [('wool','wool price'),('revenue','Visitor Center revenue'),('royalties','royalties')]:
            if b.get(field):lines.append(f"+{b[field]}% {label}")
        lines+=details(i,g)
        if i.get('performer'):lines.append('Eligible performer: '+i['performer'])
        rows.append(commissions.magazine_title(key)+'\n  '+'\n  '.join(lines))
    if rows:rows.insert(0,f'Extra guests per group (average): +{effects.extra_guests(g):g}')
    return '\n\n'.join(rows) or 'No active magazine modifiers.'


def install(C):
    old_sale=commissions.for_sale
    commissions.for_sale=lambda g,k:old_sale(g,k) and eligible(g,k)
    effects.apply_shelf_preferences=preferences
    desc=effects.descriptions
    effects.descriptions=lambda k:[x for x in desc(k) if x!='No rack bonuses.']+details(commissions.MAGAZINES[k]) or ['No rack bonuses.']
    import visitor_recruit_tags
    visitor_recruit_tags.magazine_summary=summary
    old=C.get_daily_volunteer_pool_size
    C.get_daily_volunteer_pool_size=lambda g:old(g)+sum(i.get('bonuses',{}).get('daily_volunteers',0) for i in active(g))
