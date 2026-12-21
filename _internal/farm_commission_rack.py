"""Magazine rack for the Visitor Center lobby."""
import farm_rack_effects as sin_bonus
import farm_commissions as commissions
import visitor_notices as notices
import magazine_stacks as stacks
import math
import tkinter as tk

BG = '#14282a'
GOLD = '#ffcd79'
CREAM = '#fff3d6'
GREEN = '#176c60'


def rack_layout(value, books):
    seen = set()
    slots = []
    for item in (value if isinstance(value, list) else [])[:10]:
        if isinstance(item, str) and item in books and item not in seen:
            slots.append(item)
            seen.add(item)
        else:
            slots.append(None)
    return slots + [None] * (10 - len(slots))


def place(slots, book, index):
    if book in slots:
        slots[slots.index(book)] = slots[index]
    slots[index] = book


from pathlib import Path

ARTICLES = Path(__file__).resolve().parent / 'data' / 'VisitorCenter' / 'Articles'


def read_article(book):
    try:
        content = (ARTICLES / (book + '.txt')).read_text(encoding='utf-8-sig')
    except (OSError, UnicodeError):
        return book.partition('-')[2], 'Article unavailable. Check ' + book + '.txt.'
    title, _, body = content.partition(chr(10))
    return title.strip(), body.strip()


