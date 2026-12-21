"""Data-driven manager specializations for Trans-Farm. No game imports required."""
import json
import math
from pathlib import Path
import tkinter as tk
from tkinter import messagebox

CATALOG = Path(__file__).resolve().parent / 'data' / 'manager_specializations.json'
with CATALOG.open(encoding='utf-8') as stream:
    CONFIG = json.load(stream)


def active(game, species):
    return species in getattr(game, 'hired_managers', ()) or getattr(game, 'player_manager_species', None) == species


def level(game, species):
    values = getattr(game, 'manager_specialization_levels', {})
    try:
        return max(1, min(1000, int(values.get(species, 1))))
    except (TypeError, ValueError, OverflowError):
        return 1


def value(game, species, effect):
    if not active(game, species):
        return 0
    return effect['base'] + (level(game, species) - 1) * effect.get('step', 0)


def effects(game, kind):
    for species, spec in CONFIG['managers'].items():
        if active(game, species):
            for effect in spec['effects']:
                if effect['kind'] == kind:
                    yield species, effect, value(game, species, effect)


def raw_multiplier(game, member, resource):
    bonus = sum(v for species, e, v in effects(game, 'raw')
                if resource == e['resource'] and (e.get('all_species') or member.form_name == species)
                and (not e.get('requires_hive') or getattr(game, 'hive_level', 0) > 0))
    return 1 + bonus / 100


def happiness(game, member, base):
    if member.form_name == 'Latex Drone':
        return base  # Preserve fixed Drone happiness.
    points = sum(v for s,e,v in effects(game,'happiness') if s == member.form_name)
    global_pct = sum(v for s,e,v in effects(game,'farm_happiness'))
    species_pct = sum(v for s,e,v in effects(game,'species_happiness_pct') if s == member.form_name)
    return (base + points) * (1 + global_pct/100) * (1 + species_pct/100)


def man_milk(game):
    return sum(v for _,_,v in effects(game,'man_milk'))


def crafted_multiplier(game, product, ingredients=()):
    bonus = sum(v for _,e,v in effects(game,'product') if product == e['resource'])
    ingredients = set(ingredients)
    bonus += sum(v for _,e,v in effects(game,'ingredient') if e['resource'] in ingredients)
    return 1 + bonus/100


def crafted_yield(game, product, count, ingredients=()):
    # The game already stores fractional units; sell/use whole items normally.
    return count * crafted_multiplier(game, product, ingredients)


def crop_yield(game, crop, amount):
    return amount * (1 + sum(v for _,e,v in effects(game,'crop') if crop == e['resource'])/100)


def charge_multiplier(game):
    return 1 + sum(v for _,_,v in effects(game,'charge'))/100


def sellable(game, milk_resources, cheeses):
    jobs = game.job_definitions
    crafted = {d['product'] for d in jobs.values()}
    researched = {d['product'] for name,d in jobs.items() if name in game.researched_jobs}
    result = []
    for name in game.resource_prices:
        if name not in game.resources or name in ('Credits','TF Serum'):
            continue
        if name in milk_resources and not game.is_milk_resource_unlocked(name):
            continue
        if name in cheeses:
            if not game.is_cheese_unlocked(name):
                continue
        elif name in crafted and name not in researched:
            continue
        if name == 'Honey' and not game.honey_production_unlocked:
            continue
        if name == 'Man Milk' and not game.man_milk_unlocked:
            continue
        result.append(name)
    return result


def upgrade_cost(game, species):
    spec = CONFIG['managers'].get(species,{})
    base = spec.get('upgrade_base', CONFIG['upgrade_base'])
    return int(base * CONFIG['upgrade_growth'] ** (level(game,species)-1))


def upgrade(game, species):
    if not active(game,species) or species not in CONFIG['managers']:
        return False
    if level(game,species) >= 1000:
        return False
    cost = game.test_price(upgrade_cost(game,species))
    if game.credits < cost:
        messagebox.showwarning('Not enough credits', f'Need {cost:,} Credits.')
        return False
    game.credits -= cost
    game.manager_specialization_levels[species] = level(game,species)+1
    game.refresh_managers()
    game.refresh_farm_members()
    game.render_player_card()
    game.update_ui()
    return True


def panel(game, parent, species):
    spec = CONFIG['managers'].get(species)
    if not spec:
        return
    enabled=active(game,species)
    lvl=level(game,species)
    colors=game.colors
    bg=colors['panel_dark']; fg=colors['text']
    box=tk.Frame(parent,bg=bg,padx=6,pady=4)
    box.pack(fill='x',pady=(3,2))
    tk.Label(box,text=f"{spec['title']} — Specialization Lv {lvl}" if enabled else spec['title']+' — Preview',bg=bg,fg=colors['gold'],font=('Arial',8,'bold')).pack(fill='x')
    lines=[]
    for e in spec['effects']:
        v=e['base']+(lvl-1)*e.get('step',0)
        suffix='' if e['kind'] in ('happiness','man_milk') else '%'
        lines.append(f"{e['label']}: +{v:g}{suffix}")
    tk.Label(box,text='\n'.join(lines),bg=bg,fg=fg,font=('Arial',8),justify='left',anchor='w').pack(fill='x')
    cost=game.test_price(upgrade_cost(game,species))
    tk.Button(box,text=f'Upgrade specialization • {cost:,} cr',command=lambda:upgrade(game,species),state='normal' if enabled and lvl<1000 else 'disabled',bg=colors['blue'],fg='white',font=('Arial',8,'bold')).pack(fill='x',pady=(3,0))


def install(C):
    old_init=C.__init__
    def init(self,*args,**kwargs):
        self.manager_specialization_levels={}
        return old_init(self,*args,**kwargs)
    C.__init__=init
    old_save=C.build_save_data
    def save(self,*args,**kwargs):
        data=old_save(self,*args,**kwargs)
        data['manager_specialization_levels']=dict(self.manager_specialization_levels)
        return data
    C.build_save_data=save
    old_load=C.apply_loaded_save_data
    def load(self,data,*args,**kwargs):
        raw=data.get('manager_specialization_levels',{})
        self.manager_specialization_levels={}
        if isinstance(raw,dict):
            for k,v in raw.items():
                try:self.manager_specialization_levels[str(k)]=max(1,min(1000,int(v)))
                except (TypeError,ValueError,OverflowError):pass
        return old_load(self,data,*args,**kwargs)
    C.apply_loaded_save_data=load
    # Apply after Fabricator installs its methods. Keep the existing base recharge upgrade.
    if hasattr(C,'fab_rate'):
        old_rate=C.fab_rate
        C.fab_rate=lambda self: round(old_rate(self)*charge_multiplier(self), 3)
    # A future honey-based Fabricator recipe that produces a sellable resource
    # receives the ingredient bonus when collected, including operator collection.
    if hasattr(C,'fab_collect'):
        old_collect=C.fab_collect
        def collect(self,*a,**kw):
            from fabricator import RECIPES
            name=self.fabricator.get('pending')
            ingredients=RECIPES.get(name,({},0,0))[0]
            before=self.resources.get(name,0)
            result=old_collect(self,*a,**kw)
            if result and name in self.resources:
                produced=max(0,self.resources[name]-before)
                extra=produced*(crafted_multiplier(self,name,ingredients)-1)
                if extra:
                    self.resources[name]+=extra
                    self.update_ui()
            return result
        C.fab_collect=collect
