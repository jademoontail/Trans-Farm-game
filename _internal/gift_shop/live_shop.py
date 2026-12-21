"""Visitor Center Gift Shop economy and deferred sales integration."""
from collections import Counter
from pathlib import Path
import inspect
import json
import math
import random
import re
import textwrap
from decimal import Decimal, ROUND_HALF_UP
from . import shop_view as ui
from .game_catalog import scan, sales_metadata, key
from .shop_economy import Economy

ROOT=Path(__file__).resolve().parent
STATE='gift_shop_test_v16'
MAGAZINE_COPY_PRICE=10
MARKUP_MIN=-90
MARKUP_MAX=300

def marked_price(base, percent):
    if base is None: return None
    return float((Decimal(str(base))*(Decimal(100)+Decimal(percent))/100).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP))



def state(g):
    s=g.vc.setdefault(STATE,{})
    for k,v in {'stock':{},'day':(g.vc.get('day') or g.current_day),'visitors':0,'sold':{},'revenue':0,'history':[], 'lobby_pending':0,'markup':{}}.items():
        s.setdefault(k,v)
    return s


def odds_modifier(game, name):
    """Extension point for future Gift Shop magazine effects. No effects now."""
    return 1.0


class LiveEconomy(Economy):
    def __init__(self,g,commissions,meta,mag_ids):
        super().__init__(); self.g=g; self.commissions=commissions; self.meta=meta; self.mag_ids=mag_ids; self.base_price={}
        self.sync()
    def sync(self):
        g=self.g; s=state(g); self.day=s['day']; self.visitors=s['visitors']; self.sold=Counter(s['sold']); self.revenue=s['revenue']; self.history=s['history']
        mags=set(self.commissions.state(g)['owned'])
        for name,(kind,price) in self.meta.items():
            self.equipped[name]=0 # item_inventory is already spare (unequipped) copies.
            if kind=='magazine':
                self.owned[name]=int(self.mag_ids.get(name) in mags); self.reserve[name]=0; self.base_price[name]=MAGAZINE_COPY_PRICE
            elif kind=='gift':
                self.owned[name]=max(0,g.item_inventory.get(name,0)); self.reserve[name]=0; self.base_price[name]=price
            else:
                self.owned[name]=max(0,math.floor(g.resources.get(name,0))); self.reserve[name]=max(0,math.ceil(g.resource_stores.get(name,0))); self.base_price[name]=g.resource_prices.get(name,price)
            self.price[name]=marked_price(self.base_price[name],self.markup_for(ui.CAT_OF.get(name,'')))
    def markup_for(self,category):
        try: return max(MARKUP_MIN,min(MARKUP_MAX,int(state(self.g)['markup'].get(category,0))))
        except (TypeError,ValueError): return 0
    def set_markup(self,values):
        clean={}
        for category in ui.CATEGORIES:
            value=int(values.get(category,self.markup_for(category)))
            if not MARKUP_MIN<=value<=MARKUP_MAX: raise ValueError(f'Markup must be {MARKUP_MIN}% to +{MARKUP_MAX}%.')
            clean[category]=value
        state(self.g)['markup']=clean
        self.sync()
    def available_names(self):
        return {name for name in self.meta if self.available(name)>0}
    def visible(self,stock):
        v={}; used=Counter()
        for sid,name in stock.items():
            if name not in self.meta: continue
            kind=self.kind(name)
            if self.available(name)>0 and (kind!='produce' or used[name]<self.available(name)):
                v[sid]=name; used[name]+=1
        return v
    def can_assign(self,name,trial,previous):
        if name not in self.meta:return False
        count=sum(n==name for n in trial.values()); before=sum(n==name for n in previous.values())
        if count<=before:return True
        if self.kind(name)=='magazine':return self.available(name)>0 and count<=1
        return super().can_assign(name,trial,previous)
    def stock_label(self,name):
        if self.kind(name)=='magazine':return f'{self.price[name]:g} cr • '+('Owned' if self.available(name) else 'Not owned — obtain in lobby')
        if self.kind(name)=='gift':return f'{self.price.get(name) or 0:g} cr • {self.available(name)} spare'
        return super().stock_label(name)
    def simulate(self,stock,visitors,rate=.05,rng=None):
        rng=rng or random; self.sync(); sold=Counter(); revenue=0
        for _ in range(visitors):
            self.visitors+=1; weights=self.weights(stock)
            weights={n:w*max(0,odds_modifier(self.g,n)) for n,w in weights.items()}
            weights={n:w for n,w in weights.items() if w>0}; total=sum(weights.values())
            if not total or rng.random()>=1-(1-rate)**total:continue
            name=rng.choices(list(weights),weights=list(weights.values()),k=1)[0]; amount=self.price[name]
            if self.kind(name)=='produce':
                if self.g.resources.get(name,0)-self.g.resource_stores.get(name,0)<1:continue
                self.g.resources[name]-=1; self.owned[name]=max(0,math.floor(self.g.resources[name]))
            self.revenue=round(self.revenue+amount,2); revenue=round(revenue+amount,2); sold[name]+=1; self.sold[name]+=1
        state(self.g).update(visitors=self.visitors,sold=dict(self.sold),revenue=self.revenue)
        return sold,revenue


