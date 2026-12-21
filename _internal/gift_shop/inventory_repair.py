"""Repair missing gift inventory records without overwriting valid stock."""
import json
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, filedialog, ttk
from . import resource_repair


def count(value):
    if isinstance(value,bool): return None
    try:
        n=int(value)
        if n<0 or (isinstance(value,float) and value!=n): return None
        return n
    except (TypeError,ValueError,OverflowError): return None


def missing_entries(g):
    return sorted(n for n in g.get_gift_item_definitions() if n not in g.item_inventory or count(g.item_inventory[n]) is None)


def repair_entries(g):
    names=missing_entries(g)
    for n in names: g.item_inventory[n]=0
    return names


def backup_candidates(g,data):
    if not isinstance(data,dict) or not isinstance(data.get('item_inventory'),dict):
        raise ValueError('This file does not contain a Trans-Farm item inventory.')
    # Only restore spare quantities for currently empty known records. Never
    # change equipped items, existing positive counts, resources or credits.
    return {n:qty for n in sorted(g.get_gift_item_definitions())
            if not (count(g.item_inventory.get(n)) or 0)
            and (qty:=count(data['item_inventory'].get(n))) is not None and qty>0}


def restore_selected(g,candidates,selected):
    """Apply only explicitly selected, still-empty, defined item types."""
    restored=[]
    known=set(g.get_gift_item_definitions())
    for n in dict.fromkeys(selected):
        qty=count(candidates.get(n))
        if n in known and qty is not None and qty>0 and not (count(g.item_inventory.get(n)) or 0):
            g.item_inventory[n]=qty;restored.append(n)
    repair_entries(g)
    return restored


def refresh(g):
    g.update_ui()
    page=getattr(g,'vc_page',None)
    app=getattr(page,'_gift_shop_test',None)
    if app and app.root.winfo_exists(): app.sync_game(force=True)


def show(g):
    win=tk.Toplevel(g.root);win.title('Fill in missing items');win.transient(g.root);win.geometry('620x540')
    ttk.Label(win,text='Fill in missing items',font=('Arial',15,'bold'),padding=10).pack(anchor='w')
    ttk.Label(win,text='Check purchased research, stored resources, missing farm-resource icons and Sell entries, as well as gift inventory records. Existing valid amounts and equipped items stay unchanged.',wraplength=550,padding=10,justify='left').pack(fill='x')
    status=tk.StringVar(win);ttk.Label(win,textvariable=status,wraplength=550,padding=10).pack(fill='x')
    def update():
        names=missing_entries(g); status.set(f'{len(names)} missing or invalid gift inventory records.'+(('\n'+', '.join(names)) if names else ' All current item types have a valid record.'))
    def repair():
        names=repair_entries(g)
        report=resource_repair.repair(g)
        refresh(g);update()
        detail='\n'.join(report) or 'No missing resource records or cards found.'
        messagebox.showinfo('Inventory and resource repair',f'Repaired {len(names)} gift record(s).\n\n'+detail+'\n\nSave normally to retain repaired unlocks and records.',parent=win)
    def restore():
        path=filedialog.askopenfilename(parent=win,title='Choose an older save from this same farm',filetypes=[('Save files','*.json *.save'),('All files','*.*')])
        if not path:return
        try: data=json.loads(Path(path).read_text(encoding='utf-8-sig')); candidates=backup_candidates(g,data)
        except (OSError,ValueError,UnicodeError) as exc: messagebox.showerror('Inventory repair',str(exc),parent=win);return
        if not candidates:messagebox.showinfo('Inventory repair','No empty known items have a positive count in this backup.',parent=win);return
        pick=tk.Toplevel(win);pick.title('Select quantities to restore');pick.geometry('520x410');pick.transient(win)
        ttk.Label(pick,text='Select only items lost due to an update. Items used, gifted or sold normally should not be restored.',wraplength=480,padding=8).pack(fill='x')
        frame=ttk.Frame(pick);frame.pack(fill='both',expand=True,padx=8,pady=4)
        tree=ttk.Treeview(frame,columns=('qty',),show='tree headings',selectmode='extended');tree.heading('#0',text='Item');tree.heading('qty',text='Spare copies in backup');tree.column('qty',width=140,anchor='center');bar=ttk.Scrollbar(frame,command=tree.yview);tree.configure(yscrollcommand=bar.set);bar.pack(side='right',fill='y');tree.pack(fill='both',expand=True)
        for i,(n,q) in enumerate(candidates.items()):tree.insert('', 'end',iid=str(i),text=n,values=(q,))
        keys=list(candidates)
        def apply():
            selected=[keys[int(i)] for i in tree.selection()]
            if not selected:return
            if not messagebox.askyesno('Restore selected items',f'Restore {len(selected)} selected empty item type(s) from this backup? Confirm this is a save from the same farm.',parent=pick):return
            restored=restore_selected(g,candidates,selected)
            refresh(g);update();pick.destroy();messagebox.showinfo('Inventory repair',f'Restored {len(restored)} item type(s). Save your game normally to keep the changes.',parent=win)
        ttk.Button(pick,text='Restore selected',command=apply).pack(side='right',padx=8,pady=8);ttk.Button(pick,text='Select all',command=lambda:tree.selection_set(tree.get_children())).pack(side='left',padx=8);ttk.Button(pick,text='Cancel',command=pick.destroy).pack(side='right');pick.grab_set();pick.focus_set()
    ttk.Button(win,text='Scan and repair resources and inventory',command=repair).pack(fill='x',padx=12,pady=5)
    ttk.Button(win,text='Restore missing quantities from older save…',command=restore).pack(fill='x',padx=12,pady=5)
    ttk.Label(win,text='Existing stock is retained. Missing quantities without a reliable saved record start at zero. Missing original artwork uses a backup when available, otherwise a labeled temporary icon. Save normally after repairs.',wraplength=550,padding=10,justify='left').pack(fill='x')
    ttk.Button(win,text='Close',command=win.destroy).pack(side='bottom',pady=8);update()


