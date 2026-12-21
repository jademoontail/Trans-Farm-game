"""Unread entries and the red exclamation used on Visitor Center buttons."""
import tkinter as tk
import farm_commissions as commissions

def update(game, section, entries, viewing=False):
    seen = commissions.state(game).setdefault('notice_seen', {}).setdefault(section, [])
    fresh = [key for key in entries if key not in seen]
    if viewing:
        seen.extend(fresh)
        return False
    return bool(fresh)


def mark(button, visible):
    if not hasattr(button, 'notice_icon'):
        icon = tk.PhotoImage(master=button, width=9, height=15)
        icon.put('#ff5252', to=(3,1,7,8))
        icon.put('#ff5252', to=(4,8,6,10))
        icon.put('#ff5252', to=(3,11,7,14))
        button.notice_icon = icon
    button.configure(image=button.notice_icon if visible else '', compound='right')
