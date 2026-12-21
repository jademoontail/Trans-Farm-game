"""Session speed and recoverable deletion in the game's save browser."""
import hashlib
import json
import os
from pathlib import Path
import textwrap
import tkinter as tk
from tkinter import ttk
import uuid

SPEEDS=(1,2,5,10)

def speed_controls(menu,parent):
    g=menu.game
    box=menu.box(parent,'Game speed','Freeze the clock to keep producing at the current time of day. Space pauses everything. Manual day skips still work.')
    row=menu.row(box)
    buttons={}
    def update(speed):
        g._live_speed=speed
        for n,button in buttons.items():
            button.config(bg=menu.c['gold' if n==speed else 'accent'],
                          fg=menu.c['dark_text'] if n==speed else 'white')
        g.update_day_display()
    for n in SPEEDS:
        buttons[n]=menu.button(row,f'{n}×',lambda n=n:update(n))
    freeze=tk.BooleanVar(master=box,value=getattr(g,'_freeze_clock',False))
    def toggle():
        g._freeze_clock=freeze.get()
        g.update_day_display()
    ttk.Checkbutton(row,text='Freeze day/night cycle',variable=freeze,command=toggle).pack(side='left',padx=8)
    update(getattr(g,'_live_speed',1))

def clock_note(g):
    speed=getattr(g,'_live_speed',1)
    return (' • Frozen' if getattr(g,'_freeze_clock',False) else '')+(f' • {speed}×' if speed!=1 else '')

def stamp(data):
    return hashlib.sha256(data).hexdigest()

def archive(folder,entry,title):
    root=Path(folder).resolve(strict=True)
    src=Path(entry['path'])
    if (src.is_symlink() or not src.is_file() or src.parent.resolve()!=root or
            src.suffix.lower()!='.json' or src.name!=entry['filename']):
        raise ValueError('This is not a regular save in the saves folder.')
    content=src.read_bytes()
    if stamp(content)!=entry['stamp']:
        raise ValueError('The save changed. Reopen Save Files to review it.')
    data=json.loads(content.decode('utf-8'))
    if not isinstance(data,dict) or data.get('game_title')!=title or not isinstance(data.get('resources'),dict):
        raise ValueError('This file could not be verified as a Trans-Farm save.')
    dest=root/'Deleted'
    dest.mkdir(exist_ok=True)
    if dest.is_symlink() or dest.resolve()!=dest:
        raise ValueError('The Deleted folder must be inside the saves folder.')
    target=dest/src.name
    if os.path.lexists(target):
        target=dest/(src.stem[:100]+'-'+uuid.uuid4().hex+src.suffix)
    src.rename(target)
    return target

def save_actions(game,card,entry,load,folder,title,feedback,delete_only):
    panel=tk.Frame(card,bg=game.colors['cream'])
    panel.pack(side='right',padx=(8,0))
    def remove():
        try:
            target=archive(folder,entry,title)
        except (OSError,ValueError) as err:
            feedback.config(text=f'Could not delete save. {err}')
            confirm.pack_forget()
            normal.pack(fill='x')
            return
        feedback.config(text=f'Moved to Deleted/{target.name}. Move it back to the saves folder to restore.')
        card.destroy()
    def ask():
        normal.pack_forget()
        confirm.pack(fill='x')
    def cancel():
        confirm.pack_forget()
        normal.pack(fill='x')
    def button(frame,text,fn,color):
        tk.Button(frame,text=text,command=fn,bg=game.colors[color],fg='white',
                  font=('Arial',10,'bold'),padx=10,pady=5).pack(fill='x',pady=2)
    normal=tk.Frame(panel,bg=game.colors['cream'])
    normal.pack(fill='x')
    confirm=tk.Frame(panel,bg=game.colors['cream'])
    if not delete_only:button(normal,'Load',lambda:load(entry),'blue')
    button(normal,'Delete Save',ask,'orange')
    tk.Label(confirm,text=f"Move {entry['filename']} to Deleted?",wraplength=185,
             bg=game.colors['cream'],fg=game.colors['dark_text']).pack()
    button(confirm,'Cancel',cancel,'blue')
    button(confirm,'Confirm Delete',remove,'orange')