class Rack(tk.Frame):
    def __init__(self, center, art, photo):
        super().__init__(center.body, bg=BG)
        self.pack(fill='both', expand=True)
        self.center, self.art, self.photo = center, art, photo
        self.books = {p.stem: p for p in sorted((art / 'Covers').glob('*.png')) if p.stem in commissions.state(center.g)['owned']}
        state = center.g.vc
        self.stacks = stacks.sync(state, self.books, commissions.MAGAZINES)
        self.slots = state['magazine_rack']
        self.reading = self.selected = self.press = self.ghost = None
        self.article_panel = None
        self.page = 0
        self.library_page = 0
        self.drawer = self.target_height = 0
        self.timer = None
        self.cache = {}
        self.regions = []
        self.bar = tk.Frame(self, bg=BG)
        self.bar.pack(side='bottom', fill='x')
        self.action = self.button('Magazine Library', self.toggle)
        self.update_notice()
        self.previous = self.button('Previous page', lambda: self.turn(-1))
        self.next = self.button('Next page', lambda: self.turn(1))
        self.previous.pack_forget()
        self.next.pack_forget()
        self.caption = tk.Label(self.bar, text='', bg=BG, fg=CREAM)
        self.caption.pack(side='left')
        self.cv = tk.Canvas(self, bg=BG, highlightthickness=0, takefocus=True)
        self.cv.pack(fill='both', expand=True)
        for event, handler in [('<Configure>', self.draw), ('<ButtonPress-1>', self.down),
                               ('<B1-Motion>', self.move), ('<ButtonRelease-1>', self.up),
                               ('<Escape>', self.escape)]:
            self.cv.bind(event, handler)
        self.bind('<Destroy>', self.cleanup)

    def update_notice(self):
        g = self.center.g
        sale = [key for key in commissions.MAGAZINES if commissions.for_sale(g, key)]
        unread = notices.update(g, 'magazines', sale, bool(self.target_height and not self.reading))
        notices.mark(self.action, unread and not self.reading)

    def button(self, text, fn):
        button = tk.Button(self.bar, text=text, command=fn, bg=GREEN, fg=CREAM, relief='flat', padx=12, pady=4)
        button.pack(side='left', padx=2)
        return button

    def cleanup(self, event):
        if event.widget == self and self.timer:
            self.after_cancel(self.timer)

    def picture(self, path, w, h):
        size = max(1, int(w)), max(1, int(h))
        hit = self.cache.get(path)
        if not hit or hit[0] != size:
            self.cache[path] = size, self.photo(path, *size)
        image = self.cache[path][1]
        self.visible_images.append(image)
        return image

    def draw(self, event=None):
        cv = self.cv
        w, h = cv.winfo_width(), cv.winfo_height()
        if min(w, h) < 3:
            return
        cv.delete('all')
        self.regions = []
        self.visible_images = []
        if self.reading:
            if self.pages[self.page] is None:
                return
            cv.create_image(w/2, h/2, image=self.picture(self.pages[self.page], w, h))
            return
        shelf_h = max(1, h - self.drawer)
        scene = self.picture(self.art / 'rack-empty.png', w, shelf_h)
        cx, cy = (w-scene.width())/2, (shelf_h-scene.height())/2
        cv.create_image(cx, cy, anchor='nw', image=scene)
        sx, sy = scene.width()/2048, scene.height()/1536
        self.transform = cx, cy, sx, sy
        for i, book in enumerate(self.slots):
            x = cx + (92 + 170*(i%5))*sx
            y = cy + ((1445 if i >= 5 else 1168)-252)*sy
            rw, rh = 168*sx, 252*sy
            self.regions.append(('slot', i, x, y, x+rw, y+rh))
            if book and book != self.ghost:
                count = len(self.stacks[i])
                if count > 1:
                    cv.create_rectangle(x+rw*.08, y-rh*.035, x+rw*.98, y+rh*.96, fill='#b9a791', outline=GOLD)
                cv.create_image(x+rw/2, y+rh, anchor='s', image=self.picture(self.books[book], rw, rh))
                if count > 1:
                    radius = max(7, min(13, rw*.15))
                    bx, by = x+rw-radius, y+radius
                    cv.create_oval(bx-radius, by-radius, bx+radius, by+radius, fill=GOLD, outline=BG)
                    cv.create_text(bx, by, text=str(count), fill=BG, font=('Arial', max(8, int(radius)), 'bold'))
            if self.ghost or self.selected:
                cv.create_rectangle(x, y, x+rw, y+rh, outline=GOLD, dash=(3, 4))
        if self.drawer:
            cv.create_rectangle(0, shelf_h, w, h, fill='#263c39', outline='')
            available = [b for b in self.books if b not in stacks.all_issues(self.stacks)]
            sale = [key for key in commissions.MAGAZINES if commissions.for_sale(self.center.g, key)]
            # Keep cover cards readable even as the catalog grows.
            entries = [('buy', k) for k in sale] + [('library', k) for k in available]
            per_page = max(1, (w-64)//120)
            pages = max(1, (len(entries)+per_page-1)//per_page)
            self.library_page = min(self.library_page, pages-1)
            chunk = entries[self.library_page*per_page:(self.library_page+1)*per_page]
            sale = [k for kind, k in chunk if kind == 'buy']
            available = [k for kind, k in chunk if kind == 'library']
            cell = min(140, max(1, w-64)/max(1,len(chunk)))
            if pages > 1:
                for kind, x, symbol, enabled in [('library_prev', w-64, '<', self.library_page > 0),
                                                   ('library_next', w-32, '>', self.library_page+1 < pages)]:
                    cv.create_rectangle(x+2, shelf_h+8, x+30, shelf_h+42, fill=GREEN if enabled else BG, outline=GOLD)
                    cv.create_text(x+16, shelf_h+25, text=symbol, fill=CREAM)
                    if enabled:
                        self.regions.append((kind, None, x, shelf_h, x+32, h))
                cv.create_text(w-32, shelf_h+58, text=f'{self.library_page+1}/{pages}', fill=CREAM)
            for j, key in enumerate(sale):
                x = j*cell
                self.regions.append(('buy', key, x, shelf_h, x+cell, h))
                cv.create_image(x+cell/2, shelf_h+2, anchor='n', image=self.picture(self.art/'Covers'/(key+'.png'), cell-4, 70))
                cv.create_text(x+cell/2, shelf_h+86, text='Buy '+commissions.magazine_title(key)+f' · {commissions.issue_price(self.center.g):,} cr', fill=GOLD, width=max(1,cell-6), font=('Arial', 9), justify='center')
            if not sale and not available:
                msg = 'All magazines are on the rack.' if self.books else 'No magazines available yet.'
                cv.create_text(w/2, shelf_h+20, text=msg, fill=CREAM)
            for j, book in enumerate(available):
                x = (len(sale)+j)*cell
                self.regions.append(('library', book, x, shelf_h, x+cell, h))
                if book != self.ghost:
                    cv.create_image(x+cell/2, shelf_h+4, anchor='n', image=self.picture(self.books[book], cell-4, 94))
                if self.selected == book:
                    cv.create_rectangle(x+1, shelf_h+1, x+cell-1, h-1, outline=GOLD, width=2)
        if self.ghost:
            cv.create_image(*self.pointer, image=self.picture(self.books[self.ghost], 72, 108))

    def region(self, x, y):
        for kind, key, l, t, r, b in reversed(self.regions):
            if l <= x < r and t <= y < b:
                return kind, key
        return None, None

    def toggle(self):
        if self.reading:
            self.close_article()
            self.reading = None
            self.previous.pack_forget()
            self.next.pack_forget()
            self.caption.config(text='')
            self.action.config(text='Close library' if self.target_height else 'Magazine Library')
            self.draw()
            return
        self.selected = None
        self.target_height = 0 if self.target_height else min(104, self.cv.winfo_height()//3)
        self.action.config(text='Close library' if self.target_height else 'Magazine Library')
        self.update_notice()
        if self.timer is None:
            self.animate()

    def animate(self):
        delta = self.target_height - self.drawer
        self.drawer += max(-18, min(18, delta))
        self.draw()
        self.timer = self.after(16, self.animate) if self.drawer != self.target_height else None

    def down(self, e):
        if self.reading:
            return
        self.cv.focus_set()
        kind, key = self.region(e.x, e.y)
        self.press = (kind, key, e.x, e.y)

    def move(self, e):
        if not self.press:
            return
        kind, key, x, y = self.press
        if not self.ghost and math.hypot(e.x-x, e.y-y) < 6:
            return
        self.ghost = key if kind == 'library' else self.slots[key] if kind == 'slot' else None
        if self.ghost:
            self.pointer = e.x, e.y
            self.draw()

    def up(self, e):
        if not self.press:
            return
        source, start, _, _ = self.press
        kind, key = self.region(e.x, e.y)
        moving = self.ghost
        self.press = self.ghost = None
        if moving:
            if kind == 'slot':
                if source == 'slot':
                    stacks.move_stack(self.stacks, start, key, commissions.MAGAZINES)
                    self.commit_stacks()
                else:
                    self.add_to_stack(moving, key)
            elif source == 'slot' and self.drawer and 0 <= e.x < self.cv.winfo_width() and self.cv.winfo_height()-self.drawer <= e.y < self.cv.winfo_height():
                self.stacks[start] = []
                self.commit_stacks()
            self.selected = None
        elif (source, start) == (kind, key):
            if kind in ('library_prev', 'library_next'):
                self.library_page += -1 if kind == 'library_prev' else 1
                self.selected = None
            elif kind == 'buy':
                if commissions.buy_issue(self.center.g, key):
                    self.books[key] = self.art/'Covers'/(key+'.png')
                    self.caption.config(text='')
                elif self.center.g.credits < commissions.issue_price(self.center.g):
                    self.caption.config(text=f'Need {commissions.issue_price(self.center.g):,} credits to buy an issue.')
            elif kind == 'library':
                self.selected = None if key == self.selected else key
            elif kind == 'slot':
                if self.selected:
                    self.add_to_stack(self.selected, key)
                    self.selected = None
                elif self.slots[key]:
                    self.open_stack(key)
            elif e.y < self.cv.winfo_height()-self.drawer:
                self.lobby_click(e)
                if not self.winfo_exists():
                    return
        self.draw()

    def escape(self, event):
        if self.reading:
            self.toggle()
        else:
            self.selected = self.press = self.ghost = None
            self.draw()

    def commit_stacks(self):
        self.slots = stacks.commit(self.center.g.vc, self.stacks)
        self.draw()

    def add_to_stack(self, book, index):
        if stacks.add_issue(self.stacks, book, index, commissions.MAGAZINES):
            self.caption.config(text='Only the front cover in each slot grants bonuses.')
            self.commit_stacks()
        else:
            self.caption.config(text='Choose an empty slot or the matching publication.')

    def open_stack(self, index):
        if not self.stacks[index]:
            return
        if len(self.stacks[index]) == 1:
            self.open_book(self.stacks[index][0])
            return
        win = tk.Toplevel(self)
        win.title('Magazine issues')
        win.configure(bg=BG)
        win.transient(self.winfo_toplevel())
        win.geometry('640x440')
        win.minsize(360, 260)
        win.grab_set()
        tk.Label(win, text='Choose an issue to read', bg=BG, fg=GOLD,
                 font=('Arial', 16, 'bold')).pack(pady=(12, 4))
        tk.Label(win, text='Only the front issue is active. Separate issues into different slots to combine bonuses.',
                 bg=BG, fg=CREAM, wraplength=340).pack(padx=8, pady=(0, 8))
        wrap = tk.Frame(win, bg=BG)
        wrap.pack(fill='both', expand=True, padx=10)
        canvas = tk.Canvas(wrap, bg=BG, highlightthickness=0)
        scroll = tk.Scrollbar(wrap, orient='vertical', command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        canvas.pack(side='left', fill='both', expand=True)
        rows = tk.Frame(canvas, bg=BG)
        item = canvas.create_window((0, 0), window=rows, anchor='nw')
        rows.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>', lambda e: canvas.itemconfigure(item, width=e.width))
        def close():
            win.destroy()
        def read(book):
            close()
            if self.winfo_exists():
                self.open_book(book)
        def promote(book):
            stacks.front(self.stacks, index, book)
            self.commit_stacks()
            refresh()
        def separate(book):
            if [] not in self.stacks:
                self.caption.config(text='Free a slot first.')
                return
            destination=self.stacks.index([])
            self.stacks[index].remove(book)
            self.stacks[destination]=[book]
            self.commit_stacks()
            refresh()
        def remove(book):
            stacks.remove(self.stacks, index, book)
            self.commit_stacks()
            if self.stacks[index]:
                refresh()
            else:
                close()
        def refresh():
            for child in rows.winfo_children():
                child.destroy()
            for n, book in enumerate(self.stacks[index]):
                row = tk.Frame(rows, bg='#263c39', padx=8, pady=6)
                row.pack(fill='x', pady=3)
                cover = tk.Label(row, bg='#263c39')
                cover.image = self.photo(self.books[book], 52, 78)
                cover.config(image=cover.image)
                cover.pack(side='left', padx=(0, 8))
                details = tk.Frame(row, bg='#263c39')
                details.pack(side='left', fill='both', expand=True)
                tk.Label(details, text=commissions.magazine_title(book), bg='#263c39', fg=CREAM,
                         font=('Arial', 12, 'bold'), anchor='w').pack(fill='x')
                tk.Label(details, text='FRONT - bonuses active' if n == 0 else 'Behind front - bonuses inactive',
                         bg='#263c39', fg=GOLD if n == 0 else CREAM, anchor='w').pack(fill='x')
                actions = tk.Frame(details, bg='#263c39')
                actions.pack(fill='x')
                for title, action, enabled in [('Read', read, True), ('Move to Front', promote, n != 0),
                                               ('Separate',separate,len(self.stacks[index])>1 and [] in self.stacks), ('Return to Library', remove, True)]:
                    tk.Button(actions, text=title, command=lambda fn=action, k=book: fn(k),
                              state='normal' if enabled else 'disabled', bg=GREEN, fg=CREAM,
                              relief='flat', wraplength=110).pack(side='left', padx=(0, 4), pady=3)
        tk.Button(win, text='Back to rack', command=close, bg=GREEN, fg=CREAM,
                  relief='flat').pack(pady=8)
        win.protocol('WM_DELETE_WINDOW', close)
        win.bind('<Escape>', lambda e: close())
        refresh()

    def open_book(self, book):
        self.reading = book
        self.update_notice()
        self.pages = [self.books[book], *sorted((self.art/'Pages'/book).glob('*.png'))]
        if (book in commissions.MAGAZINES and not commissions.MAGAZINES[book].get('cover_only_test')) or (ARTICLES / (book + '.txt')).is_file():
            self.pages.insert(1, None)
        self.action.config(text='Back to rack')
        if len(self.pages) > 1:
            for button in (self.previous, self.next):
                button.pack(side='left', padx=2)
        self.page = 0
        self.turn(0)

    def turn(self, step):
        self.page = max(0, min(self.page + step, len(self.pages)-1))
        self.caption.config(text=commissions.magazine_title(self.reading))
        self.previous.config(state='normal' if self.page else 'disabled')
        self.next.config(state='normal' if self.page+1 < len(self.pages) else 'disabled')
        article = self.pages[self.page] is None
        self.next.config(text='Read article' if self.page + 1 < len(self.pages) and self.pages[self.page+1] is None else 'Next page')
        if article:
            self.show_article()
        else:
            self.close_article()
        self.draw()

    def close_article(self):
        if self.article_panel is not None:
            self.article_panel.destroy()
            self.article_panel = None

    def show_article(self):
        if self.article_panel is not None:
            return
        panel = self.article_panel = tk.Frame(self.cv, bg=BG)
        panel.place(relwidth=1, relheight=1)
        scroll = tk.Scrollbar(panel)
        scroll.pack(side='right', fill='y')
        text = tk.Text(panel, wrap='word', bg='#201a1b', fg=CREAM,
                       padx=24, pady=16, borderwidth=0, font=('Georgia', 14),
                       yscrollcommand=scroll.set, spacing2=3)
        text.pack(fill='both', expand=True)
        scroll.config(command=text.yview)
        text.tag_configure('title', font=('Georgia', 23, 'bold'), foreground=GOLD, spacing3=12)
        text.tag_configure('heading', font=('Arial', 14, 'bold'), foreground=GOLD, spacing1=16)
        title, body = read_article(self.reading)
        text.insert('end', title + chr(10), 'title')
        text.insert('end', body + chr(10))
        text.insert('end', 'Rack bonuses' + chr(10), 'heading')
        status = ('Front issue - bonuses active' if self.reading in self.slots else
                  'In stack - bonuses inactive' if self.reading in stacks.all_issues(self.stacks) else 'Off rack')
        text.insert('end', status + chr(10))
        bonuses = sin_bonus.descriptions(self.reading)
        for bonus in bonuses:
            text.insert('end', '•  ' + bonus + chr(10))
        text.config(state='disabled')
        text.bind('<Escape>', self.escape)
        text.focus_set()

    def lobby_click(self, event):
        ox, oy, sx, sy = self.transform
        x = (event.x-ox)/sx * 1448/2048
        y = (event.y-oy)/sy * 1086/1536
        if 744<x<923 and 681<y<824:
            self.center.toggle()
        elif 1030<x<1230 and 837<y<937:
            self.center.page('Tickets')
        elif 30<x<592 and 300<y<676:
            self.center.page('Attractions')
        elif 605<x<1375 and 285<y<676:
            self.center.page('Results')