class LiveShelf(ui.ShelfModel):
    def __init__(self,g,economy):self.g=g;self.economy=economy
    @property
    def stock(self):return state(self.g)['stock']
    @stock.setter
    def stock(self,value):state(self.g)['stock']=value
    def proposed(self,*args,**kwargs):
        self.economy.sync(); return super().proposed(*args,**kwargs)
    def next_magazine(self,name):
        self.economy.sync()
        if not self.economy.available(name) or name in self.stock.values():return None
        return super().next_magazine(name)

    def auto_stock(self):
        """Add one display per new item type, preserving manual assignments."""
        self.economy.sync()
        before=len(self.stock)
        owned=self.economy.available_names()
        groups={}
        for name,_ in ui.ITEMS['Magazines']:
            if name in owned:
                groups.setdefault(ui.publication(name),[]).append(name)
        def group_order(group):
            # Numeric publication IDs match the game's library sequence.
            return min((self.economy.mag_ids.get(n,'999-'+n) for n in group),default='')
        for group in sorted(groups.values(),key=group_order):
            for name in sorted(group,key=lambda n:ui.magazine_issue(n)[1]):
                if name in self.stock.values(): continue
                matches=[]; empty=[]; mixed=[]
                for stack in ui.MAGAZINE_STACKS:
                    names=ui.stack_names(self.stock,stack)
                    free=next((slot for slot in stack if slot.id not in self.stock),None)
                    if free is None or not ui.stack_valid(names+[name]):continue
                    if names and all(ui.publication(n)==ui.publication(name) for n in names):matches.append(free)
                    elif not names:empty.append(free)
                    elif len(names)==1 and len(groups.get(ui.publication(names[0]),[]))<=1:mixed.append(free)
                options=matches+(empty+mixed if len(group)>1 else mixed+empty)
                if options:self.put(name,options[0].id)
        for category in ui.CATEGORIES[1:]:
            for name,_ in ui.ITEMS[category]:
                if name not in owned or name in self.stock.values():continue
                slot=next((slot for slot in ui.SLOTS if slot.category==category and slot.id not in self.stock),None)
                if slot is None:break
                self.put(name,slot.id)
        return len(self.stock)-before


