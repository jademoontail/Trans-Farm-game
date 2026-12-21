"""End Day menu for the WOOL test host and the optional main game cheat hook."""
import tkinter as tk
from functools import wraps

def end_day(game):
    # Advance only the last instant, never simulate the skipped hours.
    length=max(1,int(game.day_length_seconds.get()))
    game.day_elapsed_seconds=length-0.000001
    game.advance_day_clock(length-game.day_elapsed_seconds)
    game.update_ui()

def find_day(widget):
    for child in widget.winfo_children():
        if isinstance(child,tk.LabelFrame) and child.cget('text').strip()=='Set Day Count':
            return child
        found=find_day(child)
        if found is not None:return found

def install(cls):
    if getattr(cls,'_wool_day_menu',False):return
    cls._wool_day_menu=True
    original=cls.open_cheat_menu
    @wraps(original)
    def show(game,*args,**kw):
        result=original(game,*args,**kw)
        window=game.cheat_window
        if window is None or getattr(window,'end_day_added',False):return result
        box=find_day(window)
        if box is None:return result
        def finish(choice):
            # Keep settlement hooks, suppress intermediate report windows.
            reports=game.show_end_of_day_report
            previous=vars(game).get('show_end_of_day_report')
            initial=game.vc.get('fashion_lifetime',0)
            pending=[]
            try:
                game.show_end_of_day_report=lambda *a,**kw:pending.append((a,kw))
                note=advance(game,choice,lambda:end_day(game))
            finally:
                if previous is None: del game.show_end_of_day_report
                else:game.show_end_of_day_report=previous
            if pending:
                for args,kwargs in pending[:-1]:
                    if args:getattr(game,'vc_reports',{}).pop(args[0],None)
                note+=f"\nClothing royalties earned: {game.vc.get('fashion_lifetime',0)-initial:,} cr"
                args,kwargs=pending[-1]
                reports(*args,**kwargs)
            if choice!=1:
                messagebox.showinfo('End Day',note,parent=game.root)
            if not box.winfo_exists():return
            for child in box.winfo_children():
                if isinstance(child,tk.Label) and child.cget('text').startswith('Current Day:'):
                    child.configure(text=f'Current Day: {game.current_day}')
                if isinstance(child,tk.Entry):
                    child.delete(0,'end')
                    child.insert(0,str(game.current_day))
        control(box.master,game,finish,game.colors['accent']).pack(before=box,fill='x',padx=18,pady=(0,6))
        window.end_day_added=True
        return result
    cls.open_cheat_menu=show

from tkinter import messagebox

def schedule(game):
    """Only unowned, future releases with satisfied prerequisites."""
    if not getattr(game,'visitor_owned',False):
        return {}
    try:
        import farm_commissions as jobs
    except ImportError:
        return {}
    s=jobs.state(game)
    future={}
    for key,issue in jobs.MAGAZINES.items():
        if key not in s['owned'] and 'contact_delay' in issue.get('unlock',{}):
            from magazine_balance import contact_release
            release=contact_release(game,issue)
            if release is not None and release>game.current_day:
                future.setdefault(release,[]).append(jobs.magazine_title(key))
            continue
        if key in s['owned']:
            continue
        try:
            days=[s['finished'][k] for k in issue.get('requires_commissions',())]
            days.extend(s['acquired'][k] for k in issue.get('requires_issues',()))
        except KeyError:
            continue
        if key in jobs.covers.BASE:
            start=jobs.covers.first_ready(game,key)
            if start is not None:days.append(start)
        if days:
            day=max(days)+jobs.covers.issue_days(game,key)
            if day>game.current_day:
                future.setdefault(day,[]).append(jobs.magazine_title(key))
    return future

def advance(game, choice, step):
    dates=schedule(game)
    start=game.current_day
    target=min(dates,default=start) if choice=='drop' else start+int(choice)
    if target<=start:
        return 'No future magazine release is scheduled. Complete a commission or check the Magazine Library.'
    for _ in range(target-start):
        old=game.current_day
        step()
        if game.current_day!=old+1:
            return f'Stopped on day {game.current_day}. Resolve any pending day-end events first.'
    result=[f'Day {start} → Day {game.current_day}']
    for day in sorted(dates):
        if day<=game.current_day:
            result.append(f'Day {day} releases  •  '+', '.join(dates[day]))
    return '\n'.join(result)

def control(parent,game,callback,color):
    button=tk.Menubutton(parent,text='End Day ▾',bg=color,fg='white',relief='raised',padx=9,pady=4)
    menu=tk.Menu(button,tearoff=False)
    button.configure(menu=menu)
    def populate():
        menu.delete(0,'end')
        dates=schedule(game)
        when=f'  (Day {min(dates)})' if dates else '  (none scheduled)'
        for label,n in [('Skip to next day',1),('Skip a week',7),('Skip to next magazine drop'+when,'drop')]:
            menu.add_command(label=label,command=lambda value=n:callback(value))
    menu.configure(postcommand=populate)
    return button
