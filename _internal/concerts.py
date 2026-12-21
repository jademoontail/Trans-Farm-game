"""One booking check per open day with eligible issues displayed."""
import random
import wool
import farm_commissions as commissions

VENUE = 'Trans Farm Amphitheater'


def acts(game):
    return [commissions.MAGAZINES[key]['performer'] for key in commissions.displayed(game)
            if commissions.MAGAZINES[key].get('performer')]


def booking(game, rng=random):
    vc = game.vc
    lineup = list(dict.fromkeys(acts(game)))
    if not lineup or not vc['open'] or vc.get('concert_day') == game.current_day:
        return
    vc['concert_day'] = game.current_day
    if rng.random() >= .35:
        vc['concert_note'] = 'No concert booked today.'
        return
    double = len(lineup) >= 2 and rng.random() < .10
    artists = lineup if double else [rng.choice(lineup)]
    events = vc.get('concert_count', 0)
    audience = (12 + 4 * events) * len(artists)
    income = wool.revenue(game, audience * vc['fees'][0])
    vc['concert_count'] = events + 1
    vc['tickets'][0] += audience
    vc['visits'][VENUE] = vc['visits'].get(VENUE, 0) + audience
    vc['total'] += income
    vc['earned'] += income
    game.credits += income
    for _ in range(audience):
        commissions.on_guest(game)
    vc['concert_note'] = f"{VENUE} · {' + '.join(artists)} · {audience} guests · {income:,} cr"
