"""Farmhand-operated Fabricator orders, with reserved inputs and saved progress.

Special job, like Harvesting: deliberately kept out of the ordinary resource-
conversion job table. One operator runs one machine at its normal recipe speed.
"""
from collections import Counter
import copy
import math
import time
import tkinter as tk
from tkinter import messagebox, ttk

from fabricator import RECIPES, RESOURCE_ITEMS

JOB = "Fabricator Operator"
RESEARCH_COST = 1000
MAX_QUANTITY = 999
MAX_ORDERS = 50
MAX_STEPS = 10000
BASIC_ICON = "Jobs/job_fabricator_operator_basic.png"
BIMBOSIAN_ICON = "Jobs/job_fabricator_operator_bimbosian.png"
JOURNAL_TEXT = (
    "A Fabricator Operator manages the machine's crafting queue. Research this "
    "job after unlocking the Basic Fabricator, then assign it from a Farmhand's "
    "Job dropdown. One operator is enough; additional operators do not increase "
    "crafting speed. Farmhands retain their normal resource production.\n\n"
    "Open Recipe Queue in the Fabricator tab. Choose any unlocked recipe and "
    "quantity to stockpile components or make finished products. Existing "
    "components are used first. Missing craftable components are automatically "
    "made in order: for example, serum can require parts, an Empty Injector, "
    "and finally the serum itself. Raw ingredients must already be available.\n\n"
    "Adding an order reserves its ingredients immediately, removing them from "
    "the available inventory so sales and other jobs cannot spend them. The "
    "preview lists those ingredients, all crafting steps, and total power. "
    "Finished products enter storage automatically. Orders run in listed order.\n\n"
    "Each crafting step uses one of the Basic Fabricator's five daily uses. "
    "After the Bimbosian upgrade, each step instead spends its normal stored "
    "charge cost. The queue waits and resumes when power is available. Pausing "
    "the queue or removing its operator lets the current step finish, then "
    "holds further steps. Cancellation returns unused reserved materials and "
    "completed intermediate parts; the current step finishes into storage. "
    "Power already spent is not refunded. Orders and reservations survive saves."
)


def fresh_state():
    return {"version": 1, "orders": [], "next_id": 1, "active": None, "paused": False}


def build_plan(name, quantity, owned, unlocked):
    """Pure dependency expansion. Never mutate inventory or reuse target stock."""
    if isinstance(quantity, bool) or not isinstance(quantity, int) or not 1 <= quantity <= MAX_QUANTITY:
        raise ValueError(f"Choose a whole quantity from 1 to {MAX_QUANTITY}.")
    if name not in RECIPES or not unlocked(name):
        raise ValueError("Choose an unlocked recipe.")
    available = Counter()
    reserved = Counter()
    missing = Counter()
    steps = []

    def available_count(item):
        if item not in available:
            value = float(owned(item))
            available[item] = max(0, int(value)) if math.isfinite(value) else 0
        return available[item]

    def craft(recipe, final=False, ancestors=()):
        if recipe in ancestors:
            raise ValueError("This recipe has a circular dependency.")
        if not unlocked(recipe):
            raise ValueError(f"Research the recipe for {recipe} first.")
        for item, amount in RECIPES[recipe][0].items():
            taken = min(amount, available_count(item))
            available[item] -= taken
            reserved[item] += taken
            shortage = amount - taken
            if shortage and item in RECIPES:
                for _ in range(shortage):
                    craft(item, ancestors=(*ancestors, recipe))
            elif shortage:
                missing[item] += shortage
        steps.append({"name": recipe, "final": final})
        if len(steps) > MAX_STEPS:
            raise ValueError("This order contains too many crafting steps.")

    for _ in range(quantity):
        craft(name, final=True)
    if missing:
        raise ValueError("Missing ingredients: " + ", ".join(f"{n} ×{q}" for n, q in missing.items()))
    return {
        "recipe": name, "quantity": quantity, "completed": 0, "cursor": 0,
        "steps": steps, "pool": {n: q for n, q in reserved.items() if q},
        "charge": sum(RECIPES[s["name"]][1] for s in steps),
    }


