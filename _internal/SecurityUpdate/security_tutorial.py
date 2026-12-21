"""Security-only extension to the existing Tori upgrade-tour engine."""
from pathlib import Path
import functools

NAME = 'Security'
ROUTES = [{'route': 'Overview'}, {'route': 'Overview'}, {'route': 'Personnel'}, {'route': 'Security upgrades', 'target': 'Security Uniforms'}, {'route': 'Infrastructure'}, {'route': 'Security upgrades', 'target': 'Detention Center'}, {'route': 'Detainees'}, {'route': 'Security upgrades', 'target': 'Reconditioning Facility'}, {'route': 'Reconditioning'}, {'route': 'Farmhands upgrades', 'target': 'Blank'}, {'route': 'Reconditioning'}, {'route': 'Managers', 'target': 'Cyborg'}, {'route': 'Incident Reports'}]

def load_lessons():
    path=Path(__file__).resolve().parent.parent/'data'/'Tutorial'/'Security.txt'
    blocks={};current=None
    for raw in path.read_text(encoding='utf-8-sig').splitlines():
        line=raw.strip()
        if line.startswith('[') and line.endswith(']'):
            current=line[1:-1];blocks[current]=[]
        elif current and line and not line.startswith('#'):blocks[current].append(line)
    lessons=[]
    for index,route in enumerate(ROUTES,1):
        lines=blocks.get(f'Step {index:02d}',[])
        if len(lines)<2:raise ValueError(f'Missing title or dialogue in Security.txt step {index}')
        lessons.append(dict(route,title=lines[0],text='\n'.join(lines[1:])))
    return lessons

LESSONS=load_lessons()


def mapped(widget):
    return widget is not None and widget.winfo_exists() and widget.winfo_ismapped()


def child_button(parent, prefix):
    if parent is None:
        return None
    for child in parent.winfo_children():
        if child.winfo_class() in ('Button', 'TButton') and str(child.cget('text')).startswith(prefix):
            return child
        result = child_button(child, prefix)
        if result is not None:
            return result
    return None


def scroll_into_view(g, target):
    if target is None:
        return
    g.root.update_idletasks()
    canvas = g.upgrades_canvas
    bounds = canvas.bbox('all')
    if bounds and bounds[3] > bounds[1]:
        offset = target.winfo_rooty() - g.upgrades_content.winfo_rooty()
        canvas.yview_moveto(max(0, (offset - 8) / (bounds[3] - bounds[1])))
        g.root.update_idletasks()


def manager_card(g, species):
    """Select the real manager card, with or without the optional paging patch."""
    managers = getattr(getattr(g, '_sec_game', None), 'MANAGERS', {})
    definition = managers.get(species)
    if not definition or not hasattr(g, 'manager_frame'):
        return None
    # Paged managers use the species key, not the visible index (locked
    # species can be omitted). The native list uses rendered card indices.
    if hasattr(g, '_mp_species'):
        if g._mp_species != species or species not in getattr(g, '_mp_keys', ()):
            g._mp_species = species
            g.refresh_managers()
        if g._mp_species == species:
            cards = getattr(g, 'manager_cards', [])
            g.root.update_idletasks()
            return cards[0] if cards else None
        return None
    def identifies(widget):
        if widget.winfo_class() in ('Label', 'TLabel'):
            text = str(widget.cget('text'))
            if definition['human_name'] in text and definition['animal_name'] in text:
                return True
        return any(identifies(child) for child in widget.winfo_children())
    for index, card in enumerate(getattr(g, 'manager_cards', [])):
        if identifies(card):
            g.scroll_to_manager_index(index)
            g.root.update_idletasks()
            return card
    return None


def route(g, lesson):
    """Navigate without buying, recruiting, spending or changing any policies."""
    name = lesson['route']
    if g.current_center_page != NAME:
        g.show_center_page(NAME)
    page = getattr(g, '_sec_page', None)
    fallback = g.center_tab_buttons.get(NAME)
    right = None
    if name in ('Security upgrades', 'Farmhands upgrades'):
        section = 'Security' if name == 'Security upgrades' else 'Farmhands'
        g.show_tab('Upgrades')
        g.show_upgrade_section(section)
        frame = g.upgrade_section_frames[section]
        target = child_button(frame, lesson.get('target', ''))
        scroll_into_view(g, target)
        right = 'Upgrades'
        if not mapped(target):
            target = g.upgrade_category_buttons.get(section)
    elif name == 'Managers':
        g.show_tab('Managers')
        g.root.update_idletasks()
        target = manager_card(g, lesson.get('target', 'Cyborg'))
        if not mapped(target):
            target = g.tabs.get('Managers')
        right = 'Managers'
    elif name == 'Detainees':
        if page is not None:
            page.show('Detention')
        # Do not open the actual detainee list; doing so clears unread alerts
        # and would change a player's selection. Point to the entry instead.
        target = getattr(g, '_sec_dbutton', None)
        if not mapped(target):
            target = page.canvas if page is not None else fallback
    else:
        if page is not None:
            page.show(name)
            target = page.canvas
        else:
            target = fallback
    g.root.update_idletasks()
    return target if mapped(target) else fallback, right


