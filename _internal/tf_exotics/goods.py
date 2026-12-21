"""Shared stock, Fabricator and Gift Shop integration."""
from dataclasses import replace
from pathlib import Path
from PIL import Image
from . import owned, TITLE
from .orchard import PRODUCTS

RAW = PRODUCTS['Maple']
BOTTLE = 'Bottled Maple Syrup'
SERUM = 'Reconditioning Serum'
ICON = 'Items/product_bottled_maple_syrup.png'

def migrate(grove, data):
    legacy = grove.pop('items', {}) or {}
    stock = dict(data.get('resources') or {})
    for kind, product in PRODUCTS.items():
        stock.setdefault(product, legacy.get(kind, 0))
    stock.setdefault(BOTTLE, 0)
    return dict(data, resources=stock)

def refresh(g):
    security = getattr(g, 'sec', {}) or {}
    for name, label in getattr(g, 'exotic_labels', {}).items():
        if name == SERUM:
            count = security.get('serums', 0)
            unlocked = security.get('facility', False)
        else:
            count = g.resources.get(name, 0)
            unlocked = owned(g)
        visible = bool(unlocked or count)
        g.set_header_resource_visible(name, visible)
        value = f'{int(count):,}'
        if label.cget('text') != value:
            label.config(text=value)
        if name in PRODUCTS.values() and name != RAW:
            button = getattr(g,'sell_resource_buttons',{}).get(name)
            if button is not None and bool(button.winfo_manager()) != visible:
                if visible: button.pack(fill='x',padx=12,pady=5)
                else: button.pack_forget()

def install(C):
    import fabricator as fab
    from gift_shop import shop_view
    # Register with native collection and operator queues. The ordinary
    # crop generator would incorrectly charge three buckets per jar.
    fab.RECIPES[BOTTLE] = ({'Empty Jar':1, RAW:1}, 20, 12)
    fab.RESOURCE_ITEMS[RAW] = RAW
    if RAW not in fab.CHOICES:
        fab.CHOICES.append(RAW)
    fab.JAR_PRODUCTS[BOTTLE] = (RAW, 'bottled_maple_syrup', 45)
    unlocked, choose = C.fab_recipe_unlocked, C.fab_choose_item
    def recipe(g, name):
        if name == BOTTLE:
            return bool(g.fabricator.get('jarring') and owned(g))
        return unlocked(g, name)
    C.fab_recipe_unlocked = recipe
    C.fab_choose_item = lambda g,name: choose(g,BOTTLE if name == RAW else name)

    build = C.fab_build
    def build_machine(g):
        build(g)
        base = Path(g.fab_sprite_dir).parent
        for name, file in [(RAW,'Items/product_raw_maple_syrup.png'), (BOTTLE,ICON)]:
            with Image.open(base / file) as im:
                g.fab_images[name] = im.convert('RGBA')
        g.fab_part_stages[BOTTLE] = [g.fab_images[n] for n in ('Empty Jar',RAW,BOTTLE)]
        g.fab_key = None
    C.fab_build = build_machine
    old_refresh = C.fab_refresh
    def machine(g):
        old_refresh(g)
        widget = getattr(g,'fab_inventory_widgets',{}).get(RAW)
        if widget is not None and not recipe(g,BOTTLE):
            widget.grid_remove()
    C.fab_refresh = machine

    entries, image = C.load_journal_entries, C.get_journal_image
    def journal(g, filename):
        data = entries(g,filename)
        if filename == 'research.txt':
            data[TITLE] = 'An extension to Farm Plots for permanent Erotiarbor trees. Open Farm Plots → Exotics to plant trees, harvest fruit and collect raw maple syrup.'
        if filename == 'products.txt' and BOTTLE in data:
            data[BOTTLE] = 'Combine one Empty Jar and one bucket of Raw Maple Syrup in the Fabricator. Sells for 45 credits before Gift Shop markup.'
        return data
    C.load_journal_entries = journal
    def artwork(g,category,name):
        if category=='Research' and name==TITLE:
            return 'Upgrades/upgrade_exotics.png'
        if category=='Products' and name==BOTTLE:
            return ICON
        return image(g,category,name)
    C.get_journal_image = artwork
    discover = C.get_discovered_journal_entries
    def discovered(g):
        data=discover(g)
        if owned(g):
            data['Research'].add(TITLE)
        return data
    C.get_discovered_journal_entries=discovered

    old_ui = C.update_ui
    def update(g):
        result = old_ui(g)
        refresh(g)
        return result
    C.update_ui = update

    sprite = shop_view.Art.sprite
    def display(art,name,slot):
        if name=='Lust Pear' and slot.rim is not None:
            # Raise the pear above the basket lip without widening the hit box.
            slot=replace(slot,size=(39,62),anchor=(slot.anchor[0],slot.rim+4))
        return sprite(art,name,slot)
    shop_view.Art.sprite = display