def restore_state(raw):
    """Restore the separate order ledger; legacy saves simply have no queue."""
    state = fresh_state()
    if not isinstance(raw, dict) or raw.get("version") != 1:
        return state
    orders = raw.get("orders", [])
    if not isinstance(orders, list):
        return state
    ids = set()
    valid_items = set(RECIPES) | set(RESOURCE_ITEMS)
    total_steps = 0
    for order in orders[:MAX_ORDERS]:
        if not isinstance(order, dict):
            continue
        try:
            oid, qty, done, cursor = (order[k] for k in ("id", "quantity", "completed", "cursor"))
            steps, pool = order["steps"], order["pool"]
            if any(type(x) is not int for x in (oid, qty, done, cursor)):
                continue
            if oid < 1 or oid in ids or not 1 <= qty <= MAX_QUANTITY or not 0 <= done <= qty:
                continue
            if order.get("recipe") not in RECIPES or not isinstance(steps, list) or not steps:
                continue
            if not 0 <= cursor <= len(steps) or total_steps + len(steps) > MAX_STEPS:
                continue
            if any(not isinstance(s, dict) or s.get("name") not in RECIPES
                   or type(s.get("final")) is not bool for s in steps):
                continue
            if sum(s["final"] for s in steps) != qty:
                continue
            if any(s["final"] and s["name"] != order["recipe"] for s in steps):
                continue
            if not isinstance(pool, dict) or any(n not in valid_items or type(q) is not int
                                                or q < 0 for n, q in pool.items()):
                continue
            clean = {k: copy.deepcopy(order[k]) for k in
                     ("id", "recipe", "quantity", "completed", "cursor", "steps", "pool")}
            clean["charge"] = sum(RECIPES[s["name"]][1] for s in steps)
            state["orders"].append(clean)
            total_steps += len(steps)
            ids.add(oid)
        except (KeyError, TypeError, ValueError):
            continue
    state["next_id"] = max(ids, default=0) + 1
    if type(raw.get("next_id")) is int:
        state["next_id"] = max(state["next_id"], raw["next_id"])
    state["paused"] = raw.get("paused") is True
    active = raw.get("active")
    if (isinstance(active, dict) and type(active.get("order_id")) is int
            and active.get("name") in RECIPES and type(active.get("final")) is bool):
        state["active"] = {k: active[k] for k in ("order_id", "name", "final")}
    return state