def session(g,vc):
    old=getattr(g,'_gift_shop_live_session',None)
    if old is not None:return old
    catalog,articles,pages,issues,notes,warnings=scan(vc.ROOT,ui.ART)
    meta=sales_metadata(vc.ROOT,catalog)
    # Match magazine identity to the existing ownership catalog, not the lobby display.
    mag_ids={}
    for name,filename in catalog['Magazines']:
        if filename:
            stem=Path(filename).stem
            if stem in vc.commissions.MAGAZINES:mag_ids[name]=stem
        if name not in mag_ids:
            pub,num=issues[name]
            for stem in vc.commissions.MAGAZINES:
                m=re.fullmatch(r'\d+-(.+?)(?:-(\d+))?',stem)
                if m and key(m.group(1))==pub and int(m.group(2) or 1)==num:mag_ids[name]=stem;break
    # Live eligibility uses the game's current definitions. Exclude non-produce components.
    gift_names=set(g.get_gift_item_definitions()) if hasattr(g,'get_gift_item_definitions') else set(g.item_inventory)
    meta={n:(k,p) for n,(k,p) in meta.items() if (k=='magazine' and n in mag_ids) or (k=='gift' and n in gift_names) or (k=='produce' and n in g.resources and n in g.resource_prices and n not in {'Labor','TF Serum','Credits'})}
    catalog={c:[(n,p) for n,p in entries if n in meta] for c,entries in catalog.items()}
    for dest,src in ((ui.ITEMS,catalog),(ui.ARTICLES,articles),(ui.PAGES,pages),(ui.ISSUES,issues),(ui.NOTES,notes)):
        dest.clear();dest.update(src)
    ui.CAT_OF.clear();ui.CAT_OF.update({n:c for c,entries in catalog.items() for n,_ in entries})
    ui.FILE_OF.clear();ui.FILE_OF.update({n:p for entries in catalog.values() for n,p in entries})
    model=LiveShelf(g,LiveEconomy(g,vc.commissions,meta,mag_ids));g._gift_shop_live_session=model
    model.stock={sid:n for sid,n in model.stock.items() if sid in ui.BY_ID and n in meta and ui.CAT_OF[n]==ui.BY_ID[sid].category}
    return model


def settle(g):
    s=state(g)
    # This hook is invoked before the native report clears lobby counters.
    if s['day']>=g.current_day:return None
    summary={'day':s['day'],'visitors':s['visitors'],'sold':dict(s['sold']),'revenue':s['revenue'],'lobby':s['lobby_pending']}
    g.credits+=summary['revenue']+summary['lobby']
    s['history']=(s['history']+[summary])[-30:]
    s.update(day=g.current_day,visitors=0,sold={},revenue=0,lobby_pending=0)
    return summary


def install(vc):
    if getattr(vc,'_gift_shop_v16',False):return
    # Replace only the exact native copy-payout statement, not admission or other credits.
    original_arrive,original_rollover=vc.arrive,vc.rollover
    source=textwrap.dedent(inspect.getsource(original_arrive))
    target='g.credits += copy_price'
    if source.count(target)!=1 or 'issue_income' not in source:
        raise RuntimeError('Visitor Center magazine payout has changed; the Gift Shop needs an updated adapter.')
    def defer_lobby(g,amount):
        s=state(g);s['lobby_pending']=round(s['lobby_pending']+amount,2)
    scope=original_arrive.__globals__
    scope['_gift_shop_defer_lobby']=defer_lobby
    namespace={}
    exec(compile(source.replace(target,'_gift_shop_defer_lobby(g, copy_price)'),'<Gift Shop deferred lobby payout>','exec'),scope,namespace)
    native_arrive=namespace[original_arrive.__name__]
    def arrive(g):
        s=g.vc; before=sum(s.get('tickets',[]))
        result=native_arrive(g)
        if sum(s.get('tickets',[]))<=before:return result
        if state(g)['stock'] or hasattr(g,'_gift_shop_live_session'):
            model=session(g,vc);model.economy.simulate(model.stock,1)
        else:state(g)['visitors']+=1
        return result
    def rollover(g):
        if g.vc.get('day')==g.current_day:return original_rollover(g)
        summary=settle(g)
        result=original_rollover(g)
        if summary:
            reports=g.vc_reports; day=g.current_day-1
            detail=f"\nGift Shop • {sum(summary['sold'].values())} sales • +{summary['revenue']:,.2f} cr paid\nLobby magazine sales • +{summary['lobby']:,.2f} cr paid at day-end"
            detail+=''.join(f'\n  {n} × {qty}' for n,qty in sorted(summary['sold'].items()))
            reports[day]=reports.get(day,'')+detail
        return result
    vc.arrive=arrive;vc.rollover=rollover
    from .visitor_center_tab import attach_live
    attach_live(vc)
    vc._gift_shop_v16=True
