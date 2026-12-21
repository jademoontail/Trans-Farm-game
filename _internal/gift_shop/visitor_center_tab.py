"""Runtime-only Gift Shop navigation and native Tori tutorial integration."""
from pathlib import Path
import json
import tkinter as tk
from tkinter import messagebox


def attach(*args,**kwargs):
    # Compatibility with an optional v15 hook still in a local visitor_center.py.
    # Only the v16 launcher enables the live adapter.
    return None


def attach_live(vc):
    from .shop_view import GiftShop
    from .live_shop import session,state
    cls=vc.Center
    if getattr(cls,'_gift_shop_v16_attached',False):return
    import upgrade_tours as tours
    lesson=json.loads((Path(__file__).resolve().parent.parent/'data'/'Tutorial'/'GiftShop.json').read_text(encoding='utf8'))
    tours.LESSONS['Gift Shop']=lesson
    old_feature=tours.feature_page; old_start=tours.start
    tours.feature_page=lambda n: 'Visitor Center' if n=='Gift Shop' else old_feature(n)
    def start(g,n,replay=False):
        if n=='Gift Shop' and replay and getattr(g,'visitor_owned',False):
            if getattr(g,'_guided_tour',None) or g.root.grab_current():return
            g.show_center_page('Visitor Center');g.vc_page.page('Gift Shop',tutorial=False)
        return old_start(g,n,replay)
    tours.start=start
    original_init,original_page,original_sync=cls.__init__,cls.page,cls.sync_view
    def init(self,*a,**kw):
        original_init(self,*a,**kw)
        if not self.demo:
            self.gift_shop_button=vc.btn(self.back.master,'Gift Shop',lambda:self.page('Gift Shop'),vc.DARK)
    def page(self,name,*a,tutorial=True,**kw):
        app=getattr(self,'_gift_shop_test',None)
        if name!='Gift Shop':
            if app and app.root.winfo_exists() and self.view=='Gift Shop':
                app.cancel(); app.root.pack_forget(); self.body.pack(fill='both',expand=True)
            result=original_page(self,name,*a,**kw)
            if name=='Results' and hasattr(self,'results'):
                # Native page will destroy its own widgets on navigation. Avoid duplicate rows.
                if not getattr(self,'_gift_result',None) or not self._gift_result.winfo_exists():
                    self._gift_result=vc.label(self.body,'',vc.GOLD)
                    self.results.append((self._gift_result,lambda _: f"Gift Shop: {sum(state(self.g)['sold'].values())} sold • {state(self.g)['revenue']:,.2f} cr pending\nLobby magazine earnings pending: {state(self.g)['lobby_pending']:,.2f} cr"))
                    original_sync(self)
            return result
        if self.demo:return original_page(self,'Lobby')
        if not app or not app.root.winfo_exists():
            frame=tk.Frame(self,bg=vc.BG)
            try:
                model=session(self.g,vc)
                app=GiftShop(frame,game_model=model)
            except Exception as exc:
                frame.destroy();messagebox.showerror('Gift Shop',str(exc),parent=self);return
            self._gift_shop_test=app
        self.view='Gift Shop';self.back.config(text='‹ Back');self.body.pack_forget();app.root.pack(fill='both',expand=True)
        app.sync_game(force=True);app.resize()
        if tutorial:
            def introduce():
                if self.winfo_exists() and self.winfo_ismapped() and self.view=='Gift Shop':tours.start(self.g,'Gift Shop')
            self.after_idle(introduce)
    def sync_view(self):
        if self.view=='Gift Shop':
            app=getattr(self,'_gift_shop_test',None)
            if app and app.root.winfo_exists():app.sync_game()
            return
        return original_sync(self)
    cls.__init__,cls.page,cls.sync_view=init,page,sync_view
    cls._gift_shop_v16_attached=True
