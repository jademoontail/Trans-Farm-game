"""Apply the bonuses configured on owned, displayed magazine issues."""
import random
import wool
import farm_commissions as commissions


def bonuses(key):
    return commissions.MAGAZINES[key].get('bonuses', {})


def descriptions(key):
    b = bonuses(key)
    lines = []
    if b.get('species_chance'):
        lines.append(f"{b['species_chance']*100:g}% bonus roll for a volunteer to request {b['species']} form.")
    if b.get('female_chance'):
        lines.append(f"{b['female_chance']*100:g}% bonus roll for a male volunteer to request a female transformation.")
    if b.get('guests'):
        lines.append(f"+{b['guests']} average guests per arriving group." if commissions.MAGAZINES[key].get('metal_guest_roll') else f"+{b['guests']} guest per arriving group.")
    for field, label in [('wool','wool sale prices'), ('revenue','Visitor Center revenue'), ('royalties','clothing royalties')]:
        if b.get(field):
            lines.append(f'+{b[field]}% {label}.')
    act = commissions.MAGAZINES[key].get('performer')
    if act:
        lines.append(f"Opens the Trans Farm Amphitheater for {act}. Both sequel issues allow a double bill.")
    return lines or ['No rack bonuses.']


def extra_guests(game):
    return sum(bonuses(k).get('guests', 0) for k in commissions.displayed(game))


def apply_shelf_preferences(game, volunteer):
    forms = []
    displayed = commissions.displayed(game)
    groups = [bonuses(key) for key in displayed if key not in wool.ISSUES]
    rates = wool.rates(game)
    if rates:
        groups.append(dict(rates,species='Sheep'))
    for b in groups:
        if volunteer.gender == 'Male' and random.random() < b.get('female_chance', 0):
            volunteer.desired_gender = 'Female'
        if random.random() < b.get('species_chance', 0):
            forms.append(b['species'])
    if forms:
        volunteer.is_therian = True
        volunteer.therian_animal = random.choice(forms)
