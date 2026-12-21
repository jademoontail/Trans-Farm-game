import nova_beyond as nova
import json
import magazine_stacks as stacks
import random
import tkinter as tk
from pathlib import Path

ART = Path(__file__).resolve().parent / "assets" / "VisitorCenter" / "Commissions"
COMMISSION_TEXT = Path(__file__).resolve().parent / 'data' / 'VisitorCenter' / 'Commissions'
CATALOG = json.loads((COMMISSION_TEXT.parent / 'stories.json').read_text(encoding='utf-8-sig'))
JOBS = CATALOG['commissions']
MAGAZINES = stacks.catalog_with_test_covers(CATALOG, ART.parent / 'Covers')


def read_scene(key, stage):
    path = COMMISSION_TEXT / key / (stage + '.txt')
    try:
        content = path.read_text(encoding='utf-8-sig')
    except (OSError, UnicodeError):
        return key.partition('-')[2], f'Check the commission text file {key}/{stage}.txt.'
    title, _, dialogue = content.partition('\n')
    return title.strip() or key.partition('-')[2], dialogue.strip()


SALE_CHANCE = 0.10
ISSUE_PRICE = 100


def state(g):
    if 'commissions' not in g.vc:
        g.vc['commissions'] = {'finished': {}, 'owned': []}
        g.vc['magazine_rack'] = [None] * 10
    s = g.vc['commissions']
    if 'pending' not in s:
        s['pending'] = []
        s.pop('elapsed', None)
        s['acquired'] = {k: g.current_day for k in s['owned']}
    return s


def pending(g, key):
    return g.visitor_owned and key in state(g)['pending']


def staff_ok(g, key):
    if key==nova.JOB:return nova.ready(g)
    required = JOBS[key].get('farmhand')
    return not required or any(m.form_name == required for m in g.farm_members)


def offer(g, key):
    if not g.visitor_owned or key not in JOBS or not staff_ok(g,key):
        return False
    s = state(g)
    if key in s['finished'] or key in s['pending']:
        return False
    s['pending'].append(key)
    if key==nova.JOB:nova.deposit(g,s)
    return True


def on_guest(g):
    if not g.visitor_owned:
        return
    s = state(g)
    if s.get('day') != g.current_day:
        s.update(day=g.current_day, guests=0)
    s['guests'] += 1
    page = getattr(g, 'vc_page', None)
    reading = (page is not None and page.winfo_exists() and page.winfo_ismapped()
               and page.view in ('Request', 'Receipt'))
    waiting = s.setdefault('awaiting_arrival', [])
    if not reading:
        for key in waiting:
            if key in covers.HIRES:continue
            offer(g, key)
        waiting.clear()

    first = s['guests'] == 1
    bonus = s['guests'] == 25 and random.random() < .10
    if not (first or bonus):
        return
    choices = []
    for key, job in JOBS.items():
        if key==nova.JOB or key in covers.HIRES:continue
        if key in s['finished'] or key in s['pending'] or key in waiting:
            continue
        if not staff_ok(g, key):
            continue
        prerequisites = job.get('requires', [])
        if not all(k in s['finished'] for k in prerequisites):
            continue
        if any(g.current_day - s['finished'][k] < covers.commission_days(g,key) for k in prerequisites):
            continue
        # A prerequisite completed today qualifies only for today's bonus slot.
        if first and covers.commission_days(g,key)>0 and any(s['finished'][k] >= g.current_day for k in prerequisites):
            continue
        choices.append(key)
    if choices:
        key = random.choice(choices)
        if reading:
            waiting.append(key)
        else:
            offer(g, key)


def tab_title(g):
    count = len(state(g)['pending']) if g.visitor_owned else 0
    return f'Commissions ({count})' if count else 'Commissions'


def displayed(g):
    if not g.visitor_owned:
        return []
    owned = state(g)['owned']
    slots = stacks.sync(g.vc, owned, MAGAZINES)
    return [slot[0] for slot in slots if slot]


def for_sale(g, key):
    if not g.visitor_owned or key not in MAGAZINES:
        return False
    s = state(g)
    issue = MAGAZINES[key]
    if issue.get('cover_only_test') and not issue.get('test_purchase', True):
        return False
    jobs = issue.get('requires_commissions', [])
    issues = issue.get('requires_issues', [])
    if key in s['owned'] or any(k not in s['finished'] for k in jobs) or any(k not in s['owned'] for k in issues):
        return False
    days = [s['finished'][k] for k in jobs] + [s['acquired'][k] for k in issues]
    if key in covers.BASE:
        start=covers.first_ready(g,key)
        return start is not None and g.current_day>=start+covers.issue_days(g,key)
    return not days or g.current_day >= max(days) + covers.issue_days(g,key)


