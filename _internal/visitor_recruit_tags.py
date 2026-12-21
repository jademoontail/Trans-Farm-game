"""Persistent Visitor Center recruit tags and live magazine results."""
from functools import wraps

TAG = 'Visitor Center Recruit'
LEGACY = 'Visitor Center Volunteer'
MARKER = LEGACY + '  •  +10% happiness after transformation\n'


def normalized(value):
    if not isinstance(value, (list, tuple, set)):
        return []
    return list(dict.fromkeys(x for x in value if isinstance(x, str) and x))


def legacy(obj):
    story = getattr(obj, 'backstory', '') or ''
    return story.startswith((LEGACY, TAG))


def has_recruit(obj):
    return TAG in normalized(getattr(obj, 'tags', [])) or legacy(obj)


def mark(obj):
    tags = normalized(getattr(obj, 'tags', []))
    if TAG not in tags:
        tags.append(TAG)
    obj.tags = tags
    # Keep the old marker so a script rollback still recognizes the bonus.
    if not legacy(obj):
        obj.backstory = MARKER + (getattr(obj, 'backstory', '') or '')
    return obj


def restore(obj, data):
    obj.tags = normalized(data.get('tags', []))
    if has_recruit(obj):
        mark(obj)
    return obj


def saved_tags(obj):
    return normalized(mark(obj).tags if has_recruit(obj) else getattr(obj, 'tags', []))


def magazine_summary(game, commissions, effects):
    """Use the same front-issue list used by actual Visitor Center gameplay."""
    keys = commissions.displayed(game)
    if not keys:
        return 'No active magazine modifiers. Place an issue on the rack.'
    rows = ['Extra guests per group: +%g' % effects.extra_guests(game)]
    for key in keys:
        issue = commissions.MAGAZINES.get(key, {})
        b = issue.get('bonuses', {})
        title = commissions.magazine_title(key)
        details = []
        if b.get('guests'):
            details.append('+%g guests per group' % b['guests'])
        if b.get('species_chance'):
            details.append(f"{b['species_chance']:.0%} roll: desired {b.get('species', 'species')} form")
        if b.get('female_chance'):
            details.append(f"{b['female_chance']:.0%} roll: male volunteer desires female form")
        if issue.get('performer'):
            details.append('Eligible performer: ' + issue['performer'])
        # Keep future configured modifiers visible through the existing description API.
        known = {'guests', 'species_chance', 'species', 'female_chance'}
        if set(b) - known:
            details.extend(x for x in effects.descriptions(key) if x not in details and x != 'No rack bonuses.')
        rows.append(title + '\n  ' + ('\n  '.join(details) if details else 'No gameplay bonuses configured.'))
    return '\n\n'.join(rows)


def install(C):
    """Extend serialization and UI without editing the main game script."""
    if getattr(C, '_visitor_recruit_tags_installed', False):
        return
    C._visitor_recruit_tags_installed = True
    for kind in ('volunteer', 'member'):
        def serializer(old):
            @wraps(old)
            def wrapper(self, obj, *a, **kw):
                tags = saved_tags(obj)
                data = old(self, obj, *a, **kw)
                data['tags'] = tags
                return data
            return wrapper
        def deserializer(old):
            @wraps(old)
            def wrapper(self, data, *a, **kw):
                return restore(old(self, data, *a, **kw), data)
            return wrapper
        sn, dn = 'serialize_' + kind, 'deserialize_' + kind
        setattr(C, sn, serializer(getattr(C, sn)))
        setattr(C, dn, deserializer(getattr(C, dn)))

    old_refresh = C.refresh_volunteer_buttons
    @wraps(old_refresh)
    def refresh(self, *a, **kw):
        result = old_refresh(self, *a, **kw)
        for v, button in zip(self.volunteers, self.volunteer_buttons):
            if has_recruit(v):
                mark(v)
                text = button.cget('text')
                if TAG not in text:
                    button.config(text=text + '\n  ' + TAG)
        return result
    C.refresh_volunteer_buttons = refresh

    old_select = C.select_volunteer
    @wraps(old_select)
    def select(self, index, *a, **kw):
        result = old_select(self, index, *a, **kw)
        if 0 <= index < len(self.volunteers) and has_recruit(self.volunteers[index]):
            label = self.selected_volunteer_label
            text = label.cget('text')
            line = '\n' + TAG + ' (+10% Happiness after transformation)'
            if line not in text:
                split = '\n\nBackground:\n'
                label.config(text=text.replace(split, line + split, 1) if split in text else text + line)
            cv = self.volunteer_detail_canvas
            cv.update_idletasks()
            cv.configure(scrollregion=cv.bbox('all'))
        return result
    C.select_volunteer = select

    old_transform = C.transform_selected_volunteer
    @wraps(old_transform)
    def transform(self, *a, **kw):
        idx = self.selected_volunteer_index
        recruit = isinstance(idx, int) and 0 <= idx < len(self.volunteers) and has_recruit(self.volunteers[idx])
        if recruit:
            v = self.volunteers[idx]
            mark(v)  # The original transform copies this backstory before refreshing UI.
            tags = saved_tags(v)
            before = {id(m) for m in self.farm_members}
        result = old_transform(self, *a, **kw)
        if recruit:
            for member in self.farm_members:
                if id(member) not in before and legacy(member):
                    member.tags = list(dict.fromkeys(normalized(getattr(member, 'tags', [])) + tags))
                    mark(member)
        return result
    C.transform_selected_volunteer = transform
