"""Shared shelf availability and pricing helpers for the live Gift Shop."""
from collections import Counter
import random
import math

class Economy:
    def __init__(self):
        self.meta={}; self.owned={}; self.equipped={}; self.reserve={}; self.price={}
        self.visitors=0; self.sold=Counter(); self.revenue=0; self.ledger=[]
        self.day=1; self.history=[]
    def configure(self, metadata, reset=False):
        old=self.meta; self.meta=dict(metadata)
        for mapping in (self.owned,self.equipped,self.reserve,self.price):
            for name in list(mapping):
                if name not in metadata: del mapping[name]
        for name,(kind,price) in metadata.items():
            if reset or name not in old:
                self.owned[name]=1 if kind=='gift' else 30 if kind=='produce' else 1
                self.equipped[name]=0; self.reserve[name]=0; self.price[name]=price
        if reset:
            self.visitors=0; self.sold.clear(); self.revenue=0; self.ledger.clear()
            self.day=1; self.history.clear()
    def next_day(self):
        """Close the simulated day without changing inventory or prices."""
        summary={"day":self.day,"visitors":self.visitors,"sold":dict(self.sold),"revenue":self.revenue}
        self.history.append(summary)
        self.day+=1
        self.visitors=0; self.sold.clear(); self.revenue=0; self.ledger.clear()
        return summary
    @property
    def lifetime_revenue(self):
        return self.revenue+sum(row["revenue"] for row in self.history)
    def kind(self,name): return self.meta.get(name,('magazine',None))[0]
    def available(self,name):
        kind=self.kind(name)
        return max(0,self.owned.get(name,0)-(self.equipped.get(name,0) if kind=='gift' else self.reserve.get(name,0) if kind=='produce' else 0))
    def visible(self,stock):
        visible={}; used=Counter()
        for slot,name in stock.items():
            kind=self.kind(name)
            if kind=='magazine' or (kind=='gift' and self.available(name)>0) or (kind=='produce' and used[name]<self.available(name)):
                visible[slot]=name; used[name]+=1
        return visible
    def can_assign(self,name,trial,previous):
        kind=self.kind(name)
        if kind=='magazine': return True
        count=sum(n==name for n in trial.values()); before=sum(n==name for n in previous.values())
        if count<=before: return True
        return self.available(name)>0 if kind=='gift' else count<=self.available(name)
    def stock_label(self,name):
        kind=self.kind(name); p=self.price.get(name)
        price=f'{p:g} cr' if p is not None else 'price not set'
        if kind=='magazine': return f'{price} • unlimited copies'
        if kind=='gift': return f'{price} • {self.available(name)} free / {self.owned.get(name,0)} owned'
        return f'{price} • {self.available(name)} sellable / {self.owned.get(name,0)} stored'
    def weights(self,stock):
        return Counter(n for n in self.visible(stock).values() if self.price.get(n) is not None)
    def simulate(self,stock,visitors,rate=.05,rng=None):
        rng=rng or random.Random(); result=Counter(); revenue=0
        for _ in range(visitors):
            self.visitors+=1; weights=self.weights(stock); total=sum(weights.values())
            if not total or rng.random()>=1-(1-rate)**total: continue
            name=rng.choices(list(weights),weights=list(weights.values()),k=1)[0]
            if self.kind(name)=='produce': self.owned[name]-=1
            amount=self.price[name]; self.revenue+=amount; revenue+=amount
            result[name]+=1; self.sold[name]+=1
        self.ledger.append((visitors,dict(result),revenue))
        return result,revenue
