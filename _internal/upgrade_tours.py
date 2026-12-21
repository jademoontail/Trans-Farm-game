"""Feature tour definitions and first-visit/save hooks for the Tori test."""
import json
from pathlib import Path
import tkinter as tk

LESSONS = json.loads((Path(__file__).resolve().parent/'data/Tutorial/UpgradeTours.json').read_text(encoding='utf-8-sig'))


def feature_page(name):
    return 'Visitor Center' if name == 'Magazines' else name


def install_rack_lesson():
    try:
        from farm_commission_rack import Rack
    except ModuleNotFoundError as error:
        if error.name == 'farm_commission_rack':
            return
        raise
    toggle = Rack.toggle
    def toggle_with_tori(rack):
        opening = not rack.reading and not rack.target_height
        toggle(rack)
        if opening and not getattr(rack, '_replaying_tori', False):
            def introduce():
                if rack.winfo_exists() and rack.winfo_ismapped() and rack.target_height and not rack.reading:
                    start(rack.center.g, 'Magazines')
            rack.after_idle(introduce)
    Rack.toggle = toggle_with_tori


def owned(game, name):
    if name == 'Farm Plots':
        return game.farm_plot_unlocked
    if name == 'Fabricator':
        return game.fabricator['unlocked']
    if name == 'Advertising':
        return getattr(game, 'studio_owned', False)
    return getattr(game, 'visitor_owned', False)


def pages(game, name):
    result = []
    for title, path, text in LESSONS[name]:
        target = game
        for part in path.split('.'):
            target = getattr(target, part, None)
        if target is None or not target.winfo_exists() or not target.winfo_ismapped():
            target = game.center_tab_buttons[feature_page(name)]
        result.append((title, target, text, name))
    return [], result


def progress(game):
    if not hasattr(game, '_upgrade_lessons'):
        game._upgrade_lessons = {}
    return game._upgrade_lessons


def later(tour):
    tour.deferred = True
    tour.close()


def remember(tour):
    if getattr(tour, 'feature', None) and getattr(tour, 'started', False):
        progress(tour.g)[tour.feature] = tour.i if tour.deferred else 'done'


def start(game, name, replay=False):
    if not owned(game, name) or getattr(game, '_guided_tour', None) or game.root.grab_current():
        return
    record = progress(game).get(name, 0)
    if record == 'done' and not replay:
        return
    if replay:
        game.show_center_page(feature_page(name))
    if game.current_center_page != feature_page(name):
        return
    if replay and name == 'Magazines':
        center = game.vc_page
        center.page('Lobby')
        rack = center.rack
        rack._replaying_tori = True
        try:
            rack.toggle()
        finally:
            rack._replaying_tori = False
    game.root.update_idletasks()
    from __main__ import ToriTour
    game._guided_tour = ToriTour(game, False, feature=name, index=0 if replay else record)


def replay_menu(game, menu):
    sub = tk.Menu(menu, tearoff=0)
    for name in LESSONS:
        sub.add_command(label=name, command=lambda n=name: game.root.after_idle(lambda: start(game,n,True)))
    def refresh():
        for index, name in enumerate(LESSONS):
            sub.entryconfigure(index,state='normal' if owned(game,name) else 'disabled')
    sub.configure(postcommand=refresh)
    menu.add_cascade(label='Upgrade tutorials', menu=sub)


def install(cls):
    install_rack_lesson()
    build, save, load = cls.build_center_panel, cls.build_save_data, cls.apply_loaded_save_data
    def build_panel(game, *args, **kwargs):
        result = build(game, *args, **kwargs)
        menu = getattr(game, 'options_menu', None)
        if menu is not None and menu.winfo_exists() and not getattr(menu, '_has_upgrade_tours', False):
            replay_menu(game, menu)
            menu._has_upgrade_tours = True
        for name in LESSONS:
            button = game.center_tab_buttons.get(name)
            if button is None:
                continue
            command = button.cget('command')
            def click(n=name, cmd=command, b=button):
                b.tk.call(cmd)
                start(game, n)
            button.configure(command=click)
        return result
    def save_game(game, *args, **kwargs):
        data = save(game, *args, **kwargs)
        data['tori_upgrade_lessons'] = dict(progress(game))
        return data
    def load_game(game, data, *args, **kwargs):
        result = load(game, data, *args, **kwargs)
        records = data.get('tori_upgrade_lessons', {})
        game._upgrade_lessons = {k:v for k,v in records.items()
                                 if k in LESSONS and (v == 'done' or type(v) is int and 0 <= v < len(LESSONS[k]))} if isinstance(records,dict) else {}
        return result
    cls.build_center_panel, cls.build_save_data, cls.apply_loaded_save_data = build_panel, save_game, load_game