def install(cls):
    if getattr(cls,'_gift_shop_inventory_repair',False):return
    build,load=cls.build_center_panel,cls.apply_loaded_save_data
    resource_repair.install_icons(cls)
    def build_panel(g,*args,**kwargs):
        result=build(g,*args,**kwargs)
        menu=getattr(g,'options_menu',None)
        if menu is not None and menu.winfo_exists() and not getattr(menu,'_inventory_repair_installed',False):
            menu.add_command(label='Fill in missing items',command=lambda:g.root.after_idle(lambda:show(g)))
            menu._inventory_repair_installed=True
        return result
    def load_save(g,data,*args,**kwargs):
        # Native loading loops over the current inventory dictionary. Restore
        # missing keys first so valid saved quantities are not silently skipped.
        if isinstance(data,dict):
            raw=data.get('item_inventory',{})
            raw=raw if isinstance(raw,dict) else {}
            known=set(g.get_gift_item_definitions())
            repair_entries(g)
            clean=dict(raw)
            for n in list(g.item_inventory):
                if n in known:clean[n]=count(raw.get(n)) or 0
                elif n in raw:clean[n]=count(raw[n]) or 0
            data=dict(data);data['item_inventory']=clean
        if isinstance(data,dict) and hasattr(g,'resources'):
            data=resource_repair.prepare_save(g,data)
            g._resource_repair_saved={'resources':dict(data.get('resources',{})),'resource_stores':dict(data.get('resource_stores',{}))}
        result=load(g,data,*args,**kwargs)
        if hasattr(g,'resources'):
            resource_repair.repair(g,refresh=False)
            if hasattr(g,'stat_frames'):
                g._resource_header_layout_signature=None
                g.reflow_resource_header();g.update_ui()
        return result
    cls.build_center_panel=build_panel;cls.apply_loaded_save_data=load_save;cls._gift_shop_inventory_repair=True