class Operator:
    def fab_operator_ready(self):
        return self.fabricator["unlocked"] and JOB in self.researched_jobs

    def fab_operator_count(self):
        return sum(m.job == JOB for m in getattr(self, "farm_members", []))

    def fab_operator_icon(self):
        return BIMBOSIAN_ICON if self.fabricator["upgraded"] else BASIC_ICON

    def fab_operator_research(self):
        if not self.fabricator["unlocked"] or JOB in self.researched_jobs:
            return False
        cost = self.test_price(RESEARCH_COST)
        if self.credits < cost:
            return False
        self.credits -= cost
        self.researched_jobs.add(JOB)
        self.refresh_farm_members()
        self.update_ui()
        return True

    def fab_queue_plan(self, recipe, quantity):
        return build_plan(recipe, quantity, self.fab_owned, self.fab_recipe_unlocked)

    def fab_queue_add(self, recipe, quantity):
        if not self.fab_operator_ready() or not self.fab_operator_count():
            raise ValueError("Research Fabricator Operator and assign a Farmhand to that job first.")
        state = self.fabricator_operator
        if len(state["orders"]) >= MAX_ORDERS:
            raise ValueError(f"The queue is full ({MAX_ORDERS} orders).")
        plan = self.fab_queue_plan(recipe, quantity)
        if sum(len(o["steps"]) for o in state["orders"]) + len(plan["steps"]) > MAX_STEPS:
            raise ValueError("The queue is full. Finish or cancel an order before adding more.")
        # Escrow is removed from spendable inventory once, and never again on load.
        for item, amount in plan["pool"].items():
            if item in RESOURCE_ITEMS:
                self.resources[RESOURCE_ITEMS[item]] -= amount
            else:
                self.fabricator["inventory"][item] -= amount
        plan["id"] = state["next_id"]
        state["next_id"] += 1
        state["orders"].append(plan)
        self.update_ui()
        return plan["id"]

    def fab_queue_refund(self, order):
        for item, amount in order["pool"].items():
            if item in RESOURCE_ITEMS:
                key = RESOURCE_ITEMS[item]
                self.resources[key] = self.resources.get(key, 0) + amount
            else:
                inv = self.fabricator["inventory"]
                inv[item] = inv.get(item, 0) + amount
        order["pool"].clear()

    def fab_queue_cancel(self, order_id):
        orders = self.fabricator_operator["orders"]
        order = next((o for o in orders if o["id"] == order_id), None)
        if order is None:
            return False
        self.fab_queue_refund(order)
        orders.remove(order)
        # An orphan active step is still real work: it finishes into general stock.
        self.update_ui()
        return True

    def fab_queue_start_next(self):
        state, f = self.fabricator_operator, self.fabricator
        if (not self.fab_operator_ready() or not self.fab_operator_count()
                or state["paused"] or f["job"] or f.get("pending") or state["active"]):
            return False
        while state["orders"] and state["orders"][0]["cursor"] == len(state["orders"][0]["steps"]):
            self.fab_queue_refund(state["orders"].pop(0))
        if not state["orders"]:
            return False
        order = state["orders"][0]
        step = order["steps"][order["cursor"]]
        name = step["name"]
        requirements, cost, _ = RECIPES[name]
        if (not self.fab_recipe_unlocked(name) or not self.fab_has_power(cost)
                or any(order["pool"].get(n, 0) < q for n, q in requirements.items())):
            return False
        for item, amount in requirements.items():
            order["pool"][item] -= amount
        if f["upgraded"]:
            f["charge"] -= cost
        else:
            f["uses_remaining"] -= 1
        f["slots"] = (list(requirements) + ["Empty"] * 3)[:3]
        f["job"] = {"name": name, "elapsed": 0., "inputs": list(f["slots"])}
        f["last"] = None
        state["active"] = {"order_id": order["id"], "name": name, "final": step["final"]}
        order["cursor"] += 1
        return True

    def fab_queue_status(self):
        state, f = self.fabricator_operator, self.fabricator
        if not self.fab_operator_ready():
            return "Research Fabricator Operator in Jobs."
        if not self.fab_operator_count():
            return "Waiting for an assigned Fabricator Operator."
        if state["paused"]:
            return "Queue paused — the current step may finish."
        if state["active"] and f["job"]:
            return "Crafting " + f["job"]["name"]
        if not state["orders"]:
            return "Queue empty — choose recipes to stockpile or assemble."
        if f.get("pending"):
            return "Collecting finished item."
        if f["job"]:
            return "Waiting for the current manual craft."
        order = state["orders"][0]
        if order["cursor"] < len(order["steps"]):
            name = order["steps"][order["cursor"]]["name"]
            if not self.fab_recipe_unlocked(name):
                return f"Waiting for {name} research."
            if not self.fab_has_power(RECIPES[name][1]):
                return (f"Waiting for {RECIPES[name][1]} Charge — resumes automatically."
                        if f["upgraded"] else "Waiting for tomorrow's daily uses — resumes automatically.")
            if any(order["pool"].get(n, 0) < q for n, q in RECIPES[name][0].items()):
                return "Order has missing reserved materials; cancel to return its remaining stock."
        return "Ready to craft."

    def fab_operator_build(self):
        row = tk.Frame(self.fab_page, bg=self.colors["panel"])
        row.pack(fill="x", padx=5, pady=3, after=self.fab_status)
        self.fab_queue_button = ttk.Button(row, text="Recipe Queue", command=self.fab_queue_open)
        self.fab_queue_button.pack(side="left")
        self.fab_queue_summary = tk.Label(row, bg=self.colors["panel"], fg=self.colors["text"],
                                          anchor="w", wraplength=340)
        self.fab_queue_summary.pack(side="left", fill="x", expand=True, padx=6)

    def fab_operator_build_card(self):
        card = tk.Frame(self.jobs_content, bg=self.colors["cream"], padx=6, pady=6)
        self.fab_operator_card = card
        self.fab_operator_images = {
            path: self.load_photo(path, target_size=96) for path in (BASIC_ICON, BIMBOSIAN_ICON)
        }
        self.fab_operator_card_icon = tk.Label(card, bg=self.colors["cream"])
        self.fab_operator_card_icon.pack(side="left", padx=(0, 6))
        info = tk.Frame(card, bg=self.colors["cream"])
        info.pack(side="left", fill="both", expand=True)
        self.fab_operator_card_text = tk.Label(info, bg=self.colors["cream"], fg=self.colors["dark_text"],
                                               justify="left", anchor="w", wraplength=205,
                                               font=("Arial", 9, "bold"))
        self.fab_operator_card_text.pack(fill="x")
        self.fab_operator_card_button = tk.Button(info, command=self.fab_operator_research,
            bg=self.colors["accent"], fg="white", font=("Arial", 9, "bold"), wraplength=200, pady=4)
        self.fab_operator_card_button.pack(fill="x", pady=(4, 0))
        self.fab_operator_refresh()

    def fab_queue_open(self):
        old = getattr(self, "fab_queue_window", None)
        if old is not None and old.winfo_exists():
            old.lift()
            return
        w = self.fab_queue_window = tk.Toplevel(self.root)
        w.title("Fabricator Recipe Queue")
        w.transient(self.root)
        w.geometry(f"{min(850, w.winfo_screenwidth()-60)}x{min(670, w.winfo_screenheight()-80)}")
        w.minsize(580, 450)
        self.fab_queue_cache = None
        self.fab_queue_preview_key = None
        ttk.Label(w, text="Queue components in bulk, or choose a final recipe to make its missing parts first.",
                  wraplength=730).pack(fill="x", padx=12, pady=(12, 6))
        form = ttk.Frame(w)
        form.pack(fill="x", padx=12)
        self.fab_order_search = tk.StringVar()
        ttk.Label(form, text="Search").grid(row=0, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.fab_order_search).grid(row=0, column=1, sticky="ew", padx=5)
        ttk.Button(form, text="Clear", command=lambda: self.fab_order_search.set("")).grid(row=0, column=2)
        self.fab_order_recipe = tk.StringVar(value=self.fabricator.get("recipe", "Glass Tube"))
        self.fab_order_quantity = tk.StringVar(value="1")
        ttk.Label(form, text="Recipe").grid(row=1, column=0, sticky="w", pady=5)
        self.fab_order_menu = ttk.Combobox(form, textvariable=self.fab_order_recipe, state="readonly")
        self.fab_order_menu.grid(row=1, column=1, sticky="ew", padx=5)
        ttk.Spinbox(form, from_=1, to=MAX_QUANTITY, textvariable=self.fab_order_quantity, width=6).grid(row=1, column=2)
        form.columnconfigure(1, weight=1)
        self.fab_order_preview = tk.Text(w, height=6, wrap="word", state="disabled", font=("Arial", 10))
        self.fab_order_preview.pack(fill="x", padx=12, pady=6)
        self.fab_order_add = ttk.Button(w, text="Reserve ingredients and add order", command=self.fab_queue_add_from_ui)
        self.fab_order_add.pack(fill="x", padx=12)
        self.fab_queue_status_label = ttk.Label(w, wraplength=740)
        self.fab_queue_status_label.pack(fill="x", padx=12, pady=8)
        holder = ttk.Frame(w)
        holder.pack(fill="both", expand=True, padx=12)
        self.fab_queue_tree = ttk.Treeview(holder, columns=("recipe", "done", "steps"), show="headings", height=6)
        for col, title, width in (("recipe", "Ordered recipe", 300), ("done", "Finished / ordered", 135),
                                  ("steps", "Steps started / total", 140)):
            self.fab_queue_tree.heading(col, text=title)
            self.fab_queue_tree.column(col, width=width, minwidth=90)
        self.fab_queue_tree.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(holder, orient="vertical", command=self.fab_queue_tree.yview)
        scroll.pack(side="right", fill="y")
        self.fab_queue_tree.configure(yscrollcommand=scroll.set)
        footer = ttk.Frame(w)
        footer.pack(fill="x", padx=12, pady=10)
        self.fab_queue_pause = ttk.Button(footer, command=self.fab_queue_toggle_pause)
        self.fab_queue_pause.pack(side="left")
        ttk.Button(footer, text="Cancel selected order", command=self.fab_queue_cancel_selected).pack(side="left", padx=6)
        ttk.Button(footer, text="Close", command=w.destroy).pack(side="right")
        ttk.Label(w, text="Reserved stock is held aside. Cancellation returns unused inputs and finished parts.\n"
                  "A step already crafting will finish into storage; its power is not refunded.",
                  wraplength=740).pack(fill="x", padx=12, pady=(0, 10))
        for var in (self.fab_order_search, self.fab_order_recipe, self.fab_order_quantity):
            var.trace_add("write", lambda *_: self.fab_queue_refresh_window(force=True))
        self.fab_queue_refresh_window(force=True)

    def fab_queue_add_from_ui(self):
        try:
            self.fab_queue_add(self.fab_order_recipe.get(), int(self.fab_order_quantity.get()))
        except (ValueError, OverflowError) as error:
            messagebox.showwarning("Cannot Queue Recipe", str(error), parent=self.fab_queue_window)
        self.fab_queue_refresh_window(force=True)

    def fab_queue_cancel_selected(self):
        for selected in self.fab_queue_tree.selection():
            self.fab_queue_cancel(int(selected))
        self.fab_queue_refresh_window(force=True)

    def fab_queue_toggle_pause(self):
        state = self.fabricator_operator
        state["paused"] = not state["paused"]
        self.fab_operator_refresh()

    def fab_queue_refresh_window(self, force=False):
        w = getattr(self, "fab_queue_window", None)
        if w is None or not w.winfo_exists() or not hasattr(self, "fab_queue_tree"):
            return
        if getattr(self, "_fab_queue_rendering", False):
            return
        self._fab_queue_rendering = True
        try:
            terms = self.fab_order_search.get().casefold().split()
            choices = [n for n in RECIPES if self.fab_recipe_unlocked(n)
                       and all(t in (n + " " + " ".join(RECIPES[n][0])).casefold() for t in terms)]
            self.fab_order_menu.configure(values=choices)
            if self.fab_order_recipe.get() not in choices:
                self.fab_order_recipe.set(choices[0] if choices else "")
            state = self.fabricator_operator
            self.fab_queue_status_label.configure(text=self.fab_queue_status())
            self.fab_queue_pause.configure(text="Resume queue" if state["paused"] else "Pause queue")
            rows = tuple((o["id"], o["recipe"], o["completed"], o["quantity"], o["cursor"], len(o["steps"]))
                         for o in state["orders"])
            if rows != self.fab_queue_cache:
                selected = self.fab_queue_tree.selection()
                self.fab_queue_tree.delete(*self.fab_queue_tree.get_children())
                for oid, recipe, done, qty, cursor, total in rows:
                    self.fab_queue_tree.insert("", "end", iid=str(oid), values=(recipe, f"{done} / {qty}", f"{cursor} / {total}"))
                self.fab_queue_tree.selection_set([s for s in selected if self.fab_queue_tree.exists(s)])
                self.fab_queue_cache = rows
            now = time.monotonic()
            if not force and now < getattr(self, "fab_queue_next_preview", 0):
                return
            self.fab_queue_next_preview = now + 1
            ready = self.fab_operator_ready() and self.fab_operator_count() > 0
            try:
                plan = self.fab_queue_plan(self.fab_order_recipe.get(), int(self.fab_order_quantity.get()))
                counts = Counter(s["name"] for s in plan["steps"])
                power = f"{plan['charge']:,} Charge" if self.fabricator["upgraded"] else f"{len(plan['steps']):,} daily uses"
                summary = ", ".join(f"{n} ×{q}" for n, q in plan["pool"].items()) or "None (inorganic parts use power)."
                text = f"Reserve from storage: {summary}\nWill craft: " + ", ".join(f"{n} ×{q}" for n, q in counts.items())
                text += f"\nPower: {power}. Missing components are made before each finished item."
                if not ready:
                    text += "\nResearch the job and assign a Fabricator Operator to add orders."
            except (ValueError, OverflowError) as error:
                text = str(error)
                ready = False
            self.fab_order_add.configure(state="normal" if ready else "disabled")
            if text != self.fab_queue_preview_key:
                self.fab_order_preview.configure(state="normal")
                self.fab_order_preview.delete("1.0", "end")
                self.fab_order_preview.insert("1.0", text)
                self.fab_order_preview.configure(state="disabled")
                self.fab_queue_preview_key = text
        finally:
            self._fab_queue_rendering = False

    def fab_operator_refresh(self):
        ready = self.fab_operator_ready()
        count = self.fab_operator_count()
        if hasattr(self, "fab_operator_card"):
            if self.fabricator["unlocked"]:
                if not self.fab_operator_card.winfo_manager():
                    self.fab_operator_card.pack(fill="x", padx=10, pady=5)
            else:
                self.fab_operator_card.pack_forget()
        if hasattr(self, "fab_operator_card_button"):
            cost = self.test_price(RESEARCH_COST)
            self.fab_operator_card_icon.configure(image=self.fab_operator_images[self.fab_operator_icon()])
            self.fab_operator_card_text.configure(text=f"{JOB}\nQueues recipes, makes missing parts, and collects output.\nAssigned: {count}")
            self.fab_operator_card_button.configure(
                text=("RESEARCHED — assign on Farmhand card" if ready else
                      (f"Research — {cost:,} Credits" if self.fabricator["unlocked"] else "Requires Basic Fabricator")),
                state="normal" if self.fabricator["unlocked"] and not ready and self.credits >= cost else "disabled")
        if hasattr(self, "fab_queue_button"):
            self.fab_queue_button.configure(state="normal" if ready or self.fabricator_operator["orders"] else "disabled")
            self.fab_queue_summary.configure(text=f"{len(self.fabricator_operator['orders'])} orders | " + self.fab_queue_status())
        if self.fabricator_operator["orders"] and hasattr(self, "fab_action"):
            self.fab_action.configure(text="Recipe queue owns the machine — manage orders in Recipe Queue", state="disabled")
        self.fab_queue_refresh_window()