def snapshot(g):
    frames = getattr(g, 'upgrade_section_frames', {})
    current = next((n for n, f in frames.items() if f.winfo_manager()), None)
    canvas = getattr(g, 'upgrades_canvas', None)
    page = getattr(g, '_sec_page', None)
    return (current, canvas.yview()[0] if canvas is not None else None,
            getattr(page, 'section', None),
            (getattr(g, '_mp_species', None), getattr(g, 'manager_scroll_index', None)))


def restore(g, record):
    section, scroll, security_section, manager_selection = record
    species, index = manager_selection
    if species is not None and hasattr(g, '_mp_species') and g._mp_species != species:
        g._mp_species = species
        g.refresh_managers()
    elif species is None and index is not None and hasattr(g, 'scroll_to_manager_index'):
        g.scroll_to_manager_index(index)
    if section in getattr(g, 'upgrade_section_frames', {}):
        if section != NAME or g.sec.get('unlocked'):
            g.show_upgrade_section(section)
            if scroll is not None:
                g.upgrades_canvas.yview_moveto(scroll)
    page = getattr(g, '_sec_page', None)
    if security_section and mapped(page) and g.current_center_page == NAME:
        page.show(security_section)


def install(game):
    """Install before native upgrade_tours.install builds its menu and save hooks."""
    tours = getattr(game, 'upgrade_tours', None)
    Tori = getattr(game, 'ToriTour', None)
    if tours is None or Tori is None:
        print('Security tutorial unavailable: native Tori feature tours not found.')
        return False
    if getattr(tours, '_security_tutorial_installed', False):
        return True
    required = ('LESSONS', 'owned', 'pages', 'start', 'progress')
    if not all(hasattr(tours, name) for name in required):
        print('Security tutorial unavailable: incompatible Tori upgrade-tour API.')
        return False
    tours._security_tutorial_installed = True
    # Native persistence validates records against LESSONS and uses its keys
    # to build Options > Upgrade tutorials, so no separate save schema is needed.
    tours.LESSONS[NAME] = [(l['title'], '_sec_button', l['text']) for l in LESSONS]
    old_owned, old_pages = tours.owned, tours.pages
    def owned(g, name):
        return bool(getattr(g, 'sec', {}).get('unlocked')) if name == NAME else old_owned(g, name)
    def pages(g, name):
        if name != NAME:
            return old_pages(g, name)
        return [], [(l['title'], g.center_tab_buttons.get(NAME), l['text'], NAME) for l in LESSONS]
    tours.owned, tours.pages = owned, pages
    old_start = tours.start
    @functools.wraps(old_start)
    def start(g, name, *args, **kwargs):
        if name != NAME:
            return old_start(g, name, *args, **kwargs)
        # Native start calls update_idletasks before assigning _guided_tour.
        # An idle introduction queued by show_center_page must not re-enter it.
        if getattr(g, '_security_tori_starting', False):
            return
        g._security_tori_starting = True
        try:
            return old_start(g, name, *args, **kwargs)
        finally:
            g._security_tori_starting = False
    tours.start = start
    old_move, old_close = Tori.move, Tori.close
    @functools.wraps(old_move)
    def move(self, delta):
        if self.feature == NAME:
            if not hasattr(self, '_security_tour_snapshot'):
                self._security_tour_snapshot = snapshot(self.g)
            index = max(0, self.i + delta)
            if index < len(LESSONS):
                lesson = LESSONS[index]
                target, right = route(self.g, lesson)
                self.steps[index] = (lesson['title'], target, lesson['text'], right or NAME)
        return old_move(self, delta)
    @functools.wraps(old_close)
    def close(self):
        record = getattr(self, '_security_tour_snapshot', None)
        if record is not None:
            self._security_tour_snapshot = None
        try:
            return old_close(self)
        finally:
            if record is not None:
                restore(self.g, record)
    Tori.move, Tori.close = move, close
    # Native button clicks start upgrade tutorials themselves. Also cover the
    # Intruders alert's Open Security button, which calls show_center_page directly.
    cls = game.TransFarmGame
    old_show = cls.show_center_page
    @functools.wraps(old_show)
    def show(g, name, *args, **kwargs):
        result = old_show(g, name, *args, **kwargs)
        if (name == NAME and owned(g, NAME) and not getattr(g, '_guided_tour', None)
                and not getattr(g, '_sec_loading', False)
                and not getattr(g, '_security_tori_pending', False)
                and not getattr(g, '_security_tori_starting', False)
                and tours.progress(g).get(NAME) != 'done'):
            g._security_tori_pending = True
            def introduce():
                g._security_tori_pending = False
                if (g.current_center_page == NAME and owned(g, NAME)
                        and not getattr(g, '_sec_loading', False)
                        and not getattr(g, '_guided_tour', None)
                        and not getattr(g, '_security_tori_starting', False)
                        and not g.root.grab_current()):
                    tours.start(g, NAME)
            g.root.after_idle(introduce)
        return result
    cls.show_center_page = show
    return True