def grant_issue(g, key):
    if not g.visitor_owned or key not in MAGAZINES:
        return False
    s = state(g)
    if key in s['owned']:
        return False
    s['owned'].append(key)
    s['acquired'][key] = g.current_day
    return True


def issue_price(g):
    return g.test_price(ISSUE_PRICE)

def buy_issue(g, key):
    price = issue_price(g)
    if not for_sale(g, key) or g.credits < price:
        return False
    g.credits -= price
    grant_issue(g, key)
    g.update_ui()
    return True


def quote(g):
    return g.test_price(g.serum_cost())


def terms(g, key):
    from copy import copy
    quantity = JOBS[key].get('quantity', 1)
    missing = max(0, quantity - g.tf_serum)
    preview = copy(g)
    cost = 0
    for _ in range(missing):
        cost += quote(preview)
        preview.serums_purchased += 1
    payment=quantity*(g.serum_cost()+1000)
    return quantity,missing,cost,round(payment*1.5) if key==nova.JOB else payment


def fulfill(g, key):
    if not pending(g, key):
        return False
    quantity, missing, cost, payment = terms(g, key)
    if g.credits < cost:
        return False
    member = covers.recruit(g,key) if key in covers.PEOPLE else None
    g.credits += payment - cost
    g.serums_purchased += missing
    g.tf_serum += missing - quantity
    s = state(g)
    s['pending'].remove(key)
    s['finished'][key] = g.current_day
    if member is not None:
        g.farm_members.append(member)
        g.refresh_farm_members()
    g.update_ui()
    return True


def menu(center):
    g = center.g
    def review(key):
        center.review_issue = key
        center.page('Request')
    if not state(g)['finished'] and not state(g)['pending']:
        tk.Label(center.body,text='No commissions available yet.').pack(pady=12)
    for key in JOBS:
        name, _ = read_scene(key, 'before')
        if pending(g,key):
            tk.Button(center.body,text='Review · '+name,command=lambda k=key:review(k)).pack(pady=5)
        elif key in state(g)['finished']:
            tk.Label(center.body,text=name+' · Completed').pack(pady=5)


def refresh_quote(center):
    g = center.g
    quantity, missing, cost, payment = terms(g, center.review_issue)
    center.terms.config(text=("1,500 cr advance paid • " if center.review_issue==nova.JOB else "")+f"Payment: {payment:,} cr • Requires {quantity} serum(s).\n"
                        f"In stock: {g.tf_serum}. Buy {missing} missing for {cost:,} cr.")
    center.confirm.config(text="Buy & transform" if missing else "Use serum & transform",
                          state="normal" if g.credits >= cost else "disabled")