def install(cls):
    for name, method in Operator.__dict__.items():
        if name.startswith("fab_"):
            setattr(cls, name, method)
    old_init = cls.__init__
    def init(self, *args, **kwargs):
        self.fabricator_operator = fresh_state()
        old_init(self, *args, **kwargs)
    cls.__init__ = init

    old_build = cls.fab_build
    def build(self):
        old_build(self)
        self.fab_operator_build()
    cls.fab_build = build

    old_right = cls.build_right_panel
    def right(self):
        old_right(self)
        self.fab_operator_build_card()
    cls.build_right_panel = right

    old_start = cls.fab_start
    def start(self, name):
        if self.fabricator_operator["orders"] or self.fabricator_operator["active"]:
            return False
        return old_start(self, name)
    cls.fab_start = start

    old_collect = cls.fab_collect
    def collect(self):
        state, f = self.fabricator_operator, self.fabricator
        active = state["active"]
        if not active or not f.get("pending"):
            return old_collect(self)
        order = next((o for o in state["orders"] if o["id"] == active["order_id"]), None)
        state["active"] = None
        if order is not None and not active["final"]:
            name = f["pending"]
            order["pool"][name] = order["pool"].get(name, 0) + 1
            f["pending"] = f["last"] = None
            result = True
        else:
            if order is not None:
                order["completed"] += 1
            result = old_collect(self)
        if order is not None and order["cursor"] == len(order["steps"]):
            self.fab_queue_refund(order)
            state["orders"].remove(order)
        self.update_ui()
        return result
    cls.fab_collect = collect

    old_tick = cls.fab_tick
    def tick(self, dt):
        self.fab_queue_start_next()
        old_tick(self, dt)
        state = self.fabricator_operator
        if (self.fab_operator_ready() and self.fab_operator_count()
                and (state["orders"] or state["active"]) and self.fabricator.get("pending")):
            self.fab_collect()
        self.fab_queue_start_next()
    cls.fab_tick = tick

    old_refresh = cls.fab_refresh
    def refresh(self):
        old_refresh(self)
        self.fab_operator_refresh()
    cls.fab_refresh = refresh

    old_save = cls.build_save_data
    def save(self):
        data = old_save(self)
        data["fabricator_operator"] = copy.deepcopy(self.fabricator_operator)
        return data
    cls.build_save_data = save

    old_load = cls.apply_loaded_save_data
    def load(self, data):
        self.fabricator_operator = restore_state(data.get("fabricator_operator"))
        old_load(self, data)
        active = self.fabricator_operator["active"]
        job = self.fabricator.get("job")
        if active and active["name"] != (job["name"] if job else self.fabricator.get("pending")):
            # Reject stale ownership while retaining held stock for cancellation.
            self.fabricator_operator["active"] = None
            self.fabricator_operator["paused"] = True
        self.fab_operator_refresh()
    cls.apply_loaded_save_data = load

    old_entries = cls.load_journal_entries
    def entries(self, filename):
        data = old_entries(self, filename)
        if filename == "research.txt":
            data[JOB] = JOURNAL_TEXT
        return data
    cls.load_journal_entries = entries

    old_image = cls.get_journal_image
    def journal_image(self, category, name):
        if category == "Research" and name == JOB:
            return self.fab_operator_icon()
        return old_image(self, category, name)
    cls.get_journal_image = journal_image
