"""Route wheel events by pointer position, before widget and legacy global bindings."""
import tkinter as tk
import time
import sys

class Router:
    def __init__(self,g):
        self.g=g
        self.root=r=g.root
        self.tag='LiveWheel'+str(id(self))
        self.last=None
        self.residual=0
        self.when=0
        for seq in ('<MouseWheel>','<Shift-MouseWheel>','<Button-4>','<Button-5>',
                    '<Shift-Button-4>','<Shift-Button-5>'):
            r.bind_class(self.tag,seq,self.route)
        r.bind_all('<Map>',self.attach,add='+')
        self.attach()

    def attach(self,event=None):
        w=self.root if event is None else event.widget
        if not isinstance(w,tk.Misc):return
        try:
            tags=w.bindtags()
            if self.tag not in tags:w.bindtags((self.tag,)+tags)
        except tk.TclError:pass

    def steps(self,w,e):
        num=getattr(e,'num',None)
        if num in (4,5):return -1 if num==4 else 1
        delta=getattr(e,'delta',0)
        if not delta:return 0
        now=time.monotonic()
        if self.last!=str(w) or now-self.when>.35 or self.residual*delta<0:
            self.residual=0
        self.last,self.when=str(w),now
        self.residual+=delta
        unit=1 if sys.platform=='darwin' else 120
        count=int(self.residual/unit)
        self.residual-=count*unit
        return max(-5,min(5,-count))

    @staticmethod
    def scroll(w,axis,steps):
        if steps:
            increment=0
            if w.winfo_class()=='Canvas':
                increment=w.winfo_pixels(w.cget(axis+'scrollincrement'))
            units=max(1,round(48/increment)) if increment else (1 if w.winfo_class()=='Canvas' else 3)
            getattr(w,axis+'view_scroll')(steps*units,'units')

    def route(self,e):
        try:
            hovered=self.root.winfo_containing(e.x_root,e.y_root)
            if hovered is None:return 'break'
            return self.dispatch(hovered,e)
        except (tk.TclError,KeyError,ValueError,AttributeError):
            # Native menus and the ttk combobox list can use Tcl-only windows.
            return None

    def dispatch(self,w,e):
        g=self.g
        grid=getattr(g,'_tf_grid',None)
        office=getattr(g,'studio_office',None)
        shift=bool(getattr(e,'state',0)&1)
        while w is not None:
            kind=w.winfo_class()
            if kind=='Menu':return None
            if grid is not None and (w is grid.panel or w is grid.scroll):
                n=self.steps(grid.panel,e)
                if n:grid.move(n)
                return 'break'
            if kind in ('Scrollbar','TScrollbar'):
                parts=w.tk.splitlist(w.cget('command'))
                n=self.steps(w,e)
                if n and parts:w.tk.call(*parts,'scroll',n,'units')
                return 'break'
            if kind in ('Canvas','Text','Listbox','Treeview','TTreeview'):
                canvas=kind=='Canvas'
                if not canvas or w.cget('scrollregion'):
                    horizontal=canvas and w.cget('xscrollcommand') and not w.cget('yscrollcommand')
                    axes=('x','y') if shift or horizontal else ('y','x')
                    for axis in axes:
                        if axis=='x' and not (shift or horizontal or w.cget('xscrollcommand')):continue
                        if axis=='y' and horizontal:continue
                        first,last=map(float,getattr(w,axis+'view')())
                        if last-first>=.999999:continue
                        direction=(-1 if e.num==4 else 1) if getattr(e,'num',None) in (4,5) else -getattr(e,'delta',0)
                        if (direction<0 and first<=0) or (direction>0 and last>=1):break
                        n=self.steps(w,e)
                        self.scroll(w,axis,n)
                        return 'break'
            if office is not None and w is office.r:
                office.scroll_campaign(e)
                return 'break'
            if getattr(w,'_tf_magazine_rack',False) and w.drawer and not w.reading:
                n=self.steps(w,e)
                if n:
                    key='library_next' if n>0 else 'library_prev'
                    if any(row[0]==key for row in w.regions):
                        w.library_page+=1 if n>0 else -1
                        w.selected=None
                        w.draw()
                return 'break'
            if kind in ('Tk','Toplevel'):break
            w=getattr(w,'master',None)
        return 'break'
