"""Shared testing prices and searchable cheat controls."""
import math
import tkinter as tk
from tkinter import ttk, messagebox

class AppliedPrice(int):
    """Marks a price already adjusted so nested pricing paths never stack."""

def valid_discount(value):
    try:
        n=float(value)
        return min(100.,max(0.,n)) if math.isfinite(n) else 0.
    except (TypeError, ValueError, OverflowError):return 0.

def discounted_price(amount, percentage):
    if isinstance(amount, AppliedPrice):return amount
    return AppliedPrice(max(0,math.ceil(float(amount)*(100-valid_discount(percentage))/100 - 1e-9)))

def matches(label, query):
    return all(term in str(label).casefold() for term in query.casefold().split())

def add_checklist_search(parent, rows):
    """Filter existing checkbox rows without destroying variables or levels."""
    def label(widget):
        try:
            if widget.cget('text'):return str(widget.cget('text'))
        except tk.TclError:pass
        return ' '.join(label(w) for w in widget.winfo_children())
    entries=[(w,label(w),w.pack_info()) for w in rows.winfo_children()]
    bar=tk.Frame(parent,bg=parent.cget('bg'))
    children=parent.pack_slaves()
    if children:bar.pack(fill='x',before=children[0],pady=4)
    else:bar.pack(fill='x',pady=4)
    query=tk.StringVar(master=bar)
    tk.Label(bar,text='Search:',bg=bar.cget('bg'),fg='white').pack(side='left')
    ttk.Entry(bar,textvariable=query).pack(side='left',fill='x',expand=True,padx=4)
    ttk.Button(bar,text='Clear',command=lambda:query.set('')).pack(side='left')
    count=tk.Label(bar,bg=bar.cget('bg'),fg='white');count.pack(side='left',padx=4)
    def refresh(*_):
        visible=0
        for widget,text,options in entries:
            widget.pack_forget()
            if matches(text,query.get()):
                widget.pack(**options);visible+=1
        count.config(text=f'{visible}/{len(entries)}')
    token=query.trace_add('write',refresh)
    bar.bind('<Destroy>',lambda e:query.trace_remove('write',token) if e.widget is bar else None,add='+')
    refresh()
    return bar

def refresh_purchase_prices(game):
    # Refresh open panels without touching saves, inventory or the selected ad.
    game.update_crop_ui(force=True)
    vc=getattr(game,'vc_page',None)
    if vc is not None and vc.winfo_exists() and vc.winfo_ismapped():
        vc.refresh_info()
        vc.sync_view()
        if vc.view=='Lobby' and vc.rack.drawer and not vc.rack.reading:
            vc.rack.draw()
    studio=getattr(game,'studio_office',None)
    if studio is not None and studio.r.winfo_exists():
        studio.sync()
    page=getattr(game,'_sec_page',None)
    if page is not None and page.winfo_exists():
        if page.section=='Infrastructure':
            page.show(page.section)
        elif page.section=='Reconditioning' and game.sec['facility']:
            # Update just the prices. Preserve any unsaved automation entries.
            import security_core
            unit=security_core.serum_price(game.sec)
            for w in page.body.winfo_children():
                if 'text' not in w.keys():continue
                label=str(w.cget('text'))
                if label.startswith('Reconditioning TF Serum:'):
                    w.configure(text=f'Reconditioning TF Serum: {game.sec["serums"]} · {game.test_price(unit):,} cr each')
                elif label.startswith('Purchase 10 serums'):
                    w.configure(text=f'Purchase 10 serums · {game.test_price(unit*10):,} cr')

def add_discount_controls(game,parent):
    box=tk.LabelFrame(parent,text='Testing price discount',bg=game.colors['panel'],fg='white',padx=8,pady=6)
    box.pack(fill='x',padx=18,pady=8)
    value=tk.StringVar(master=box,value=f"{getattr(game,'test_discount_percent',0):g}")
    tk.Label(box,text='Discount % (0–100):',bg=game.colors['panel'],fg='white').pack(side='left')
    ttk.Spinbox(box,from_=0,to=100,textvariable=value,width=7).pack(side='left',padx=5)
    status=tk.Label(parent,bg=game.colors['panel'],fg=game.colors['gold'],wraplength=580)
    status.pack(fill='x',padx=18)
    def apply(reset=False):
        try:
            n=0. if reset else float(value.get())
            if not math.isfinite(n) or not 0<=n<=100:raise ValueError
        except ValueError:
            messagebox.showerror('Invalid discount','Enter a percentage from 0 to 100.',parent=box.winfo_toplevel());return
        game.test_discount_percent=n;value.set(f'{n:g}')
        if getattr(game,'seed_shop_window',None) is not None and game.seed_shop_window.winfo_exists():
            game.close_seed_shop();game.open_seed_shop()
        for name in ('refresh_managers','refresh_seed_shop','refresh_seed_recovery_ui',
                     'refresh_special_seed_research_ui','refresh_bimbosian_hire_offers','update_ui'):
            getattr(game,name)()
        refresh_purchase_prices(game)
        refresh_status()
    def refresh_status():
        status.config(text=f"Purchase discount: {getattr(game,'test_discount_percent',0):g}% • Saved with this game.\n"
                      'Credit and Man Milk purchases only. Sale values, crafting ingredients and daily uses stay unchanged.')
    ttk.Button(box,text='Apply',command=apply).pack(side='left',padx=3)
    ttk.Button(box,text='Reset to 0%',command=lambda:apply(True)).pack(side='left',padx=3)
    refresh_status()

    # Studio discount presets 1.2
    def choose_percent(percent):
        value.set(str(percent))
        apply()
    shortcuts=ttk.Frame(parent)
    shortcuts.pack(fill='x',padx=18,pady=4,after=box)
    for col,percent in enumerate((25,50,100)):
        shortcuts.columnconfigure(col,weight=1)
        ttk.Button(shortcuts,text=f'{percent}%',command=lambda n=percent:choose_percent(n)).grid(row=0,column=col,sticky='ew',padx=2)