def detail(center, receipt, photo):
    key = center.review_issue
    prefix = JOBS[key].get('art_prefix', key + '-')
    title, dialogue = read_scene(key, 'after' if receipt else 'before')
    area = center.body
    row = tk.Frame(area,bg='#14282a')
    row.pack(expand=True,fill='both')
    panel = tk.Frame(row,bg='#14282a',padx=10)
    panel.pack(side='right',fill='y')
    def done():
        if fulfill(center.g,key):
            center.page('Receipt')
    for line,font in [(title,('Arial',17,'bold')),
                      (dialogue,('Arial',11))]:
        tk.Label(panel,text=line,font=font,bg='#14282a',fg='#fff3d6',wraplength=390 if key in covers.PEOPLE else 320,justify='left').pack(pady=8)
    center.terms = tk.Label(panel,bg='#14282a',fg='#ffcd79',wraplength=320)
    center.terms.pack(pady=6)
    if receipt:
        names = [magazine_title(k) + ' · day ' + str(state(center.g)['finished'][key] + covers.issue_days(center.g,k)) for k, issue in MAGAZINES.items()
                 if key in issue.get('requires_commissions', []) and k not in state(center.g)['owned']
                 and all(j in state(center.g)['finished'] for j in issue['requires_commissions'])
                 and all(i in state(center.g)['owned'] for i in issue.get('requires_issues', []))]
        center.terms.config(text=('Magazine release: ' + ', '.join(names)) if names else 'Commission completed.')
        if key in covers.PEOPLE:
            center.terms.config(text=covers.PEOPLE[key][1]+' joined the farm.\n'+center.terms.cget('text'))
        if key==nova.JOB:tk.Label(panel,text='Six free Nova ads unlocked',bg='#14282a',fg='#fff3d6').pack()
        if key == '09-WOOL':
            tk.Label(panel, text='Fairchild Ewe Couture  •  Wool +25%\n250 cr + 50 per Sheep each day',bg='#14282a',fg='#fff3d6').pack(pady=5)
        tk.Button(panel,text='Finish & close',command=lambda:center.page('Lobby')).pack()
    else:
        center.confirm = tk.Button(panel,command=done)
        center.confirm.pack()
        tk.Button(panel,text='Maybe later',command=lambda:center.page('Commissions')).pack(pady=4)
        refresh_quote(center)
    canvas = tk.Canvas(row,bg='#14282a',highlightthickness=0)
    canvas.pack(side='left',expand=True,fill='both')
    path = ART/(prefix+('after' if receipt else 'before')+'.png')
    def draw(event):
        if path.is_file() and min(event.width,event.height)>1:
            canvas.picture = photo(path,event.width,event.height)
            canvas.delete('all')
            canvas.create_image(event.width//2,event.height//2,image=canvas.picture)
    canvas.bind('<Configure>',draw)

def magazine_title(key):
    return MAGAZINES.get(key, {}).get('title', key)


def journal(g):
    pages = {'Commissions': {}, 'Magazines': {}}
    if not g.visitor_owned:
        return pages
    s = state(g)
    for key in JOBS:
        done = key in s['finished']
        if done or key in s['pending']:
            title, request = read_scene(key, 'before')
            result = read_scene(key, 'after')[1] if done else ''
            pages['Commissions'][title] = ('Completed' if done else 'Requested') + '\n\n' + request + ('\n\n' + result if done else '')
    import wool
    if wool.complete(g):
        day=s['finished'][wool.KEY]
        tab=pages['Commissions']
        tab['A Wool New Me']=f'Ellie Fairchild   •   Day {day}\n\n'+read_scene(wool.KEY,'after')[1]
        tab['A Wool New Me · Before']='Elliot Fairchild\n\n'+read_scene(wool.KEY,'before')[1]
        tab[wool.BRAND]=wool.summary(g)+'\n\nPartnership +25% wool sale price.\nEach active WOOL cover adds its rack bonuses.'
    from farm_rack_effects import descriptions
    for key in MAGAZINES:
        if key in s['owned'] or for_sale(g, key):
            status = 'Active on rack' if key in displayed(g) else 'Owned • inactive' if key in s['owned'] else 'Available in Magazine Library'
            pages['Magazines'][magazine_title(key)] = status + '\n\n' + '\n'.join(descriptions(key))
    return pages


def journal_image(g, category, title):
    if category=='Commissions' and title in ('A Wool New Me · Before','Fairchild Ewe Couture'):
        return 'VisitorCenter/Commissions/wool-'+('before' if title.endswith('Before') else 'after')+'.png'
    if category == 'Magazines':
        for key in MAGAZINES:
            if magazine_title(key) == title:
                return f'VisitorCenter/Covers/{key}.png'
    elif category == 'Commissions':
        for key, job in JOBS.items():
            if read_scene(key, 'before')[0] == title:
                stage = 'after' if key in state(g)['finished'] else 'before'
                prefix = job.get('art_prefix', key + '-')
                return f'VisitorCenter/Commissions/{prefix}{stage}.png'
    return None


def cheat_controls(g, parent):
    from tkinter import ttk
    box = tk.LabelFrame(parent, text='Visitor Center')
    box.pack(fill='x', padx=18, pady=8)
    status = tk.StringVar(master=box)
    def row(keys, label, title, action):
        keys = list(keys)
        choice = ttk.Combobox(box, state='readonly', values=[title(k) for k in keys])
        choice.pack(fill='x')
        if keys:
            choice.current(0)
        def apply():
            if not g.visitor_owned:
                status.set('Purchase the Visitor Center first.')
                return
            if choice.current() < 0:
                return
            if action is offer and not staff_ok(g,keys[choice.current()]):
                status.set('Hire the Queen and wait 3 days from contact.' if keys[choice.current()]==nova.JOB else 'Requires a Sheep farmhand.')
                return
            if action(g, keys[choice.current()]):
                status.set('Added: ' + choice.get())
                page = getattr(g, 'vc_page', None)
                if page is not None and page.winfo_exists() and page.view in ('Commissions','Lobby'):
                    page.page(page.view)
                g.update_ui()
            else:
                status.set('Already requested, completed, or owned.')
        tk.Button(box, text=label, command=apply).pack()
    row(JOBS, 'Start commission', lambda key: read_scene(key, 'before')[0], offer)
    row(MAGAZINES, 'Grant magazine', magazine_title, grant_issue)
    tk.Label(box, textvariable=status).pack()

import cover_recruits as covers
