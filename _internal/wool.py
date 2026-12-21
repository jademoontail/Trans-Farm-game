import nova_beyond as nova
"""Fairchild Ewe Couture. All persistent values travel with the Visitor Center."""
import farm_commissions as jobs

KEY = '09-WOOL'
SECOND = '09-WOOL-2'
ISSUES = (KEY, SECOND)
BRAND = 'Fairchild Ewe Couture'

def sheep(g):
    return sum(m.form_name == 'Sheep' for m in g.farm_members)

def complete(g):
    return KEY in jobs.state(g)['finished']

def rates(g):
    active = [jobs.MAGAZINES[k]['bonuses'] for k in jobs.displayed(g) if k in ISSUES]
    if not active:
        return {}
    return {field:round(sum(b[field] for b in active),6) for field in
            ('wool','revenue','royalties','species_chance','female_chance')}

def wool_percent(g):
    return (25 if complete(g) else 0) + rates(g).get('wool', 0)

def royalties(g):
    if not complete(g):
        return 0
    return royalty_parts(g)[0]

def royalty_parts(g):
    base = 250 + 50 * sheep(g)
    return divmod(base * (10000 + round(rates(g).get('royalties',0)*100)) + g.vc.get('royalty_remainder',0),10000)

def revenue(g, amount):
    # Preserve fractions between transactions to avoid rounding every 25 cr ticket.
    s = g.vc
    carry = s.pop('fashion_fraction',0)*100 + s.get('revenue_remainder',0)
    extra, s['revenue_remainder'] = divmod(carry + amount * round((rates(g).get('revenue',0)+nova.revenue(g))*100),10000)
    s['fashion_extra'] = s.get('fashion_extra', 0) + extra
    return amount + extra

def settle(g, day):
    s = g.vc
    if s.get('fashion_paid', -1) >= day:
        return
    s['fashion_paid'] = day
    amount = 0
    if complete(g):
        amount,s['royalty_remainder'] = royalty_parts(g)
    g.credits += amount
    s['fashion_lifetime'] = s.get('fashion_lifetime', 0) + amount
    s['fashion_last'] = amount

def magazine(g, key=KEY):
    s = jobs.state(g)
    if key in jobs.displayed(g):
        return 'On display'
    if any(key in stack for stack in g.vc.get('magazine_stacks',[])):
        return 'Stacked • inactive'
    if key in s['owned']:
        return 'Owned • off rack'
    if jobs.for_sale(g, key):
        return f'Available • {jobs.issue_price(g):,} cr'
    if complete(g):
        return 'Releases on day ' + str(s['finished'][KEY] + jobs.covers.issue_days(g,key))
    return 'Locked'

def summary(g):
    if not complete(g):
        return 'Complete A Wool New Me to launch the brand.'
    n = sheep(g)
    return (f'Day {g.current_day}     •     WOOL 1 {magazine(g)}   •   WOOL 2 {magazine(g, SECOND)}     •     Wool +{wool_percent(g)}%\n'
            f'Guaranteed 250 cr   +   {n} Sheep × 50 cr ({50*n:,} cr)   +   {rates(g).get("royalties",0)}% rack bonus\n'
            f'Tonight  {royalties(g):,} cr      •      Lifetime royalties  {g.vc.get("fashion_lifetime",0):,} cr')
