"""Isolated crop lifecycle rules for Trans-Farm."""
LIMITS = {
    "Strawberry": 5, "Tomato": 5, "Cucumber": 4, "Cocoa": 8,
    "Pumpkin": 3, "Hay Grass": 6, "Lettuce": 3, "Cloudberry": 5,
    "Dragon Pepper": 5, "Bimberry": 5, "Succuberry": 5, "Vegetable Lamb": 3,
}
STAGES = ("Sprout", "Seedling", "Young growth", "Established", "Developing",
          "Maturing", "Nearly ripe", "Harvest ready", "Withered")
REPLANT_DELAY = 3.0

def limit(crop):
    return LIMITS.get(crop, 1)

def count(plot):
    try:
        return max(0, min(limit(plot.get("crop")), int(plot.get("harvests", 0))))
    except (TypeError, ValueError):
        return 0

def extra(plot):
    try:
        spent = max(0., min(REPLANT_DELAY, float(plot.get("spent_elapsed", 0))))
    except (TypeError, ValueError):
        spent = 0.
    n = count(plot)
    return {"harvests": n, "withered": bool(plot.get("crop") and (plot.get("withered") or n >= limit(plot.get("crop")))), "spent_elapsed": spent}

def restore(plot, saved):
    if plot.get("crop"):
        plot.update(extra(dict(saved, crop=plot["crop"])))
        if plot["withered"]:
            plot["ready"] = False
    return plot

def stage(game, plot):
    crop = plot.get("crop")
    if crop not in game.crop_definitions:
        return 0
    if plot.get("withered"):
        return 9
    duration = float(game.crop_definitions[crop]["duration"])
    if plot.get("ready") or plot.get("elapsed", 0) >= duration:
        return 8
    return 1 + min(6, max(0, int(plot.get("elapsed", 0) / duration * 7)))

def progress(plot, duration):
    if plot.get("ready") or plot.get("withered"):
        return 100.
    start = duration / 2 if count(plot) else 0.
    return max(0., min(100., (plot.get("elapsed", 0) - start) / (duration - start) * 100))

def summary(plot):
    return f"Harvests: {count(plot)}/{limit(plot.get('crop'))}"

def after_harvest(game, plot):
    n = count(plot) + 1
    plot.update(harvests=n, ready=False)
    duration = float(game.crop_definitions[plot["crop"]]["duration"])
    if n >= limit(plot["crop"]):
        plot.update(withered=True, spent_elapsed=0., elapsed=duration)
    else:
        plot.update(withered=False, elapsed=duration / 2)

def clear(game, index, automatic=False):
    plot = game.crop_plots[index]
    crop = plot.get("crop")
    replant = bool(plot.get("auto_replant"))
    if automatic:
        if not (replant and game.has_harvester() and game.crop_seed_inventory.get(crop,0)>0):
            return False
        game.crop_seed_inventory[crop] -= 1
    game.crop_plots[index] = {"crop": crop if automatic else None, "elapsed": 0.,
                              "ready": False, "auto_replant": replant,
                              "harvests": 0, "withered": False, "spent_elapsed": 0.}
    game._crop_plot_rendered[index] = None
    return True

def advance_spent(game, index, delta):
    plot=game.crop_plots[index]
    plot["spent_elapsed"] = min(REPLANT_DELAY, plot.get("spent_elapsed",0.)+delta)
    return plot["spent_elapsed"] >= REPLANT_DELAY and clear(game,index,True)

def cheat(game, action, all_plots=False):
    indices = range(game.crop_plots_owned) if all_plots else [game.selected_crop_plot_index]
    for index in indices:
        if not 0 <= index < game.crop_plots_owned:
            continue
        p=game.crop_plots[index]
        if p.get("crop") not in game.crop_definitions:
            continue
        duration=float(game.crop_definitions[p["crop"]]["duration"])
        if action == "clear":
            clear(game,index)
        elif action == "wither":
            p.update(withered=True, ready=False, harvests=limit(p["crop"]), elapsed=duration, spent_elapsed=0.)
        elif not p.get("withered"):
            p["elapsed"] = duration if action == "ripe" else min(duration,p.get("elapsed",0)+10)
            p["ready"] = p["elapsed"] >= duration
    game.update_crop_ui(force=True)
    game.refresh_seed_shop()

def add_cheats(game, parent):
    import tkinter as tk
    box=tk.LabelFrame(parent, text=" Crop Growth ", bg=game.colors["panel"], fg=game.colors["text"])
    box.pack(fill="x", padx=18, pady=8)
    for label, action, all_plots in [
        ("Selected plot +10 seconds","advance",False), ("All plots +10 seconds","advance",True),
        ("Ripen selected plot","ripe",False), ("Ripen all plots","ripe",True),
        ("Wither selected plot","wither",False), ("Clear selected plot","clear",False)]:
        tk.Button(box,text=label,command=lambda a=action,b=all_plots:cheat(game,a,b)).pack(fill="x",padx=6,pady=2)
