"""Rain: a manager-only Latex Wolf, built on the existing specialization system."""
import json
import random
from pathlib import Path
from tkinter import messagebox
import manager_specializations as specs
import manager_paging

FORM = 'Latex Wolf'
DRONE = 'Latex Drone'
FLUID = 'Drone Nutritional Fluid'
CONFIG = json.loads((Path(__file__).resolve().parent/'data'/'rain_manager.json').read_text(encoding='utf-8'))

def install(C, managers):
    if FORM in managers:
        raise RuntimeError('Latex Wolf manager is already registered.')
    managers[FORM] = CONFIG['manager']
    specs.CONFIG['managers'][FORM] = CONFIG['specialization']
    old_available = manager_paging.available
    def available(g, catalog):
        return [s for s in old_available(g,catalog) if s != FORM or getattr(g,'farm_drone_unlocked',False) or specs.active(g,FORM)]
    manager_paging.available = available
    old_cost = C.manager_credit_cost
    C.manager_credit_cost = lambda self,species: CONFIG['hire_credits'] if species == FORM else old_cost(self,species)
    old_hire = C.hire_manager
    def hire(self,species):
        if species == FORM and not self.farm_drone_unlocked:
            messagebox.showinfo('Manager Locked','Research Farm Drone before hiring Rain.')
            return
        return old_hire(self,species)
    C.hire_manager = hire
    old_research = C.buy_farm_drone
    def research(self,*a,**kw):
        before=self.farm_drone_unlocked
        result=old_research(self,*a,**kw)
        if not before and self.farm_drone_unlocked: self.refresh_managers()
        return result
    C.buy_farm_drone = research
    old_prod = C.get_production_for_form
    def production(self,form,gender):
        if form != FORM: return old_prod(self,form,gender)
        if gender == 'Female' and self.is_lactation_unlocked(DRONE):
            return {'Labor':0.5,FLUID:1.0}
        return {'Labor':1.0}
    C.get_production_for_form = production
    old_lact = C.is_lactation_unlocked
    C.is_lactation_unlocked = lambda self,form: old_lact(self,DRONE if form==FORM else form)
    old_sync = C.sync_lactation_production
    def sync(self,forms=None):
        if forms is not None:
            forms=set(forms)
            if DRONE in forms: forms.add(FORM)
        return old_sync(self,forms)
    C.sync_lactation_production = sync
    # No entry in normal FORMS, no fixed Drone happiness and no Drone-wide
    # support aura from Rain herself. Only Rain's specialization boosts drones.
    old_raw = specs.raw_multiplier
    def raw(g,member,resource):
        base=old_raw(g,member,resource)
        if member.form_name in (DRONE,FORM):
            # Add percentage points to the specialization multiplier, not to
            # the underlying base rate; shared fluid effect applies to both.
            base += sum(v for s,e,v in specs.effects(g,'drone_output') if s==FORM)/100
        return base
    specs.raw_multiplier = raw
    # Science magazine already boosts the same nutritional fluid product.
    try:
        import magazine_balance as mb
    except ImportError:
        mb=None
    if mb is not None:
        old_mag=mb.production_multiplier
        def mag(g,product,species=None,raw=False,ingredients=()):
            return old_mag(g,product,DRONE if species==FORM and raw and product==FLUID else species,raw,ingredients)
        mb.production_multiplier=mag
    def line(g):
        lines=list(CONFIG['dialogue']['general'])
        if g.is_lactation_unlocked(DRONE): lines+=CONFIG['dialogue']['lactation']
        return random.choice(lines)
    old_comment=C.get_manager_comment
    C.get_manager_comment=lambda self,species: line(self) if species==FORM else old_comment(self,species)
    old_member=C.get_member_comment
    def comment(self,member):
        if member.form_name==FORM:
            result=line(self);member.last_comment=result;return result
        return old_member(self,member)
    C.get_member_comment=comment
