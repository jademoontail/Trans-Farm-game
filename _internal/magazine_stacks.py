"""Trans-Farm magazine stacks. Front IDs remain in the legacy rack field."""
import re

SLOT_COUNT = 10


def series(key, catalog):
    explicit = catalog.get(key, {}).get('series')
    if explicit:
        return explicit
    base = re.sub(r'-\d+$', '', key)
    return base if base in catalog else key


def commit(state, stacks):
    fronts = [stack[0] if stack else None for stack in stacks]
    old = state.get('magazine_rack')
    if isinstance(old, list):
        old[:] = fronts
    else:
        state['magazine_rack'] = fronts
    state['magazine_stacks'] = stacks
    return state['magazine_rack']


def sync(state, owned, catalog):
    allowed = set(owned).intersection(catalog)
    legacy = state.get('magazine_rack')
    legacy = legacy if isinstance(legacy, list) else []
    stored = state.get('magazine_stacks')
    # A vanilla game may have changed the legacy rack after rollback. In that
    # case preserve its new choices, and keep hidden issues owned in the library.
    stored_fronts = ([s[0] if isinstance(s, list) and s else None for s in stored]
                     if isinstance(stored, list) else None)
    old_fronts = (legacy[:SLOT_COUNT] + [None]*SLOT_COUNT)[:SLOT_COUNT]
    source = stored if stored_fronts == old_fronts else [[k] for k in old_fronts]
    clean = [[] for _ in range(SLOT_COUNT)]
    seen = set()
    for i, stack in enumerate(source[:SLOT_COUNT]):
        if not isinstance(stack, list):
            continue
        for key in stack:
            if not isinstance(key,str) or key not in allowed or key in seen:
                continue
            if clean[i] and series(key,catalog)!=series(clean[i][0],catalog):
                continue
            clean[i].append(key)
            seen.add(key)
    # Keep UI references valid when gameplay checks bonuses in the background.
    if isinstance(stored, list):
        stored[:] = clean
        clean = stored
    commit(state, clean)
    return clean


def all_issues(stacks):
    return {key for stack in stacks for key in stack}


def newest(stack, catalog):
    def number(book):
        match = re.search(r'-(\d+)$',book)
        return int(catalog[book].get('issue_number',match.group(1) if match else 1))
    stack.sort(key=number,reverse=True)


def add_issue(stacks, book, target, catalog):
    if book in all_issues(stacks) or book not in catalog:
        return False
    dest=stacks[target]
    if dest and series(dest[0],catalog)!=series(book,catalog):
        return False
    dest.append(book)
    newest(dest,catalog)
    return True


def move_stack(stacks, source, target, catalog=None):
    if source == target:
        return
    a,b=stacks[source],stacks[target]
    if catalog and a and b and series(a[0],catalog)==series(b[0],catalog):
        b.extend(a)
        newest(b,catalog)
        stacks[source]=[]
    else:
        stacks[source],stacks[target]=b,a


def front(stacks, index, book):
    stack = stacks[index]
    if book in stack:
        stack.remove(book)
        stack.insert(0, book)


def remove(stacks, index, book):
    if book in stacks[index]:
        stacks[index].remove(book)


def catalog_with_test_covers(catalog, covers):
    """Explicit story definitions always win; cover-only issues use a test default.

    Set default_cover_purchase to false in stories.json to disable the fallback.
    An explicit entry in magazines can define any future requirements or bonus.
    """
    configured = dict(catalog['magazines'])
    purchase_enabled = bool(catalog.get('default_cover_purchase', True))
    for path in sorted(covers.glob('*.png')):
        key = path.stem
        if key in configured:
            continue
        name = re.sub(r'^\d+-', '', key).replace('-', ' ')
        configured[key] = {'title': name or key, 'cover_only_test': True, 'test_purchase': purchase_enabled}
    return configured
