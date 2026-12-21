# Trans-Farm 1.9
import os,sys
os.environ['PYGAME_HIDE_SUPPORT_PROMPT']='1'
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'_packages_'+sys.implementation.cache_tag))
import tkinter as tk
from fabricator_settings import QUEEN_HIRE_MAN_MILK
from tkinter import messagebox, filedialog, ttk
import random
import time
import os
import json
import re
import shutil
import math
import crop_growth
from testing_tools import add_checklist_search, add_discount_controls, matches

class SearchableOption(tk.Frame):
    """A separate search field filters choices without changing the selected value."""
    def __init__(self,parent,variable,*choices):
        super().__init__(parent,bg=parent.cget('bg'))
        self.variable=variable
        self.choices=list(choices)
        self.search=tk.StringVar(master=self)
        search_row=tk.Frame(self,bg=parent.cget('bg'))
        search_row.pack(fill='x')
        tk.Label(search_row,text='Search',bg=parent.cget('bg'),fg='white',font=('Arial',8)).pack(side='left')
        entry=ttk.Entry(search_row,textvariable=self.search,width=12)
        entry.pack(side='left',fill='x',expand=True,padx=3)
        ttk.Button(search_row,text='×',width=2,command=lambda:self.search.set('')).pack(side='right')
        self.picker=tk.OptionMenu(self,variable,*(self.choices or ['']))
        self.picker.pack(fill='x')
        self._search_trace=self.search.trace_add('write',lambda *_:self.filter_choices())
        self.bind('<Destroy>',self.cleanup,add='+')
        self.filter_choices()
    def cleanup(self,event):
        if event.widget is self:
            self.search.trace_remove('write',self._search_trace)
    def set_choices(self,choices):
        self.choices=list(choices)
        self.filter_choices()
    def filter_choices(self):
        terms=self.search.get().casefold().split()
        matches=[v for v in self.choices if all(t in str(v).casefold() for t in terms)]
        menu=self.picker['menu'];menu.delete(0,'end')
        for value in matches:
            menu.add_command(label=value,command=lambda v=value:self.variable.set(v))
        if not matches:menu.add_command(label='No matches',state='disabled')
    def configure(self,cnf=None,**kw):
        if not hasattr(self,'picker'):return super().configure(cnf,**kw)
        options=dict(cnf or {});options.update(kw)
        if not options:return self.picker.configure()
        return self.picker.configure(**options)
    config=configure
    def __getitem__(self,key):
        if key=='menu':return self.picker['menu']
        return super().__getitem__(key)

GAME_TITLE = "Trans-Farm"

STARTING_SERUM = 1
SERUM_BASE_COST = 25
TICK_RATE_MS = 100
AUTO_SELL_INTERVAL = 1.0
PINEAPPLE_TREATS_COST = 1500
LIVESTREAM_CAMERAS_COST = 2000
LIVESTREAM_CREDITS_PER_MINUTE_PER_FARMHAND = 10
LIVESTREAMER_BONUS_CREDITS_PER_MINUTE = 5
FARM_DRONE_COST = 2000
DRONE_WAREHOUSE_COST = 2000
HIVE_COST = 2000
LACTATION_RESEARCH_COST = 2000
SPECIAL_STORAGE_CAPACITY = 50

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSET_DIR = os.path.join(BASE_DIR, "assets")


# ============================================================
# MODDABLE CONTENT
# ============================================================

DATA_DIR = os.path.join(BASE_DIR, "data")
DIALOGUE_DIR = os.path.join(DATA_DIR, "dialogue")
SAVE_DIR = __import__('os').environ['GAME_SAVE_DIR'] if getattr(__import__('sys'), 'frozen', False) else (os.path.join(DATA_DIR, "saves"))
# Trans-Farm Exotics Green House v5
import tf_exotics as _exo

DEFAULT_FIRST_NAMES = [
    "Alex", "Jamie", "Morgan", "Taylor", "Jordan", "Casey",
    "Riley", "Avery", "Cameron", "Quinn", "Sam", "Rowan",
    "Skyler", "Robin", "Drew", "Jesse", "Bailey", "Parker",
    "Reese", "Charlie", "Emery", "Hayden", "Blake", "Dakota",
    "Sage", "Finley", "Harper", "Logan", "Elliot"
]

DEFAULT_LAST_NAMES = [
    "Hart", "Vale", "Brooks", "Miller", "Stone", "Rivera",
    "Fields", "Woods", "Marsh", "Hill", "Bell", "Reed",
    "Lane", "Fox", "West", "Lake", "Green", "Young",
    "Clark", "Gray"
]


def natural_sort_key(value):
    """Sort filenames so _2 comes before _10."""
    parts = []
    current = ""

    for character in value.lower():
        if character.isdigit():
            if current and not current.isdigit():
                parts.append(current)
                current = ""
        else:
            if current and current.isdigit():
                parts.append(int(current))
                current = ""
        current += character

    if current:
        parts.append(
            int(current)
            if current.isdigit()
            else current
        )

    return parts


def load_name_options(filename, fallback):
    """
    Load one name option per line from data/<filename>.

    Blank lines and lines beginning with # are ignored.
    If the file is missing or empty, the built-in defaults are used.
    """
    path = os.path.join(
        DATA_DIR,
        filename
    )

    try:
        with open(
            path,
            "r",
            encoding="utf-8"
        ) as name_file:
            names = [
                line.strip()
                for line in name_file
                if line.strip()
                and not line.lstrip().startswith("#")
            ]
    except OSError:
        names = []

    return names or fallback.copy()


def load_text_options(filename, fallback):
    """
    Load reusable text options, ignoring blanks/comments.

    Dialogue is organized under data/dialogue/:
        all/<dialogue type>/...
        species/<species>/<dialogue type>/...

    Legacy flat dialogue filenames are still readable for compatibility.
    Other text documents continue to load directly from data/.
    """
    search_paths = []
    normalized = filename.replace("\\", "/")

    if normalized.startswith(("all/", "species/")):
        search_paths.append(
            os.path.join(DIALOGUE_DIR, *normalized.split("/"))
        )
    elif filename.startswith("dialogue_"):
        search_paths.append(os.path.join(DIALOGUE_DIR, filename))
        search_paths.append(os.path.join(DATA_DIR, filename))
    else:
        search_paths.append(os.path.join(DATA_DIR, filename))

    for path in search_paths:
        try:
            with open(path, "r", encoding="utf-8") as text_file:
                options = [
                    line.strip()
                    for line in text_file
                    if line.strip()
                    and not line.lstrip().startswith("#")
                ]
        except OSError:
            options = []

        if options:
            return options

    return fallback.copy()


def species_dialogue_path(form, dialogue_type, filename):
    slug = form.lower().replace(" ", "_")
    return f"species/{slug}/{dialogue_type}/{filename}"


def all_dialogue_path(dialogue_type, filename):
    return f"all/{dialogue_type}/{filename}"


def load_farmhand_name_parts(filename="farmhand_name_parts.txt"):
    """
    Load species/gender First + Last name pools from data/<filename>.

    Section format:
        [Cow Female First]
        Daisy
        Clover

        [Cow Female Last]
        Meadow
        Bell

    Stored keys are (species, gender, part), where part is First or Last.
    """
    path = os.path.join(DATA_DIR, filename)
    pools = {}
    current_key = None

    try:
        with open(path, "r", encoding="utf-8") as handle:
            lines = handle.readlines()
    except OSError:
        return pools

    for raw_line in lines:
        line = raw_line.strip()

        if not line or line.startswith("#"):
            continue

        if line.startswith("[") and line.endswith("]"):
            heading = line[1:-1].strip()
            parts = heading.rsplit(" ", 2)

            if (
                len(parts) == 3
                and parts[1] in ("Male", "Female")
                and parts[2] in ("First", "Last")
            ):
                current_key = (parts[0], parts[1], parts[2])
                pools.setdefault(current_key, [])
            else:
                current_key = None

            continue

        if current_key is not None:
            pools[current_key].append(line)

    return pools


FARMHAND_NAME_PARTS = load_farmhand_name_parts()


DEFAULT_BACKSTORY_ORIGINS = [
    "grew up in a small farming town",
    "spent most of their life in the city",
    "grew up around animals",
    "moved often and learned to adapt quickly",
    "came from a quiet rural community",
]

DEFAULT_BACKSTORY_JOBS = [
    "worked as a mechanic",
    "worked at a bakery",
    "worked in an office",
    "worked as a delivery driver",
    "worked at an animal shelter",
    "helped on a family farm",
]

DEFAULT_BACKSTORY_REASONS = [
    "They volunteered because they wanted a completely new life.",
    "They heard about Trans-Farm and became fascinated by the transformation program.",
    "They wanted to experience life from an entirely different perspective.",
    "They were looking for somewhere quieter to live and work.",
    "They wanted a fresh start and decided the farm was worth the risk.",
]

BACKSTORY_ORIGINS = load_text_options("backstory_origins.txt", DEFAULT_BACKSTORY_ORIGINS)
BACKSTORY_JOBS = load_text_options("backstory_jobs.txt", DEFAULT_BACKSTORY_JOBS)
BACKSTORY_REASONS = load_text_options("backstory_reasons.txt", DEFAULT_BACKSTORY_REASONS)
BACKSTORY_TRANS_REASONS = load_text_options(
    "backstory_trans_reasons.txt",
    [
        "They were especially curious about how transformation might change the way they saw themself.",
        "They hoped the program would let them explore a body that felt more comfortable to them.",
        "For them, volunteering was also a chance to explore their identity in a new way.",
    ]
)
BACKSTORY_DESIRED_FORM_REASONS = load_text_options(
    "backstory_desired_form_reasons.txt",
    [
        "Their long-standing connection to {animal}s made the farm's transformation work especially appealing.",
        "They have always felt a strong personal connection to {animal}s and secretly hope to become one.",
        "The possibility of taking on a {animal} form is the part of the program that excites them most.",
    ]
)

DIALOGUE_GENERIC = load_text_options(
    all_dialogue_path("general", "generic.txt"),
    ["Hey!", "Another busy day on the farm.", "Thanks for checking on me.", "I think I'm getting used to this place."]
)
DIALOGUE_SPECIES = {
    form: load_text_options(
        species_dialogue_path(form, "general", "base.txt"),
        [f"Being a {form.lower()} is certainly different."]
    )
    for form in (
        "Human", "Cow", "Chicken", "Dragon", "Sheep", "Demon", "Goat",
        "Honey Bee", "Latex Drone", "Sheep Dog", "Bimbosian"
    )
}

# Species with only one supported gender use one shared species dialogue
# document instead of redundant gender-specific files.
SINGLE_GENDER_DIALOGUE_SPECIES = {"Honey Bee", "Bimbosian"}

# Multi-gender species can provide separate male/female dialogue. The general
# species file remains the fallback for older/custom data packs and for any
# missing gender-specific document.
DIALOGUE_SPECIES_GENDER = {
    (form, gender): load_text_options(
        (
            species_dialogue_path(
            form, "general", f"{gender.lower()}.txt"
        )
        ),
        DIALOGUE_SPECIES[form]
    )
    for form in DIALOGUE_SPECIES
    if form not in SINGLE_GENDER_DIALOGUE_SPECIES
    for gender in ("Male", "Female")
}



# Conditional production dialogue is kept in separate moddable files so these
# lines only enter the conversation pool when the matching production system
# is actually active.
CONDITIONAL_LACTATION_DIALOGUE_FORMS = (
    "Human", "Cow", "Chicken", "Dragon", "Sheep", "Demon", "Goat",
    "Honey Bee", "Latex Drone", "Sheep Dog", "Bimbosian"
)
DIALOGUE_LACTATION_FEMALE = {
    form: load_text_options(
        (
            species_dialogue_path(form, "lactation", "female.txt")
        ),
        []
    )
    for form in CONDITIONAL_LACTATION_DIALOGUE_FORMS
}
DIALOGUE_LACTATION_MALE = {
    form: load_text_options(
        (
            species_dialogue_path(form, "lactation", "male.txt")
        ),
        []
    )
    for form in CONDITIONAL_LACTATION_DIALOGUE_FORMS
}

# Man Milk reactions shared by all applicable Farmhands are split by gender
# and reaction type. Males get production/harvest plus tasting; females get
# tasting only. Bimbosians retain their distinct affinity dialogue, while
# Latex Drone males retain clinical production-only wording.
DIALOGUE_MAN_MILK_MALE_PRODUCTION_SHARED = load_text_options(
    all_dialogue_path("man_milk", "male/production.txt"),
    []
)
DIALOGUE_MAN_MILK_MALE_TASTING_SHARED = load_text_options(
    all_dialogue_path("man_milk", "male/tasting.txt"),
    []
)
DIALOGUE_MAN_MILK_FEMALE_TASTING_SHARED = load_text_options(
    all_dialogue_path("man_milk", "female/tasting.txt"),
    []
)
DIALOGUE_MAN_MILK_LATEX_DRONE_MALE_PRODUCTION = load_text_options(
    species_dialogue_path("Latex Drone", "man_milk", "male/production.txt"),
    []
)
DIALOGUE_BIMBOSIAN_MAN_MILK = load_text_options(
    species_dialogue_path("Bimbosian", "man_milk", "tasting/general.txt"),
    []
)
DIALOGUE_BIMBOSIAN_MAN_MILK_FORMER_MALE = load_text_options(
    species_dialogue_path("Bimbosian", "man_milk", "tasting/former_male.txt"),
    []
)
DIALOGUE_BIMBOSIAN_MANAGER_MAN_MILK = load_text_options(
    species_dialogue_path("Bimbosian", "manager", "man_milk.txt"),
    []
)

# Farmhands hired directly from the Bimbosian Mothership are native Bimbosians,
# not transformed Earth volunteers. Their dedicated dialogue route avoids
# transformation-specific wording while still sharing all normal Bimbosian
# production, Happiness, gift, job, and contextual dialogue rules.
DIALOGUE_BIMBOSIAN_NATIVE_GENERAL = load_text_options(
    species_dialogue_path("Bimbosian", "native", "general.txt"),
    []
)
DIALOGUE_BIMBOSIAN_NATIVE_LACTATION = load_text_options(
    species_dialogue_path("Bimbosian", "native", "lactation.txt"),
    []
)
DIALOGUE_BIMBOSIAN_NATIVE_MAN_MILK = load_text_options(
    species_dialogue_path("Bimbosian", "native", "man_milk.txt"),
    []
)

# All non-Drone male Farmhands may comment on sampling any currently enabled
# lactation/honey/Nutritional Fluid product, regardless of whether their own
# species' lactation research is enabled.
DIALOGUE_MILK_SAMPLING_MALE = load_text_options(
    all_dialogue_path("milk_sampling", "male.txt"),
    []
)

DIALOGUE_BEE_WITH_QUEEN = load_text_options(
    species_dialogue_path("Honey Bee", "queen", "general.txt"),
    [
        "Queen {queen} keeps the hive running smoothly.",
        "I feel calmer knowing Queen {queen} is looking after the hive.",
        "Queen {queen} says every jar counts.",
        "The hive has been buzzing since Queen {queen} arrived.",
        "I hope Queen {queen} is pleased with today's honey."
    ]
)

MANAGER_DIALOGUE_GENERIC = load_text_options(
    all_dialogue_path("manager", "generic.txt"),
    [
        "{name}: Keep production steady and I'll handle the rest.",
        "{name}: A good manager watches the details.",
        "{name}: I'll keep the farm moving.",
        "{name}: Let's make today productive."
    ]
)

MANAGER_DIALOGUE_SPECIES = {
    species: load_text_options(
        species_dialogue_path(species, "manager", "general.txt"),
        fallback
    )
    for species, fallback in {
        "Cow": [
            "{name}: Keep that milk flowing.",
            "{name}: A steady dairy line keeps the farm healthy."
        ],
        "Chicken": [
            "{name}: Eggs and feathers are moving nicely.",
            "{name}: Keep the nesting area tidy and production stays smooth."
        ],
        "Dragon": [
            "{name}: Scales, eggs, and milk are all accounted for.",
            "{name}: Careful handling keeps dragon stock valuable."
        ],
        "Sheep": [
            "{name}: Wool and milk are moving on schedule.",
            "{name}: Good shearing starts with calm sheep."
        ],
        "Demon": [
            "{name}: Leave the difficult sales to me.",
            "{name}: I can make even unusual inventory profitable."
        ],
        "Honey Bee": [
            "{name}: The hive is thriving.",
            "{name}: Every Bee deserves a happy hive.",
            "{name}: Keep the honey coming, my workers.",
            "{name}: A queen looks after her hive."
        ],
        "Bimbosian": [
            "{name}: Our trade agreement is proving very productive.",
            "{name}: Bimbo has waited a long time for this partnership.",
            "{name}: Keep the Alien Milk flowing and I will handle the sales."
        ],
    }.items()
}
DIALOGUE_HIGH_HAPPINESS = load_text_options(
    all_dialogue_path("happiness", "high.txt"),
    ["I really like it here.", "Today's been a good day.", "I feel great today."]
)
DIALOGUE_LOW_HAPPINESS = load_text_options(
    all_dialogue_path("happiness", "low.txt"),
    ["It's been a long day.", "I could use a little cheering up.", "Things could be better today."]
)
DIALOGUE_TRANS_EUPHORIA = load_text_options(
    all_dialogue_path("transformation", "gender_euphoria.txt"),
    ["Seeing myself like this still makes me smile.", "This transformation suits me better than I expected."]
)
DIALOGUE_DESIRED_FORM_EUPHORIA = load_text_options(
    all_dialogue_path("desired_form", "euphoria.txt"),
    ["This form feels wonderfully natural to me.", "I don't think I've ever felt this comfortable in my own skin."]
)

# Desired Form dialogue is species-specific and branches on whether the
# transformation kept or changed the volunteer's gender. Lines may use:
# {species}, {species_lower}, {old_gender}, {new_gender},
# {old_gender_lower}, and {new_gender_lower}.
DIALOGUE_DESIRED_FORM_SPECIES = {
    (form, gender_result): load_text_options(
        (
            species_dialogue_path(
            form, "desired_form", f"{gender_result}.txt"
        )
        ),
        []
    )
    for form in DIALOGUE_SPECIES
    for gender_result in ("same_gender", "changed_gender")
}

DIALOGUE_JOBS = {
    "Knitting": load_text_options(all_dialogue_path("jobs", "knitting.txt"), ["One more sweater coming right up."]),
    "Egg Packing": load_text_options(all_dialogue_path("jobs", "egg_packing.txt"), ["Another dozen eggs is almost packed."]),
    "Cheesemaking": load_text_options(all_dialogue_path("jobs", "cheesemaking.txt"), ["I think this batch turned out better."]),
    "Jewelry Crafting": load_text_options(all_dialogue_path("jobs", "jewelry_crafting.txt"), ["I'm getting pretty good at the fine details."]),
    "Protein Blending": load_text_options(all_dialogue_path("jobs", "protein_blending.txt"), ["Another batch is almost ready."]),
    "Livestreamer": load_text_options(
        all_dialogue_path("jobs", "livestreamer.txt"),
        [
            "Looks like the stream is doing pretty well today.",
            "Chat has been surprisingly nice today.",
            "I think we just gained a few more viewers."
        ]
    ),
}
DIALOGUE_COLLARS = {
    "Brown Collar": load_text_options(all_dialogue_path("collars", "brown.txt"), ["This brown collar is pretty comfortable."]),
    "Blue Collar": load_text_options(all_dialogue_path("collars", "blue.txt"), ["The blue looks pretty good on me, doesn't it?"]),
    "Pink Collar": load_text_options(all_dialogue_path("collars", "pink.txt"), ["This pink collar really stands out."]),
}


def discover_portraits(relative_folder, prefix):
    """
    Return every PNG in an asset folder whose filename starts with prefix.

    This makes portrait packs plug-and-play: add a correctly named PNG,
    restart the game, and it is automatically registered.
    """
    folder = os.path.join(
        ASSET_DIR,
        *relative_folder.split("/")
    )

    try:
        filenames = os.listdir(folder)
    except OSError:
        return []

    matches = [
        filename
        for filename in filenames
        if filename.lower().endswith(".png")
        and filename.lower().startswith(prefix.lower())
    ]

    matches.sort(
        key=natural_sort_key
    )

    return [
        f"{relative_folder}/{filename}"
        for filename in matches
    ]


FIRST_NAMES = load_name_options(
    "first_names.txt",
    DEFAULT_FIRST_NAMES
)

LAST_NAMES = load_name_options(
    "last_names.txt",
    DEFAULT_LAST_NAMES
)


# ============================================================
# PORTRAITS
# ============================================================

HUMAN_PORTRAITS = {
    gender: discover_portraits(
        "Volunteer",
        f"human_{gender.lower()}_"
    )
    for gender in (
        "Male",
        "Female"
    )
}


def discover_human_farmhand_portraits(result_gender):
    """Return all Human Farmhand portraits for the requested resulting gender."""
    base = os.path.join(ASSET_DIR, "Farmhand", "Human")
    choices = []
    try:
        folders = sorted(os.listdir(base), key=natural_sort_key)
    except OSError:
        return choices

    prefix = f"{result_gender}_".lower()
    for folder_name in folders:
        folder = os.path.join(base, folder_name)
        if not os.path.isdir(folder):
            continue
        try:
            filenames = sorted(os.listdir(folder), key=natural_sort_key)
        except OSError:
            continue
        for filename in filenames:
            if filename.lower().endswith(".png") and filename.lower().startswith(prefix):
                choices.append(f"Farmhand/Human/{folder_name}/{filename}")
    return choices


# Human Farmhand portraits are deliberately mapped to the exact Volunteer
# portrait set. For example, human_male_3.png can ONLY use portraits from
# Farmhand/Human/Male 3/, regardless of the resulting gender.
def human_farmhand_portraits_for_volunteer(volunteer_portrait, result_gender):
    filename = os.path.basename(volunteer_portrait)
    match = re.fullmatch(r"human_(male|female)_(\d+)\.png", filename, re.IGNORECASE)
    if not match:
        return []

    starting_gender = match.group(1).capitalize()
    set_number = match.group(2)
    relative_folder = f"Farmhand/Human/{starting_gender} {set_number}"
    absolute_folder = os.path.join(ASSET_DIR, relative_folder)

    if not os.path.isdir(absolute_folder):
        return []

    prefix = f"{result_gender}_"
    filenames = [
        item
        for item in os.listdir(absolute_folder)
        if item.lower().endswith(".png")
        and item.lower().startswith(prefix.lower())
    ]
    filenames.sort(key=natural_sort_key)

    return [
        f"{relative_folder}/{item}"
        for item in filenames
    ]


ANIMAL_PORTRAITS = {
    (form, gender): discover_portraits(
        "Farmhand/Animal",
        f"{form.lower().replace(chr(32), chr(95))}_{gender.lower()}_"
    )
    for form in (
        "Cow",
        "Chicken",
        "Dragon",
        "Sheep",
        "Demon",
        "Goat",
        "Honey Bee",
        "Latex Drone",
        "Sheep Dog",
        "Bimbosian"
    )
    for gender in (
        "Male",
        "Female"
    )
}


# BEGIN NATIVE BIMBOSIAN PORTRAIT PACK UPDATE
# Native Bimbosian portrait pack.
#
# These portraits are deliberately stored outside Farmhand/Animal so the normal
# Bimbosian transformation portrait discovery cannot pick them up. Only
# Mothership-hired Native Bimbosians use this visual set.
NATIVE_BIMBOSIAN_PORTRAITS = discover_portraits(
    "Farmhand/Native Bimbosian",
    "native_bimbosian_female_"
)


def native_bimbosian_portrait_for(portrait):
    # Map a Native Bimbosian to the dedicated native portrait pack.
    if not NATIVE_BIMBOSIAN_PORTRAITS:
        return portrait

    if portrait in NATIVE_BIMBOSIAN_PORTRAITS:
        return portrait

    normalized = str(portrait or "").replace("\\", "/")
    filename = normalized.rsplit("/", 1)[-1]
    match = re.fullmatch(
        r"(?:native_)?bimbosian_female_(\d+)\.png",
        filename,
        re.IGNORECASE
    )
    if match:
        desired_number = int(match.group(1))
        suffix = f"native_bimbosian_female_{desired_number}.png"
        for candidate in NATIVE_BIMBOSIAN_PORTRAITS:
            if candidate.lower().endswith(suffix.lower()):
                return candidate

    # Legacy/custom native recruits without a numbered Bimbosian portrait get
    # a deterministic native image rather than falling back to transformed art.
    return NATIVE_BIMBOSIAN_PORTRAITS[0]
# END NATIVE BIMBOSIAN PORTRAIT PACK UPDATE

# ANIMAL FORMS
# ============================================================

SPECIES_MILK_RESOURCES = {
    "Cow": "Cow Milk",
    "Goat": "Goat Milk",
    "Sheep": "Sheep Milk",
    "Dragon": "Dragon Milk",
    "Demon": "Demon Milk",
    "Human": "Human Milk",
    "Bimbosian": "Alien Milk",
    "Chicken": "Chicken Milk",
    "Sheep Dog": "Dog Milk",
    "Latex Drone": "Drone Nutritional Fluid",
}

# All of these count as lactation resources for production multipliers, even
# when the in-world product uses a non-milk name (Drone Nutritional Fluid).
MILK_RESOURCES = tuple(dict.fromkeys(SPECIES_MILK_RESOURCES.values()))

# Cow lactation is baseline. Human Lactation keeps its existing dedicated
# progression flag. Every other entry below is a one-time species research
# unlock and can be extended as new species/resources are added.
LACTATION_RESEARCH = {
    "Goat": {
        "name": "Goat Lactation",
        "resource": "Goat Milk",
        "image": "Upgrades/upgrade_goat_lactation.png",
    },
    "Sheep": {
        "name": "Sheep Lactation",
        "resource": "Sheep Milk",
        "image": "Upgrades/upgrade_sheep_lactation.png",
    },
    "Dragon": {
        "name": "Dragon Lactation",
        "resource": "Dragon Milk",
        "image": "Upgrades/upgrade_dragon_lactation.png",
    },
    "Demon": {
        "name": "Demon Lactation",
        "resource": "Demon Milk",
        "image": "Upgrades/upgrade_demon_lactation.png",
    },
    "Bimbosian": {
        "name": "Bimbosian Lactation",
        "resource": "Alien Milk",
        "image": "Upgrades/upgrade_bimbosian_lactation.png",
    },
    "Chicken": {
        "name": "Chicken Lactation",
        "resource": "Chicken Milk",
        "image": "Upgrades/upgrade_chicken_lactation.png",
    },
    "Sheep Dog": {
        "name": "Dog Lactation",
        "resource": "Dog Milk",
        "image": "Upgrades/upgrade_dog_lactation.png",
    },
    "Latex Drone": {
        "name": "Latex Drone Lactation",
        "resource": "Drone Nutritional Fluid",
        "image": "Upgrades/upgrade_latex_drone_lactation.png",
    },
}

SPECIES_CHEESE_RECIPES = {
    "Cow Cheese": ("Cow Milk", "Cheese"),
    "Goat Cheese": ("Goat Milk", "Goat Cheese"),
    "Sheep Cheese": ("Sheep Milk", "Sheep Cheese"),
    "Draconic Cheese": ("Dragon Milk", "Draconic Cheese"),
    "Demonic Cheese": ("Demon Milk", "Demonic Cheese"),
    "Human Milk Cheese": ("Human Milk", "Human Milk Cheese"),
    "Alien Cheese": ("Alien Milk", "Alien Cheese"),
    "Fowl Cheese": ("Chicken Milk", "Fowl Cheese"),
    "Canine Cheese": ("Dog Milk", "Canine Cheese"),
    "Drone Nutritional Block": ("Drone Nutritional Fluid", "Drone Nutritional Block")
}
SPECIES_CHEESE_BY_FORM = {
    "Cow": "Cheese",
    "Goat": "Goat Cheese",
    "Sheep": "Sheep Cheese",
    "Dragon": "Draconic Cheese",
    "Demon": "Demonic Cheese",
    "Bimbosian": "Alien Cheese",
    "Chicken": "Fowl Cheese",
    "Sheep Dog": "Canine Cheese",
    "Latex Drone": "Drone Nutritional Block"
}


FORMS = {
    "Human": {
        "female_only": False,
        "description": (
            "Remain Human. The resulting portrait stays tied to this exact "
            "Volunteer's portrait set; changing gender uses the matching portrait "
            "from the same set. Humans produce 1 Labor. After Human Lactation, "
            "female Humans produce Human Milk and 0.5 Labor."
        )
    },

    "Cow": {
        "female_only": False,
        "description": (
            "Cow forms can be Male or Female. All produce Labor; female Cows "
            "have baseline lactation and produce Cow Milk with 0.5 Labor."
        )
    },

    "Chicken": {
        "female_only": False,
        "description": (
            "Chicken forms can be Male or Female. Both produce Labor + Feathers; "
            "females also produce Eggs. Chicken Lactation adds Chicken Milk and "
            "reduces female Labor to 0.5."
        )
    },

    "Dragon": {
        "female_only": False,
        "description": (
            "Dragons produce Labor + Scales; females also produce Eggs. "
            "Dragon Lactation adds Dragon Milk and reduces female Labor to 0.5."
        )
    },

    "Sheep": {
        "female_only": False,
        "description": (
            "Sheep produce Labor + Wool. Sheep Lactation adds Sheep Milk "
            "to females and reduces their Labor to 0.5."
        )
    },
    "Demon": {
        "female_only": False,
        "description": (
            "Demons of both genders produce Labor. Demon Lactation adds Demon Milk "
            "to females and reduces their Labor to 0.5."
        )
    },
    "Goat": {
        "female_only": False,
        "description": (
            "Goats of both genders produce Labor. Goat Lactation adds Goat Milk "
            "to females and reduces their Labor to 0.5."
        )
    },
    "Honey Bee": {
        "female_only": True,
        "description": (
            "Honey Bee is a female-only form unlocked by Honey Production. "
            "Produces 1 Labor and Honey."
        )
    },
    "Latex Drone": {
        "female_only": False,
        "description": (
            "Latex Drones can be Male or Female. They produce Labor and remain "
            "permanently at 200 Happiness; each Drone gives every other character "
            "+5% production. Latex Drone Lactation lets females produce Drone "
            "Nutritional Fluid with 0.5 Labor."
        )
    },
    "Sheep Dog": {
        "female_only": False,
        "description": (
            "Sheep Dogs can be Male or Female and produce Labor. Dog Lactation "
            "lets females produce Dog Milk with 0.5 Labor. Each Sheep Dog increases "
            "Farmhand Happiness by 5% and boosts Cow/Chicken/Sheep/Goat resources by 5%."
        )
    },
    "Bimbosian": {
        "female_only": True,
        "description": (
            "Bimbosians are an all-female alien people from the planet Bimbo. "
            "They produce Labor; Bimbosian Lactation adds Alien Milk and reduces "
            "Labor to 0.5. Their form becomes available only after Queen Xilarxia joins."
        )
    }
}


MANAGERS = {
    "Cow": {
        "human_name": "Ethan Cole",
        "human_gender": "Male",
        "animal_name": "Elsie Meadow",
        "animal_gender": "Female",
        "form": "Cow",

        "human_portrait": "Manager/Human/manager_cow_human.png",
        "animal_portrait": "Manager/Animal/manager_cow_animal.png",

        "auto_sell": [
            "Cow Milk",
            "Labor"
        ]
    },

    "Chicken": {
        "human_name": "Lily Hart",
        "human_gender": "Female",
        "animal_name": "Henrietta Cluck",
        "animal_gender": "Female",
        "form": "Chicken",

        "human_portrait": "Manager/Human/manager_chicken_human.png",
        "animal_portrait": "Manager/Animal/manager_chicken_animal.png",

        "auto_sell": [
            "Eggs",
            "Feathers"
        ]
    },

    "Dragon": {
        "human_name": "Douglas Williams",
        "human_gender": "Male",
        "animal_name": "Jade Moontail",
        "animal_gender": "Female",
        "form": "Dragon",

        "human_portrait": "Manager/Human/manager_dragon_human.png",
        "animal_portrait": "Manager/Animal/manager_dragon_animal.png",

        "auto_sell": [
            "Dragon Milk",
            "Eggs",
            "Scales"
        ]
    },

    "Sheep": {
        "human_name": "Oliver Reed",
        "human_gender": "Male",
        "animal_name": "Willow Fleece",
        "animal_gender": "Female",
        "form": "Sheep",

        "human_portrait": "Manager/Human/manager_sheep_human.png",
        "animal_portrait": "Manager/Animal/manager_sheep_animal.png",

        "auto_sell": [
            "Wool",
            "Sheep Milk"
        ]
    },
    "Demon": {
        "human_name": "Marcus Hale",
        "human_gender": "Male",
        "animal_name": "Vespera Ash",
        "animal_gender": "Female",
        "form": "Demon",

        "human_portrait": "Manager/Human/manager_demon_human.png",
        "animal_portrait": "Manager/Animal/manager_demon_animal.png",

        "auto_sell": [
            "Demon Milk",
            "Man Milk"
        ]
    },
    "Honey Bee": {
        "human_name": "Oliver Hart",
        "human_gender": "Male",
        "animal_name": "Queen Mellifera",
        "animal_gender": "Female",
        "form": "Honey Bee",
        "is_trans": True,
        "is_therian": True,
        "human_portrait": "Manager/Human/manager_honey_bee_human.png",
        "animal_portrait": "Manager/Animal/manager_honey_bee_animal.png",
        "auto_sell": ["Honey"]
    },
    "Sheep Dog": {
        "human_name": "Maya Brooks",
        "human_gender": "Female",
        "animal_name": "Mason Shepherd",
        "animal_gender": "Male",
        "form": "Sheep Dog",
        "is_trans": True,
        "is_therian": True,
        "human_portrait": "Manager/Human/manager_sheep_dog_human.png",
        "animal_portrait": "Manager/Animal/manager_sheep_dog_animal.png",
        "auto_sell": ["Labor"]
    },
    "Bimbosian": {
        "human_name": "Queen Xilarxia",
        "human_gender": "Female",
        "animal_name": "Queen Xilarxia",
        "animal_gender": "Female",
        "form": "Bimbosian",
        "is_trans": False,
        "is_therian": False,
        "pretransformed": True,
        "human_portrait": "Manager/Human/manager_bimbosian_human.png",
        "animal_portrait": "Manager/Animal/manager_bimbosian_animal.png",
        "auto_sell": ["Alien Milk", "Labor"]
    },
}


# DATA
# ============================================================

class Volunteer:
    def __init__(
        self,
        name,
        gender,
        portrait,
        desired_gender=None,
        is_therian=False,
        therian_animal=None,
        backstory=""
    ):
        self.name = name
        self.gender = gender
        self.portrait = portrait

        self.desired_gender = desired_gender if desired_gender in ("Male", "Female") and desired_gender != gender else None

        # Desired Form is independent of gender.
        # selected animal identity. Becoming that animal grants an
        # immediate +50 permanent Happiness bonus.
        self.is_therian = is_therian
        self.therian_animal = therian_animal
        self.backstory = backstory

    @property
    def is_trans(self):
        return bool(self.desired_gender)

    @is_trans.setter
    def is_trans(self, value):
        self.desired_gender = ("Female" if self.gender == "Male" else "Male") if value else None

    def gender_bonus(self, result):
        return 50 if self.desired_gender and result == self.desired_gender else 0

class FarmMember:
    def __init__(
        self,
        original_name,
        current_name,
        original_gender,
        form_name,
        current_gender,
        production,
        portrait,
        is_manager=False,
        auto_sell=None,
        transformation_happiness_bonus=0,
        therian_happiness_bonus=0,
        is_trans=False,
        is_therian=False,
        therian_animal=None,
        backstory="",
        is_native_bimbosian=False
    ):
        self.original_name = original_name
        self.current_name = current_name

        self.original_gender = original_gender
        self.current_gender = current_gender

        self.form_name = form_name

        self.production = production.copy()

        self.portrait = portrait

        self.is_manager = is_manager

        self.auto_sell = (
            list(auto_sell)
            if auto_sell
            else []
        )

        # Permanent happiness awarded at transformation time.
        # Trans volunteers receive +50 if their animal gender is
        # opposite their starting gender. Managers receive the same
        # +50 automatically when their fixed animal gender differs.
        self.transformation_happiness_bonus = (
            transformation_happiness_bonus
        )

        # Permanent Desired Form Happiness bonus. This is awarded when
        # a Desired Form volunteer becomes their desired animal, or to
        # every manager because their fixed animal is their desired form.
        self.therian_happiness_bonus = (
            therian_happiness_bonus
        )

        # Identity flags are retained after transformation so gifts can react
        # to Trans/Desired Form identity rather than only to one-time bonuses.
        self.is_trans = is_trans
        self.is_therian = is_therian
        self.therian_animal = therian_animal

        # Generic gifted/equipped item slots.
        # Only one item may occupy a given slot. All collars share the
        # "collar" slot; other item types use their own slot, so a collar
        # and a Personal Massager can be held at the same time.
        self.equipped_items = {}
        self.equipped_collar = None
        self.has_personal_massager = False

        # Optional researched crafting job.
        self.job = None

        # Character flavor persists after transformation.
        self.backstory = backstory

        # True only for Bimbosians recruited directly from the Mothership.
        # Mechanics continue to use form_name == "Bimbosian" so native and
        # transformed Bimbosians share the same production/stat rules.
        self.is_native_bimbosian = bool(is_native_bimbosian)
        if self.is_native_bimbosian and self.form_name == "Bimbosian":
            self.portrait = native_bimbosian_portrait_for(self.portrait)
        self.last_comment = ""


# ============================================================
# GAME
# ============================================================

import tf_live_grid, tf_panels, tf_controls

class TransFarmGame:
    def show_splash_screen(self):
        """Display the demo splash before revealing the main game UI."""
        splash_path = os.path.join(
            ASSET_DIR,
            "UI",
            "loading_splash_1.png"
        )

        if not os.path.exists(splash_path):
            return

        self.root.withdraw()

        splash = tk.Toplevel(self.root)
        splash.overrideredirect(True)
        splash.configure(bg="black")

        image = tk.PhotoImage(file=splash_path)

        # Scale the 1536x1024 splash to a comfortable startup size using
        # Tk's integer subsampling, preserving the original artwork.
        screen_w = splash.winfo_screenwidth()
        screen_h = splash.winfo_screenheight()
        factor = 1
        while (
            image.width() // factor > int(screen_w * 0.90)
            or image.height() // factor > int(screen_h * 0.90)
        ):
            factor += 1

        if factor > 1:
            image = image.subsample(factor, factor)

        panel = tk.Label(
            splash,
            image=image,
            bg="black",
            cursor="hand2"
        )
        panel.image = image
        panel.pack()

        # Center the splash on the physical monitor rather than relative to
        # the hidden/maximized game window. Apply the position after Tk has
        # calculated the splash size, then repeat after idle so Windows does
        # not replace the requested coordinates while mapping the Toplevel.
        splash.update_idletasks()
        width = image.width()
        height = image.height()

        def center_splash():
            try:
                current_screen_w = splash.winfo_screenwidth()
                current_screen_h = splash.winfo_screenheight()
                x = max(0, (current_screen_w - width) // 2)
                y = max(0, (current_screen_h - height) // 2)
                splash.geometry(
                    f"{width}x{height}+{x}+{y}"
                )
            except tk.TclError:
                pass

        center_splash()
        splash.after_idle(center_splash)
        splash.after(75, center_splash)

        closed = {"done": False}

        def continue_to_game(event=None):
            if closed["done"]:
                return
            closed["done"] = True
            try:
                splash.grab_release()
            except tk.TclError:
                pass
            splash.destroy()
            self.root.deiconify()

            # Re-apply the selected window mode after the splash. Windows/Tk
            # can reset border/maximize state while a root is withdrawn.
            self.root.after_idle(self.apply_window_mode)
            self.root.after(150, self.apply_window_mode)
            self.root.lift()
            self.root.focus_force()

        panel.bind("<Button-1>", continue_to_game)
        splash.bind("<Button-1>", continue_to_game)
        splash.bind("<Return>", continue_to_game)
        splash.bind("<space>", continue_to_game)
        splash.bind("<Escape>", continue_to_game)
        splash.protocol("WM_DELETE_WINDOW", continue_to_game)

        splash.focus_force()
        splash.grab_set()
        self.root.wait_window(splash)

    def __init__(
        self,
        root
    ):
        self.root = root
        self.grove = _exo.o.fresh()
        import tf_wheel
        self._wheel_router = tf_wheel.Router(self)
        self.apply_window_icon()

        self.root.title(
            GAME_TITLE
        )

        self.root.geometry(
            "1500x1050"
        )

        self.root.minsize(
            1280,
            850
        )

        # Start Trans-Farm maximized so the interface uses the full desktop.
        # Keep a fallback for platforms where Tk does not support "zoomed".
        try:
            self.root.state("zoomed")
        except tk.TclError:
            try:
                self.root.attributes("-zoomed", True)
            except tk.TclError:
                screen_width = self.root.winfo_screenwidth()
                screen_height = self.root.winfo_screenheight()
                self.root.geometry(
                    f"{screen_width}x{screen_height}+0+0"
                )

        self.colors = {
            "background": "#28232f",
            "panel": "#393142",
            "panel_dark": "#211d28",
            "accent": "#9457bd",
            "accent_light": "#bd83df",
            "green": "#56915a",
            "blue": "#5686b8",
            "orange": "#b86d46",
            "cream": "#efe4d0",
            "text": "#fff7ff",
            "dark_text": "#302838",
            "gold": "#d7a940"
        }

        self.root.configure(
            bg=self.colors["background"]
        )

        # Window option: start borderless by default. This removes the
        # operating-system title bar while keeping Trans-Farm's own top bar,
        # Options menu, and Exit Game button available.
        self.borderless_window = tk.BooleanVar(value=True)

        # Top farm-resource icon scale. 100% matches the original icon size.
        self.farm_resource_icon_scale = tk.IntVar(value=100)

        # In-game calendar. By default one full day lasts 10 real minutes.
        # The setting stores seconds so the game loop can remain independent
        # of the menu labels.
        self.day_length_seconds = tk.IntVar(value=600)
        self.current_day = 1
        self.day_elapsed_seconds = 0.0

        # End-of-day production accounting. Totals are tracked at the exact
        # point resources are created, so manual clicks, Auto Farm, Player
        # Auto-Clicker, Managers, and crafting jobs all appear in the report.
        self.daily_production_totals = {}
        self.daily_member_production = {}

        # Crop activity is tracked separately from passive/job production so
        # the end-of-day recap can clearly show what was harvested and sold.
        self.daily_crop_harvests = {}
        self.daily_crop_sales = {}
        self.daily_member_harvests = {}
        self.harvest_assignment_index = 0

        self.end_of_day_report_open = False

        # ----------------------------------------------------
        # GAME STATE
        # ----------------------------------------------------

        self.tf_serum = STARTING_SERUM

        self.credits = 0.0

        self.resources = {'Cow Milk': 0, 'Goat Milk': 0, 'Sheep Milk': 0, 'Dragon Milk': 0, 'Demon Milk': 0, 'Human Milk': 0, 'Alien Milk': 0, 'Chicken Milk': 0, 'Dog Milk': 0, 'Drone Nutritional Fluid': 0, 'Honey': 0, 'Goat Cheese': 0, 'Sheep Cheese': 0, 'Draconic Cheese': 0, 'Demonic Cheese': 0, 'Human Milk Cheese': 0, 'Alien Cheese': 0, 'Fowl Cheese': 0, 'Canine Cheese': 0, 'Drone Nutritional Block': 0, 'Eggs': 0, 'Wool': 0, 'Scales': 0, 'Feathers': 0, 'Labor': 0, 'Man Milk': 0, 'Sweater': 0, 'A Dozen Eggs': 0, 'Cheese': 0, 'Protein Shake': 0, 'Jewelry': 0, 'Hay': 0, 'Carrots': 0, 'Strawberries': 0, 'Corn': 0, 'Pumpkins': 0, 'Meat': 0, 'Cloudberries': 0, 'Dragon Peppers': 0, 'Bimberries': 0, 'Succuberries': 0, 'Mutatoes': 0, 'Wheat': 0, 'Cocoa Pods': 0, 'Garlic': 0, 'Rice': 0, 'Sunflower Seeds': 0, 'Sugar Beets': 0, 'Potatoes': 0, 'Onions': 0, 'Tomatoes': 0, 'Lettuce': 0, 'Cucumbers': 0, 'Strawberry Jam': 0, 'Cloudberry Jam': 0, 'Bimberry Jam': 0, 'Succuberry Jam': 0, 'Dragon Pepper Jam': 0, 'Pickled Corn': 0, 'Pickled Pumpkin': 0, 'Pickled Carrots': 0, 'Apple': 0, 'Orange': 0, 'Lust Pear': 0, 'Coconut': 0, 'Bottled Maple Syrup': 0, 'Raw Maple Syrup': 0}

        # Player-defined reserve floors ("Stores").  Selling systems may only
        # sell whole units above these amounts.
        self.resource_stores = {
            resource: 0
            for resource in self.resources
        }

        self.resource_prices = {'Cow Milk': 2, 'Goat Milk': 3, 'Sheep Milk': 3, 'Dragon Milk': 5, 'Demon Milk': 4, 'Human Milk': 3, 'Alien Milk': 7, 'Chicken Milk': 3, 'Dog Milk': 4, 'Drone Nutritional Fluid': 6, 'Honey': 6, 'Goat Cheese': 12, 'Sheep Cheese': 12, 'Draconic Cheese': 20, 'Demonic Cheese': 16, 'Human Milk Cheese': 12, 'Alien Cheese': 24, 'Fowl Cheese': 12, 'Canine Cheese': 16, 'Drone Nutritional Block': 24, 'Eggs': 2, 'Wool': 3, 'Scales': 5, 'Feathers': 2, 'Labor': 4, 'Sweater': 9, 'A Dozen Eggs': 7, 'Cheese': 8, 'Protein Shake': 18, 'Jewelry': 22, 'Hay': 4, 'Carrots': 5, 'Strawberries': 7, 'Corn': 6, 'Pumpkins': 10, 'Meat': 8, 'Cloudberries': 11, 'Dragon Peppers': 12, 'Bimberries': 14, 'Succuberries': 14, 'Mutatoes': 18, 'Wheat': 6, 'Cocoa Pods': 13, 'Garlic': 7, 'Rice': 6, 'Sunflower Seeds': 9, 'Sugar Beets': 8, 'Potatoes': 7, 'Onions': 6, 'Tomatoes': 8, 'Lettuce': 5, 'Cucumbers': 8, 'Strawberry Jam': 28, 'Cloudberry Jam': 44, 'Bimberry Jam': 56, 'Succuberry Jam': 56, 'Dragon Pepper Jam': 48, 'Pickled Corn': 24, 'Pickled Pumpkin': 40, 'Pickled Carrots': 20, 'Apple': 8, 'Orange': 8, 'Lust Pear': 18, 'Coconut': 12, 'Bottled Maple Syrup': 45}

        self.volunteers = []

        # Daily Volunteer system. The established base pool is five.
        # Each Farm Tours research level adds one Volunteer to each day's pool.
        self.base_daily_volunteer_pool = 5
        self.farm_tours_level = 0
        self.volunteer_pool_day = 1
        self.volunteer_reshuffle_week = 0

        # Achievement progress is persistent. Sale totals are lifetime totals,
        # so spending or selling stock later never removes earned progress.
        self.unlocked_achievements = set()
        self.lifetime_resource_sales = {}
        self.lifetime_livestream_credits = 0.0
        self.achievement_alert_queue = []
        self.achievement_alert_active = False

        # Bimbosian first-contact progression.
        self.man_milk_production_start_day = None
        self.bimbosian_contact_unlocked = False
        self.bimbosian_event_discovered = False
        self.bimbosian_event_window = None

        # Daily Mothership recruitment manifest. This remains hidden until
        # Queen Xilarxia has joined the farm.
        self.bimbosian_hire_offers = []
        self.bimbosian_hire_offers_day = 0

        self.selected_volunteer_index = None

        self.farm_members = []

        # ----------------------------------------------------
        # FARM PLOTS — MULTI-CROP SYSTEM
        # ----------------------------------------------------
        # Crop art follows the shared-layer setup documented in
        # assets/Farm/README_crop_assets.txt: one persistent plot base plus a
        # transparent growth-stage overlay that is swapped as the crop grows.
        # Crops currently mature in one real-time minute.
        self.crop_definitions = {'Hay Grass': {'slug': 'hay', 'duration': 60.0, 'yield_min': 1, 'yield_max': 6, 'seed_price': 1, 'harvest_name': 'Hay', 'stage_names': ('Young Shoots', 'Lush Growth', 'Golden Hay')}, 'Carrot': {'slug': 'carrot', 'duration': 60.0, 'yield_min': 1, 'yield_max': 6, 'seed_price': 2, 'harvest_name': 'Carrots', 'stage_names': ('Seedlings', 'Leafy Growth', 'Mature Carrots')}, 'Strawberry': {'slug': 'strawberry', 'duration': 60.0, 'yield_min': 1, 'yield_max': 6, 'seed_price': 3, 'harvest_name': 'Strawberries', 'stage_names': ('Young Plants', 'Flowering', 'Ripe Berries')}, 'Corn': {'slug': 'corn', 'duration': 60.0, 'yield_min': 1, 'yield_max': 6, 'seed_price': 4, 'harvest_name': 'Corn', 'stage_names': ('Corn Shoots', 'Tall Stalks', 'Ripe Ears')}, 'Pumpkin': {'slug': 'pumpkin', 'duration': 60.0, 'yield_min': 1, 'yield_max': 6, 'seed_price': 5, 'harvest_name': 'Pumpkins', 'stage_names': ('Vines', 'Flowering Vines', 'Ripe Pumpkins')}, 'Vegetable Lamb': {'slug': 'vegetable_lamb', 'duration': 60.0, 'yield_min': 2, 'yield_max': 6, 'seed_price': 8, 'harvest_name': 'Meat', 'stage_names': ('Rooted Sprout', 'Leafy Lamb Form', 'Mature Vegetable Lamb')}, 'Cloudberry': {'slug': 'cloudberry', 'duration': 60.0, 'yield_min': 1, 'yield_max': 6, 'seed_price': 6, 'harvest_name': 'Cloudberries', 'stage_names': ('Young Leaves', 'Flowering Cloudberry', 'Ripe Cloudberries')}, 'Dragon Pepper': {'slug': 'dragon_pepper', 'duration': 60.0, 'yield_min': 1, 'yield_max': 6, 'seed_price': 7, 'harvest_name': 'Dragon Peppers', 'stage_names': ('Pepper Sprout', 'Green Dragon Peppers', 'Ripe Dragon Peppers')}, 'Bimberry': {'slug': 'bimberry', 'duration': 60.0, 'yield_min': 1, 'yield_max': 6, 'seed_price': 9, 'harvest_name': 'Bimberries', 'stage_names': ('Young Bimberry', 'Fruiting Bimberry', 'Ripe Bimberries')}, 'Succuberry': {'slug': 'succuberry', 'duration': 60.0, 'yield_min': 1, 'yield_max': 6, 'seed_price': 9, 'harvest_name': 'Succuberries', 'stage_names': ('Infernal Sprout', 'Budding Succuberry', 'Ripe Succuberries')}, 'Mutato': {'slug': 'mutato', 'duration': 60.0, 'yield_min': 1, 'yield_max': 6, 'seed_price': 12, 'harvest_name': 'Mutatoes', 'stage_names': ('Mutant Sprout', 'Unstable Growth', 'Mutagenic Bloom')}, 'Wheat': {'slug': 'wheat', 'duration': 60.0, 'yield_min': 1, 'yield_max': 6, 'seed_price': 3, 'harvest_name': 'Wheat', 'stage_names': ('Wheat Shoots', 'Green Ears', 'Golden Wheat')}, 'Cocoa': {'slug': 'cocoa', 'duration': 60.0, 'yield_min': 1, 'yield_max': 6, 'seed_price': 8, 'harvest_name': 'Cocoa Pods', 'stage_names': ('Cocoa Seedling', 'Young Cocoa Tree', 'Ripe Cocoa Pods')}, 'Garlic': {'slug': 'garlic', 'duration': 60.0, 'yield_min': 1, 'yield_max': 6, 'seed_price': 4, 'harvest_name': 'Garlic', 'stage_names': ('Garlic Sprout', 'Growing Garlic', 'Mature Garlic')}, 'Rice': {'slug': 'rice', 'duration': 60.0, 'yield_min': 1, 'yield_max': 6, 'seed_price': 3, 'harvest_name': 'Rice', 'stage_names': ('Rice Shoots', 'Green Rice', 'Golden Rice')}, 'Sunflower': {'slug': 'sunflower', 'duration': 60.0, 'yield_min': 1, 'yield_max': 6, 'seed_price': 5, 'harvest_name': 'Sunflower Seeds', 'stage_names': ('Sunflower Sprout', 'Flower Bud', 'Mature Sunflower')}, 'Sugar Beet': {'slug': 'sugar_beet', 'duration': 60.0, 'yield_min': 1, 'yield_max': 6, 'seed_price': 4, 'harvest_name': 'Sugar Beets', 'stage_names': ('Beet Sprout', 'Leafy Beet', 'Mature Sugar Beet')}, 'Potato': {'slug': 'potato', 'duration': 60.0, 'yield_min': 1, 'yield_max': 6, 'seed_price': 4, 'harvest_name': 'Potatoes', 'stage_names': ('Potato Sprout', 'Leafy Potato', 'Mature Potatoes')}, 'Onion': {'slug': 'onion', 'duration': 60.0, 'yield_min': 1, 'yield_max': 6, 'seed_price': 3, 'harvest_name': 'Onions', 'stage_names': ('Onion Sprout', 'Growing Bulb', 'Mature Onion')}, 'Tomato': {'slug': 'tomato', 'duration': 60.0, 'yield_min': 1, 'yield_max': 6, 'seed_price': 4, 'harvest_name': 'Tomatoes', 'stage_names': ('Tomato Seedling', 'Flowering Tomato', 'Ripe Tomatoes')}, 'Lettuce': {'slug': 'lettuce', 'duration': 60.0, 'yield_min': 1, 'yield_max': 6, 'seed_price': 2, 'harvest_name': 'Lettuce', 'stage_names': ('Lettuce Sprout', 'Leafy Growth', 'Mature Lettuce')}, 'Cucumber': {'slug': 'cucumber', 'duration': 60.0, 'yield_min': 1, 'yield_max': 6, 'seed_price': 4, 'harvest_name': 'Cucumbers', 'stage_names': ('Cucumber Sprout', 'Flowering Vine', 'Ripe Cucumbers')}}
        self.seed_recovery_level = 0
        self.crop_seed_inventory = {
            crop_name: (10 if crop_name == "Hay Grass" else 3)
            for crop_name in self.crop_definitions
        }
        self.harvested_crops = {
            crop_name: 0
            for crop_name in self.crop_definitions
        }
        self.base_crop_plot_slots = 4
        self.max_crop_plots = self.base_crop_plot_slots
        self.crop_plots_owned = 1
        self.crop_plots = [
            {
                "crop": None,
                "elapsed": 0.0,
                "ready": False,
                "auto_replant": False
            }
            for _ in range(self.max_crop_plots)
        ]
        self.selected_crop_plot_index = 0
        self._crop_plot_rendered = [None] * self.max_crop_plots
        self.seed_shop_window = None
        self.seed_shop_count_labels = {}

        # Optional first-serum player character. The player lives outside the
        # Farmhand list so they never receive passive production ticks.
        self.player_member = None
        self.player_manager_species = None
        # A Manager chosen as the Player is free to recruit, but their
        # automatic selling service must be purchased separately.
        self.player_manager_autosell_unlocked = False
        self.first_serum_available_for_player = True
        self.player_setup_window = None
        self.player_setup_tab_count = 0
        self.player_setup_tab_reset_job = None

        # Repeatable Player Auto-Clicker upgrade.
        # Level 1 clicks once every 60 seconds; each level halves the interval,
        # down to a minimum of one automatic click per second.
        self.player_autoclick_level = 0
        self.player_autoclick_elapsed = 0.0

        self.serums_purchased = 0

        self.milking_machine_level = 0
        self.safety_shears_level = 0
        self.nesting_level = 0
        self.scale_polisher_level = 0
        self.farm_output_level = 0

        # Apartment level controls ordinary Farmhand capacity.
        # Level 0 = 1 Farmhand; every upgrade adds one more slot.
        # The legacy save key remains comfortable_barn_level for compatibility.
        self.comfortable_barn_level = 0

        # One-time species room upgrades. Each room increases the total
        # Happiness of characters of that species by 50%.
        self.species_room_unlocks = {
            "Cow": False,
            "Sheep": False,
            "Goat": False,
            "Demon": False,
            "Dragon": False
        }

        # One-time economy upgrades.
        self.pineapple_treats_unlocked = False
        self.livestream_cameras_unlocked = False
        # Unlocks the three Pretty Uniform variants in the Items shop.
        self.pretty_uniforms_unlocked = False
        # Unlocks the female-only Honey Bee form and Honey production.
        self.honey_production_unlocked = False
        # Human Lactation lets female Human Farmhands produce Human Milk.
        self.human_lactation_unlocked = False

        # Species lactation research. Cow lactation is baseline and therefore
        # is not stored here; Human keeps its legacy dedicated flag above.
        self.lactation_unlocks = {
            species: False
            for species in LACTATION_RESEARCH
        }

        # Unlocks Male/Female Latex Drone transformations and Drone desired forms.
        self.farm_drone_unlocked = False
        # Unlocks Male/Female Sheep Dog transformations and their support bonuses.
        self.sheep_dogs_unlocked = False

        # Repeatable specialized housing. Each level holds 50 matching
        # Farmhands without consuming Apartment capacity.
        self.drone_warehouse_level = 0
        self.hive_level = 0

        # Repeatable Auto Farm upgrade, mirroring Player Auto-Clicker:
        # Level 1 farms ordinary Farmhands every 60 seconds, then each level
        # halves the interval down to a minimum of once per second.
        self.auto_farm_level = 0
        self.auto_farm_elapsed = 0.0

        # Cheese recipes are derived automatically from Cheesemaking research
        # plus availability of the recipe's source milk. Individual cheese
        # types are not separate research projects.

        # Hidden special resource upgrade.
        self.man_milk_unlocked = False

        # Special crop research. These crops remain unavailable in both the
        # Seed Shop and planting selector until their research is completed.
        self.vegetable_lamb_unlocked = False
        self.bimberry_unlocked = False
        self.mutato_unlocked = False

        # Repeatable global Man Milk production bonus.
        self.demon_touch_level = 0
        # Repeatable Reading Material upgrade: +10% Man Milk per level,
        # capped at level 10 (+100%).
        self.reading_material_level = 0
        self.man_milker_level = 0

        # Researchable Farmhand jobs. A job converts half of its source
        # resource output into the crafted product.
        self.job_definitions = {
            "Knitting": {
                "source": "Wool",
                "input_amount": 5,
                "product": "Sweater",
                "cost": 500,
                "image": "Jobs/job_knitting.png"
            },
            "Egg Packing": {
                "source": "Eggs",
                "input_amount": 12,
                "product": "A Dozen Eggs",
                "cost": 750,
                "image": "Jobs/job_egg_packing.png"
            },
            "Cheesemaking": {
                "source": "Cow Milk",
                "input_amount": 10,
                "product": "Cheese",
                "cost": 1000,
                "image": "Jobs/job_cheesemaking.png"
            },
            "Protein Blending": {
                "source": "Man Milk",
                "input_amount": 2,
                "product": "Protein Shake",
                "cost": 1250,
                "image": "Jobs/job_protein_blending.png"
            },
            "Jewelry Crafting": {
                "source": "Scales",
                "input_amount": 5,
                "product": "Jewelry",
                "cost": 1500,
                "image": "Jobs/job_jewelry_crafting.png"
            }
        }
        self.researched_jobs = set()
        self.farm_plot_unlocked = False
        self.farm_plot_research_level = 0

        # Wearable farmhand items.
        # Production bonus is derived from Happiness:
        # every 2 Happiness = +1% production, with no Happiness cap.
        self.collar_types = {
            "Brown Collar": {
                "cost": 40,
                "slot": "collar",
                "happiness": 10,
                "image": "Items/item_collar_brown.png"
            },
            "Blue Collar": {
                "cost": 100,
                "slot": "collar",
                "happiness": 25,
                "image": "Items/item_collar_blue.png"
            },
            "Pink Collar": {
                "cost": 250,
                "slot": "collar",
                "happiness": 50,
                "image": "Items/item_collar_pink.png"
            }
        }

        self.item_inventory = {
            collar_name: 0
            for collar_name in self.collar_types
        }
        self.personal_massager = {
            "slot": "personal_massager",
            "cost": 150,
            "happiness": 10,
            "man_milk_multiplier": 1.10,
            "image": "Items/item_personal_massager.png"
        }
        self.item_inventory["Personal Massager"] = 0

        # Additional gift items. Each non-collar item has its own slot, so
        # different gift types can be held together. All collars still share
        # the single "collar" slot.
        self.gift_items = {
            "Cow Plushie": {
                "slot": "cow_plushie",
                "cost": 180,
                "happiness": 15,
                "description": "+15 Happiness; Cows get +5 more",
                "image": "Items/item_cow_plushie.png"
            },
            "Fancy Cowbell": {
                "slot": "fancy_cowbell",
                "cost": 240,
                "happiness": 10,
                "description": "+10 Happiness; +5% all species milk",
                "image": "Items/item_fancy_cowbell.png"
            },
            "Chocolate Hearts": {
                "slot": "chocolate_hearts",
                "cost": 120,
                "happiness": 20,
                "description": "+20 Happiness",
                "image": "Items/item_chocolate_hearts.png"
            },
            "Fluffy Blanket": {
                "slot": "fluffy_blanket",
                "cost": 220,
                "happiness": 15,
                "description": "+15 Happiness",
                "image": "Items/item_fluffy_blanket.png"
            },
            "Premium Milk Bottle": {
                "slot": "premium_milk_bottle",
                "cost": 300,
                "happiness": 10,
                "description": "+10 Happiness; +10% all species milk",
                "image": "Items/item_premium_milk_bottle.png"
            },
            "Lucky Horseshoe": {
                "slot": "lucky_horseshoe",
                "cost": 450,
                "happiness": 10,
                "description": "+10 Happiness; +5% all production",
                "image": "Items/item_lucky_horseshoe.png"
            },
            "Work Gloves": {
                "slot": "work_gloves",
                "cost": 260,
                "happiness": 5,
                "description": "+5 Happiness; +15% Labor",
                "image": "Items/item_work_gloves.png"
            },
            "Grooming Brush": {
                "slot": "grooming_brush",
                "cost": 210,
                "happiness": 15,
                "description": "+15 Happiness; Sheep/Goats get +10 more",
                "image": "Items/item_grooming_brush.png"
            },
            "Dragon Gemstone": {
                "slot": "dragon_gemstone",
                "cost": 500,
                "happiness": 15,
                "description": "+15 Happiness; Dragons get +10% Scales",
                "image": "Items/item_dragon_gemstone.png"
            },
            "Golden Egg Charm": {
                "slot": "golden_egg_charm",
                "cost": 380,
                "happiness": 15,
                "description": "+15 Happiness; Chickens get +10% Eggs",
                "image": "Items/item_golden_egg_charm.png"
            },
            "Animal Treat Bag": {
                "slot": "animal_treat_bag",
                "cost": 200,
                "happiness": 10,
                "description": "+10 Happiness; matching Desired Forms get +10 more",
                "image": "Items/item_animal_treat_bag.png"
            },
            "You are Valid Book": {
                "slot": "you_are_valid_book",
                "cost": 350,
                "happiness": 10,
                "description": (
                    "+10 Happiness; Trans +15 more; Desired Form +15 more"
                ),
                "image": "Items/item_you_are_valid.png"
            },
            "Transformation Crystal": {
                "slot": "transformation_crystal",
                "cost": 600,
                "happiness": 10,
                "description": (
                    "+10 Happiness; Trans or Desired Form +10 more; "
                    "+5% all production"
                ),
                "image": "Items/item_transformation_crystal.png"
            }
,
            "Pretty Uniform - Pink": {
                "slot": "pretty_uniform",
                "cost": 750,
                "happiness": 0,
                "requires_pretty_uniforms": True,
                "farmhand_only": True,
                "required_gender": "Female",
                "description": "Female Farmhands only; +50% Livestreamer earnings",
                "image": "Items/item_pretty_uniform_pink.png"
            },
            "Pretty Uniform - Blue": {
                "slot": "pretty_uniform",
                "cost": 750,
                "happiness": 0,
                "requires_pretty_uniforms": True,
                "farmhand_only": True,
                "required_gender": "Female",
                "description": "Female Farmhands only; +50% Livestreamer earnings",
                "image": "Items/item_pretty_uniform_blue.png"
            },
            "Pretty Uniform - Lavender": {
                "slot": "pretty_uniform",
                "cost": 750,
                "happiness": 0,
                "requires_pretty_uniforms": True,
                "farmhand_only": True,
                "required_gender": "Female",
                "description": "Female Farmhands only; +50% Livestreamer earnings",
                "image": "Items/item_pretty_uniform_lavender.png"
            },
            "Support Gear - Green": {
                "slot": "support_gear",
                "cost": 750,
                "happiness": 5,
                "farmhand_only": True,
                "required_gender": "Male",
                "description": "Male Farmhands only; +5 Happiness; +10% Labor; +50% Livestreamer earnings",
                "image": "Items/item_support_gear_green.png"
            },
            "Support Gear - Purple": {
                "slot": "support_gear",
                "cost": 750,
                "happiness": 5,
                "farmhand_only": True,
                "required_gender": "Male",
                "description": "Male Farmhands only; +5 Happiness; +10% Labor; +50% Livestreamer earnings",
                "image": "Items/item_support_gear_purple.png"
            },
            "Support Gear - Red": {
                "slot": "support_gear",
                "cost": 750,
                "happiness": 5,
                "farmhand_only": True,
                "required_gender": "Male",
                "description": "Male Farmhands only; +5 Happiness; +10% Labor; +50% Livestreamer earnings",
                "image": "Items/item_support_gear_red.png"
            }
        }
        for gift_name in self.gift_items:
            self.item_inventory[gift_name] = 0

        self.hired_managers = set()

        self.bee_manager_human_name = "Oliver Hart"
        self.bee_manager_animal_name = "Queen Mellifera"
        MANAGERS["Honey Bee"]["human_name"] = self.bee_manager_human_name
        MANAGERS["Honey Bee"]["animal_name"] = self.bee_manager_animal_name

        # Manager selling speed. Every hired/unlocked Manager starts at
        # Level 1, selling up to 5 units/sec of each resource they manage.
        # Each level adds another 5 units/sec.
        self.manager_sell_levels = {
            species: 1
            for species in MANAGERS
        }

        # Persistent per-manager performance statistics. These dictionaries
        # are keyed by Manager species, so newly added Managers automatically
        # receive their own counters without changing the save format.
        self.manager_lifetime_items_sold = {
            species: 0
            for species in MANAGERS
        }
        self.manager_lifetime_credits_earned = {
            species: 0.0
            for species in MANAGERS
        }
        self.manager_last_activity = {
            species: "Waiting to be hired."
            for species in MANAGERS
        }
        # Manager-card chat remains visible beneath the profile row until it is
        # replaced by another line. It is intentionally session UI state rather
        # than gameplay/save progression.
        self.manager_chat_comments = {
            species: ""
            for species in MANAGERS
        }

        self.last_tick = time.time()

        self.last_auto_sell = time.time()

        # Prevent Tkinter images from being garbage-collected.
        self.image_cache = {}

        # Hidden cheat-menu trigger: press Tab three times quickly.
        self.cheat_tab_count = 0
        self.cheat_tab_reset_job = None
        self.cheat_window = None
        self.qa_window = None

        # ----------------------------------------------------
        # BUILD
        # ----------------------------------------------------

        self.create_loading_screen()
        self.build_ui_with_loading()

        # Apply window mode only after Start Game reveals the root.

        # Triple-Tab opens the hidden cheat menu.
        self.root.bind_all(
            "<KeyRelease-Tab>",
            self.handle_cheat_tab,
            add="+"
        )

        # The startup splash is now also the loading screen. Build everything
        # behind it, then reveal the completed interface before save selection.
        self.set_loading_progress(96, "Preparing save data...")
        self.finish_loading_screen()

        loaded_save = self.startup_save_loaded
        if not loaded_save:
            self.generate_volunteers()

        self.render_player_card()
        self.refresh_farm_members()
        self.refresh_managers()
        self.update_ui()

        # Once startup data and UI are ready, show the quick-start guide.
        self.root.after(250, lambda: _first_tour(self))

        self._tf_grid.refresh()
        self.game_loop()

    def show_how_to_play_splash(self):
        """Show a centered quick-start guide after the game finishes loading."""
        window = tk.Toplevel(self.root)
        window.title("How to Play Trans-Farm")
        window.configure(bg=self.colors["panel_dark"])
        window.transient(self.root)
        window.resizable(False, False)

        # Keep the guide above the game until the player dismisses it.
        window.grab_set()

        outer = tk.Frame(
            window,
            bg=self.colors["panel_dark"],
            highlightthickness=3,
            highlightbackground=self.colors["gold"],
            padx=14,
            pady=14
        )
        outer.pack(fill="both", expand=True)

        tk.Label(
            outer,
            text="HOW TO PLAY TRANS-FARM",
            bg=self.colors["accent"],
            fg="white",
            font=("Arial", 18, "bold"),
            padx=12,
            pady=10
        ).pack(fill="x", pady=(0, 10))

        tk.Label(
            outer,
            text=(
                "Build your farm by recruiting Volunteers, transforming them, "
                "assigning Jobs, buying Upgrades, and selling what your Farmhands produce."
            ),
            bg=self.colors["panel_dark"],
            fg=self.colors["text"],
            font=("Arial", 10, "bold"),
            wraplength=650,
            justify="center"
        ).pack(fill="x", padx=8, pady=(0, 10))

        steps = [
            (
                "1. Recruit & Transform",
                "Choose a Volunteer, then use TF Serum to transform them into a Farmhand. "
                "Different forms produce different resources."
            ),
            (
                "2. Harvest & Grow",
                "Click Farmhand portraits to manually harvest. Farmhands also produce "
                "resources automatically over time."
            ),
            (
                "3. Use Jobs",
                "Research Jobs, then assign them from a Farmhand card. Jobs consume stored "
                "ingredients to create higher-value products such as Cheese."
            ),
            (
                "4. Buy Upgrades",
                "Use Credits to unlock stronger production, special resources, new Jobs, "
                "Livestreaming, specialty Cheeses, and other farm improvements."
            ),
            (
                "5. Give Items",
                "Use Give on a Farmhand card to equip gifts and gear. Happiness improves "
                "production. Some gear has gender-specific bonuses and restrictions."
            ),
            (
                "6. Hire Managers",
                "Managers automatically sell resources associated with their form. "
                "Upgrade Manager sell speed as your farm grows."
            ),
            (
                "7. Sell for Credits",
                "Use the Sell tab whenever you want to convert stored products into Credits "
                "for more Serum, Upgrades, Items, and research."
            )
        ]

        body = tk.Frame(outer, bg=self.colors["panel_dark"])
        body.pack(fill="both", expand=True)

        for title, description in steps:
            row = tk.Frame(
                body,
                bg=self.colors["cream"],
                padx=10,
                pady=7
            )
            row.pack(fill="x", padx=4, pady=4)

            tk.Label(
                row,
                text=title,
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                font=("Arial", 10, "bold"),
                anchor="w"
            ).pack(fill="x")

            tk.Label(
                row,
                text=description,
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                font=("Arial", 9),
                wraplength=620,
                justify="left",
                anchor="w"
            ).pack(fill="x", pady=(2, 0))

        tk.Label(
            outer,
            text=(
                "Tip: Watch the top resource bar to see what your farm is producing. "
                "You can reopen this guide later from Options."
            ),
            bg=self.colors["panel_dark"],
            fg=self.colors["accent_light"],
            font=("Arial", 9, "italic"),
            wraplength=650,
            justify="center",
            pady=8
        ).pack(fill="x")

        def close_guide():
            try:
                window.grab_release()
            except tk.TclError:
                pass
            window.destroy()

        tk.Button(
            outer,
            text="Start Farming",
            command=close_guide,
            bg=self.colors["green"],
            fg="white",
            font=("Arial", 11, "bold"),
            padx=14,
            pady=8
        ).pack(fill="x", padx=100, pady=(4, 0))

        window.protocol("WM_DELETE_WINDOW", close_guide)
        window.bind("<Return>", lambda event: close_guide())
        window.bind("<Escape>", lambda event: close_guide())

        # Center it on the user's screen after Tk calculates the final size.
        window.update_idletasks()
        width = window.winfo_reqwidth()
        height = window.winfo_reqheight()
        screen_w = window.winfo_screenwidth()
        screen_h = window.winfo_screenheight()
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2)
        window.geometry(f"{width}x{height}+{x}+{y}")

        window.lift()
        window.focus_force()
        self.root.wait_window(window)

    def apply_window_icon(self):
        """Apply the Trans-Farm app icon to the main Tk window."""
        try:
            icon_path = os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                "assets", "UI", "trans_farm.ico"
            )
            if os.path.exists(icon_path):
                self.root.iconbitmap(default=icon_path)
        except (tk.TclError, OSError):
            # Some non-Windows Tk builds cannot read .ico files.
            try:
                png_path = os.path.join(
                    os.path.dirname(os.path.abspath(__file__)),
                    "assets", "UI", "trans_farm_icon.png"
                )
                if os.path.exists(png_path):
                    self._app_icon_photo = tk.PhotoImage(file=png_path)
                    self.root.iconphoto(True, self._app_icon_photo)
            except (tk.TclError, OSError):
                pass

    # ========================================================
    # SAVE / LOAD
    # ========================================================

    def ensure_save_directory(self):
        """Create data/saves on first use and return its path."""
        os.makedirs(SAVE_DIR, exist_ok=True)
        return SAVE_DIR

    def serialize_volunteer(self, volunteer):
        return {
            "name": volunteer.name,
            "gender": volunteer.gender,
            "portrait": volunteer.portrait,
            "desired_gender": volunteer.desired_gender,
            "is_therian": volunteer.is_therian,
            "therian_animal": volunteer.therian_animal,
            "backstory": volunteer.backstory
        }

    def deserialize_volunteer(self, data):
        v = Volunteer(
            name=data.get("name", "Volunteer"),
            gender=data.get("gender", "Female"),
            portrait=data.get("portrait", ""),
            desired_gender=data.get("desired_gender") or (
                ("Female" if data.get("gender", "Female") == "Male" else "Male")
                if data.get("is_trans", False) else data.get("gender", "Female")
            ),
            is_therian=bool(data.get("is_therian", False)),
            therian_animal=data.get("therian_animal"),
            backstory=data.get("backstory", "")
        )

        v._tree_checked=True
        return v

    def serialize_member(self, member):
        """Convert a FarmMember to plain JSON-safe data."""
        return {
            "original_name": member.original_name,
            "current_name": member.current_name,
            "original_gender": member.original_gender,
            "form_name": member.form_name,
            "current_gender": member.current_gender,
            "production": dict(member.production),
            "portrait": member.portrait,
            "is_manager": bool(member.is_manager),
            "auto_sell": list(member.auto_sell),
            "transformation_happiness_bonus":
                member.transformation_happiness_bonus,
            "therian_happiness_bonus":
                member.therian_happiness_bonus,
            "is_trans": bool(getattr(member, "is_trans", False)),
            "is_therian": bool(getattr(member, "is_therian", False)),
            "therian_animal": getattr(member, "therian_animal", None),
            "is_native_bimbosian": bool(
                getattr(member, "is_native_bimbosian", False)
            ),
            "equipped_items": dict(
                getattr(member, "equipped_items", {})
            ),
            "equipped_collar": getattr(member, "equipped_collar", None),
            "has_personal_massager": bool(
                getattr(member, "has_personal_massager", False)
            ),
            "job": getattr(member, "job", None),
            "job_progress": float(
                getattr(member, "job_progress", 0.0)
            ),
            "cheese_types": list(
                getattr(member, "cheese_types", ["Cow Cheese"])
            ),
            "cheese_recipe_index": int(
                getattr(member, "cheese_recipe_index", 0)
            ),
            "backstory": getattr(member, "backstory", ""),
            "last_comment": getattr(member, "last_comment", "")
        }

    def deserialize_member(self, data):
        member = FarmMember(
            original_name=data.get("original_name", "Unknown"),
            current_name=data.get("current_name", "Unknown"),
            original_gender=data.get("original_gender", "Female"),
            form_name=data.get("form_name", "Cow"),
            current_gender=data.get("current_gender", "Female"),
            production=data.get("production", {}),
            portrait=data.get("portrait", ""),
            is_manager=bool(data.get("is_manager", False)),
            auto_sell=data.get("auto_sell", []),
            transformation_happiness_bonus=data.get(
                "transformation_happiness_bonus", 0
            ),
            therian_happiness_bonus=data.get(
                "therian_happiness_bonus", 0
            ),
            is_trans=bool(data.get("is_trans", False)),
            is_therian=bool(data.get("is_therian", False)),
            therian_animal=data.get("therian_animal"),
            backstory=data.get("backstory", ""),
            is_native_bimbosian=bool(
                data.get("is_native_bimbosian", False)
            )
        )

        member.equipped_items = dict(
            data.get("equipped_items", {})
        )
        member.equipped_collar = data.get("equipped_collar")
        member.has_personal_massager = bool(
            data.get("has_personal_massager", False)
        )
        member.job = data.get("job")
        member.job_progress = float(
            data.get("job_progress", 0.0)
        )
        member.cheese_types = [
            name for name in data.get("cheese_types", ["Cow Cheese"])
            if name in SPECIES_CHEESE_RECIPES
        ] or ["Cow Cheese"]
        member.cheese_recipe_index = int(data.get("cheese_recipe_index", 0))
        member.last_comment = data.get("last_comment", "")

        # Migrate old FarmMember production dictionaries that used generic
        # Milk so existing transformed residents immediately use species milk.
        if "Milk" in member.production:
            legacy_rate = member.production.pop("Milk")
            species_milk = SPECIES_MILK_RESOURCES.get(member.form_name)
            if species_milk:
                member.production[species_milk] = (
                    member.production.get(species_milk, 0)
                    + legacy_rate
                )

        self.sync_legacy_item_state(member)
        return member

    def build_save_data(self):
        """Build the complete persistent game-state dictionary."""
        return {
            "save_version": 1,
            "game_title": GAME_TITLE,
            "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "tf_serum": self.tf_serum,
            "credits": self.credits,
            "resources": dict(self.resources),
            "resource_stores": dict(self.resource_stores),
            "serums_purchased": self.serums_purchased,
            "milking_machine_level": self.milking_machine_level,
            "safety_shears_level": self.safety_shears_level,
            "nesting_level": self.nesting_level,
            "scale_polisher_level": self.scale_polisher_level,
            "farm_output_level": self.farm_output_level,
            "comfortable_barn_level": self.comfortable_barn_level,
            "species_room_unlocks": dict(self.species_room_unlocks),
            "pineaapple_legacy": False,
            "pineapple_treats_unlocked":
                self.pineapple_treats_unlocked,
            "livestream_cameras_unlocked":
                self.livestream_cameras_unlocked,
            "pretty_uniforms_unlocked":
                self.pretty_uniforms_unlocked,
            "honey_production_unlocked":
                self.honey_production_unlocked,
            "human_lactation_unlocked":
                self.human_lactation_unlocked,
            "lactation_unlocks": dict(self.lactation_unlocks),
            "farm_drone_unlocked":
                self.farm_drone_unlocked,
            "sheep_dogs_unlocked":
                self.sheep_dogs_unlocked,
            "drone_warehouse_level":
                self.drone_warehouse_level,
            "hive_level":
                self.hive_level,
            "auto_farm_level":
                self.auto_farm_level,
            "auto_farm_elapsed":
                self.auto_farm_elapsed,
            "man_milk_unlocked": self.man_milk_unlocked,
            "vegetable_lamb_unlocked": self.vegetable_lamb_unlocked,
            "bimberry_unlocked": self.bimberry_unlocked,
            "mutato_unlocked": self.mutato_unlocked,
            "demon_touch_level": self.demon_touch_level,
            "reading_material_level": self.reading_material_level,
            "man_milker_level": self.man_milker_level,
            "player_autoclick_level": self.player_autoclick_level,
            "player_autoclick_elapsed": self.player_autoclick_elapsed,
            "researched_jobs": sorted(self.researched_jobs),
            "farm_plot_unlocked": bool(self.farm_plot_unlocked),
            "farm_plot_research_level": int(self.farm_plot_research_level),
            "item_inventory": dict(self.item_inventory),
            "hired_managers": sorted(self.hired_managers),
            "bee_manager_human_name": self.bee_manager_human_name,
            "bee_manager_animal_name": self.bee_manager_animal_name,
            "manager_sell_levels": dict(self.manager_sell_levels),
            "manager_lifetime_items_sold":
                dict(self.manager_lifetime_items_sold),
            "manager_lifetime_credits_earned":
                dict(self.manager_lifetime_credits_earned),
            "manager_last_activity":
                dict(self.manager_last_activity),
            "player_manager_species": self.player_manager_species,
            "player_manager_autosell_unlocked":
                self.player_manager_autosell_unlocked,
            "first_serum_available_for_player":
                self.first_serum_available_for_player,
            "farm_resource_icon_scale":
                self.farm_resource_icon_scale.get(),
            "current_day": self.current_day,
            "day_elapsed_seconds": self.day_elapsed_seconds,
            "day_length_seconds": self.day_length_seconds.get(),
            "daily_production_totals": dict(self.daily_production_totals),
            "daily_member_production": {
                key: dict(values)
                for key, values in self.daily_member_production.items()
            },
            "daily_crop_harvests": dict(self.daily_crop_harvests),
            "daily_crop_sales": {
                resource: dict(values)
                for resource, values in self.daily_crop_sales.items()
            },
            "daily_member_harvests": {
                key: dict(values)
                for key, values in self.daily_member_harvests.items()
            },
            "harvest_assignment_index": int(self.harvest_assignment_index),
            "farm_tours_level": self.farm_tours_level,
            "volunteer_pool_day": self.volunteer_pool_day,
            "volunteer_reshuffle_week": self.volunteer_reshuffle_week,
            "unlocked_achievements": sorted(self.unlocked_achievements),
            "lifetime_resource_sales": dict(self.lifetime_resource_sales),
            "lifetime_livestream_credits": self.lifetime_livestream_credits,
            "man_milk_production_start_day": self.man_milk_production_start_day,
            "bimbosian_contact_unlocked": self.bimbosian_contact_unlocked,
            "bimbosian_event_discovered": self.bimbosian_event_discovered,
            "bimbosian_hire_offers_day": self.bimbosian_hire_offers_day,
            "bimbosian_hire_offers": [
                {
                    "name": offer.get("name", ""),
                    "portrait": offer.get("portrait", ""),
                    "cost": int(offer.get("cost", 100))
                }
                for offer in self.bimbosian_hire_offers
            ],
            "seed_recovery_level": int(getattr(self, "seed_recovery_level", 0)),
            "farm_plot_system": {
                "seed_inventory": {
                    crop_name: int(self.crop_seed_inventory.get(crop_name, 0))
                    for crop_name in self.crop_definitions
                },
                "harvested": {
                    crop_name: int(self.harvested_crops.get(crop_name, 0))
                    for crop_name in self.crop_definitions
                },
                "plots_owned": int(self.crop_plots_owned),
                "plots": [
                    {
                        "crop": plot.get("crop"),
                        "elapsed": float(plot.get("elapsed", 0.0)),
                        "ready": bool(plot.get("ready", False)),
                        "auto_replant": bool(plot.get("auto_replant", False)),
                        **crop_growth.extra(plot)
                    }
                    for plot in self.crop_plots
                ]
            },
            "volunteers": [
                self.serialize_volunteer(v)
                for v in self.volunteers
            ],
            "farm_members": [
                self.serialize_member(m)
                for m in self.farm_members
            ],
            "player_member": (
                self.serialize_member(self.player_member)
                if self.player_member is not None
                else None
            )
        }

    def save_game_to_path(self, path):
        self.ensure_save_directory()
        data = self.build_save_data()

        with open(path, "w", encoding="utf-8") as handle:
            json.dump(
                data,
                handle,
                indent=2,
                ensure_ascii=False
            )

    def save_game_dialog(self):
        self.ensure_save_directory()
        default_name = time.strftime(
            "trans_farm_%Y%m%d_%H%M%S.json"
        )
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Save Trans-Farm",
            initialdir=SAVE_DIR,
            initialfile=default_name,
            defaultextension=".json",
            filetypes=[
                ("Trans-Farm Save", "*.json"),
                ("JSON Files", "*.json")
            ]
        )
        if not path:
            return

        try:
            self.save_game_to_path(path)

            # Unlock Good Habits only after a successful save, then save once
            # more so the achievement is persisted in this same save file.
            good_habits_unlocked_now = False
            if "Good Habits" not in self.unlocked_achievements:
                self.unlocked_achievements.add("Good Habits")
                self.save_game_to_path(path)
                good_habits_unlocked_now = True

            messagebox.showinfo(
                "Game Saved",
                "Your Trans-Farm game was saved successfully.",
                parent=self.root
            )

            if good_habits_unlocked_now:
                self.achievement_alert_queue.append("Good Habits")
                if not self.achievement_alert_active:
                    self.show_next_achievement_alert()
        except (OSError, TypeError, ValueError) as exc:
            messagebox.showerror(
                "Save Failed",
                f"Could not save the game:\n{exc}",
                parent=self.root
            )

    def apply_loaded_save_data(self, data):
        self._live_speed=1
        self._freeze_clock=False
        self._sale_elapsed=0.0
        """Apply validated save data to the current game instance."""
        self.tf_serum = int(data.get("tf_serum", STARTING_SERUM))
        self.credits = float(data.get("credits", 0.0))

        loaded_resources = data.get("resources", {})
        for resource in ('Wheat', 'Cocoa Pods', 'Garlic', 'Rice', 'Sunflower Seeds', 'Sugar Beets', 'Potatoes', 'Onions', 'Tomatoes', 'Lettuce', 'Cucumbers'):
            self.resources[resource] = 0
        for crop in ('Wheat', 'Cocoa', 'Garlic', 'Rice', 'Sunflower', 'Sugar Beet', 'Potato', 'Onion', 'Tomato', 'Lettuce', 'Cucumber'):
            self.crop_seed_inventory[crop] = 3
            self.harvested_crops[crop] = 0
        for resource in self.resources:
            if resource in loaded_resources:
                self.resources[resource] = float(
                    loaded_resources[resource]
                )

        # Pre-species-milk saves stored Cow/Dragon/Sheep/Demon milk in one
        # pooled "Milk" resource. Preserve that stock by migrating it to
        # Cow Milk, the direct replacement for the original base Milk.
        if "Milk" in loaded_resources:
            self.resources["Cow Milk"] += float(
                loaded_resources.get("Milk", 0)
            )

        loaded_stores = data.get("resource_stores", {})
        for resource in self.resource_stores:
            try:
                self.resource_stores[resource] = max(
                    0,
                    int(loaded_stores.get(resource, 0))
                )
            except (TypeError, ValueError):
                self.resource_stores[resource] = 0

        # Missing fields in older saves reset this upgrade, even when loading
        # into a running session that has already purchased it.
        try:
            self.man_milker_level = max(0, min(10, int(data.get("man_milker_level", 0))))
        except (TypeError, ValueError, OverflowError):
            self.man_milker_level = 0

        integer_fields = [
            "serums_purchased",
            "milking_machine_level",
            "safety_shears_level",
            "nesting_level",
            "scale_polisher_level",
            "farm_output_level",
            "comfortable_barn_level",
            "demon_touch_level",
            "reading_material_level",
            "player_autoclick_level"
        ]
        for field in integer_fields:
            if field in data:
                setattr(self, field, int(data[field]))

        self.player_autoclick_elapsed = float(
            data.get("player_autoclick_elapsed", 0.0)
        )

        self.pineapple_treats_unlocked = bool(
            data.get("pineapple_treats_unlocked", False)
        )
        self.livestream_cameras_unlocked = bool(
            data.get("livestream_cameras_unlocked", False)
        )
        self.pretty_uniforms_unlocked = bool(
            data.get("pretty_uniforms_unlocked", False)
        )
        self.honey_production_unlocked = bool(
            data.get("honey_production_unlocked", False)
        )
        self.human_lactation_unlocked = bool(
            data.get("human_lactation_unlocked", False)
        )
        loaded_lactation = data.get("lactation_unlocks", {})
        for species in self.lactation_unlocks:
            self.lactation_unlocks[species] = bool(
                loaded_lactation.get(species, False)
            )
        self.farm_drone_unlocked = bool(
            data.get("farm_drone_unlocked", False)
        )
        self.sheep_dogs_unlocked = bool(
            data.get("sheep_dogs_unlocked", False)
        )
        self.drone_warehouse_level = int(
            data.get("drone_warehouse_level", 0)
        )
        self.hive_level = int(
            data.get("hive_level", 0)
        )
        self.auto_farm_level = int(
            data.get(
                "auto_farm_level",
                1 if data.get("auto_farm_unlocked", False) else 0
            )
        )
        self.auto_farm_elapsed = float(
            data.get("auto_farm_elapsed", 0.0)
        )

        loaded_species_rooms = data.get("species_room_unlocks", {})
        for species in self.species_room_unlocks:
            self.species_room_unlocks[species] = bool(
                loaded_species_rooms.get(species, False)
            )

        # Older saves may contain "specialty_cheese_unlocks". It is ignored:
        # cheese availability is now derived from the source milk unlock.
        self.man_milk_unlocked = bool(
            data.get("man_milk_unlocked", False)
        )
        self.vegetable_lamb_unlocked = bool(
            data.get("vegetable_lamb_unlocked", False)
        )
        self.bimberry_unlocked = bool(
            data.get("bimberry_unlocked", False)
        )
        self.mutato_unlocked = bool(
            data.get("mutato_unlocked", False)
        )

        self.researched_jobs = set(
            data.get("researched_jobs", [])
        )
        self.farm_plot_unlocked = bool(
            data.get("farm_plot_unlocked", "Harvesting" in self.researched_jobs)
        )
        try:
            self.farm_plot_research_level = max(
                0,
                int(data.get(
                    "farm_plot_research_level",
                    1 if self.farm_plot_unlocked else 0
                ))
            )
        except (TypeError, ValueError):
            self.farm_plot_research_level = 1 if self.farm_plot_unlocked else 0

        if self.farm_plot_unlocked:
            self.researched_jobs.add("Harvesting")
        else:
            self.researched_jobs.discard("Harvesting")

        loaded_inventory = data.get("item_inventory", {})
        for item_name in self.item_inventory:
            if item_name in loaded_inventory:
                self.item_inventory[item_name] = int(
                    loaded_inventory[item_name]
                )

        self.hired_managers = {
            species
            for species in data.get("hired_managers", [])
            if species in MANAGERS
        }

        self.bee_manager_human_name = "Oliver Hart"
        self.bee_manager_animal_name = "Queen Mellifera"
        MANAGERS["Honey Bee"]["human_name"] = self.bee_manager_human_name
        MANAGERS["Honey Bee"]["animal_name"] = self.bee_manager_animal_name

        loaded_manager_levels = data.get(
            "manager_sell_levels", {}
        )
        for species in self.manager_sell_levels:
            if species in loaded_manager_levels:
                self.manager_sell_levels[species] = max(
                    1,
                    int(loaded_manager_levels[species])
                )

        loaded_manager_items = data.get(
            "manager_lifetime_items_sold", {}
        )
        loaded_manager_credits = data.get(
            "manager_lifetime_credits_earned", {}
        )
        loaded_manager_activity = data.get(
            "manager_last_activity", {}
        )
        for species in MANAGERS:
            self.manager_lifetime_items_sold[species] = int(
                loaded_manager_items.get(species, 0)
            )
            self.manager_lifetime_credits_earned[species] = float(
                loaded_manager_credits.get(species, 0.0)
            )
            self.manager_last_activity[species] = (
                loaded_manager_activity.get(
                    species,
                    (
                        "Ready to auto-sell."
                        if species in self.hired_managers
                        else "Waiting to be hired."
                    )
                )
            )

        self.player_manager_species = data.get(
            "player_manager_species"
        )
        if self.player_manager_species not in MANAGERS:
            self.player_manager_species = None
        self.player_manager_autosell_unlocked = bool(
            data.get(
                "player_manager_autosell_unlocked",
                False
            )
        )
        self.first_serum_available_for_player = bool(
            data.get(
                "first_serum_available_for_player",
                self.tf_serum > 0
            )
        )

        self.farm_resource_icon_scale.set(
            int(data.get("farm_resource_icon_scale", 100))
        )

        loaded_day_length = int(data.get("day_length_seconds", 600))
        if loaded_day_length not in (300, 600, 900, 1200, 1800):
            loaded_day_length = 600
        self.day_length_seconds.set(loaded_day_length)
        self.current_day = max(1, int(data.get("current_day", 1)))
        self.day_elapsed_seconds = max(
            0.0,
            float(data.get("day_elapsed_seconds", 0.0))
        )
        # Old or edited saves cannot leave the clock outside the chosen day.
        self.day_elapsed_seconds %= loaded_day_length
        self.daily_production_totals = {
            str(name): float(amount)
            for name, amount in data.get("daily_production_totals", {}).items()
        }
        self.daily_member_production = {
            str(key): {
                str(name): float(amount)
                for name, amount in values.items()
            }
            for key, values in data.get("daily_member_production", {}).items()
            if isinstance(values, dict)
        }
        self.daily_crop_harvests = {
            str(name): float(amount)
            for name, amount in data.get("daily_crop_harvests", {}).items()
        }
        self.daily_crop_sales = {
            str(resource): {
                "amount": float(values.get("amount", 0.0)),
                "credits": float(values.get("credits", 0.0))
            }
            for resource, values in data.get("daily_crop_sales", {}).items()
            if isinstance(values, dict)
        }
        self.daily_member_harvests = {
            str(key): {
                str(name): float(amount)
                for name, amount in values.items()
            }
            for key, values in data.get("daily_member_harvests", {}).items()
            if isinstance(values, dict)
        }
        self.harvest_assignment_index = max(
            0,
            int(data.get("harvest_assignment_index", 0))
        )
        self.end_of_day_report_open = False

        self.farm_tours_level = max(0, int(data.get("farm_tours_level", 0)))
        self.volunteer_pool_day = max(
            1, int(data.get("volunteer_pool_day", self.current_day))
        )
        self.volunteer_reshuffle_week = max(
            0, int(data.get("volunteer_reshuffle_week", 0))
        )
        self.unlocked_achievements = set(
            data.get("unlocked_achievements", [])
        )
        self.lifetime_resource_sales = {
            str(name): int(amount)
            for name, amount in data.get("lifetime_resource_sales", {}).items()
        }
        self.lifetime_livestream_credits = max(
            0.0, float(data.get("lifetime_livestream_credits", 0.0))
        )
        start_day = data.get("man_milk_production_start_day")
        self.man_milk_production_start_day = (
            max(1, int(start_day))
            if start_day is not None
            else None
        )
        self.bimbosian_contact_unlocked = bool(
            data.get("bimbosian_contact_unlocked", False)
        )
        self.bimbosian_event_discovered = bool(
            data.get("bimbosian_event_discovered", self.bimbosian_contact_unlocked)
        )
        if "Bimbosian" in self.hired_managers:
            self.bimbosian_contact_unlocked = True
            self.bimbosian_event_discovered = True
        self.bimbosian_event_window = None

        # Restore the current Mothership manifest when possible. Old saves do
        # not contain these keys; they simply receive a fresh manifest once the
        # Queen has been hired.
        self.bimbosian_hire_offers_day = max(
            0, int(data.get("bimbosian_hire_offers_day", 0))
        )
        valid_bimbosian_portraits = set(NATIVE_BIMBOSIAN_PORTRAITS)
        self.bimbosian_hire_offers = []
        for raw_offer in data.get("bimbosian_hire_offers", []):
            if not isinstance(raw_offer, dict):
                continue
            name = str(raw_offer.get("name", "")).strip()
            portrait = str(raw_offer.get("portrait", "")).strip()
            try:
                cost = int(raw_offer.get("cost", 100))
            except (TypeError, ValueError):
                continue
            if (
                name
                and portrait in valid_bimbosian_portraits
                and 100 <= cost <= 500
            ):
                self.bimbosian_hire_offers.append(
                    {
                        "name": name,
                        "portrait": portrait,
                        "cost": cost
                    }
                )

        try:
            self.seed_recovery_level = max(0, min(10, int(data.get("seed_recovery_level", 0))))
        except (TypeError, ValueError, OverflowError):
            self.seed_recovery_level = 0
        farm_data = data.get("farm_plot_system")
        if not isinstance(farm_data, dict):
            # Backward compatibility with saves created while the crop system
            # still used its temporary test-era save key.
            farm_data = data.get("test_farm_system")
        if isinstance(farm_data, dict):
            for crop in ('Wheat', 'Cocoa', 'Garlic', 'Rice', 'Sunflower', 'Sugar Beet', 'Potato', 'Onion', 'Tomato', 'Lettuce', 'Cucumber'):
                self.crop_seed_inventory[crop] = 3
            seed_data = farm_data.get("seed_inventory", {})
            harvested_data = farm_data.get("harvested", {})
            if isinstance(seed_data, dict):
                for crop_name in self.crop_definitions:
                    try:
                        self.crop_seed_inventory[crop_name] = max(
                            0,
                            int(seed_data.get(crop_name, self.crop_seed_inventory[crop_name]))
                        )
                    except (TypeError, ValueError):
                        pass
            if isinstance(harvested_data, dict):
                for crop_name in self.crop_definitions:
                    try:
                        self.harvested_crops[crop_name] = max(
                            0,
                            int(harvested_data.get(crop_name, 0))
                        )
                    except (TypeError, ValueError):
                        pass

            try:
                self.crop_plots_owned = max(
                    1,
                    int(farm_data.get("plots_owned", 1))
                )
            except (TypeError, ValueError):
                self.crop_plots_owned = 1

            saved_plots = farm_data.get("plots", [])
            saved_plot_count = (
                len(saved_plots)
                if isinstance(saved_plots, list)
                else 0
            )
            self.ensure_crop_plot_capacity(
                max(self.crop_plots_owned, saved_plot_count)
            )

            if isinstance(saved_plots, list):
                for index in range(len(saved_plots)):
                    saved_plot = saved_plots[index]
                    if not isinstance(saved_plot, dict):
                        continue
                    crop_name = saved_plot.get("crop")
                    if crop_name not in self.crop_definitions:
                        crop_name = None
                    elapsed = 0.0
                    ready = False
                    if crop_name is not None:
                        duration = self.crop_definitions[crop_name]["duration"]
                        try:
                            elapsed = max(
                                0.0,
                                min(duration, float(saved_plot.get("elapsed", 0.0)))
                            )
                        except (TypeError, ValueError):
                            elapsed = 0.0
                        ready = bool(
                            saved_plot.get("ready", False)
                            or elapsed >= duration
                        )
                    self.crop_plots[index] = crop_growth.restore({
                        "crop": crop_name,
                        "elapsed": elapsed,
                        "ready": ready,
                        "auto_replant": bool(saved_plot.get("auto_replant", False))
                    }, saved_plot)
        else:
            # Backward compatibility with the original single-plot Hay Grass prototype.
            plot_data = data.get("test_farm_plot", {})
            if isinstance(plot_data, dict):
                try:
                    self.crop_seed_inventory["Hay Grass"] = max(
                        0,
                        int(plot_data.get("hay_seeds", 10))
                    )
                except (TypeError, ValueError):
                    self.crop_seed_inventory["Hay Grass"] = 10
                try:
                    self.harvested_crops["Hay Grass"] = max(
                        0,
                        int(plot_data.get("harvested_hay", 0))
                    )
                except (TypeError, ValueError):
                    self.harvested_crops["Hay Grass"] = 0

                if bool(plot_data.get("planted", False)):
                    duration = self.crop_definitions["Hay Grass"]["duration"]
                    try:
                        elapsed = max(
                            0.0,
                            min(duration, float(plot_data.get("elapsed", 0.0)))
                        )
                    except (TypeError, ValueError):
                        elapsed = 0.0
                    self.crop_plots[0] = {
                        "crop": "Hay Grass",
                        "elapsed": elapsed,
                        "ready": bool(
                            plot_data.get("ready", False)
                            or elapsed >= duration
                        ),
                        "auto_replant": False
                    }

        # Migration from the short-lived research/Harvesting test patch
        # that stored its farm plots at the save root.
        if not isinstance(farm_data, dict):
            legacy_multi_plots = data.get("farm_plots", [])
            if isinstance(legacy_multi_plots, list) and legacy_multi_plots:
                try:
                    self.crop_plots_owned = max(
                        1,
                        int(data.get("max_farm_plots", len(legacy_multi_plots)))
                    )
                except (TypeError, ValueError):
                    self.crop_plots_owned = 1

                self.ensure_crop_plot_capacity(
                    max(self.crop_plots_owned, len(legacy_multi_plots))
                )

                legacy_seed_data = data.get("seed_inventory", {})
                if isinstance(legacy_seed_data, dict):
                    for legacy_name, amount in legacy_seed_data.items():
                        crop_name = "Carrot" if legacy_name == "Carrots" else legacy_name
                        if crop_name in self.crop_seed_inventory:
                            try:
                                self.crop_seed_inventory[crop_name] = max(
                                    0,
                                    int(amount)
                                )
                            except (TypeError, ValueError):
                                pass

                for index in range(len(legacy_multi_plots)):
                    raw_plot = legacy_multi_plots[index]
                    if not isinstance(raw_plot, dict):
                        continue

                    crop_name = raw_plot.get("crop")
                    if crop_name == "Carrots":
                        crop_name = "Carrot"
                    if crop_name not in self.crop_definitions:
                        crop_name = None

                    duration = (
                        float(self.crop_definitions[crop_name]["duration"])
                        if crop_name in self.crop_definitions
                        else 60.0
                    )
                    try:
                        elapsed = max(
                            0.0,
                            min(
                                duration,
                                float(raw_plot.get("progress", 0.0))
                            )
                        )
                    except (TypeError, ValueError):
                        elapsed = 0.0

                    self.crop_plots[index] = {
                        "crop": crop_name,
                        "elapsed": elapsed,
                        "ready": (
                            bool(raw_plot.get("ready", False))
                            if crop_name
                            else False
                        ),
                        "auto_replant": bool(
                            raw_plot.get("auto_replant", False)
                        )
                    }

        if self.farm_plot_unlocked:
            self.farm_plot_research_level = max(
                self.farm_plot_research_level,
                self.crop_plots_owned
            )

        self._crop_plot_rendered = [None] * self.max_crop_plots

        self.volunteers = [
            self.deserialize_volunteer(v)
            for v in data.get("volunteers", [])
            if isinstance(v, dict)
        ]

        self.farm_members = [
            self.deserialize_member(m)
            for m in data.get("farm_members", [])
            if isinstance(m, dict)
        ]

        player_data = data.get("player_member")
        self.player_member = (
            self.deserialize_member(player_data)
            if isinstance(player_data, dict)
            else None
        )

        # Production is derived from current research rather than trusted from
        # the save. This migrates older saves to the universal-Labor and
        # species-lactation rules immediately.
        self.sync_lactation_production()

        # Repair Player-Manager identity before rebuilding the Managers tab.
        # This makes old saves immediately show Activate Auto-Sell instead
        # of incorrectly falling back to Hire.
        self.sync_player_manager_identity()

        self.selected_volunteer_index = None
        self.last_tick = time.time()
        self.last_auto_sell = time.time()

        # Rebuild/refresh the saved daily Volunteer pool. An empty saved
        # list is meaningful: that day's pool may already have been consumed.
        if self.volunteer_pool_day != self.current_day:
            self.start_new_volunteer_day()
        else:
            self.ensure_volunteer_button_count(len(self.volunteers))
            self.refresh_volunteer_buttons()
            self.selected_volunteer_label.config(text="No volunteer selected.")
            self.update_volunteer_pool_ui()

        self.sync_lactation_production()
        self.refresh_lactation_resource_ui()
        self.apply_farm_resource_icon_scale()
        self.update_day_display()
        self.render_player_card()
        self.refresh_cheese_unlock_ui()
        self.refresh_farm_members()
        self.refresh_bimbosian_hire_tab_visibility()
        self.refresh_honey_bee_form_menu()
        if hasattr(self, "crop_plot_canvases"):
            self.update_crop_ui(force=True)
        self.update_ui()

    def load_game_from_path(self, path):
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)

        if not isinstance(data, dict):
            raise ValueError("Save file does not contain valid game data.")

        self.apply_loaded_save_data(data)

    def get_save_browser_entries(self):
        """Return readable Trans-Farm saves plus lightweight player metadata."""
        self.ensure_save_directory()
        entries = []
        try:
            filenames = sorted(os.listdir(SAVE_DIR), key=natural_sort_key)
        except OSError:
            return entries

        for filename in filenames:
            if not filename.lower().endswith(".json"):
                continue
            path = os.path.join(SAVE_DIR, filename)
            if not os.path.isfile(path):
                continue
            try:
                with open(path, "rb") as handle:
                    raw = handle.read()
                data = json.loads(raw.decode('utf-8'))
                if not isinstance(data, dict):
                    continue
                player = data.get("player_member")
                player = player if isinstance(player, dict) else {}
                entries.append({
                    "path": path,
                    "filename": filename, "stamp": tf_controls.stamp(raw),
                    "player_name": player.get("current_name") or "No Player",
                    "form_name": player.get("form_name") or "",
                    "gender": player.get("current_gender") or "",
                    "portrait": player.get("portrait") or "",
                    "day": data.get("current_day", data.get("day", "?")),
                    "credits": data.get("credits", 0),
                })
            except (OSError, json.JSONDecodeError, TypeError, ValueError):
                # Keep damaged/foreign JSON out of the visual save list.
                continue
        return entries

    def open_save_browser(self, parent=None, on_loaded=None, delete_only=False):
        """Open the in-game save-file page and show each save's Player icon."""
        entries = self.get_save_browser_entries()
        if not entries:
            messagebox.showinfo(
                "Save Files",
                "No Trans-Farm save files were found.",
                parent=parent or self.root
            )
            return False

        browser = tk.Toplevel(parent or self.root)
        browser.title("Trans-Farm — Save Files")
        browser.configure(bg=self.colors["background"])
        browser.geometry("760x650")
        browser.minsize(620, 440)
        browser.transient(parent or self.root)

        header = tk.Frame(browser, bg=self.colors["panel_dark"], padx=16, pady=12)
        header.pack(fill="x")
        tk.Label(
            header, text="Delete Save" if delete_only else "Save Files", bg=self.colors["panel_dark"],
            fg=self.colors["text"], font=("Arial", 18, "bold")
        ).pack(anchor="w")
        feedback = tk.Label(header, text="Delete Save moves the selected file to the Deleted folder after confirmation.",
            bg=self.colors["panel_dark"], fg=self.colors["cream"], wraplength=550, justify="left")
        feedback.pack(anchor="w", pady=(3,0))

        body = tk.Frame(browser, bg=self.colors["background"])
        body.pack(fill="both", expand=True, padx=12, pady=12)
        canvas = tk.Canvas(body, bg=self.colors["background"], highlightthickness=0)
        scrollbar = ttk.Scrollbar(body, orient="vertical", command=canvas.yview)
        list_frame = tk.Frame(canvas, bg=self.colors["background"])
        list_window = canvas.create_window((0, 0), window=list_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        list_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(list_window, width=e.width))

        def load_entry(entry):
            try:
                self.load_game_from_path(entry["path"])
            except (OSError, json.JSONDecodeError, TypeError, ValueError, KeyError) as exc:
                messagebox.showerror(
                    "Load Failed", f"Could not load that save:\n{exc}", parent=browser
                )
                return
            browser.destroy()
            if on_loaded is not None:
                on_loaded(entry["path"])
            else:
                messagebox.showinfo(
                    "Game Loaded",
                    "Your Trans-Farm save was loaded successfully.",
                    parent=self.root
                )

        for entry in entries:
            card = tk.Frame(
                list_frame, bg=self.colors["cream"], padx=8, pady=8,
                highlightthickness=2, highlightbackground=self.colors["gold"]
            )
            card.pack(fill="x", pady=5)

            portrait = None
            if entry["portrait"]:
                try:
                    portrait = self.load_photo(entry["portrait"], target_size=86)
                except (OSError, tk.TclError, ValueError):
                    portrait = None

            if portrait is not None:
                icon = tk.Label(card, image=portrait, bg=self.colors["cream"])
                icon.image = portrait
            else:
                icon = tk.Label(
                    card, text="?", width=5, height=2,
                    bg=self.colors["panel"], fg=self.colors["text"],
                    font=("Arial", 20, "bold")
                )
            icon.pack(side="left", padx=(0, 10))

            tf_controls.save_actions(self,card,entry,load_entry,SAVE_DIR,GAME_TITLE,feedback,delete_only)
            info = tk.Frame(card, bg=self.colors["cream"])
            info.pack(side="left", fill="both", expand=True)
            tk.Label(
                info, text=entry["player_name"], bg=self.colors["accent"],
                fg="white", font=("Arial", 11, "bold"), anchor="w", padx=6, pady=2
            ).pack(fill="x")
            identity = " • ".join(
                value for value in (entry["form_name"], entry["gender"]) if value
            ) or "Player not created"
            tk.Label(
                info,
                text=f"{identity}\n{entry['filename']}\nDay {entry['day']} • {self.format_number(entry['credits'])} Credits",
                bg=self.colors["cream"], fg=self.colors["dark_text"],
                font=("Arial", 9), justify="left", anchor="w"
            ).pack(fill="x", pady=(4, 0))

        tk.Button(
            browser, text="Close", command=browser.destroy,
            bg=self.colors["orange"], fg="white", font=("Arial", 10, "bold"),
            padx=18, pady=6
        ).pack(pady=(0, 12))
        return True

    def load_game_dialog(self):
        return self.open_save_browser(parent=self.root)

    def offer_load_save_on_startup(self):
        """
        On startup, offer to load a save if data/saves contains JSON saves.
        Choosing No immediately starts a new game.
        """
        self.ensure_save_directory()

        try:
            saves = sorted(
                [
                    name
                    for name in os.listdir(SAVE_DIR)
                    if name.lower().endswith(".json")
                ]
            )
        except OSError:
            saves = []

        if not saves:
            return False

        wants_load = messagebox.askyesno(
            "Load Saved Game?",
            (
                "Saved Trans-Farm games were found.\n\n"
                "Would you like to load a save?"
            ),
            parent=self.root
        )

        if not wants_load:
            return False

        return self.load_game_dialog()

    # ========================================================
    # IMAGE LOADER
    # ========================================================
    def load_photo(self, filename, subsample=1, target_size=None):
        # Loading performance update v1
        size = max(1, round(320 / max(1, subsample))) if target_size is None else max(1, int(target_size))
        key = (filename, size)
        if key in self.image_cache:
            return self.image_cache[key]
        try:
            from PIL import Image, ImageTk
        except ImportError:
            return self._legacy_load_photo(filename, subsample, target_size)
        path = os.path.join(ASSET_DIR, *filename.replace("\\", "/").split("/"))
        # Farmhands portrait fix v3
        from PIL import ImageOps
        try:
            with Image.open(path) as source:
                resized = ImageOps.pad(source.convert("RGBA"), (size, size),
                                       method=Image.Resampling.NEAREST, color=(0, 0, 0, 0))
        except (OSError, ValueError) as problem:
            if not filename.replace(chr(92), "/").lower().startswith("farmhand/"):
                raise
            print("Unavailable Farmhand portrait:", path, problem)
            from PIL import ImageDraw
            resized = Image.new("RGBA", (size, size), "#42394e")
            pen = ImageDraw.Draw(resized)
            pen.ellipse((size*.32,size*.14,size*.68,size*.50), fill="#dfc6ec")
            pen.ellipse((size*.16,size*.55,size*.84,size*1.15), fill="#dfc6ec")
        photo = ImageTk.PhotoImage(resized, master=self.root)
        self.image_cache[key] = photo
        return photo

    def _legacy_load_photo(
        self,
        filename,
        subsample=1,
        target_size=None
    ):
        """
        Load a square image at the UI size expected by the original assets.

        Existing calls use ``subsample`` to describe the intended display
        size (the original art was 320x320). New square PNGs may therefore
        be any resolution: 256x256, 768x768, 1024x1024, etc. They are
        automatically scaled to the same on-screen size.

        Tk PhotoImage supports integer zoom/subsample operations, so the
        loader first zooms when necessary and then subsamples to obtain the
        closest possible target size without adding an external dependency.
        """
        if target_size is None:
            target_size = max(1, round(320 / max(1, subsample)))
        else:
            target_size = max(1, int(target_size))

        key = (
            filename,
            target_size
        )

        if key not in self.image_cache:
            path = os.path.join(
                ASSET_DIR,
                *filename.replace("\\", "/").split("/")
            )

            if not os.path.exists(path):
                raise FileNotFoundError(
                    "Missing portrait asset:\n"
                    + path
                )

            image = tk.PhotoImage(file=path)
            width = image.width()
            height = image.height()

            # Fit rectangular portraits into the original square card.
            width = max(width, height)
            if width != target_size:
                # Choose integer zoom/subsample values whose ratio most
                # closely matches target_size / width.
                best_zoom = 1
                best_subsample = 1
                best_error = abs(width - target_size)

                # A modest search handles common square asset sizes while
                # keeping image loading quick.
                for zoom in range(1, 17):
                    ideal_subsample = max(
                        1,
                        round((width * zoom) / target_size)
                    )
                    for sample in {
                        max(1, ideal_subsample - 1),
                        ideal_subsample,
                        ideal_subsample + 1
                    }:
                        result_size = (width * zoom) / sample
                        error = abs(result_size - target_size)
                        if error < best_error:
                            best_error = error
                            best_zoom = zoom
                            best_subsample = sample

                if best_zoom > 1:
                    image = image.zoom(
                        best_zoom,
                        best_zoom
                    )
                if best_subsample > 1:
                    image = image.subsample(
                        best_subsample,
                        best_subsample
                    )

            self.image_cache[key] = image

        return self.image_cache[key]

    # ========================================================
    # MAIN UI
    # ========================================================

    def load_loading_splash_image(self, index):
        """Fit each splash inside a fixed viewport without stretching."""
        if index in self.loading_splash_cache:
            return self.loading_splash_cache[index]
        if not 0 <= index < len(self.loading_splash_paths):
            return None
        path = self.loading_splash_paths[index]
        if not os.path.exists(path):
            return None
        width, height = self.loading_image_size
        try:
            from PIL import Image, ImageTk
        except ImportError:
            image = tk.PhotoImage(file=path)
            factor = max(1, math.ceil(image.width() / width), math.ceil(image.height() / height))
            if factor > 1:
                image = image.subsample(factor, factor)
        else:
            with Image.open(path) as source:
                fitted = source.convert("RGBA")
                fitted.thumbnail((width, height), Image.Resampling.LANCZOS)
            image = ImageTk.PhotoImage(fitted, master=self.root)
        self.loading_splash_cache[index] = image
        return image


    def set_loading_splash(self, index):
        """Swap the displayed loading image while preserving its Tk reference."""
        if not hasattr(self, "loading_splash_label"):
            return

        image = self.load_loading_splash_image(index)
        if image is None:
            return

        self.loading_current_splash_index = index
        self.loading_image = image
        self.loading_splash_label.configure(image=image)
        self.loading_splash_label.image = image

    def schedule_loading_splash_rotation(self):
        """Advance to the next loading splash every ten seconds."""
        try:
            if not self.loading_window.winfo_exists():
                return
            self.loading_rotation_job = self.loading_window.after(
                10000,
                self.rotate_loading_splash
            )
        except tk.TclError:
            pass

    def rotate_loading_splash(self, event=None):
        """Show a random available splash, avoiding the current image."""
        try:
            if not self.loading_window.winfo_exists():
                return
        except tk.TclError:
            return

        current = getattr(self, "loading_current_splash_index", -1)
        candidates = [index for index, path in enumerate(self.loading_splash_paths)
                      if index != current and os.path.isfile(path)]
        random.shuffle(candidates)
        for index in candidates:
            try:
                self.set_loading_splash(index)
            except (OSError, ValueError, tk.TclError):
                # Skip a missing or unreadable image without blocking startup.
                continue
            if self.loading_current_splash_index == index:
                break
        return "break"

    def fade_loading_splash(self, next_index, step, direction):
        """Fade out, swap the splash, then fade back in."""
        try:
            if not self.loading_window.winfo_exists():
                return
        except tk.TclError:
            return

        fade_steps = 10
        minimum_alpha = 0.15

        if direction == "out":
            progress = min(1.0, step / fade_steps)
            alpha = 1.0 - ((1.0 - minimum_alpha) * progress)
            try:
                self.loading_window.attributes("-alpha", alpha)
            except tk.TclError:
                # Platforms without alpha support still get the timed swap.
                if step >= fade_steps:
                    self.set_loading_splash(next_index)
                    self.schedule_loading_splash_rotation()
                    return

            if step >= fade_steps:
                self.set_loading_splash(next_index)
                self.loading_fade_job = self.loading_window.after(
                    50,
                    lambda: self.fade_loading_splash(
                        next_index,
                        fade_steps,
                        "in"
                    )
                )
            else:
                self.loading_fade_job = self.loading_window.after(
                    50,
                    lambda: self.fade_loading_splash(
                        next_index,
                        step + 1,
                        "out"
                    )
                )
            return

        progress = max(0.0, min(1.0, step / fade_steps))
        alpha = minimum_alpha + ((1.0 - minimum_alpha) * (1.0 - progress))
        try:
            self.loading_window.attributes("-alpha", alpha)
        except tk.TclError:
            self.schedule_loading_splash_rotation()
            return

        if step <= 0:
            try:
                self.loading_window.attributes("-alpha", 1.0)
            except tk.TclError:
                pass
            self.schedule_loading_splash_rotation()
        else:
            self.loading_fade_job = self.loading_window.after(
                50,
                lambda: self.fade_loading_splash(
                    next_index,
                    step - 1,
                    "in"
                )
            )

    def create_loading_screen(self):
        """Show a responsive startup screen while the main Tk UI is built."""
        self.root.withdraw()

        loading = tk.Toplevel(self.root)
        self.loading_window = loading
        loading.overrideredirect(True)
        loading.configure(bg=self.colors["panel_dark"])
        # Splash viewport v2: fixed for this screen, independent of image size.
        self.loading_window_size = (
            min(960, int(loading.winfo_screenwidth() * 0.85)),
            min(800, int(loading.winfo_screenheight() * 0.85))
        )
        self.loading_image_size = (self.loading_window_size[0], max(1, self.loading_window_size[1] - 220))
        loading.resizable(False, False)

        self.loading_splash_paths = [
            os.path.join(
                ASSET_DIR,
                "UI",
                f"loading_splash_{index}.png"
            )
            for index in range(1, 10)
        ]
        self.loading_splash_cache = {}
        self.loading_rotation_job = None
        self.loading_fade_job = None
        self.loading_image = None
        # Random on startup; clicking the image chooses another splash.
        self.loading_current_splash_index = -1
        first_image = None
        image_frame = tk.Frame(loading, bg="black", width=self.loading_image_size[0],
                               height=self.loading_image_size[1])
        image_frame.pack(fill="x")
        image_frame.pack_propagate(False)
        self.loading_splash_label = tk.Label(
            image_frame,
            image=first_image if first_image is not None else "",
            bg="black"
        )
        self.loading_splash_label.pack(fill="both", expand=True)
        self.loading_splash_label.configure(cursor="hand2")
        self.loading_splash_label.bind("<Button-1>", self.rotate_loading_splash)
        self.rotate_loading_splash()

        controls = tk.Frame(
            loading,
            bg=self.colors["panel_dark"],
            padx=18,
            pady=14
        )
        controls.pack(fill="x")

        self.loading_status_label = tk.Label(
            controls,
            text="Starting Trans-Farm...",
            bg=self.colors["panel_dark"],
            fg=self.colors["text"],
            font=("Arial", 10, "bold"),
            anchor="w"
        )
        self.loading_status_label.pack(fill="x", pady=(0, 7))

        self.loading_progress_canvas = tk.Canvas(
            controls,
            height=22,
            bg=self.colors["background"],
            highlightthickness=1,
            highlightbackground=self.colors["gold"]
        )
        self.loading_progress_canvas.pack(fill="x")

        self.loading_percent_label = tk.Label(
            controls,
            text="0% • Click the picture for another splash",
            bg=self.colors["panel_dark"],
            fg=self.colors["accent_light"],
            font=("Arial", 9, "bold")
        )
        self.loading_percent_label.pack(pady=(5, 0))

        def center_loading_screen():
            """Keep the splash centered on the user's current screen."""
            try:
                loading.update_idletasks()
                width, height = self.loading_window_size
                screen_w = loading.winfo_screenwidth()
                screen_h = loading.winfo_screenheight()
                x = max(0, (screen_w - width) // 2)
                y = max(0, (screen_h - height) // 2)
                loading.geometry(f"{width}x{height}+{x}+{y}")
            except tk.TclError:
                pass

        # Center immediately and again after mapping. On Windows, Tk can
        # briefly replace Toplevel coordinates while the window first appears.
        center_loading_screen()
        loading.update()
        center_loading_screen()
        loading.after_idle(center_loading_screen)
        loading.after(75, center_loading_screen)
        loading.lift()

        # Image changes are user-controlled; no automatic rotation timer.
        self.set_loading_progress(2, "Preparing game state...")

    def set_loading_progress(self, percent, message):
        """Advance the startup meter and let Tk repaint immediately."""
        if not hasattr(self, "loading_window"):
            return

        try:
            if not self.loading_window.winfo_exists():
                return

            percent = max(0, min(100, int(percent)))
            self.loading_status_label.config(text=message)
            self.loading_percent_label.config(text=f"{percent}% • Click the picture for another splash")

            self.loading_window.update_idletasks()
            width = max(1, self.loading_progress_canvas.winfo_width())
            height = max(1, self.loading_progress_canvas.winfo_height())

            self.loading_progress_canvas.delete("progress")
            fill_width = int(width * (percent / 100.0))
            if fill_width > 0:
                self.loading_progress_canvas.create_rectangle(
                    0,
                    0,
                    fill_width,
                    height,
                    fill=self.colors["accent"],
                    outline="",
                    tags="progress"
                )

            # Explicit update keeps the loading window responsive while
            # expensive Tk image/widget creation continues on the UI thread.
            self.loading_window.update()
        except tk.TclError:
            pass

    def build_ui_with_loading(self):
        """
        Construct the large interface in stages.

        Tk widgets and PhotoImage objects must be created on Tk's main thread,
        so startup work is staged rather than placed in an unsafe worker
        thread. The loading window repaints between stages.
        """
        self.set_loading_progress(6, "Building game frame...")

        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(0, weight=1)

        self.game_shell = tk.Frame(
            self.root,
            bg=self.colors["background"],
            highlightthickness=4,
            highlightbackground=self.colors["gold"],
            highlightcolor=self.colors["gold"]
        )
        self.game_shell.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=4,
            pady=4
        )
        self.game_shell.grid_columnconfigure(1, weight=1)
        self.game_shell.grid_rowconfigure(3, weight=1)

        self.set_loading_progress(12, "Building game controls...")
        self.build_game_menu_bar()

        self.set_loading_progress(20, "Loading farm banner...")
        self.build_top_banner()

        self.set_loading_progress(32, "Loading resource bar...")
        self.build_header()

        self.set_loading_progress(46, "Building volunteer panel...")
        self.build_left_panel()

        self.set_loading_progress(60, "Building farm management...")
        self.build_center_panel()

        self.set_loading_progress(72, "Loading tabs and game assets...")
        self.build_right_panel()

        self.set_loading_progress(92, "Finishing interface layout...")
        self.root.update_idletasks()

    def finish_loading_screen(self):
        """Wait for Start Game or a successfully loaded save."""
        self.set_loading_progress(100, "Ready — choose Start Game or Load Game.")
        self.startup_save_loaded = False
        ready = tk.BooleanVar(master=self.loading_window, value=False)
        actions = tk.Frame(self.loading_window, bg=self.colors["panel_dark"])
        actions.pack(fill="x", padx=18, pady=(0, 12))

        def load_saved_game():
            def startup_load_complete(path):
                self.startup_save_loaded = True
                ready.set(True)

            self.open_save_browser(
                parent=self.loading_window,
                on_loaded=startup_load_complete
            )


        tk.Button(actions, text="Start Game", command=lambda: ready.set(True),
                  bg=self.colors["accent"], fg="white", font=("Arial", 12, "bold"),
                  padx=18, pady=7).pack(side="left", fill="x", expand=True, padx=4)
        self.ensure_save_directory()
        try:
            has_saves = any(name.lower().endswith(".json") and os.path.isfile(os.path.join(SAVE_DIR, name))
                            for name in os.listdir(SAVE_DIR))
        except OSError:
            has_saves = False
        if has_saves:
            tk.Button(actions, text="Load Game", command=load_saved_game,
                      bg=self.colors["blue"], fg="white", font=("Arial", 12, "bold"),
                      padx=18, pady=7).pack(side="left", fill="x", expand=True, padx=4)
        self.loading_window.wait_variable(ready)
        for job_name in ("loading_rotation_job", "loading_fade_job"):
            job = getattr(self, job_name, None)
            if job is not None:
                try:
                    self.loading_window.after_cancel(job)
                except tk.TclError:
                    pass
                setattr(self, job_name, None)
        self.loading_window.destroy()
        self.last_tick = time.time()
        self.last_auto_sell = self.last_tick
        self.root.deiconify()
        self.root.after_idle(self.apply_window_mode)
        self.root.after(150, self.apply_window_mode)
        self.root.lift()
        self.root.focus_force()


    def build_ui(
        self
    ):
        # Outer in-game border. This sits inside the normal Windows frame,
        # so the game keeps standard minimize/maximize/close behavior.
        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(0, weight=1)

        self.game_shell = tk.Frame(
            self.root,
            bg=self.colors["background"],
            highlightthickness=4,
            highlightbackground=self.colors["gold"],
            highlightcolor=self.colors["gold"]
        )
        self.game_shell.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=4,
            pady=4
        )

        self.game_shell.grid_columnconfigure(1, weight=1)
        self.game_shell.grid_rowconfigure(3, weight=1)

        self.build_game_menu_bar()
        self.build_top_banner()
        self.build_header()
        self.build_left_panel()
        self.build_center_panel()
        self.build_right_panel()

    # Space pause controls v1
    def toggle_game_pause(self):
        self.game_paused = not getattr(self, "game_paused", False)
        self.last_tick = time.time()
        self.last_auto_sell = self.last_tick
        self.pause_button.config(
            text="Resume [Space]" if self.game_paused else "Pause [Space]",
            bg=self.colors["orange"] if self.game_paused else self.colors["accent"]
        )

    def install_pause_keys(self):
        tag = "TransFarmPauseKeys" + str(id(self))
        self._pause_key_down = False
        self._pause_key_release_job = None
        def attach(event=None):
            widget = event.widget if event is not None else self.root
            if widget.winfo_toplevel() != self.root:
                return
            tags = widget.bindtags()
            if tag not in tags:
                widget.bindtags((tag,) + tags)
        def press(event):
            if event.widget.winfo_class() in (
                "Entry", "TEntry", "Text", "Spinbox", "TSpinbox", "TCombobox"
            ):
                return
            if self.root.grab_current() is not None:
                return
            if self._pause_key_release_job is not None:
                self.root.after_cancel(self._pause_key_release_job)
                self._pause_key_release_job = None
            if not self._pause_key_down:
                self._pause_key_down = True
                self.toggle_game_pause()
            return "break"
        def release(event):
            if not self._pause_key_down:
                return
            def clear():
                self._pause_key_down = False
                self._pause_key_release_job = None
            self._pause_key_release_job = self.root.after_idle(clear)
            return "break"
        self.root.bind_class(tag, "<KeyPress-space>", press)
        self.root.bind_class(tag, "<KeyRelease-space>", release)
        self.root.bind_all("<FocusIn>", attach, add="+")
        attach()
        widget = self.root.focus_get()
        if widget is not None:
            attach(type("FocusEvent", (), {"widget": widget})())

    def build_game_menu_bar(self):
        bar = tk.Frame(
            self.game_shell,
            bg=self.colors["panel_dark"],
            height=34
        )
        bar.grid(
            row=0,
            column=0,
            columnspan=3,
            sticky="ew"
        )
        bar.grid_columnconfigure(0, weight=1)

        tk.Label(
            bar,
            text="Trans-Farm",
            bg=self.colors["panel_dark"],
            fg=self.colors["text"],
            font=("Arial", 11, "bold"),
            padx=10,
            pady=5
        ).grid(
            row=0,
            column=0,
            sticky="w"
        )

        options_button = tk.Menubutton(
            bar,
            text="Options ▾",
            bg=self.colors["accent"],
            fg="white",
            activebackground=self.colors["accent_light"],
            activeforeground="white",
            relief="raised",
            bd=1,
            font=("Arial", 9, "bold"),
            padx=12,
            pady=4
        )
        self.day_display_label = tk.Label(
            bar,
            text="Day 1 • Morning",
            bg=self.colors["panel_dark"],
            fg=self.colors["gold"],
            font=("Arial", 9, "bold"),
            padx=10,
            pady=5
        )
        self.day_display_label.grid(
            row=0,
            column=1,
            padx=(4, 4),
            pady=3
        )

        options_button.grid(
            row=0,
            column=3,
            padx=(4, 4),
            pady=3
        )

        options_menu = tk.Menu(
            options_button,
            tearoff=False,
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            activebackground=self.colors["accent_light"],
            activeforeground="white"
        )
        options_menu.add_checkbutton(
            label="Borderless Window",
            variable=self.borderless_window,
            command=self.apply_window_mode
        )

        resource_scale_menu = tk.Menu(
            options_menu,
            tearoff=False,
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            activebackground=self.colors["accent_light"],
            activeforeground="white"
        )
        for scale_percent in (50, 75, 100, 125, 150, 175, 200):
            resource_scale_menu.add_radiobutton(
                label=f"{scale_percent}%",
                variable=self.farm_resource_icon_scale,
                value=scale_percent,
                command=self.apply_farm_resource_icon_scale
            )

        options_menu.add_cascade(
            label="Farm Resource Item Scale",
            menu=resource_scale_menu
        )

        day_length_menu = tk.Menu(
            options_menu,
            tearoff=False,
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            activebackground=self.colors["accent_light"],
            activeforeground="white"
        )
        for minutes in (5, 10, 15, 20, 30):
            day_length_menu.add_radiobutton(
                label=f"{minutes} minutes",
                variable=self.day_length_seconds,
                value=minutes * 60,
                command=self.update_day_display
            )
        options_menu.add_cascade(
            label="Day Length",
            menu=day_length_menu
        )

        options_menu.add_command(
            label="Tori Tutorial Game Start",
            command=lambda: self.root.after_idle(lambda: _start_tori(self))
        )
        options_menu.add_command(
            label="Reset Tori Tutorial",
            command=lambda: self.root.after_idle(lambda: _start_tori(self,reset=True))
        )
        options_menu.add_command(
            label="How to Play",
            command=self.show_how_to_play_splash
        )
        options_menu.add_separator()
        options_menu.add_command(
            label="Save Game",
            command=self.save_game_dialog
        )
        options_menu.add_command(
            label="Load Game",
            command=self.load_game_dialog
        )
        options_menu.add_command(
            label="Delete Save",
            command=lambda: self.open_save_browser(parent=self.root,delete_only=True)
        )
        options_menu.add_separator()
        options_menu.add_command(
            label="Maximize Window",
            command=self.maximize_game_window
        )
        options_menu.add_command(
            label="Windowed",
            command=self.restore_game_window
        )
        options_menu.add_separator()
        options_menu.add_command(
            label="Exit Game",
            command=self.exit_game
        )
        options_button.configure(menu=options_menu)
        self.options_menu = options_menu

        tk.Button(
            bar,
            text="Exit Game",
            command=self.exit_game,
            bg=self.colors["orange"],
            fg="white",
            activebackground=self.colors["accent"],
            activeforeground="white",
            font=("Arial", 9, "bold"),
            padx=12,
            pady=3
        ).grid(
            row=0,
            column=4,
            padx=(0, 5),
            pady=3
        )

        self.game_paused = False
        self.pause_button = tk.Button(
            bar, text="Pause [Space]", command=self.toggle_game_pause,
            bg=self.colors["accent"], fg="white",
            font=("Arial", 9, "bold"), padx=8, pady=3, takefocus=False
        )
        self.pause_button.grid(row=0, column=2, padx=4, pady=3)
        self.install_pause_keys()

    def get_time_of_day_name(self):
        """Return the quarter-day period for the current calendar position."""
        length = max(1, int(self.day_length_seconds.get()))
        progress = (self.day_elapsed_seconds % length) / length
        if progress < 0.25:
            return "Morning"
        if progress < 0.50:
            return "Afternoon"
        if progress < 0.75:
            return "Evening"
        return "Night"

    def update_day_display(self):
        """Refresh the compact Day / period / countdown display."""
        if not hasattr(self, "day_display_label"):
            return
        length = max(1, int(self.day_length_seconds.get()))
        # Keep elapsed time valid if the player changes Day Length mid-day.
        self.day_elapsed_seconds = min(
            max(0.0, self.day_elapsed_seconds),
            max(0.0, length - 0.001)
        )
        remaining = max(0, int(length - self.day_elapsed_seconds))
        minutes, seconds = divmod(remaining, 60)
        self.day_display_label.config(
            text=(
                f"Day {self.current_day} • {self.get_time_of_day_name()} "
                f"• {minutes:02d}:{seconds:02d}{tf_controls.clock_note(self)}"
            )
        )

    def advance_day_clock(self, delta_time):
        """Advance calendar time while the game is actively running."""
        length = max(1, int(self.day_length_seconds.get()))
        self.day_elapsed_seconds += max(0.0, float(delta_time))
        while self.day_elapsed_seconds >= length:
            self.day_elapsed_seconds -= length
            completed_day = self.current_day
            totals_snapshot = dict(self.daily_production_totals)
            members_snapshot = {
                key: dict(values)
                for key, values in self.daily_member_production.items()
            }
            crop_harvests_snapshot = dict(self.daily_crop_harvests)
            crop_sales_snapshot = {
                resource: dict(values)
                for resource, values in self.daily_crop_sales.items()
            }
            member_harvests_snapshot = {
                key: dict(values)
                for key, values in self.daily_member_harvests.items()
            }

            self.daily_production_totals = {}
            self.daily_member_production = {}
            self.daily_crop_harvests = {}
            self.daily_crop_sales = {}
            self.daily_member_harvests = {}

            self.current_day += 1
            self.start_new_volunteer_day()
            self.show_end_of_day_report(
                completed_day,
                totals_snapshot,
                members_snapshot,
                crop_harvests_snapshot,
                crop_sales_snapshot,
                member_harvests_snapshot
            )
        self.update_day_display()

    def apply_farm_resource_icon_scale(self):
        """Immediately resize the top farm-resource icons."""
        if not hasattr(self, "top_bar_icon_labels"):
            return

        scale_percent = self.farm_resource_icon_scale.get()
        base_icon_size = 52
        icon_size = max(
            24,
            round(base_icon_size * scale_percent / 100)
        )

        for title, label in self.top_bar_icon_labels.items():
            filename = self.top_bar_icon_files.get(title)
            if not filename:
                continue

            try:
                icon = self.load_photo(
                    filename,
                    target_size=icon_size
                )
                self.top_bar_icons[title] = icon
                label.configure(image=icon)
                label.image = icon
            except (tk.TclError, ValueError):
                pass

        # Recalculate fixed card dimensions after the icons change size.
        try:
            self.root.update_idletasks()
        except tk.TclError:
            pass

        if hasattr(self, "resource_header_canvas"):
            self._resource_header_layout_signature = None
            self.reflow_resource_header(
                self.resource_header_canvas.winfo_width()
            )

    def apply_window_mode(self):
        """Apply the Borderless Window option safely on Windows/Tk."""
        borderless = bool(self.borderless_window.get())

        try:
            self.root.update_idletasks()

            if borderless:
                # Tk/Windows applies overrideredirect most reliably from a
                # normal state. Then size the client area to the full screen.
                try:
                    self.root.state("normal")
                except tk.TclError:
                    pass

                self.root.overrideredirect(True)

                screen_width = self.root.winfo_screenwidth()
                screen_height = self.root.winfo_screenheight()
                self.root.geometry(
                    f"{screen_width}x{screen_height}+0+0"
                )

                self.root.lift()
                self.root.focus_force()
            else:
                # Restore native Windows borders/title bar, then maximize so
                # turning Borderless off still uses the available desktop.
                self.root.overrideredirect(False)
                self.root.update_idletasks()

                def restore_native_maximized():
                    try:
                        self.root.state("zoomed")
                    except tk.TclError:
                        try:
                            self.root.attributes("-zoomed", True)
                        except tk.TclError:
                            pass

                self.root.after_idle(restore_native_maximized)
                self.root.after(100, restore_native_maximized)

        except tk.TclError:
            pass

    def maximize_game_window(self):
        # Maximizing with Borderless enabled means filling the whole screen.
        if self.borderless_window.get():
            self.apply_window_mode()
            return

        try:
            self.root.state("zoomed")
        except tk.TclError:
            try:
                self.root.attributes("-zoomed", True)
            except tk.TclError:
                pass

    def restore_game_window(self):
        # Windowed mode requires native window decorations.
        if self.borderless_window.get():
            self.borderless_window.set(False)
            try:
                self.root.overrideredirect(False)
            except tk.TclError:
                pass

        try:
            self.root.state("normal")
            self.root.geometry("1500x1050")
        except tk.TclError:
            try:
                self.root.attributes("-zoomed", False)
            except tk.TclError:
                pass

    def exit_game(self):
        if messagebox.askyesno(
            "Exit Trans-Farm",
            "Exit the game?"
        ):
            self.root.destroy()

    def build_top_banner(self):
        """Show the exact 1920x225 banner without resizing game content."""
        banner_host = tk.Frame(
            self.game_shell,
            bg=self.colors["background"],
            height=112
        )
        banner_host.grid(
            row=1,
            column=0,
            columnspan=3,
            sticky="ew"
        )
        banner_host.grid_propagate(False)

        banner_path = os.path.join(
            ASSET_DIR,
            "UI",
            "trans_farm_top_banner.png"
        )

        try:
            self.top_banner_image = tk.PhotoImage(file=banner_path)
            tk.Label(
                banner_host,
                image=self.top_banner_image,
                bg=self.colors["background"],
                bd=0,
                highlightthickness=0
            ).place(
                relx=0.5,
                rely=0.5,
                anchor="center"
            )
        except tk.TclError:
            tk.Label(
                banner_host,
                text="Trans-Farm",
                bg=self.colors["background"],
                fg=self.colors["text"],
                font=("Arial", 22, "bold")
            ).place(
                relx=0.5,
                rely=0.5,
                anchor="center"
            )

    # ========================================================
    # HEADER
    # ========================================================

    def build_header(self):
        """
        Build a fixed-cell, two-row resource bar.

        Visible cards flow in a stable order.  When future resources would
        require a third row, the bar grows horizontally instead and exposes a
        scrollbar, preventing new unlocks from jumbling or stretching cards.
        """
        self.header = tk.Frame(
            self.game_shell,
            bg=self.colors["panel_dark"],
            height=66
        )
        self.header.grid(
            row=2,
            column=0,
            columnspan=3,
            sticky="nsew"
        )
        self.header.grid_columnconfigure(0, weight=1)

        # The canvas keeps the resource bar at a maximum of two card rows.
        # Extra/future resources extend horizontally instead of forcing a
        # third row into the rest of the game UI.
        self.resource_header_canvas = tk.Canvas(
            self.header,
            bg=self.colors["panel_dark"],
            highlightthickness=0,
            borderwidth=0,
            height=190
        )
        self.resource_header_canvas.grid(
            row=0,
            column=0,
            sticky="nsew"
        )

        self.resource_header_scrollbar = tk.Scrollbar(
            self.header,
            orient="horizontal",
            command=self.resource_header_canvas.xview
        )
        self.resource_header_canvas.configure(
            xscrollcommand=self.resource_header_scrollbar.set
        )

        self.header_resource_grid = tk.Frame(
            self.resource_header_canvas,
            bg=self.colors["panel_dark"]
        )
        self._resource_header_canvas_window = (
            self.resource_header_canvas.create_window(
                (0, 0),
                window=self.header_resource_grid,
                anchor="nw"
            )
        )

        self.header_resource_order = ['TF Serum', 'Credits', 'Cow Milk', 'Goat Milk', 'Sheep Milk', 'Dragon Milk', 'Demon Milk', 'Human Milk', 'Alien Milk', 'Chicken Milk', 'Dog Milk', 'Drone Nutritional Fluid', 'Honey', 'Goat Cheese', 'Sheep Cheese', 'Draconic Cheese', 'Demonic Cheese', 'Human Milk Cheese', 'Alien Cheese', 'Fowl Cheese', 'Canine Cheese', 'Drone Nutritional Block', 'Eggs', 'Wool', 'Scales', 'Feathers', 'Labor', 'Man Milk', 'Sweater', 'A Dozen Eggs', 'Cheese', 'Protein Shake', 'Jewelry', 'Hay', 'Carrots', 'Strawberries', 'Corn', 'Pumpkins', 'Meat', 'Cloudberries', 'Dragon Peppers', 'Bimberries', 'Succuberries', 'Wheat', 'Cocoa Pods', 'Garlic', 'Rice', 'Sunflower Seeds', 'Sugar Beets', 'Potatoes', 'Onions', 'Tomatoes', 'Lettuce', 'Cucumbers']
        # Preserve first occurrence if a future merge accidentally adds the
        # same resource twice.  A widget must never occupy two grid slots.
        self.header_resource_order = list(
            dict.fromkeys(self.header_resource_order)
        )

        self.header_hidden_resources = {'Sunflower Seeds', 'Cloudberries', 'Protein Shake', 'Canine Cheese', 'Potatoes', 'Jewelry', 'Dragon Peppers', 'Meat', 'Honey', 'Human Milk', 'Garlic', 'Onions', 'Sheep Milk', 'Demon Milk', 'Bimberries', 'Drone Nutritional Fluid', 'Dog Milk', 'Cheese', 'Dragon Milk', 'Fowl Cheese', 'Wheat', 'Sugar Beets', 'Drone Nutritional Block', 'Chicken Milk', 'A Dozen Eggs', 'Lettuce', 'Pumpkins', 'Strawberries', 'Tomatoes', 'Sweater', 'Cucumbers', 'Goat Milk', 'Man Milk', 'Cocoa Pods', 'Rice', 'Alien Milk', 'Human Milk Cheese', 'Alien Cheese', 'Corn', 'Succuberries', 'Carrots', 'Hay'}

        self.serum_label = self.stat_box(self.header_resource_grid, "TF Serum", 0)
        self.credit_label = self.stat_box(self.header_resource_grid, "Credits", 1)
        self.cow_milk_label = self.stat_box(self.header_resource_grid, "Cow Milk", 2)
        self.goat_milk_label = self.stat_box(self.header_resource_grid, "Goat Milk", 3)
        self.sheep_milk_label = self.stat_box(self.header_resource_grid, "Sheep Milk", 4)
        self.dragon_milk_label = self.stat_box(self.header_resource_grid, "Dragon Milk", 5)
        self.demon_milk_label = self.stat_box(self.header_resource_grid, "Demon Milk", 6)
        self.human_milk_label = self.stat_box(self.header_resource_grid, "Human Milk", 7)
        self.alien_milk_label = self.stat_box(self.header_resource_grid, "Alien Milk", 8)
        self.chicken_milk_label = self.stat_box(self.header_resource_grid, "Chicken Milk", 9)
        self.dog_milk_label = self.stat_box(self.header_resource_grid, "Dog Milk", 10)
        self.drone_fluid_label = self.stat_box(
            self.header_resource_grid, "Drone Nutritional Fluid", 11
        )
        self.honey_label = self.stat_box(self.header_resource_grid, "Honey", 12)
        self.egg_label = self.stat_box(self.header_resource_grid, "Eggs", 8)
        self.wool_label = self.stat_box(self.header_resource_grid, "Wool", 9)
        self.scale_label = self.stat_box(self.header_resource_grid, "Scales", 10)
        self.feather_label = self.stat_box(self.header_resource_grid, "Feathers", 11)
        self.labor_label = self.stat_box(self.header_resource_grid, "Labor", 12)
        self.man_milk_label = self.stat_box(self.header_resource_grid, "Man Milk", 12)
        self.sweater_label = self.stat_box(self.header_resource_grid, "Sweater", 13)
        self.dozen_eggs_label = self.stat_box(
            self.header_resource_grid, "A Dozen Eggs", 14
        )
        self.cheese_label = self.stat_box(self.header_resource_grid, "Cheese", 15)
        self.protein_shake_label = self.stat_box(
            self.header_resource_grid, "Protein Shake", 16
        )
        self.jewelry_label = self.stat_box(self.header_resource_grid, "Jewelry", 17)
        self.goat_cheese_label = self.stat_box(self.header_resource_grid, "Goat Cheese", 18)
        self.sheep_cheese_label = self.stat_box(self.header_resource_grid, "Sheep Cheese", 19)
        self.draconic_cheese_label = self.stat_box(self.header_resource_grid, "Draconic Cheese", 20)
        self.demonic_cheese_label = self.stat_box(self.header_resource_grid, "Demonic Cheese", 21)
        self.human_milk_cheese_label = self.stat_box(
            self.header_resource_grid, "Human Milk Cheese", 22
        )
        self.alien_cheese_label = self.stat_box(
            self.header_resource_grid, "Alien Cheese", 23
        )
        self.fowl_cheese_label = self.stat_box(
            self.header_resource_grid, "Fowl Cheese", 24
        )
        self.canine_cheese_label = self.stat_box(
            self.header_resource_grid, "Canine Cheese", 25
        )
        self.drone_nutritional_block_label = self.stat_box(
            self.header_resource_grid, "Drone Nutritional Block", 26
        )
        self.hay_label = self.stat_box(self.header_resource_grid, "Hay", 27)
        self.carrots_label = self.stat_box(self.header_resource_grid, "Carrots", 28)
        self.strawberries_label = self.stat_box(
            self.header_resource_grid, "Strawberries", 29
        )
        self.corn_label = self.stat_box(self.header_resource_grid, "Corn", 30)
        self.pumpkins_label = self.stat_box(self.header_resource_grid, "Pumpkins", 31)
        self.meat_label = self.stat_box(self.header_resource_grid, "Meat", 32)
        self.cloudberries_label = self.stat_box(
            self.header_resource_grid, "Cloudberries", 33
        )
        self.dragon_peppers_label = self.stat_box(
            self.header_resource_grid, "Dragon Peppers", 34
        )
        self.bimberries_label = self.stat_box(
            self.header_resource_grid, "Bimberries", 35
        )
        self.succuberries_label = self.stat_box(
            self.header_resource_grid, "Succuberries", 36
        )

        self.expansion_crop_labels = {}
        self.expansion_crop_labels['Wheat'] = self.stat_box(self.header_resource_grid, 'Wheat', 50)
        self.expansion_crop_labels['Cocoa Pods'] = self.stat_box(self.header_resource_grid, 'Cocoa Pods', 51)
        self.expansion_crop_labels['Garlic'] = self.stat_box(self.header_resource_grid, 'Garlic', 52)
        self.expansion_crop_labels['Rice'] = self.stat_box(self.header_resource_grid, 'Rice', 53)
        self.expansion_crop_labels['Sunflower Seeds'] = self.stat_box(self.header_resource_grid, 'Sunflower Seeds', 54)
        self.expansion_crop_labels['Sugar Beets'] = self.stat_box(self.header_resource_grid, 'Sugar Beets', 55)
        self.expansion_crop_labels['Potatoes'] = self.stat_box(self.header_resource_grid, 'Potatoes', 56)
        self.expansion_crop_labels['Onions'] = self.stat_box(self.header_resource_grid, 'Onions', 57)
        self.expansion_crop_labels['Tomatoes'] = self.stat_box(self.header_resource_grid, 'Tomatoes', 58)
        self.expansion_crop_labels['Lettuce'] = self.stat_box(self.header_resource_grid, 'Lettuce', 59)
        self.expansion_crop_labels['Cucumbers'] = self.stat_box(self.header_resource_grid, 'Cucumbers', 60)

        self.exotic_labels = {}
        self.exotic_labels['Reconditioning Serum'] = self.stat_box(self.header_resource_grid, 'Reconditioning Serum', 61)
        self.exotic_labels['Apple'] = self.stat_box(self.header_resource_grid, 'Apple', 62)
        self.exotic_labels['Orange'] = self.stat_box(self.header_resource_grid, 'Orange', 63)
        self.exotic_labels['Lust Pear'] = self.stat_box(self.header_resource_grid, 'Lust Pear', 64)
        self.exotic_labels['Coconut'] = self.stat_box(self.header_resource_grid, 'Coconut', 65)
        self.exotic_labels['Bottled Maple Syrup'] = self.stat_box(self.header_resource_grid, 'Bottled Maple Syrup', 66)
        self.exotic_labels['Raw Maple Syrup'] = self.stat_box(self.header_resource_grid, 'Raw Maple Syrup', 67)
        self.header_resource_order.extend(self.exotic_labels)
        self.header_hidden_resources.update(self.exotic_labels)
        for title in self.header_hidden_resources:
            self.stat_frames[title].grid_remove()

        self._resource_header_reflow_job = None
        self._resource_header_layout_signature = None
        self.resource_header_canvas.bind(
            "<Configure>",
            self.schedule_resource_header_reflow
        )
        self.header_resource_grid.bind(
            "<Configure>",
            self.update_resource_header_scrollregion
        )
        self.resource_header_canvas.bind(
            "<Shift-MouseWheel>",
            self.scroll_resource_header
        )
        self.resource_header_canvas.bind(
            "<Button-4>",
            self.scroll_resource_header
        )
        self.resource_header_canvas.bind(
            "<Button-5>",
            self.scroll_resource_header
        )
        self.root.after_idle(self.reflow_resource_header)

    def schedule_resource_header_reflow(self, event=None):
        """Debounce resource viewport resizes so cards do not visibly flash."""
        if not hasattr(self, "resource_header_canvas"):
            return

        if self._resource_header_reflow_job is not None:
            try:
                self.root.after_cancel(self._resource_header_reflow_job)
            except tk.TclError:
                pass

        width = (
            event.width
            if event is not None and hasattr(event, "width")
            else self.resource_header_canvas.winfo_width()
        )

        self._resource_header_reflow_job = self.root.after(
            40,
            lambda w=width: self.reflow_resource_header(w)
        )

    def get_resource_header_tile_metrics(self):
        """Return stable card dimensions for the current resource icon scale."""
        scale_percent = (
            self.farm_resource_icon_scale.get()
            if hasattr(self, "farm_resource_icon_scale")
            else 100
        )
        icon_size = max(
            24,
            round(52 * scale_percent / 100)
        )

        # Keep every resource in the same sized cell.  Long names wrap beside
        # the icon rather than forcing one grid column wider than its peers.
        tile_width = max(126, icon_size + 76)
        tile_height = max(92, icon_size + 38)
        return tile_width, tile_height, icon_size

    def update_resource_header_scrollregion(self, event=None):
        """Keep the horizontal canvas scroll range matched to its card grid."""
        if not hasattr(self, "resource_header_canvas"):
            return
        bbox = self.resource_header_canvas.bbox("all")
        if bbox:
            self.resource_header_canvas.configure(scrollregion=bbox)

    def scroll_resource_header(self, event):
        """Scroll the resource bar horizontally with Shift+wheel or wheel buttons."""
        if not hasattr(self, "resource_header_canvas"):
            return "break"

        if getattr(event, "num", None) == 4:
            units = -3
        elif getattr(event, "num", None) == 5:
            units = 3
        else:
            delta = getattr(event, "delta", 0)
            if delta == 0:
                return "break"
            units = -max(-3, min(3, int(delta / 120)))

        self.resource_header_canvas.xview_scroll(units, "units")
        return "break"

    def reflow_resource_header(self, width=None):
        """
        Flow resources through equal-sized cells with a maximum of two rows.

        If the visible resource count outgrows those two rows, columns extend
        to the right and the horizontal scrollbar becomes available.  This
        keeps future unlocks from creating detached cards or a third resource
        row that pushes the main game UI downward.
        """
        if not hasattr(self, "resource_header_canvas"):
            return

        if width is None or isinstance(width, tk.Event):
            width = self.resource_header_canvas.winfo_width()
        width = max(
            1,
            int(
                width
                or self.resource_header_canvas.winfo_width()
                or self.header.winfo_width()
            )
        )

        visible = []
        seen = set()
        for title in self.header_resource_order:
            if title in seen:
                continue
            seen.add(title)
            if title in self.header_hidden_resources:
                continue
            if title not in self.stat_frames:
                continue
            visible.append(title)

        if not visible:
            self._resource_header_reflow_job = None
            return

        tile_width, tile_height, icon_size = (
            self.get_resource_header_tile_metrics()
        )
        cell_width = tile_width + 4
        cell_height = tile_height + 4

        # Fill the available width first.  Only after two complete rows are
        # full do we extend the number of columns and enable horizontal scroll.
        fit_columns = max(1, (max(width, cell_width) - 4) // cell_width)
        minimum_two_row_columns = max(1, (len(visible) + 1) // 2)
        columns = min(
            len(visible),
            max(fit_columns, minimum_two_row_columns)
        )
        rows = min(2, (len(visible) + columns - 1) // columns)

        content_width = columns * cell_width
        content_height = rows * cell_height
        scroll_needed = content_width > width

        layout_signature = (
            width,
            columns,
            rows,
            tile_width,
            tile_height,
            tuple(visible)
        )

        if layout_signature == self._resource_header_layout_signature:
            self._resource_header_reflow_job = None
            return

        self._resource_header_layout_signature = layout_signature
        self._resource_header_reflow_job = None

        previous_columns = getattr(
            self,
            "_resource_header_configured_columns",
            0
        )
        configured_columns = max(previous_columns, columns)

        for col in range(configured_columns):
            if col < columns:
                self.header_resource_grid.grid_columnconfigure(
                    col,
                    weight=(1 if not scroll_needed else 0),
                    minsize=tile_width,
                    uniform="resource"
                )
            else:
                self.header_resource_grid.grid_columnconfigure(
                    col,
                    weight=0,
                    minsize=0,
                    uniform=""
                )

        self._resource_header_configured_columns = columns

        for row_index in range(2):
            self.header_resource_grid.grid_rowconfigure(
                row_index,
                weight=0,
                minsize=(tile_height if row_index < rows else 0)
            )

        visible_set = set(visible)

        for title, frame in self.stat_frames.items():
            if title not in visible_set:
                if frame.winfo_manager():
                    frame.grid_remove()
                continue

            frame.configure(
                width=tile_width,
                height=tile_height
            )
            frame.pack_propagate(False)

            title_row = getattr(
                self,
                "top_bar_title_rows",
                {}
            ).get(title)
            if title_row is not None:
                title_row.configure(height=icon_size)
                title_row.pack_propagate(False)

            title_label = getattr(
                self,
                "top_bar_title_labels",
                {}
            ).get(title)
            if title_label is not None:
                title_label.configure(
                    wraplength=max(50, tile_width - icon_size - 20)
                )

        for index, title in enumerate(visible):
            frame = self.stat_frames[title]
            row = index // columns
            column = index % columns
            grid_info = frame.grid_info() if frame.winfo_manager() else {}

            if (
                not grid_info
                or int(grid_info.get("row", -1)) != row
                or int(grid_info.get("column", -1)) != column
            ):
                frame.grid(
                    row=row,
                    column=column,
                    padx=2,
                    pady=2,
                    sticky="nsew"
                )

        # Make the inner frame at least as wide as the viewport so normal
        # layouts still fill the bar.  Overflow keeps its natural fixed-cell
        # width and is reached with the scrollbar.
        window_width = max(width, content_width)
        self.resource_header_canvas.itemconfigure(
            self._resource_header_canvas_window,
            width=window_width,
            height=content_height
        )
        self.resource_header_canvas.configure(height=content_height)

        if scroll_needed:
            self.resource_header_scrollbar.grid(
                row=1,
                column=0,
                sticky="ew"
            )
        else:
            self.resource_header_scrollbar.grid_remove()
            self.resource_header_canvas.xview_moveto(0)

        self.root.after_idle(self.update_resource_header_scrollregion)

    def open_resource_store(self, resource):
        """Edit the amount of a sellable resource that must remain in storage."""
        if resource not in self.resources:
            messagebox.showinfo(
                "Stores",
                f"{resource} is not a sellable stored resource.",
                parent=self.root
            )
            return

        window = tk.Toplevel(self.root)
        window.title(f"{resource} Stores")
        window.configure(bg=self.colors["panel"])
        window.transient(self.root)
        window.resizable(False, False)

        tk.Label(
            window,
            text=f"{resource} Stores",
            bg=self.colors["accent"],
            fg="white",
            font=("Arial", 14, "bold"),
            padx=18,
            pady=9
        ).pack(fill="x")

        current_stock = int(self.resources.get(resource, 0))
        current_store = int(self.resource_stores.get(resource, 0))

        tk.Label(
            window,
            text=(
                f"Current stock: {current_stock}\n"
                "Set the number of whole units that selling must always leave behind."
            ),
            bg=self.colors["panel"],
            fg=self.colors["text"],
            justify="center",
            wraplength=390,
            padx=16,
            pady=12
        ).pack(fill="x")

        value_var = tk.StringVar(value=str(current_store))
        entry = tk.Entry(
            window,
            textvariable=value_var,
            justify="center",
            font=("Arial", 13, "bold"),
            width=14
        )
        entry.pack(padx=18, pady=(0, 12))
        entry.select_range(0, "end")
        entry.focus_set()

        def save_store(event=None):
            try:
                value = int(value_var.get().strip())
            except ValueError:
                messagebox.showwarning(
                    "Invalid Stores Amount",
                    "Enter a whole number of 0 or more.",
                    parent=window
                )
                return
            if value < 0:
                messagebox.showwarning(
                    "Invalid Stores Amount",
                    "Stores cannot be negative.",
                    parent=window
                )
                return
            self.resource_stores[resource] = value
            window.destroy()
            self.update_ui()

        tk.Button(
            window,
            text="Save Stores",
            command=save_store,
            bg=self.colors["green"],
            fg="white",
            font=("Arial", 10, "bold"),
            padx=16,
            pady=7
        ).pack(fill="x", padx=18, pady=(0, 14))

        window.bind("<Return>", save_store)

    def set_header_resource_visible(self, title, visible=True):
        """Show/hide a resource card and compact the grid without flashing."""
        if not hasattr(self, "header_hidden_resources"):
            return

        currently_visible = title not in self.header_hidden_resources
        visible = bool(visible)

        if currently_visible == visible:
            return

        if visible:
            self.header_hidden_resources.discard(title)
        else:
            self.header_hidden_resources.add(title)

        self._resource_header_layout_signature = None
        self.reflow_resource_header()

    def stat_box(
        self,
        parent,
        title,
        column,
        row=0
    ):
        tile_width, tile_height, icon_size = (
            self.get_resource_header_tile_metrics()
        )

        frame = tk.Frame(
            parent,
            bg=self.colors["panel"],
            padx=4,
            pady=4,
            width=tile_width,
            height=tile_height
        )
        # Resource cards are fixed-size cells.  Their contents wrap inside the
        # cell instead of changing the geometry of the whole resource bar.
        frame.pack_propagate(False)

        frame.grid(
            row=row,
            column=column,
            padx=2,
            pady=3,
            sticky="nsew"
        )

        # Small pixel-art icon beside each top-bar title.
        icon_files = {'TF Serum': 'Items/item_serum.png', 'Credits': 'Upgrades/upgrade_credits.png', 'Cow Milk': 'Items/product_cow_milk.png', 'Goat Milk': 'Items/product_goat_milk.png', 'Sheep Milk': 'Items/product_sheep_milk.png', 'Dragon Milk': 'Items/product_dragon_milk.png', 'Demon Milk': 'Items/product_demon_milk.png', 'Human Milk': 'Items/product_human_milk.png', 'Alien Milk': 'Items/product_alien_milk.png', 'Chicken Milk': 'Items/product_chicken_milk.png', 'Dog Milk': 'Items/product_dog_milk.png', 'Drone Nutritional Fluid': 'Items/product_drone_nutritional_fluid.png', 'Honey': 'Items/product_honey.png', 'Goat Cheese': 'Items/product_goat_cheese.png', 'Sheep Cheese': 'Items/product_sheep_cheese.png', 'Draconic Cheese': 'Items/product_draconic_cheese.png', 'Demonic Cheese': 'Items/product_demonic_cheese.png', 'Human Milk Cheese': 'Items/product_human_milk_cheese.png', 'Alien Cheese': 'Items/product_alien_cheese.png', 'Fowl Cheese': 'Items/product_fowl_cheese.png', 'Canine Cheese': 'Items/product_canine_cheese.png', 'Drone Nutritional Block': 'Items/product_drone_nutritional_block.png', 'Eggs': 'Items/product_eggs.png', 'Wool': 'Items/product_wool.png', 'Scales': 'Items/product_scales.png', 'Feathers': 'Items/product_feathers.png', 'Labor': 'Items/product_labor.png', 'Sweater': 'Jobs/job_knitting.png', 'A Dozen Eggs': 'Jobs/job_egg_packing.png', 'Cheese': 'Jobs/job_cheesemaking.png', 'Protein Shake': 'Items/crafted_protein_shake.png', 'Jewelry': 'Jobs/job_jewelry_crafting.png', 'Man Milk': 'Items/product_man_milk.png', 'Hay': 'Farm/hay_harvest.png', 'Carrots': 'Farm/carrot_harvest.png', 'Strawberries': 'Farm/strawberry_harvest.png', 'Corn': 'Farm/corn_harvest.png', 'Pumpkins': 'Farm/pumpkin_harvest.png', 'Meat': 'Farm/vegetable_lamb_harvest.png', 'Cloudberries': 'Farm/cloudberry_harvest.png', 'Dragon Peppers': 'Farm/dragon_pepper_harvest.png', 'Bimberries': 'Farm/bimberry_harvest.png', 'Succuberries': 'Farm/succuberry_harvest.png', 'Wheat': 'Farm/wheat_harvest.png', 'Cocoa Pods': 'Farm/cocoa_harvest.png', 'Garlic': 'Farm/garlic_harvest.png', 'Rice': 'Farm/rice_harvest.png', 'Sunflower Seeds': 'Farm/sunflower_harvest.png', 'Sugar Beets': 'Farm/sugar_beet_harvest.png', 'Potatoes': 'Farm/potato_harvest.png', 'Onions': 'Farm/onion_harvest.png', 'Tomatoes': 'Farm/tomato_harvest.png', 'Lettuce': 'Farm/lettuce_harvest.png', 'Cucumbers': 'Farm/cucumber_harvest.png', 'Reconditioning Serum': 'Items/item_reconditioning_serum.png', 'Apple': 'Items/product_apple.png', 'Orange': 'Items/product_orange.png', 'Lust Pear': 'Items/product_lust_pear.png', 'Coconut': 'Items/product_coconut.png', 'Bottled Maple Syrup': 'Items/product_bottled_maple_syrup.png', 'Raw Maple Syrup': 'Items/product_raw_maple_syrup.png'}

        title_row = tk.Frame(
            frame,
            bg=self.colors["panel"],
            height=icon_size
        )
        title_row.pack(fill="x")
        title_row.pack_propagate(False)

        # Farm-resource icons are user-scalable from Options.  The card
        # metrics above grow with the icon scale while keeping every card in
        # the grid identical in size.
        icon = self.load_photo(
            icon_files[title],
            target_size=icon_size
        )

        # Keep permanent references and widget/file mappings so changing the
        # option can update icons immediately without rebuilding the game UI.
        if not hasattr(self, "top_bar_icons"):
            self.top_bar_icons = {}
        if not hasattr(self, "top_bar_icon_labels"):
            self.top_bar_icon_labels = {}
        if not hasattr(self, "top_bar_icon_files"):
            self.top_bar_icon_files = {}
        if not hasattr(self, "top_bar_title_rows"):
            self.top_bar_title_rows = {}
        if not hasattr(self, "top_bar_title_labels"):
            self.top_bar_title_labels = {}

        self.top_bar_icons[title] = icon
        self.top_bar_icon_files[title] = icon_files[title]
        self.top_bar_title_rows[title] = title_row

        icon_label = tk.Label(
            title_row,
            image=icon,
            bg=self.colors["panel"]
        )
        icon_label.image = icon
        self.top_bar_icon_labels[title] = icon_label
        icon_label.pack(
            side="left",
            padx=(0, 3)
        )
        icon_label.configure(cursor="hand2")
        icon_label.bind(
            "<Button-1>",
            lambda event, resource=title: self.open_resource_store(resource)
        )

        title_label = tk.Label(
            title_row,
            text=title,
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=(
                "Arial",
                8,
                "bold"
            ),
            justify="left",
            anchor="w",
            wraplength=max(50, tile_width - icon_size - 20)
        )
        self.top_bar_title_labels[title] = title_label
        title_label.pack(
            side="left",
            fill="both",
            expand=True
        )

        label = tk.Label(
            frame,
            text="0",
            bg=self.colors["panel"],
            fg="white",
            font=(
                "Arial",
                11,
                "bold"
            )
        )

        label.pack()

        if not hasattr(self, "stat_frames"):
            self.stat_frames = {}
        self.stat_frames[title] = frame

        return label

    # ========================================================
    # LEFT PANEL
    # ========================================================

    def build_left_panel(
        self
    ):
        panel = tk.Frame(
            self.game_shell,
            bg=self.colors["panel"],
            width=315
        )

        panel.grid(
            row=3,
            column=0,
            sticky="nsew"
        )

        panel.grid_propagate(
            False
        )

        tk.Label(
            panel,
            text="Willing Volunteers",
            bg=self.colors["accent"],
            fg="white",
            font=(
                "Arial",
                18,
                "bold"
            ),
            pady=10
        ).pack(
            fill="x"
        )

        # Recruitment tabs live directly beneath the Willing Volunteers header.
        # The Mothership Hire tab is deliberately not packed until Queen
        # Xilarxia has actually joined the farm.
        recruitment_tabs = tk.Frame(
            panel,
            bg=self.colors["panel_dark"]
        )
        recruitment_tabs.pack(fill="x")

        self.volunteer_left_tab_button = tk.Button(
            recruitment_tabs,
            text="Volunteers",
            command=lambda: self.show_left_recruitment_tab("Volunteers"),
            bg=self.colors["accent_light"],
            fg=self.colors["dark_text"],
            font=("Arial", 9, "bold"),
            relief="flat",
            pady=5
        )
        self.volunteer_left_tab_button.pack(
            side="left",
            fill="x",
            expand=True,
            padx=(4, 2),
            pady=4
        )

        self.bimbosian_hire_tab_button = tk.Button(
            recruitment_tabs,
            text="Hire",
            command=lambda: self.show_left_recruitment_tab("Hire"),
            bg=self.colors["panel_dark"],
            fg=self.colors["text"],
            font=("Arial", 9, "bold"),
            relief="flat",
            pady=5
        )

        recruitment_content = tk.Frame(
            panel,
            bg=self.colors["panel"]
        )
        recruitment_content.pack(
            fill="both",
            expand=True
        )

        self.volunteer_tab_frame = tk.Frame(
            recruitment_content,
            bg=self.colors["panel"]
        )
        self.bimbosian_hire_tab_frame = tk.Frame(
            recruitment_content,
            bg=self.colors["panel"]
        )
        self.left_recruitment_tab = "Volunteers"
        self.volunteer_tab_frame.pack(
            fill="both",
            expand=True
        )

        tk.Label(
            self.volunteer_tab_frame,
            text=(
                "All volunteers are consenting adults.\n"
                "Portraits are randomly assigned by gender."
            ),
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=(
                "Arial",
                9
            ),
            pady=6
        ).pack()

        # Scrollable volunteer list. The canvas keeps the left column compact
        # even when volunteer cards contain longer backstories.
        volunteer_list_holder = tk.Frame(
            self.volunteer_tab_frame,
            bg=self.colors["panel"]
        )
        volunteer_list_holder.pack(
            fill="both",
            expand=True,
            padx=8,
            pady=4
        )

        self.volunteer_canvas = tk.Canvas(
            volunteer_list_holder,
            bg=self.colors["panel"],
            highlightthickness=0,
            bd=0
        )
        volunteer_scrollbar = tk.Scrollbar(
            volunteer_list_holder,
            orient="vertical",
            command=self.volunteer_canvas.yview
        )
        self.volunteer_canvas.configure(
            yscrollcommand=volunteer_scrollbar.set
        )

        volunteer_scrollbar.pack(
            side="right",
            fill="y"
        )
        self.volunteer_canvas.pack(
            side="left",
            fill="both",
            expand=True
        )

        self.volunteer_buttons_frame = tk.Frame(
            self.volunteer_canvas,
            bg=self.colors["panel"]
        )
        self.volunteer_canvas_window = self.volunteer_canvas.create_window(
            (0, 0),
            window=self.volunteer_buttons_frame,
            anchor="nw"
        )

        def resize_volunteer_scroll_region(event=None):
            self.volunteer_canvas.configure(
                scrollregion=self.volunteer_canvas.bbox("all")
            )

        def resize_volunteer_content(event):
            self.volunteer_canvas.itemconfigure(
                self.volunteer_canvas_window,
                width=event.width
            )

        self.volunteer_buttons_frame.bind(
            "<Configure>",
            resize_volunteer_scroll_region
        )
        self.volunteer_canvas.bind(
            "<Configure>",
            resize_volunteer_content
        )

        def volunteer_mousewheel(event):
            self.volunteer_canvas.yview_scroll(
                int(-1 * (event.delta / 120)),
                "units"
            )

        def bind_volunteer_wheel(event):
            self.volunteer_canvas.bind_all(
                "<MouseWheel>",
                volunteer_mousewheel
            )

        def unbind_volunteer_wheel(event):
            self.volunteer_canvas.unbind_all(
                "<MouseWheel>"
            )

        self.volunteer_canvas.bind(
            "<Enter>",
            bind_volunteer_wheel
        )
        self.volunteer_canvas.bind(
            "<Leave>",
            unbind_volunteer_wheel
        )
        self.volunteer_buttons_frame.bind(
            "<Enter>",
            bind_volunteer_wheel
        )
        self.volunteer_buttons_frame.bind(
            "<Leave>",
            unbind_volunteer_wheel
        )

        self.volunteer_buttons = []

        # Volunteer cards are created dynamically because Farm Tours can
        # permanently increase the size of the daily pool.
        for i in range(self.get_daily_volunteer_pool_size()):
            button = tk.Button(
                self.volunteer_buttons_frame,
                command=lambda x=i:
                    self.select_volunteer(x),
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                compound="left",
                anchor="w",
                justify="left",
                wraplength=205,
                font=(
                    "Arial",
                    9,
                    "bold"
                ),
                padx=6,
                pady=6
            )

            button.pack(
                fill="x",
                pady=3
            )

            # Wheel scrolling should continue while the pointer is directly
            # over a volunteer card.
            button.bind(
                "<Enter>",
                bind_volunteer_wheel
            )
            button.bind(
                "<Leave>",
                unbind_volunteer_wheel
            )

            self.volunteer_buttons.append(
                button
            )

        self.volunteer_pool_status_label = tk.Label(
            self.volunteer_tab_frame,
            text="",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 9, "bold")
        )
        self.volunteer_pool_status_label.pack(fill="x", padx=10, pady=(4, 1))

        self.volunteer_reshuffle_button = tk.Button(
            self.volunteer_tab_frame,
            text="Reshuffle Volunteers",
            command=self.reshuffle_volunteers,
            bg=self.colors["blue"],
            fg="white",
            font=("Arial", 10, "bold"),
            pady=7
        )
        self.volunteer_reshuffle_button.pack(fill="x", padx=10, pady=5)

        # Selected volunteer details live below the list and have their own
        # scrollbar so long backstories never enlarge the volunteer cards.
        volunteer_detail_holder = tk.Frame(
            self.volunteer_tab_frame,
            bg=self.colors["panel_dark"],
            height=150
        )
        volunteer_detail_holder.pack(
            fill="x",
            padx=8,
            pady=5
        )
        volunteer_detail_holder.pack_propagate(False)

        self.volunteer_detail_canvas = tk.Canvas(
            volunteer_detail_holder,
            bg=self.colors["panel_dark"],
            highlightthickness=0,
            bd=0
        )
        volunteer_detail_scrollbar = tk.Scrollbar(
            volunteer_detail_holder,
            orient="vertical",
            command=self.volunteer_detail_canvas.yview
        )
        self.volunteer_detail_canvas.configure(
            yscrollcommand=volunteer_detail_scrollbar.set
        )

        volunteer_detail_scrollbar.pack(
            side="right",
            fill="y"
        )
        self.volunteer_detail_canvas.pack(
            side="left",
            fill="both",
            expand=True
        )

        self.selected_volunteer_label = tk.Label(
            self.volunteer_detail_canvas,
            text="No volunteer selected.",
            bg=self.colors["panel_dark"],
            fg=self.colors["text"],
            font=("Arial", 10),
            justify="left",
            anchor="nw",
            wraplength=470,
            padx=8,
            pady=8
        )

        self.volunteer_detail_window = (
            self.volunteer_detail_canvas.create_window(
                (0, 0),
                window=self.selected_volunteer_label,
                anchor="nw"
            )
        )

        def update_volunteer_detail_region(event=None):
            self.volunteer_detail_canvas.configure(
                scrollregion=self.volunteer_detail_canvas.bbox("all")
            )

        def resize_volunteer_detail(event):
            self.volunteer_detail_canvas.itemconfigure(
                self.volunteer_detail_window,
                width=event.width
            )
            # Keep wrapping aligned with the actual visible detail width.
            self.selected_volunteer_label.configure(
                wraplength=max(120, event.width - 18)
            )

        self.selected_volunteer_label.bind(
            "<Configure>",
            update_volunteer_detail_region
        )
        self.volunteer_detail_canvas.bind(
            "<Configure>",
            resize_volunteer_detail
        )

        def volunteer_detail_mousewheel(event):
            self.volunteer_detail_canvas.yview_scroll(
                int(-1 * (event.delta / 120)),
                "units"
            )

        def bind_volunteer_detail_wheel(event):
            self.volunteer_detail_canvas.bind_all(
                "<MouseWheel>",
                volunteer_detail_mousewheel
            )

        def unbind_volunteer_detail_wheel(event):
            self.volunteer_detail_canvas.unbind_all(
                "<MouseWheel>"
            )

        self.volunteer_detail_canvas.bind(
            "<Enter>",
            bind_volunteer_detail_wheel
        )
        self.volunteer_detail_canvas.bind(
            "<Leave>",
            unbind_volunteer_detail_wheel
        )
        self.selected_volunteer_label.bind(
            "<Enter>",
            bind_volunteer_detail_wheel
        )
        self.selected_volunteer_label.bind(
            "<Leave>",
            unbind_volunteer_detail_wheel
        )

        # ----------------------------------------------------
        # MOTHERSHIP HIRE TAB
        # ----------------------------------------------------
        tk.Label(
            self.bimbosian_hire_tab_frame,
            text=(
                "Hire Native Bimbosian Farmhands directly from the Mothership.\n"
                "See each card for the current Man Milk price. Their stats follow the "
                "same rules as every other Bimbosian."
            ),
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 8),
            justify="center",
            wraplength=285,
            padx=8,
            pady=8
        ).pack(fill="x")

        hire_list_holder = tk.Frame(
            self.bimbosian_hire_tab_frame,
            bg=self.colors["panel"]
        )
        hire_list_holder.pack(
            fill="both",
            expand=True,
            padx=8,
            pady=(0, 4)
        )

        self.bimbosian_hire_canvas = tk.Canvas(
            hire_list_holder,
            bg=self.colors["panel"],
            highlightthickness=0,
            bd=0
        )
        bimbosian_hire_scrollbar = tk.Scrollbar(
            hire_list_holder,
            orient="vertical",
            command=self.bimbosian_hire_canvas.yview
        )
        self.bimbosian_hire_canvas.configure(
            yscrollcommand=bimbosian_hire_scrollbar.set
        )
        bimbosian_hire_scrollbar.pack(side="right", fill="y")
        self.bimbosian_hire_canvas.pack(
            side="left",
            fill="both",
            expand=True
        )

        self.bimbosian_hire_cards_frame = tk.Frame(
            self.bimbosian_hire_canvas,
            bg=self.colors["panel"]
        )
        self.bimbosian_hire_canvas_window = (
            self.bimbosian_hire_canvas.create_window(
                (0, 0),
                window=self.bimbosian_hire_cards_frame,
                anchor="nw"
            )
        )

        def resize_bimbosian_hire_region(event=None):
            self.bimbosian_hire_canvas.configure(
                scrollregion=self.bimbosian_hire_canvas.bbox("all")
            )

        def resize_bimbosian_hire_content(event):
            self.bimbosian_hire_canvas.itemconfigure(
                self.bimbosian_hire_canvas_window,
                width=event.width
            )

        self.bimbosian_hire_cards_frame.bind(
            "<Configure>",
            resize_bimbosian_hire_region
        )
        self.bimbosian_hire_canvas.bind(
            "<Configure>",
            resize_bimbosian_hire_content
        )

        def bimbosian_hire_mousewheel(event):
            self.bimbosian_hire_canvas.yview_scroll(
                int(-1 * (event.delta / 120)),
                "units"
            )

        def bind_bimbosian_hire_wheel(event):
            self.bimbosian_hire_canvas.bind_all(
                "<MouseWheel>",
                bimbosian_hire_mousewheel
            )

        def unbind_bimbosian_hire_wheel(event):
            self.bimbosian_hire_canvas.unbind_all(
                "<MouseWheel>"
            )

        self.bimbosian_hire_canvas.bind(
            "<Enter>",
            bind_bimbosian_hire_wheel
        )
        self.bimbosian_hire_canvas.bind(
            "<Leave>",
            unbind_bimbosian_hire_wheel
        )
        self.bimbosian_hire_cards_frame.bind(
            "<Enter>",
            bind_bimbosian_hire_wheel
        )
        self.bimbosian_hire_cards_frame.bind(
            "<Leave>",
            unbind_bimbosian_hire_wheel
        )

        self.bimbosian_hire_status_label = tk.Label(
            self.bimbosian_hire_tab_frame,
            text="",
            bg=self.colors["panel_dark"],
            fg=self.colors["text"],
            font=("Arial", 8, "bold"),
            justify="center",
            wraplength=285,
            padx=8,
            pady=6
        )
        self.bimbosian_hire_status_label.pack(
            fill="x",
            padx=8,
            pady=(2, 6)
        )

    # ========================================================
    # CENTER PANEL
    # ========================================================

    def build_center_panel(
        self
    ):
        center = tk.Frame(
            self.game_shell,
            bg=self.colors["background"]
        )

        center.grid(
            row=3,
            column=1,
            sticky="nsew"
        )

        center.grid_rowconfigure(
            0,
            weight=0
        )
        center.grid_rowconfigure(
            1,
            weight=1,
            minsize=220
        )

        center.grid_columnconfigure(
            0,
            weight=1
        )

        # The central gameplay area now has its own mode tabs.  Farmhands
        # preserves the existing Transformation Barn / resident interface;
        # Crops hosts the Farm Plot system.
        center_tabs = tk.Frame(
            center,
            bg=self.colors["panel_dark"]
        )
        center_tabs.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=8,
            pady=(8, 0)
        )
        center_tabs.grid_columnconfigure(0, weight=1)
        center_tabs.grid_columnconfigure(1, weight=1)

        self.center_tab_buttons = {}
        for column, tab_name in enumerate(("Farmhands", "Farm Plots")):
            button = tk.Button(
                center_tabs,
                text=tab_name,
                command=lambda name=tab_name: self.show_center_page(name),
                bg=self.colors["panel"],
                fg=self.colors["text"],
                activebackground=self.colors["accent_light"],
                activeforeground="white",
                relief="flat",
                font=("Arial", 11, "bold"),
                pady=5
            )
            button.grid(
                row=0,
                column=column,
                sticky="ew",
                padx=(0, 3) if column == 0 else (3, 0)
            )
            self.center_tab_buttons[tab_name] = button

        self.center_page_host = tk.Frame(
            center,
            bg=self.colors["background"]
        )
        self.center_page_host.grid(
            row=1,
            column=0,
            sticky="nsew"
        )
        self.center_page_host.grid_rowconfigure(0, weight=1)
        self.center_page_host.grid_columnconfigure(0, weight=1)

        self.center_farmhands_page = tk.Frame(
            self.center_page_host,
            bg=self.colors["background"]
        )
        self.center_farmhands_page.grid(
            row=0,
            column=0,
            sticky="nsew"
        )
        self.center_farmhands_page.grid_rowconfigure(0, weight=0)
        self.center_farmhands_page.grid_rowconfigure(1, weight=1, minsize=220)
        self.center_farmhands_page.grid_columnconfigure(0, weight=1)

        self.center_crops_page = tk.Frame(
            self.center_page_host,
            bg=self.colors["background"]
        )
        self.center_crops_page.grid(
            row=0,
            column=0,
            sticky="nsew"
        )
        self.center_crops_page.grid_rowconfigure(0, weight=1)
        self.center_crops_page.grid_columnconfigure(0, weight=1)

        barn = tk.Frame(
            self.center_farmhands_page,
            bg=self.colors["panel"]
        )

        barn.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=8,
            pady=(8, 4)
        )

        tk.Label(
            barn,
            text="Transformation Barn",
            bg=self.colors["accent"],
            fg="white",
            font=(
                "Arial",
                17,
                "bold"
            ),
            pady=5
        ).pack(
            fill="x"
        )

        form_row = tk.Frame(
            barn,
            bg=self.colors["panel"]
        )

        form_row.pack(
            pady=2
        )

        tk.Label(
            form_row,
            text="Farmhand form:",
            bg=self.colors["panel"],
            fg=self.colors["text"]
        ).pack(
            side="left"
        )

        self.form_variable = tk.StringVar(
            value="Human"
        )

        self.form_option_menu = tk.OptionMenu(
            form_row,
            self.form_variable,
            *self.get_available_transformation_forms(),
            command=self.update_form_description
        )
        self.form_option_menu.pack(
            side="left",
            padx=8
        )
        # Sheep Dog menu fix: refresh whenever the menu opens.
        self.form_option_menu["menu"].configure(
            postcommand=self.refresh_honey_bee_form_menu
        )

        self.form_description = tk.Label(
            barn,
            text="",
            bg=self.colors["panel"],
            fg=self.colors["cream"],
            wraplength=600,
            justify="center"
        )

        self.form_description.pack(
            pady=3
        )

        rename = tk.Frame(
            barn,
            bg=self.colors["panel"]
        )

        rename.pack(
            pady=1
        )

        tk.Label(
            rename,
            text="New name (blank = keep original):",
            bg=self.colors["panel"],
            fg=self.colors["text"]
        ).pack(
            side="left"
        )

        self.rename_variable = tk.StringVar()

        tk.Entry(
            rename,
            textvariable=
                self.rename_variable,
            width=22
        ).pack(
            side="left",
            padx=6
        )

        self.random_farmhand_name_variable = tk.BooleanVar(
            value=False
        )

        tk.Checkbutton(
            rename,
            text="Random name",
            variable=self.random_farmhand_name_variable,
            bg=self.colors["panel"],
            fg=self.colors["text"],
            selectcolor=self.colors["panel_dark"],
            activebackground=self.colors["panel"],
            activeforeground=self.colors["text"]
        ).pack(
            side="left",
            padx=(4, 0)
        )

        gender = tk.Frame(
            barn,
            bg=self.colors["panel"]
        )

        gender.pack(
            pady=1
        )

        tk.Label(
            gender,
            text="Resulting gender:",
            bg=self.colors["panel"],
            fg=self.colors["text"]
        ).pack(
            side="left",
            padx=5
        )

        self.male_variable = tk.BooleanVar(
            value=False
        )

        self.female_variable = tk.BooleanVar(
            value=False
        )

        self.male_checkbox = tk.Checkbutton(
            gender,
            text="Male",
            variable=
                self.male_variable,
            command=
                self.select_male,
            bg=self.colors["panel"],
            fg=self.colors["text"],
            selectcolor=
                self.colors["panel_dark"],
            activebackground=
                self.colors["panel"],
            activeforeground=
                self.colors["text"]
        )

        self.female_checkbox = tk.Checkbutton(
            gender,
            text="Female",
            variable=
                self.female_variable,
            command=
                self.select_female,
            bg=self.colors["panel"],
            fg=self.colors["text"],
            selectcolor=
                self.colors["panel_dark"],
            activebackground=
                self.colors["panel"],
            activeforeground=
                self.colors["text"]
        )

        self.male_checkbox.pack(
            side="left"
        )

        self.female_checkbox.pack(
            side="left"
        )

        self.gender_help = tk.Label(
            barn,
            text="",
            bg=self.colors["panel"],
            fg=self.colors["cream"],
            font=(
                "Arial",
                9
            )
        )

        self.gender_help.pack()

        tk.Button(
            barn,
            text="Use TF Serum",
            command=
                self.transform_selected_volunteer,
            bg=self.colors["accent"],
            fg="white",
            font=(
                "Arial",
                13,
                "bold"
            ),
            pady=5
        ).pack(
            fill="x",
            padx=25,
            pady=4
        )

        self.player_transform_button = tk.Button(
            barn,
            text="Use 1 TF Serum on Yourself",
            command=self.open_player_setup,
            bg=self.colors["green"],
            fg="white",
            font=("Arial", 10, "bold"),
            pady=4
        )
        self.player_transform_button.pack(
            fill="x",
            padx=25,
            pady=(0, 4)
        )

        # ----------------------------------------------------
        # RESIDENTS
        # ----------------------------------------------------

        farm = tk.Frame(
            self.center_farmhands_page,
            bg=self.colors["panel_dark"]
        )

        farm.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=8,
            pady=(0, 8)
        )

        self._tf_barn = barn
        self._tf_grid = tf_live_grid.Grid(self,farm)
        self.member_canvas = self._tf_grid.panel

        self.update_form_description()
        self.build_crop_page(self.center_crops_page)
        self.show_center_page("Farmhands")
        self.refresh_farm_plot_unlock_ui()

    def ensure_crop_plot_capacity(self, required_count):
        """Grow Farm Plot storage/UI as needed; there is no plot maximum."""
        try:
            required_count = max(
                self.base_crop_plot_slots,
                int(required_count)
            )
        except (TypeError, ValueError):
            required_count = self.base_crop_plot_slots

        while len(self.crop_plots) < required_count:
            self.crop_plots.append(
                {
                    "crop": None,
                    "elapsed": 0.0,
                    "ready": False,
                    "auto_replant": False
                }
            )

        while len(self._crop_plot_rendered) < required_count:
            self._crop_plot_rendered.append(None)

        self.max_crop_plots = max(
            self.base_crop_plot_slots,
            required_count
        )

        if hasattr(self, "crop_plot_grid"):
            self.ensure_crop_plot_widgets()

    def is_crop_unlocked(self, crop_name):
        """Return whether a crop is currently available to buy and plant."""
        if crop_name == "Vegetable Lamb":
            return bool(self.vegetable_lamb_unlocked)
        if crop_name == "Bimberry":
            return bool(
                self.bimberry_unlocked
                and "Bimbosian" in self.hired_managers
            )
        if crop_name == "Mutato":
            return bool(self.mutato_unlocked)
        return crop_name in self.crop_definitions

    def buy_vegetable_lamb_research(self):
        if self.vegetable_lamb_unlocked:
            return
        cost = self.test_price(1000)
        if self.credits < cost:
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {cost} Credits to research Vegetable Lamb seeds.",
                parent=self.root
            )
            return
        self.credits -= cost
        self.vegetable_lamb_unlocked = True
        self.refresh_special_seed_research_ui()
        self.refresh_seed_shop()
        self.update_crop_ui(force=True)
        self.update_ui()

    def buy_bimberry_research(self):
        if self.bimberry_unlocked:
            return
        if "Bimbosian" not in self.hired_managers:
            tf_panels.notice(self,
                "Bimberry Research Locked",
                "Hire the Bimbosian Queen before researching Bimberry seeds.",
                parent=self.root
            )
            return
        cost = self.test_price(1000)
        if self.credits < cost:
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {cost} Credits to research Bimberry seeds.",
                parent=self.root
            )
            return
        self.credits -= cost
        self.bimberry_unlocked = True
        self.refresh_special_seed_research_ui()
        self.refresh_seed_shop()
        self.update_crop_ui(force=True)
        self.update_ui()

    def buy_mutato_research(self):
        if self.mutato_unlocked:
            return
        cost = self.test_price(1500)
        if self.credits < cost:
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {cost} Credits to research Mutato seeds.",
                parent=self.root
            )
            return
        self.credits -= cost
        self.mutato_unlocked = True
        self.refresh_special_seed_research_ui()
        self.refresh_seed_shop()
        self.update_crop_ui(force=True)
        self.update_ui()

    def refresh_seed_upgrade_tab_visibility(self):
        """Hide Seeds research until the farm plot system has been purchased."""
        button = getattr(self, "upgrade_category_buttons", {}).get("Seeds")
        if button is None:
            return

        visible = bool(getattr(self, "farm_plot_unlocked", False))
        manager = button.winfo_manager()

        if visible and not manager:
            # Keep Seeds at the right side of the category bar.
            button.pack(
                side="left", fill="x", expand=True, padx=1
            )
        elif not visible and manager:
            button.pack_forget()
            # If a load/reset ever leaves Seeds selected while locked,
            # return to the normal first section.
            seeds_frame = getattr(self, "upgrade_section_frames", {}).get("Seeds")
            if seeds_frame is not None and seeds_frame.winfo_manager():
                self.show_upgrade_section("Productivity")

    def refresh_special_seed_research_ui(self):
        self.refresh_seed_recovery_ui()
        vegetable_button = getattr(self, "vegetable_lamb_seed_upgrade_button", None)
        if vegetable_button is not None:
            vegetable_button.config(
                text=(
                    "Vegetable Lamb Seeds\nRESEARCHED"
                    if self.vegetable_lamb_unlocked
                    else f"Vegetable Lamb Seeds\nUnlock cultivation\nCost {self.test_price(1000)} Credits"
                ),
                state=(
                    "disabled"
                    if self.vegetable_lamb_unlocked
                    else ("normal" if self.credits >= self.test_price(1000) else "disabled")
                )
            )

        bimberry_button = getattr(self, "bimberry_seed_upgrade_button", None)
        if bimberry_button is not None:
            queen_hired = "Bimbosian" in self.hired_managers
            if self.bimberry_unlocked:
                text = "Bimberry Seeds\nRESEARCHED"
                state = "disabled"
            elif not queen_hired:
                text = "Bimberry Seeds\nRequires the Bimbosian Queen"
                state = "disabled"
            else:
                text = f"Bimberry Seeds\nUnlock cultivation\nCost {self.test_price(1000)} Credits"
                state = "normal" if self.credits >= self.test_price(1000) else "disabled"
            bimberry_button.config(text=text, state=state)

        mutato_button = getattr(self, "mutato_seed_upgrade_button", None)
        if mutato_button is not None:
            mutato_button.config(
                text=(
                    "Mutato Seeds\nRESEARCHED"
                    if self.mutato_unlocked
                    else f"Mutato Seeds\nUnlock cultivation\nCost {self.test_price(1500)} Credits"
                ),
                state=(
                    "disabled"
                    if self.mutato_unlocked
                    else ("normal" if self.credits >= self.test_price(1500) else "disabled")
                )
            )

    def refresh_crop_choice_states(self):
        """Show unlocked crops; retain disabled entries when seeds run out."""
        menu_widget = getattr(self, "crop_choice_menu", None)
        if menu_widget is None:
            return
        choices = tuple((name, "normal" if self.crop_seed_inventory.get(name, 0) > 0 else "disabled")
                        for name in self.crop_definitions if self.is_crop_unlocked(name))
        if getattr(self, "_crop_choice_state_signature", None) == choices:
            return
        self._crop_choice_state_signature = choices
        menu = menu_widget["menu"]
        menu.delete(0, "end")
        for name, state in choices:
            menu.add_command(label=name, state=state,
                             command=tk._setit(self.crop_choice_variable, name))

    def get_farm_plot_research_cost(self):
        level = max(0, int(getattr(self, "farm_plot_research_level", 0)))
        return 150 + (125 * level)

    def buy_farm_plot_research(self):
        cost = self.test_price(self.get_farm_plot_research_cost())
        if self.credits < cost:
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {cost} Credits for Farm Plot research.",
                parent=self.root
            )
            return

        self.credits -= cost
        self.farm_plot_research_level += 1

        if not self.farm_plot_unlocked:
            self.farm_plot_unlocked = True
            self.crop_plots_owned = 1
            self.researched_jobs.add("Harvesting")
            # Purchase confirmed by the research card; avoid a second modal.
        else:
            self.crop_plots_owned += 1
            self.ensure_crop_plot_capacity(self.crop_plots_owned)
            # Repeatable purchases complete immediately without a second modal.

        self.ensure_crop_plot_capacity(self.crop_plots_owned)
        self.refresh_farm_plot_unlock_ui()
        self.refresh_harvesting_job_ui()
        self.refresh_farm_members()
        self.update_crop_ui(force=True)
        self.update_ui()

    def refresh_farm_plot_research_ui(self):
        _exo.upgrade_status(self)
        button = getattr(self, "farm_plot_research_button", None)
        if button is None:
            return

        cost = self.test_price(self.get_farm_plot_research_cost())
        if not self.farm_plot_unlocked:
            text = (
                "Farm Plot Research\n"
                "Unlock Farm Plot + Harvesting + Plot 1\n"
                f"Cost {cost} Credits"
            )
        else:
            text = (
                "Farm Plot Research\n"
                f"Unlock Plot {self.crop_plots_owned + 1}\n"
                f"Cost {cost} Credits"
            )
        button.config(
            text=text,
            state=("normal" if self.credits >= cost else "disabled")
        )

    def refresh_farm_plot_unlock_ui(self):
        _exo.links(self)
        button = getattr(self, "center_tab_buttons", {}).get("Farm Plots")
        if button is None:
            return

        if self.farm_plot_unlocked:
            if not button.winfo_manager():
                button.grid(
                    row=0,
                    column=1,
                    sticky="ew",
                    padx=(3, 0)
                )
        else:
            if button.winfo_manager():
                button.grid_remove()
            if getattr(self, "current_center_page", "Farmhands") == "Farm Plots":
                self.show_center_page("Farmhands")

    def refresh_harvesting_job_ui(self):
        card = getattr(self, "harvesting_job_card", None)
        if card is None:
            return

        unlocked = "Harvesting" in self.researched_jobs
        if unlocked:
            assigned = sum(
                1
                for member in self.farm_members
                if getattr(member, "job", None) == "Harvesting"
                and not getattr(member, "is_manager", False)
            )
            self.harvesting_job_label.config(
                text=(
                    "Harvesting\n"
                    "Harvests ripe crops, tree fruit and syrup from installed taps. "
                    f"Assigned: {assigned}"
                )
            )
            if not card.winfo_manager():
                kwargs = dict(fill="x", padx=10, pady=5)
                livestream = getattr(self, "livestreamer_job_card", None)
                if livestream is not None and livestream.winfo_manager():
                    kwargs["before"] = livestream
                card.pack(**kwargs)
        else:
            if card.winfo_manager():
                card.pack_forget()

    def get_harvesters(self):
        """Return ordinary Farmhands currently assigned to Harvesting."""
        return [
            member
            for member in self.farm_members
            if getattr(member, "job", None) == "Harvesting"
            and not getattr(member, "is_manager", False)
        ]

    def has_harvester(self):
        return bool(self.get_harvesters())

    def get_next_harvester(self):
        """
        Choose the Farmhand credited for one automatic crop harvest.

        Multiple Harvesting Farmhands share completed harvests round-robin so
        the end-of-day recap reflects which Farmhand actually handled each plot.
        """
        harvesters = self.get_harvesters()
        if not harvesters:
            return None

        index = self.harvest_assignment_index % len(harvesters)
        self.harvest_assignment_index += 1
        return harvesters[index]

    def record_crop_harvest(self, crop_name, amount, member=None):
        """Record a crop harvest for the daily recap and optional Farmhand."""
        if amount <= 0 or crop_name not in self.crop_definitions:
            return

        self.daily_crop_harvests[crop_name] = (
            self.daily_crop_harvests.get(crop_name, 0.0) + amount
        )

        if member is None:
            return

        key = self.get_daily_member_key(member)
        member_totals = self.daily_member_harvests.setdefault(key, {})
        member_totals[crop_name] = (
            member_totals.get(crop_name, 0.0) + amount
        )

    def set_crop_auto_replant(self, index):
        if not (0 <= index < self.crop_plots_owned):
            return
        if index >= len(getattr(self, "crop_plot_replant_vars", [])):
            return
        self.crop_plots[index]["auto_replant"] = bool(
            self.crop_plot_replant_vars[index].get()
        )

    def show_center_page(self, name):
        """Switch the central gameplay area between Farmhands and Farm Plot."""
        if name == "Farm Plots" and not self.farm_plot_unlocked:
            name = "Farmhands"

        pages = {
            "Farmhands": self.center_farmhands_page,
            "Farm Plots": self.center_crops_page
        }
        page = pages.get(name, self.center_farmhands_page)
        page.tkraise()
        self.current_center_page = name

        for tab_name, button in self.center_tab_buttons.items():
            active = tab_name == name
            button.config(
                bg=(self.colors["accent"] if active else self.colors["panel"]),
                fg="white" if active else self.colors["text"]
            )

        if name == "Farm Plots":
            self.update_crop_ui(force=True)

    def build_crop_page(self, parent):
        """Build the Farm Plots area and Seed Shop."""
        outer = tk.Frame(parent, bg=self.colors["panel"])
        outer.pack(fill="both", expand=True, padx=8, pady=4)

        tk.Label(
            outer,
            text="Farm Plots",
            bg=self.colors["accent"],
            fg="white",
            font=("Arial", 17, "bold"),
            pady=5
        ).pack(fill="x")

        toolbar = tk.Frame(outer, bg=self.colors["panel"])
        toolbar.pack(fill="x", padx=8, pady=(5, 2))

        _exo.tabs(self,parent,outer)
        self.crop_owned_label = tk.Label(
            toolbar,
            text="",
            bg=self.colors["panel"],
            fg=self.colors["cream"],
            font=("Arial", 10, "bold")
        )
        self.crop_owned_label.pack(side="left", padx=(4, 16))

        tk.Label(
            toolbar,
            text="Crop to plant:",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 10, "bold")
        ).pack(side="left")

        self.crop_choice_variable = tk.StringVar(value="Hay Grass")
        self.crop_choice_menu = tk.OptionMenu(
            toolbar,
            self.crop_choice_variable,
            *self.crop_definitions.keys(),
            command=self.on_crop_choice_changed
        )
        self.crop_choice_menu.configure(
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            activebackground=self.colors["accent_light"]
        )
        self.crop_choice_menu.pack(side="left", padx=7)

        self.seed_shop_button = tk.Button(
            toolbar,
            text="Seed Shop",
            command=self.open_seed_shop,
            bg=self.colors["orange"],
            fg="white",
            font=("Arial", 10, "bold"),
            padx=12
        )
        self.seed_shop_button.pack(side="right", padx=(6, 4))

        self.buy_plot_button = tk.Button(
            toolbar,
            text="",
            command=lambda: self.show_tab("Upgrades"),
            bg=self.colors["blue"],
            fg="white",
            font=("Arial", 10, "bold"),
            padx=12
        )
        self.buy_plot_button.pack(side="right", padx=6)

        tk.Label(
            outer,
            text=(
                "Plant seeds, watch crops grow, and click ripe crops to harvest them. "
                "Crops currently mature in 60 seconds."
            ),
            bg=self.colors["panel"],
            fg=self.colors["cream"],
            font=("Arial", 9),
            pady=3
        ).pack(fill="x")

        content = tk.Frame(outer, bg=self.colors["panel_dark"])
        content.pack(fill="both", expand=True, padx=8, pady=(2, 8))
        content.grid_columnconfigure(0, weight=1)
        content.grid_columnconfigure(1, weight=0)
        content.grid_rowconfigure(0, weight=1)

        plot_host = tk.Frame(content, bg=self.colors["panel_dark"])
        plot_host.grid(row=0, column=0, sticky="nsew", padx=(8, 4), pady=8)
        plot_host.grid_rowconfigure(0, weight=1)
        plot_host.grid_columnconfigure(0, weight=1)

        # The first four plots use the original 2x2 layout. Additional plots
        # created by research continue in rows below and can be scrolled to.
        self.crop_plot_scroll_canvas = tk.Canvas(
            plot_host,
            bg=self.colors["panel_dark"],
            highlightthickness=0
        )
        self.crop_plot_scroll_canvas.grid(
            row=0,
            column=0,
            sticky="nsew"
        )

        self.crop_plot_scrollbar = tk.Scrollbar(
            plot_host,
            orient="vertical",
            command=self.crop_plot_scroll_canvas.yview
        )
        self.crop_plot_scrollbar.grid(
            row=0,
            column=1,
            sticky="ns"
        )
        self.crop_plot_scroll_canvas.configure(
            yscrollcommand=self.crop_plot_scrollbar.set
        )

        self.crop_plot_grid = tk.Frame(
            self.crop_plot_scroll_canvas,
            bg=self.colors["panel_dark"]
        )
        self.crop_plot_grid.grid_columnconfigure(0, weight=1)
        self.crop_plot_grid.grid_columnconfigure(1, weight=1)

        self.crop_plot_scroll_window = (
            self.crop_plot_scroll_canvas.create_window(
                (0, 0),
                window=self.crop_plot_grid,
                anchor="n"
            )
        )

        def refresh_plot_scrollregion(_event=None):
            self.crop_plot_scroll_canvas.configure(
                scrollregion=self.crop_plot_scroll_canvas.bbox("all")
            )

        def resize_plot_grid(event):
            self.crop_plot_scroll_canvas.itemconfigure(
                self.crop_plot_scroll_window,
                width=event.width
            )

        self.crop_plot_grid.bind(
            "<Configure>",
            refresh_plot_scrollregion
        )
        self.crop_plot_scroll_canvas.bind(
            "<Configure>",
            resize_plot_grid
        )

        self.crop_plot_base_image = self.load_photo(
            "Farm/farm_plot_base_v2.png",
            target_size=245
        )
        self.crop_stage_images = {
            crop_name: {
                stage: self.load_photo(
                    f"Farm/CropGrowth/{definition['slug']}_stage_{stage}.png",
                    target_size=245
                )
                for stage in range(1, 10)
            }
            for crop_name, definition in self.crop_definitions.items()
        }
        self.crop_seed_images = {
            crop_name: self.load_photo(
                f"Farm/{definition['slug']}_seeds.png",
                target_size=48
            )
            for crop_name, definition in self.crop_definitions.items()
        }
        self.crop_harvest_images = {
            crop_name: self.load_photo(
                f"Farm/{definition['slug']}_harvest.png",
                target_size=48
            )
            for crop_name, definition in self.crop_definitions.items()
        }
        self.crop_shop_seed_images = {
            crop_name: self.load_photo(
                f"Farm/{definition['slug']}_seeds.png",
                target_size=54
            )
            for crop_name, definition in self.crop_definitions.items()
        }

        self.crop_plot_canvases = []
        self.crop_plot_stage_items = []
        self.crop_plot_lock_items = []
        self.crop_plot_ready_items = []
        self.crop_plot_title_labels = []
        self.crop_plot_card_frames = []
        self.crop_plot_replant_vars = []
        self.crop_plot_replant_checks = []

        self.ensure_crop_plot_widgets()

        controls = tk.Frame(
            content,
            bg=self.colors["panel"],
            width=300,
            highlightthickness=2,
            highlightbackground=self.colors["accent"]
        )
        controls.grid(row=0, column=1, sticky="ns", padx=(4, 8), pady=8)
        controls.grid_propagate(False)

        self.crop_details_header = tk.Label(
            controls,
            text="Plot Details",
            bg=self.colors["accent"],
            fg="white",
            font=("Arial", 13, "bold"),
            pady=5
        )
        self.crop_details_header.pack(fill="x")

        self.crop_status_label = tk.Label(
            controls,
            text="",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 12, "bold"),
            justify="center",
            pady=8
        )
        self.crop_status_label.pack(fill="x")

        self.crop_stage_label = tk.Label(
            controls,
            text="",
            bg=self.colors["panel"],
            fg=self.colors["cream"],
            font=("Arial", 10),
            justify="center"
        )
        self.crop_stage_label.pack(fill="x", padx=8, pady=(0, 6))

        self.crop_progress_variable = tk.DoubleVar(value=0.0)
        self.crop_progress = ttk.Progressbar(
            controls,
            variable=self.crop_progress_variable,
            maximum=100.0,
            mode="determinate",
            length=255
        )
        self.crop_progress.pack(padx=16, pady=(0, 8))

        inventory = tk.Frame(controls, bg=self.colors["panel_dark"])
        inventory.pack(fill="x", padx=10, pady=5)

        seed_row = tk.Frame(inventory, bg=self.colors["panel_dark"])
        seed_row.pack(fill="x", padx=5, pady=4)
        self.crop_seed_icon_label = tk.Label(
            seed_row,
            bg=self.colors["panel_dark"]
        )
        self.crop_seed_icon_label.pack(side="left")
        self.crop_seed_count_label = tk.Label(
            seed_row,
            text="",
            bg=self.colors["panel_dark"],
            fg=self.colors["text"],
            font=("Arial", 10, "bold")
        )
        self.crop_seed_count_label.pack(side="left", padx=8)

        harvest_row = tk.Frame(inventory, bg=self.colors["panel_dark"])
        harvest_row.pack(fill="x", padx=5, pady=4)
        self.crop_harvest_icon_label = tk.Label(
            harvest_row,
            bg=self.colors["panel_dark"]
        )
        self.crop_harvest_icon_label.pack(side="left")
        self.crop_harvest_count_label = tk.Label(
            harvest_row,
            text="",
            bg=self.colors["panel_dark"],
            fg=self.colors["text"],
            font=("Arial", 10, "bold")
        )
        self.crop_harvest_count_label.pack(side="left", padx=8)

        self.crop_action_button = tk.Button(
            controls,
            text="",
            command=self.crop_primary_action,
            bg=self.colors["green"],
            fg="white",
            activebackground=self.colors["accent_light"],
            activeforeground="white",
            font=("Arial", 11, "bold"),
            pady=7
        )
        self.crop_action_button.pack(fill="x", padx=12, pady=(10, 5))

        self.crop_cost_yield_label = tk.Label(
            controls,
            text="",
            bg=self.colors["panel"],
            fg=self.colors["cream"],
            font=("Arial", 9),
            justify="center"
        )
        self.crop_cost_yield_label.pack(fill="x", padx=8, pady=5)

        tk.Label(
            controls,
            text=(
                "Tip: click a ripe crop to harvest it; click other plots to manage them.\n"
                "Buy seeds in the Seed Shop. Farm Plot research can keep adding more plots."
            ),
            bg=self.colors["panel"],
            fg=self.colors["cream"],
            font=("Arial", 8),
            justify="center",
            wraplength=270
        ).pack(fill="x", padx=8, pady=(8, 4))

        self.update_crop_ui(force=True)

    def ensure_crop_plot_widgets(self):
        """Create any missing plot cards after research expands the farm."""
        if not hasattr(self, "crop_plot_grid"):
            return

        while len(self.crop_plot_card_frames) < self.max_crop_plots:
            self.create_crop_plot_widget(
                len(self.crop_plot_card_frames)
            )

        if hasattr(self, "crop_plot_scroll_canvas"):
            self.root.after_idle(
                lambda: self.crop_plot_scroll_canvas.configure(
                    scrollregion=self.crop_plot_scroll_canvas.bbox("all")
                )
            )

    def create_crop_plot_widget(self, index):
        """Create one visual Farm Plot card at the next 2-column grid slot."""
        card = tk.Frame(
            self.crop_plot_grid,
            bg=self.colors["panel"],
            highlightthickness=3,
            highlightbackground=self.colors["panel"]
        )
        card.grid(
            row=index // 2,
            column=index % 2,
            padx=7,
            pady=7
        )

        canvas = tk.Canvas(
            card,
            width=255,
            height=255,
            bg=self.colors["panel_dark"],
            highlightthickness=0,
            cursor="hand2"
        )
        canvas.pack(padx=4, pady=(4, 0))
        canvas.create_image(
            127,
            127,
            image=self.crop_plot_base_image,
            anchor="center",
            tags=("plot_base",)
        )
        stage_item = canvas.create_image(
            127,
            127,
            image="",
            anchor="center",
            tags=("crop_layer",)
        )
        lock_item = canvas.create_text(
            127,
            127,
            text="",
            fill="white",
            font=("Arial", 18, "bold"),
            justify="center",
            tags=("plot_lock",)
        )
        ready_item = canvas.create_text(
            232,
            22,
            text="",
            fill="#7CFC78",
            font=("Arial", 26, "bold"),
            anchor="ne",
            tags=("crop_ready_check",)
        )
        canvas.bind(
            "<Button-1>",
            lambda event, plot_index=index:
                self.on_crop_plot_click(plot_index)
        )

        title = tk.Label(
            card,
            text=f"Plot {index + 1}",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 10, "bold"),
            pady=3
        )
        title.pack(fill="x")

        replant_var = tk.BooleanVar(value=False)
        replant_check = tk.Checkbutton(
            card,
            text="Replant same crop",
            variable=replant_var,
            command=lambda plot_index=index:
                self.set_crop_auto_replant(plot_index),
            bg=self.colors["panel"],
            fg=self.colors["text"],
            activebackground=self.colors["panel"],
            activeforeground=self.colors["text"],
            selectcolor=self.colors["panel_dark"],
            font=("Arial", 8, "bold")
        )
        replant_check.pack(fill="x", padx=6, pady=(1, 5))
        replant_check.pack_forget()

        self.crop_plot_replant_vars.append(replant_var)
        self.crop_plot_replant_checks.append(replant_check)
        self.crop_plot_card_frames.append(card)
        self.crop_plot_canvases.append(canvas)
        self.crop_plot_stage_items.append(stage_item)
        self.crop_plot_lock_items.append(lock_item)
        self.crop_plot_ready_items.append(ready_item)
        self.crop_plot_title_labels.append(title)

    def on_crop_choice_changed(self, *_args):
        """Refresh the selected empty plot when the intended crop changes."""
        self.update_crop_ui(force=True)

    def on_crop_plot_click(self, index):
        """Select a plot, and harvest it immediately when its crop is ripe."""
        if not (0 <= index < len(self.crop_plots)):
            return
        if index >= self.crop_plots_owned:
            return

        self.select_crop_plot(index)
        plot = self.crop_plots[index]
        if (
            plot.get("crop") in self.crop_definitions
            and plot.get("ready")
        ):
            self.harvest_crop_plot(index, automatic=False)

    def select_crop_plot(self, index):
        if not (0 <= index < len(self.crop_plots)):
            return
        if index >= self.crop_plots_owned:
            return
        self.selected_crop_plot_index = index
        plot = self.crop_plots[index]
        if plot.get("crop") in self.crop_definitions:
            self.crop_choice_variable.set(plot["crop"])
        self.update_crop_ui(force=True)

    def buy_next_crop_plot(self):
        """Farm plots are unlocked only through Farm Plot research."""
        self.show_tab("Upgrades")

    def open_seed_shop(self):
        """Open the crop-tab Seed Shop."""
        if (
            self.seed_shop_window is not None
            and self.seed_shop_window.winfo_exists()
        ):
            self.seed_shop_window.lift()
            self.refresh_seed_shop()
            return

        window = tk.Toplevel(self.root)
        self.seed_shop_window = window
        window.title("Seed Shop")
        window.configure(bg=self.colors["panel_dark"])
        window.resizable(False, False)
        window.transient(self.root)

        tk.Label(
            window,
            text="Seed Shop",
            bg=self.colors["accent"],
            fg="white",
            font=("Arial", 17, "bold"),
            pady=7
        ).pack(fill="x")

        self.seed_shop_credit_label = tk.Label(
            window,
            text="",
            bg=self.colors["panel_dark"],
            fg=self.colors["gold"],
            font=("Arial", 11, "bold"),
            pady=6
        )
        self.seed_shop_credit_label.pack(fill="x")

        shop_body = tk.Frame(window, bg=self.colors["panel_dark"])
        shop_body.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.seed_shop_count_labels = {}

        for crop_name, definition in self.crop_definitions.items():
            row = tk.Frame(
                shop_body,
                bg=self.colors["panel"],
                highlightthickness=1,
                highlightbackground=self.colors["accent"]
            )
            row.pack(fill="x", pady=3)

            tk.Label(
                row,
                image=self.crop_shop_seed_images[crop_name],
                bg=self.colors["panel"]
            ).pack(side="left", padx=7, pady=5)

            text_holder = tk.Frame(row, bg=self.colors["panel"])
            text_holder.pack(side="left", fill="x", expand=True, padx=4)

            tk.Label(
                text_holder,
                text=crop_name,
                bg=self.colors["panel"],
                fg=self.colors["text"],
                font=("Arial", 11, "bold"),
                anchor="w"
            ).pack(fill="x")

            count_label = tk.Label(
                text_holder,
                text="",
                bg=self.colors["panel"],
                fg=self.colors["cream"],
                font=("Arial", 9),
                anchor="w"
            )
            count_label.pack(fill="x")
            self.seed_shop_count_labels[crop_name] = count_label

            price = int(definition["seed_price"])
            tk.Button(
                row,
                text=f"Buy 1\n{self.test_price(price)} Cr",
                command=lambda name=crop_name: self.buy_crop_seeds(name, 1),
                bg=self.colors["green"],
                fg="white",
                width=8
            ).pack(side="left", padx=3, pady=5)

            tk.Button(
                row,
                text=f"Buy 5\n{self.test_price(price * 5)} Cr",
                command=lambda name=crop_name: self.buy_crop_seeds(name, 5),
                bg=self.colors["blue"],
                fg="white",
                width=8
            ).pack(side="left", padx=(3, 7), pady=5)

        window.protocol("WM_DELETE_WINDOW", self.close_seed_shop)
        self.refresh_seed_shop()

    def close_seed_shop(self):
        if (
            self.seed_shop_window is not None
            and self.seed_shop_window.winfo_exists()
        ):
            self.seed_shop_window.destroy()
        self.seed_shop_window = None
        self.seed_shop_count_labels = {}

    def refresh_seed_shop(self):
        if (
            self.seed_shop_window is None
            or not self.seed_shop_window.winfo_exists()
        ):
            return

        self.seed_shop_credit_label.config(
            text=f"Credits available: {self.format_number(self.credits)}"
        )
        for crop_name, label in self.seed_shop_count_labels.items():
            self.set_purchase_option_visible(label.master.master, self.is_crop_unlocked(crop_name))
            definition = self.crop_definitions[crop_name]
            label.config(
                text=(
                    f"Owned: {self.crop_seed_inventory.get(crop_name, 0)} seeds  •  "
                    f"{self.test_price(int(definition['seed_price']))} Credit each"
                )
            )

    def buy_crop_seeds(self, crop_name, amount=1):
        if crop_name not in self.crop_definitions:
            return
        if not self.is_crop_unlocked(crop_name):
            tf_panels.notice(self,
                "Seeds Locked",
                f"{crop_name} seeds must be unlocked in Upgrades > Seeds first.",
                parent=(
                    self.seed_shop_window
                    if self.seed_shop_window is not None
                    and self.seed_shop_window.winfo_exists()
                    else self.root
                )
            )
            return
        amount = max(1, int(amount))
        cost = self.test_price(int(self.crop_definitions[crop_name]["seed_price"]) * amount)
        if self.credits < cost:
            parent = (
                self.seed_shop_window
                if self.seed_shop_window is not None
                and self.seed_shop_window.winfo_exists()
                else self.root
            )
            tf_panels.notice(self,
                "Not Enough Credits",
                f"{amount} {crop_name} seed{'s' if amount != 1 else ''} cost "
                f"{cost} Credits.",
                parent=parent
            )
            return

        self.credits -= cost
        self.crop_seed_inventory[crop_name] = (
            self.crop_seed_inventory.get(crop_name, 0) + amount
        )
        self.refresh_seed_shop()
        self.update_crop_ui(force=True)

    def crop_primary_action(self):
        index = self.selected_crop_plot_index
        if not (0 <= index < self.crop_plots_owned):
            return

        plot = self.crop_plots[index]
        if plot.get("crop") is None:
            self.plant_selected_crop()
        elif plot.get("withered"):
            crop_growth.clear(self, index)
            self.update_crop_ui(force=True)
        elif plot.get("ready"):
            self.harvest_selected_crop()

    def plant_selected_crop(self):
        index = self.selected_crop_plot_index
        if not (0 <= index < self.crop_plots_owned):
            return

        if self.crop_plots[index].get("crop") is not None:
            return
        crop_name = self.crop_choice_variable.get()
        if crop_name not in self.crop_definitions:
            return
        if not self.is_crop_unlocked(crop_name):
            messagebox.showinfo(
                "Crop Locked",
                f"{crop_name} must be unlocked in Upgrades > Seeds first.",
                parent=self.root
            )
            return
        if self.crop_seed_inventory.get(crop_name, 0) <= 0:
            messagebox.showinfo(
                "No Seeds",
                f"You do not have any {crop_name} seeds. Visit the Seed Shop.",
                parent=self.root
            )
            return

        self.crop_seed_inventory[crop_name] -= 1
        auto_replant = bool(self.crop_plots[index].get("auto_replant", False))
        self.crop_plots[index] = {
            "crop": crop_name,
            "elapsed": 0.0,
            "ready": False,
            "auto_replant": auto_replant
        }
        self._crop_plot_rendered[index] = None
        self.update_crop_ui(force=True)
        self.refresh_seed_shop()

    # Seed Recovery update v1
    def seed_recovery_chance(self):
        return max(0, min(10, int(getattr(self, "seed_recovery_level", 0)))) / 10.0

    def buy_seed_recovery(self):
        level = int(round(self.seed_recovery_chance() * 10))
        if not self.farm_plot_unlocked or level >= 10 or self.credits < self.test_price(1000):
            return
        self.credits -= self.test_price(1000)
        self.seed_recovery_level = level + 1
        self.refresh_seed_recovery_ui()
        self.update_ui()

    def refresh_seed_recovery_ui(self):
        button = getattr(self, "seed_recovery_upgrade_button", None)
        if button is None:
            return
        level = int(round(self.seed_recovery_chance() * 10))
        text = ("Seed Recovery\n100% chance per harvest\nMAX LEVEL (10/10)"
                if level >= 10 else
                f"Seed Recovery ({level}/10)\n{level * 10}% -> {(level + 1) * 10}% per harvest\nCost {self.test_price(1000):,} Credits")
        button.config(text=text, state=("normal" if self.farm_plot_unlocked
                      and level < 10 and self.credits >= self.test_price(1000) else "disabled"))

    def recover_harvest_seed(self, crop_name):
        chance = self.seed_recovery_chance()
        if chance <= 0 or random.random() >= chance:
            return False
        self.crop_seed_inventory[crop_name] = self.crop_seed_inventory.get(crop_name, 0) + 1
        self.show_seed_recovery_notice(crop_name)
        self.refresh_seed_shop()
        return True

    def show_seed_recovery_notice(self, crop_name):
        label = getattr(self, "_seed_recovery_notice", None)
        if label is None or not label.winfo_exists():
            label = tk.Label(self.root, bg=self.colors["panel_dark"], fg="white",
                             font=("Arial", 11, "bold"), padx=14, pady=8)
            self._seed_recovery_notice = label
        pending = getattr(self, "_seed_recovery_notice_timer", None)
        if pending is not None:
            self.root.after_cancel(pending)
        label.config(text=f"+1 {crop_name} Seed recovered!")
        label.place(relx=0.5, rely=0.94, anchor="s")
        label.lift()
        def hide():
            self._seed_recovery_notice_timer = None
            if label.winfo_exists():
                label.place_forget()
        self._seed_recovery_notice_timer = self.root.after(2500, hide)

    def harvest_selected_crop(self):
        self.harvest_crop_plot(self.selected_crop_plot_index, automatic=False)

    def harvest_crop_plot(self, index, automatic=False):
        if not (0 <= index < self.crop_plots_owned):
            return False

        plot = self.crop_plots[index]
        crop_name = plot.get("crop")
        if (
            crop_name not in self.crop_definitions
            or not plot.get("ready")
            or plot.get("withered")
        ):
            return False

        definition = self.crop_definitions[crop_name]
        crop_yield = random.randint(
            int(definition.get("yield_min", 1)),
            min(6, int(definition.get("yield_max", 6)))
        )
        crop_yield = manager_specs.crop_yield(self, crop_name, crop_yield)
        # Whole crop units: preserve percentage bonuses on average without fractions.
        whole_yield = math.floor(crop_yield)
        fraction = crop_yield - whole_yield
        crop_yield = whole_yield + int(fraction > 0 and random.random() < fraction)
        resource_name = definition["harvest_name"]

        self.harvested_crops[crop_name] = (
            self.harvested_crops.get(crop_name, 0) + crop_yield
        )
        self.resources[resource_name] = (
            self.resources.get(resource_name, 0) + crop_yield
        )
        self.set_header_resource_visible(resource_name, True)

        harvesting_member = self.get_next_harvester() if automatic else None
        self.record_crop_harvest(
            crop_name,
            crop_yield,
            member=harvesting_member
        )

        self.recover_harvest_seed(crop_name)

        crop_growth.after_harvest(self, plot)

        self._crop_plot_rendered[index] = None
        if not automatic:
            self.update_crop_ui(force=True)
            self.refresh_seed_shop()
            self.update_ui()
        return True

    def get_crop_stage(self, plot):
        return crop_growth.stage(self, plot)

    def process_crop_growth(self, delta_time):
        """Advance every unlocked crop plot in real time."""
        changed = False
        delta_time = max(0.0, float(delta_time))

        for index in range(self.crop_plots_owned):
            plot = self.crop_plots[index]
            crop_name = plot.get("crop")
            if crop_name in self.crop_definitions and plot.get("withered"):
                changed = crop_growth.advance_spent(self, index, delta_time) or changed
                continue
            if (
                crop_name not in self.crop_definitions
                or plot.get("ready")
            ):
                continue

            duration = float(self.crop_definitions[crop_name]["duration"])
            old_stage = self.get_crop_stage(plot)
            plot["elapsed"] = min(
                duration,
                float(plot.get("elapsed", 0.0)) + delta_time
            )
            if plot["elapsed"] >= duration:
                plot["ready"] = True
            new_stage = self.get_crop_stage(plot)

            if (
                old_stage != new_stage
                or plot.get("ready")
                or index == self.selected_crop_plot_index
            ):
                changed = True

        if self.has_harvester():
            for index in range(self.crop_plots_owned):
                if self.crop_plots[index].get("ready"):
                    if self.harvest_crop_plot(index, automatic=True):
                        changed = True

        if changed and hasattr(self, "crop_plot_canvases"):
            self.update_crop_ui(force=False)

    def update_crop_ui(self, force=False):
        if not hasattr(self, "crop_plot_canvases"):
            return

        self.ensure_crop_plot_capacity(self.crop_plots_owned)
        self.crop_owned_label.config(
            text=f"Plots Owned: {self.crop_plots_owned}"
        )
        self.refresh_crop_choice_states()

        next_index = self.crop_plots_owned
        self.buy_plot_button.config(
            text=f"Research Plot {next_index + 1} in Upgrades",
            state="normal"
        )

        for index in range(self.max_crop_plots):
            owned = index < self.crop_plots_owned
            plot = self.crop_plots[index]
            crop_name = plot.get("crop") if owned else None
            stage = self.get_crop_stage(plot) if owned else 0
            signature = (owned, crop_name, stage, bool(plot.get("ready")))

            selected = owned and index == self.selected_crop_plot_index
            self.crop_plot_card_frames[index].config(
                highlightbackground=(
                    self.colors["accent_light"]
                    if selected
                    else self.colors["panel"]
                )
            )

            if force or signature != self._crop_plot_rendered[index]:
                # Growth sprites already include plot-relative positioning.
                self.crop_plot_canvases[index].coords(
                    self.crop_plot_stage_items[index],
                    127,
                    127
                )
                if owned and crop_name in self.crop_definitions and stage > 0:
                    image = self.crop_stage_images[crop_name][stage]
                    self.crop_plot_canvases[index].itemconfig(
                        self.crop_plot_stage_items[index],
                        image=image
                    )
                else:
                    self.crop_plot_canvases[index].itemconfig(
                        self.crop_plot_stage_items[index],
                        image=""
                    )

                if owned:
                    self.crop_plot_canvases[index].itemconfig(
                        self.crop_plot_lock_items[index],
                        text=""
                    )
                else:
                    self.crop_plot_canvases[index].itemconfig(
                        self.crop_plot_lock_items[index],
                        text="LOCKED\nResearch Required"
                    )

                self.crop_plot_canvases[index].itemconfig(
                    self.crop_plot_ready_items[index],
                    text=("✓" if owned and plot.get("ready") else "")
                )
                self._crop_plot_rendered[index] = signature

            if not owned:
                title = f"Plot {index + 1} — Locked"
            elif crop_name in self.crop_definitions:
                if plot.get("withered"):
                    title = f"Plot {index + 1} — Withered"
                elif plot.get("ready"):
                    title = f"Plot {index + 1} — Ready!"
                else:
                    title = f"Plot {index + 1} — {crop_name} ({stage}/9)"
            else:
                title = f"Plot {index + 1} — Empty"
            self.crop_plot_title_labels[index].config(text=title)

            if index < len(self.crop_plot_replant_checks):
                check = self.crop_plot_replant_checks[index]
                var = self.crop_plot_replant_vars[index]
                var.set(bool(plot.get("auto_replant", False)))
                if owned and self.has_harvester():
                    if not check.winfo_manager():
                        check.pack(fill="x", padx=6, pady=(1, 5))
                else:
                    if check.winfo_manager():
                        check.pack_forget()

        if self.selected_crop_plot_index >= self.crop_plots_owned:
            self.selected_crop_plot_index = max(0, self.crop_plots_owned - 1)

        index = self.selected_crop_plot_index
        plot = self.crop_plots[index]
        planted_crop = plot.get("crop")
        selected_crop = (
            planted_crop
            if planted_crop in self.crop_definitions
            else self.crop_choice_variable.get()
        )
        if selected_crop not in self.crop_definitions:
            selected_crop = "Hay Grass"
            self.crop_choice_variable.set(selected_crop)

        definition = self.crop_definitions[selected_crop]
        harvest_name = definition["harvest_name"]

        self.crop_details_header.config(text=f"Plot {index + 1} Details")
        self.crop_seed_icon_label.config(
            image=self.crop_seed_images[selected_crop]
        )
        self.crop_harvest_icon_label.config(
            image=self.crop_harvest_images[selected_crop]
        )
        self.crop_seed_count_label.config(
            text=f"{selected_crop} Seeds: "
                 f"{self.crop_seed_inventory.get(selected_crop, 0)}"
        )
        self.crop_harvest_count_label.config(
            text=f"Harvested {harvest_name}: "
                 f"{self.harvested_crops.get(selected_crop, 0)}"
        )
        sell_price = self.resource_prices.get(harvest_name, 0)
        self.crop_cost_yield_label.config(
            text=(
                f"Seed shop price: {self.test_price(int(definition['seed_price']))} Credits each\n"
                f"Harvest yield: {definition['yield_min']}–{definition['yield_max']} {harvest_name}\n"
                f"Sell price: {sell_price} Credits each"
            )
        )

        if planted_crop not in self.crop_definitions:
            self.crop_choice_menu.config(state="normal")
            self.crop_progress_variable.set(0.0)
            self.crop_status_label.config(
                text=f"Plot {index + 1} — Empty",
                fg=self.colors["text"]
            )
            self.crop_stage_label.config(
                text=f"Ready to plant {selected_crop}."
            )
            seeds = self.crop_seed_inventory.get(selected_crop, 0)
            self.crop_action_button.config(
                text=f"Plant {selected_crop}",
                state=("normal" if seeds > 0 else "disabled"),
                bg=self.colors["green"]
            )
            return

        if self.crop_choice_variable.get() != planted_crop:
            self.crop_choice_variable.set(planted_crop)
        self.crop_choice_menu.config(state="disabled")

        definition = self.crop_definitions[planted_crop]
        duration = float(definition["duration"])
        elapsed = min(duration, max(0.0, float(plot.get("elapsed", 0.0))))
        stage = self.get_crop_stage(plot)
        progress = crop_growth.progress(plot, duration)
        self.crop_progress_variable.set(progress)

        # Refresh icons/counts in case the plot's crop forced the selector.
        self.crop_seed_icon_label.config(
            image=self.crop_seed_images[planted_crop]
        )
        self.crop_harvest_icon_label.config(
            image=self.crop_harvest_images[planted_crop]
        )
        self.crop_seed_count_label.config(
            text=f"{planted_crop} Seeds: "
                 f"{self.crop_seed_inventory.get(planted_crop, 0)}"
        )
        self.crop_harvest_count_label.config(
            text=f"Harvested {definition['harvest_name']}: "
                 f"{self.harvested_crops.get(planted_crop, 0)}"
        )
        self.crop_cost_yield_label.config(
            text=(
                f"Seed shop price: {self.test_price(int(definition['seed_price']))} Credits each\n"
                f"Harvest yield: {definition['yield_min']}–{definition['yield_max']} {definition['harvest_name']}"
            )
        )

        if plot.get("withered"):
            self.crop_status_label.config(text=f"{planted_crop} — Withered", fg=self.colors["text"])
            self.crop_stage_label.config(text=f"Stage 9 of 9 • Withered\n{crop_growth.summary(plot)} • Clear to plant again.")
            self.crop_action_button.config(text="Clear withered crop", state="normal", bg=self.colors["green"])
            return

        if plot.get("ready"):
            self.crop_status_label.config(
                text=f"{planted_crop} — Ready!",
                fg="#8fe388"
            )
            self.crop_stage_label.config(
                text=(
                    f"Stage 8 of 9 • Harvest ready • {crop_growth.summary(plot)}\n"
                    "Click the ripe crop or use the Harvest button."
                )
            )
            self.crop_action_button.config(
                text=(
                    f"Harvest {definition['yield_min']}–{definition['yield_max']} "
                    f"{definition['harvest_name']}"
                ),
                state="normal",
                bg=self.colors["green"]
            )
            return

        remaining = max(0, int(math.ceil(duration - elapsed)))
        stage_name = crop_growth.STAGES[stage - 1]
        self.crop_status_label.config(
            text=f"{planted_crop} — Growing",
            fg=self.colors["text"]
        )
        self.crop_stage_label.config(
            text=(
                f"Stage {stage} of 9 • {stage_name}\n"
                f"{remaining} sec until harvest • {crop_growth.summary(plot)}"
            )
        )
        self.crop_action_button.config(
            text="Growing...",
            state="disabled",
            bg=self.colors["panel_dark"]
        )

    # ========================================================
    # JOURNAL
    # ========================================================

    def load_journal_entries(self, filename):
        """Load [Entry Name] journal sections from data/journal/*.txt."""
        path = os.path.join(DATA_DIR, "journal", filename)
        entries = {}
        current = None
        lines = []
        try:
            with open(path, "r", encoding="utf-8") as handle:
                for raw in handle:
                    line = raw.rstrip("\n")
                    stripped = line.strip()
                    if stripped.startswith("#"):
                        continue
                    if stripped.startswith("[") and stripped.endswith("]"):
                        if current is not None:
                            entries[current] = "\n".join(lines).strip()
                        current = stripped[1:-1].strip()
                        lines = []
                    elif current is not None:
                        lines.append(line)
                if current is not None:
                    entries[current] = "\n".join(lines).strip()
        except OSError:
            pass
        if filename == "research.txt":
            entries.update(self.load_journal_entries("man_milker.txt"))
        if filename == "crops.txt":
            for name, description in {'Wheat': 'Golden heads of grain harvested from sturdy stalks.', 'Cocoa Pods': 'Colorful pods grown on a leafy cocoa tree.', 'Garlic': 'Fragrant bulbs grown beneath slender green leaves.', 'Rice': 'Ripe grain gathered from drooping golden seed heads.', 'Sunflower Seeds': 'Seeds harvested from the center of a mature sunflower. Harvested produce is separate from planting seeds bought in the Seed Shop.', 'Sugar Beets': 'Pale, sweet roots beneath a crown of red-veined leaves.', 'Potatoes': 'Earthy tubers grown beneath leafy, flowering plants.', 'Onions': 'Golden bulbs topped with long green leaves.', 'Tomatoes': 'Juicy red fruit picked from flowering vines.', 'Lettuce': 'Crisp leaves forming a full green head.', 'Cucumbers': 'Long green fruit hanging from climbing vines.'}.items():
                entries.setdefault(name, description)
        return entries

    def get_journal_image(self, category, name):
        """Resolve an existing game image for a Journal entry."""
        from farm_commissions import journal_image
        if category in ("Commissions", "Magazines"):
            return journal_image(self, category, name)
        if category == "Species":
            if name == "Human":
                human_root = os.path.join(
                    ASSET_DIR,
                    "Farmhand",
                    "Human"
                )
                choices = []
                if os.path.isdir(human_root):
                    for set_folder in os.listdir(human_root):
                        set_path = os.path.join(human_root, set_folder)
                        if not os.path.isdir(set_path):
                            continue
                        for filename in os.listdir(set_path):
                            if (
                                filename.lower().startswith("female_")
                                and filename.lower().endswith(".png")
                            ):
                                choices.append(
                                    os.path.join(
                                        "Farmhand",
                                        "Human",
                                        set_folder,
                                        filename
                                    ).replace(os.sep, "/")
                                )
                if choices:
                    return random.choice(choices)

            for gender in ("Female", "Male"):
                choices = ANIMAL_PORTRAITS.get(
                    (name, gender),
                    []
                )
                if choices:
                    return choices[0]
        elif category == "Research":
            # Researchable jobs use the same artwork shown in the Jobs panel.
            # Only researched jobs ever reach the Journal's discovered set.
            if name in self.researched_jobs:
                job_data = self.job_definitions.get(name)
                if job_data and job_data.get("image"):
                    return job_data["image"]
                if name == "Livestreamer":
                    return "Jobs/job_livestreamer.png"

            mapping = {
                "Milking Machine": "Upgrades/upgrade_milking_machine.png",
                "Safety Shears": "Upgrades/upgrade_safety_shears.png",
                "Nesting Boxes": "Upgrades/upgrade_nesting_boxes.png",
                "Scale Polisher": "Upgrades/upgrade_scale_polisher.png",
                "Farm Expansion": "Upgrades/upgrade_farm_output.png",
                "Apartment": "Upgrades/upgrade_apartment.png",
                "Visitor Center": "VisitorCenter/upgrade.png",
                "Auto Farm": "Upgrades/upgrade_auto_farm.png",
                "Player Auto-Clicker": "Upgrades/upgrade_player_auto_clicker.png",
                "Man Milk": "Upgrades/upgrade_man_milk.png",
                "Reading Material": "Upgrades/upgrade_reading_material.png",
                "Man Milker": "Upgrades/upgrade_man_milker.png",
                "Demon's Touch": "Upgrades/upgrade_demons_touch.png",
                "Pineapple Treats": "Upgrades/upgrade_pineapple_treats.png",
                "Live Streaming Cameras": "Upgrades/upgrade_live_streaming_cameras.png",
                "Pretty Uniform": "Upgrades/upgrade_pretty_uniform.png",
                "Honey Production": "Upgrades/upgrade_honey_production.png",
                "Human Lactation": "Upgrades/upgrade_human_lactation.png",
                "Goat Lactation": "Upgrades/upgrade_goat_lactation.png",
                "Sheep Lactation": "Upgrades/upgrade_sheep_lactation.png",
                "Dragon Lactation": "Upgrades/upgrade_dragon_lactation.png",
                "Demon Lactation": "Upgrades/upgrade_demon_lactation.png",
                "Bimbosian Lactation": "Upgrades/upgrade_bimbosian_lactation.png",
                "Chicken Lactation": "Upgrades/upgrade_chicken_lactation.png",
                "Dog Lactation": "Upgrades/upgrade_dog_lactation.png",
                "Latex Drone Lactation": "Upgrades/upgrade_latex_drone_lactation.png",
                "Farm Drone": "Upgrades/upgrade_farm_drone.png",
                "Sheep Dogs": "Upgrades/upgrade_sheep_dogs.png",
                "Drone Warehouse": "Upgrades/upgrade_drone_warehouse.png",
                "Hive": "Upgrades/upgrade_hive.png",
                "Cow Room": "Upgrades/upgrade_cow_room.png",
                "Sheep Room": "Upgrades/upgrade_sheep_room.png",
                "Goat Room": "Upgrades/upgrade_goat_room.png",
                "Demon Room": "Upgrades/upgrade_demon_room.png",
                "Dragon Room": "Upgrades/upgrade_dragon_room.png",
            }
            return mapping.get(name)
        elif category == "Crops":
            if name == "Meat":
                return "Farm/vegetable_lamb_stage_3.png"
            if name in ("Meat", "Vegetable Lamb"):
                return "Farm/vegetable_lamb_stage_3.png"
            if name == "Mutatoes":
                return "Farm/mutato_basket.png"
            crop_images = {
                definition["harvest_name"]: f"Farm/{definition['slug']}_harvest.png"
                for definition in self.crop_definitions.values()
            }
            return crop_images.get(name)
        elif category == "Products":
            product_images = {
                "Cow Milk": "Items/product_cow_milk.png",
                "Goat Milk": "Items/product_goat_milk.png",
                "Sheep Milk": "Items/product_sheep_milk.png",
                "Dragon Milk": "Items/product_dragon_milk.png",
                "Demon Milk": "Items/product_demon_milk.png",
                "Human Milk": "Items/product_human_milk.png",
                "Alien Milk": "Items/product_alien_milk.png",
                "Chicken Milk": "Items/product_chicken_milk.png",
                "Dog Milk": "Items/product_dog_milk.png",
                "Drone Nutritional Fluid": "Items/product_drone_nutritional_fluid.png",
                "Honey": "Items/product_honey.png",
                "Goat Cheese": "Items/product_goat_cheese.png",
                "Sheep Cheese": "Items/product_sheep_cheese.png",
                "Draconic Cheese": "Items/product_draconic_cheese.png",
                "Demonic Cheese": "Items/product_demonic_cheese.png",
                "Human Milk Cheese": "Items/product_human_milk_cheese.png",
                "Alien Cheese": "Items/product_alien_cheese.png",
                "Fowl Cheese": "Items/product_fowl_cheese.png",
                "Canine Cheese": "Items/product_canine_cheese.png",
                "Drone Nutritional Block": "Items/product_drone_nutritional_block.png",
                "Eggs": "Items/product_eggs.png",
                "Wool": "Items/product_wool.png",
                "Scales": "Items/product_scales.png",
                "Feathers": "Items/product_feathers.png",
                "Man Milk": "Items/product_man_milk.png",
                "Sweater": "Jobs/job_knitting.png",
                "A Dozen Eggs": "Jobs/job_egg_packing.png",
                "Cheese": "Jobs/job_cheesemaking.png",
                "Protein Shake": "Items/crafted_protein_shake.png",
                "Jewelry": "Jobs/job_jewelry_crafting.png",
            }
            return product_images.get(name)
        elif category == "Items":
            data = self.get_gift_item_definitions().get(name)
            if data:
                return data.get("image")
        elif category == "Achievements":
            data = self.get_achievement_definitions().get(name)
            if data:
                return data.get("image")
        elif category == "Events":
            mapping = {
                "A call from Beyond": "Events/event_call_from_beyond.png"
            }
            return mapping.get(name)
        return None

    def get_discovered_journal_entries(self):
        """Return entries earned by the current game state."""
        species = set()

        # Managers must never reveal a species Journal page just by existing.
        # Ordinary species are discovered by encountering a non-Manager
        # Farmhand/Player. Research-gated species are added ONLY when their
        # actual unlock progression has been completed.
        gated_species = {
            "Honey Bee",
            "Latex Drone",
            "Sheep Dog",
            "Bimbosian",
        }

        characters = [
            member
            for member in self.farm_members
            if not getattr(member, "is_manager", False)
        ]
        if (
            self.player_member is not None
            and not getattr(self.player_member, "is_manager", False)
        ):
            characters.append(self.player_member)

        for member in characters:
            form = getattr(member, "form_name", None)
            if form in FORMS and form not in gated_species:
                species.add(form)

        # These pages are progression rewards, not character-presence rewards.
        # This also protects legacy saves that happen to contain one of these
        # forms before its corresponding research has been purchased.
        if self.honey_production_unlocked:
            species.add("Honey Bee")
        if self.farm_drone_unlocked:
            species.add("Latex Drone")
        if self.sheep_dogs_unlocked:
            species.add("Sheep Dog")
        if self.bimbosian_contact_unlocked or "Bimbosian" in self.hired_managers:
            species.add("Bimbosian")

        research = set()
        level_checks = {
            "Milking Machine": self.milking_machine_level,
            "Safety Shears": self.safety_shears_level,
            "Nesting Boxes": self.nesting_level,
            "Scale Polisher": self.scale_polisher_level,
            "Farm Expansion": self.farm_output_level,
            "Apartment": self.comfortable_barn_level,
            "Visitor Center": int(self.visitor_owned),
            "Auto Farm": self.auto_farm_level,
            "Player Auto-Clicker": self.player_autoclick_level,
            "Reading Material": self.reading_material_level,
            "Man Milker": self.man_milker_level,
            "Demon's Touch": self.demon_touch_level,
            "Drone Warehouse": self.drone_warehouse_level,
            "Hive": self.hive_level,
        }
        for name, level in level_checks.items():
            if level > 0:
                research.add(name)

        flag_checks = {
            "Man Milk": self.man_milk_unlocked,
            "Pineapple Treats": self.pineapple_treats_unlocked,
            "Live Streaming Cameras": self.livestream_cameras_unlocked,
            "Pretty Uniform": self.pretty_uniforms_unlocked,
            "Honey Production": self.honey_production_unlocked,
            "Human Lactation": self.human_lactation_unlocked,
            "Farm Drone": self.farm_drone_unlocked,
            "Sheep Dogs": self.sheep_dogs_unlocked,
        }
        for name, unlocked in flag_checks.items():
            if unlocked:
                research.add(name)

        for lactation_species, unlocked in self.lactation_unlocks.items():
            if unlocked and lactation_species in LACTATION_RESEARCH:
                research.add(
                    LACTATION_RESEARCH[lactation_species]["name"]
                )

        for form, unlocked in self.species_room_unlocks.items():
            if unlocked:
                research.add(f"{form} Room")
        research.update(self.researched_jobs)

        items = {
            name for name, count in self.item_inventory.items()
            if count > 0
        }
        for member in characters:
            self.sync_legacy_item_state(member)
            items.update(member.equipped_items.values())

        events = set()
        if self.bimbosian_event_discovered:
            events.add("A call from Beyond")

        crops = {
            definition["harvest_name"]
            for crop_name, definition in self.crop_definitions.items()
            if self.harvested_crops.get(crop_name, 0) > 0
        }

        # Product pages are a reference catalog. Their editable descriptions
        # live in data/journal/products.txt; crops remain discovery-gated.
        products = set(self.load_journal_entries("products.txt"))

        return {
            "Species": species,
            "Research": research,
            "Crops": crops,
            "Products": products,
            "Items": items,
            "Achievements": set(self.unlocked_achievements),
            "Events": events
        }

    def get_achievement_definitions(self):
        """Achievement names, requirements, and supplied Journal artwork."""
        return {
            "Good Habits": {
                "description": "Save your game.",
                "image": "Achievements/achievement_good_habits.png"
            },
            "Achillean Farm": {
                "description": "Reach 200 Farmhands with none being female.",
                "image": "Achievements/achievement_achillean_farm.png"
            },
            "Sapphic Farm": {
                "description": "Reach 200 Farmhands with none being male.",
                "image": "Achievements/achievement_sapphic_farm.png"
            },
            "Much Abuzzz about Bees": {
                "description": "Have 100 Honey Bee Farmhands.",
                "image": "Achievements/achievement_much_abuzzz_about_bees.png"
            },
            "Cheese Monger": {
                "description": "Sell 100 of each currently available type of Cheese.",
                "image": "Achievements/achievement_cheese_monger.png"
            },
            "Man Milk Master": {
                "description": "Sell over 1,000 Man Milk.",
                "image": "Achievements/achievement_man_milk_master.png"
            },
            "Made Partner!": {
                "description": "Generate over 1,000,000 Credits from Live Streaming.",
                "image": "Achievements/achievement_made_partner.png"
            },
            "Massive Mommy Milkers": {
                "description": "Sell 1,000 of each type of Milk.",
                "image": "Achievements/achievement_massive_mommy_milkers.png"
            },
            "Royal Jelly": {
                "description": "Sell 1,000 Honey.",
                "image": "Achievements/achievement_royal_jelly.png"
            },
            "Stream Team": {
                "description": "Have five Farmhands working as Livestreamers.",
                "image": "Achievements/achievement_stream_team.png"
            },
            "Bee-lieve it!": {
                "description": "Have 1,000 Farmhands and have every one be a Honey Bee.",
                "image": "Achievements/achievement_beelieve_it.png"
            },
            "Gender Bender Extreme!": {
                "description": (
                    "Reach 400 Farmhands whose current gender differs from "
                    "their Volunteer gender."
                ),
                "image": "Achievements/achievement_gender_bender_extreme.png"
            },
            "A perfect Trans-action": {
                "description": "Perform a male-to-female Farmhand hire.",
                "image": "Achievements/achievement_perfect_transaction.png"
            },
            "A perfect Trans-ition": {
                "description": "Perform a female-to-male Farmhand hire.",
                "image": "Achievements/achievement_perfect_transition.png"
            },
            "Factory Farm": {
                "description": "Reach 200 Farmhands with only Latex Drones.",
                "image": "Achievements/achievement_factory_farm.png"
            },
            "Bimbosian Invaders!": {
                "description": (
                    "Encounter the Bimbosian empire and hire Queen Xilarxia "
                    "to establish a trade agreement."
                ),
                "image": "Achievements/achievement_bimbosian_invaders.png"
            },
        }

    def record_resource_sale(self, resource, amount):
        if amount <= 0:
            return

        sold_amount = int(amount)
        self.lifetime_resource_sales[resource] = (
            self.lifetime_resource_sales.get(resource, 0) + sold_amount
        )

        crop_resources = {
            definition["harvest_name"]
            for definition in self.crop_definitions.values()
        }
        if resource in crop_resources:
            sale = self.daily_crop_sales.setdefault(
                resource,
                {"amount": 0.0, "credits": 0.0}
            )
            sale["amount"] += sold_amount
            sale["credits"] += (
                sold_amount * self.resource_prices.get(resource, 0)
            )

    def check_achievements(self):
        """Unlock newly completed achievements without interrupting play."""
        defs = self.get_achievement_definitions()
        members = [m for m in self.farm_members if not getattr(m, "is_manager", False)]
        total = len(members)
        sales = self.lifetime_resource_sales

        cheese_types = [
            "Cheese", "Goat Cheese", "Sheep Cheese",
            "Draconic Cheese", "Demonic Cheese", "Human Milk Cheese",
            "Alien Cheese", "Fowl Cheese", "Canine Cheese",
            "Drone Nutritional Block"
        ]
        available_cheeses = [
            c for c in cheese_types
            if c == "Cheese" or self.is_cheese_unlocked(c)
        ]
        milk_types = [
            "Cow Milk", "Goat Milk", "Sheep Milk",
            "Dragon Milk", "Demon Milk", "Human Milk"
        ]

        completed = {
            "Achillean Farm": total >= 200 and all(m.current_gender != "Female" for m in members),
            "Sapphic Farm": total >= 200 and all(m.current_gender != "Male" for m in members),
            "Much Abuzzz about Bees": sum(m.form_name == "Honey Bee" for m in members) >= 100,
            "Cheese Monger": bool(available_cheeses) and all(sales.get(c, 0) >= 100 for c in available_cheeses),
            "Man Milk Master": sales.get("Man Milk", 0) > 1000,
            "Made Partner!": self.lifetime_livestream_credits > 1000000,
            "Massive Mommy Milkers": all(sales.get(milk, 0) >= 1000 for milk in milk_types),
            "Royal Jelly": sales.get("Honey", 0) >= 1000,
            "Stream Team": sum(m.job == "Livestreamer" for m in members) >= 5,
            "Bee-lieve it!": total >= 1000 and all(m.form_name == "Honey Bee" for m in members),
            "Gender Bender Extreme!": sum(m.current_gender != m.original_gender for m in members) >= 400,
            "A perfect Trans-action": any(
                m.original_gender == "Male" and m.current_gender == "Female"
                for m in members
            ),
            "A perfect Trans-ition": any(
                m.original_gender == "Female" and m.current_gender == "Male"
                for m in members
            ),
            "Factory Farm": total >= 200 and all(m.form_name == "Latex Drone" for m in members),
            "Bimbosian Invaders!": "Bimbosian" in self.hired_managers,
        }

        for name, done in completed.items():
            if done and name not in self.unlocked_achievements:
                self.unlocked_achievements.add(name)
                self.achievement_alert_queue.append(name)

        if self.achievement_alert_queue and not self.achievement_alert_active:
            self.show_next_achievement_alert()

    def show_next_achievement_alert(self):
        """Show a compact non-blocking achievement toast with its artwork."""
        if not self.achievement_alert_queue:
            self.achievement_alert_active = False
            return
        self.achievement_alert_active = True
        name = self.achievement_alert_queue.pop(0)
        data = self.get_achievement_definitions()[name]

        alert = tk.Frame(self.game_shell,bg=self.colors['gold'])

        frame = tk.Frame(
            alert, bg=self.colors["panel_dark"],
            highlightthickness=3, highlightbackground=self.colors["gold"],
            padx=8, pady=8
        )
        frame.pack(fill="both", expand=True)

        image = None
        try:
            image = self.load_photo(data["image"], target_size=110)
        except Exception:
            image = None
        if image:
            label = tk.Label(frame, image=image, bg=self.colors["panel_dark"])
            label.image = image
            label.pack(side="left", padx=(0, 10))

        text = tk.Frame(frame, bg=self.colors["panel_dark"])
        text.pack(side="left", fill="both", expand=True)
        tk.Label(
            text, text="ACHIEVEMENT UNLOCKED!",
            bg=self.colors["panel_dark"], fg=self.colors["gold"],
            font=("Arial", 11, "bold")
        ).pack(anchor="w")
        tk.Label(
            text, text=name,
            bg=self.colors["panel_dark"], fg="white",
            font=("Arial", 14, "bold")
        ).pack(anchor="w", pady=(2, 2))
        tk.Label(
            text, text=data["description"],
            bg=self.colors["panel_dark"], fg=self.colors["text"],
            font=("Arial", 9), wraplength=330, justify="left"
        ).pack(anchor="w")

        alert.place(relx=1.0,x=-12,y=42,anchor='ne')
        alert.lift()

        def close_alert():
            try:
                alert.destroy()
            except tk.TclError:
                pass
            self.achievement_alert_active = False
            self.show_next_achievement_alert()

        alert.after(4500, close_alert)

    def safe_open_journal(self):
        """Open Journal and show a useful error instead of failing silently."""
        try:
            self.open_journal()
        except Exception as exc:
            messagebox.showerror(
                "Journal Error",
                (
                    "The Journal could not be opened.\n\n"
                    f"{type(exc).__name__}: {exc}"
                )
            )

    def load_screen_fit_photo(self, filename, max_width, max_height):
        """Load artwork at native size when possible, otherwise scale down safely."""
        path = os.path.join(
            ASSET_DIR,
            *filename.replace("\\", "/").split("/")
        )
        if not os.path.exists(path):
            raise FileNotFoundError(path)

        image = tk.PhotoImage(file=path)
        width = image.width()
        height = image.height()
        factor = 1
        while (
            width // factor > max(1, int(max_width))
            or height // factor > max(1, int(max_height))
        ):
            factor += 1
        if factor > 1:
            image = image.subsample(factor, factor)
        return image

    def confirm_research_with_art(
        self,
        filename,
        source_button,
        purchase_command,
        repeatable=False
    ):
        """Show the research card prominently before allowing a purchase."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Confirm Research")
        dialog.configure(bg=self.colors["panel"])
        dialog.transient(self.root)
        dialog.grab_set()

        screen_w = dialog.winfo_screenwidth()
        screen_h = dialog.winfo_screenheight()
        max_image = max(260, min(int(screen_w * 0.55), int(screen_h * 0.62)))

        try:
            art = self.load_screen_fit_photo(filename, max_image, max_image)
        except Exception:
            art = None

        button_text = str(source_button.cget("text") or "").strip()
        title_line = button_text.split("\n", 1)[0] if button_text else "Research"
        details = button_text if button_text else "Confirm this research purchase?"

        title_label = tk.Label(
            dialog,
            text=title_line,
            bg=self.colors["accent"],
            fg="white",
            font=("Arial", 18, "bold"),
            pady=8
        )
        title_label.pack(fill="x")

        if art:
            art_label = tk.Label(dialog, image=art, bg=self.colors["panel"])
            art_label.image = art
            art_label.pack(padx=14, pady=(14, 8))

        details_label = tk.Label(
            dialog,
            text=details,
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 10, "bold"),
            justify="center",
            wraplength=max(360, min(650, max_image))
        )
        details_label.pack(fill="x", padx=18, pady=(2, 8))

        tk.Label(
            dialog,
            text="Research this upgrade?",
            bg=self.colors["panel"],
            fg=self.colors["gold"],
            font=("Arial", 12, "bold")
        ).pack(pady=(0, 8))

        buttons = tk.Frame(dialog, bg=self.colors["panel"])
        buttons.pack(fill="x", padx=18, pady=(0, 14))

        def confirm():
            if repeatable:
                # Repeatable research stays open so the player can buy
                # additional levels without reopening the card. The latest
                # button text is copied back into the dialog after each
                # purchase so costs/levels remain current.
                purchase_command()
                if not dialog.winfo_exists():
                    return
                refreshed_text = str(source_button.cget("text") or "").strip()
                refreshed_title = (
                    refreshed_text.split("\n", 1)[0]
                    if refreshed_text
                    else title_line
                )
                title_label.config(text=refreshed_title)
                details_label.config(text=(refreshed_text or details))
                return

            dialog.grab_release()
            dialog.destroy()
            purchase_command()

        tk.Button(
            buttons, text="Cancel", command=dialog.destroy,
            bg=self.colors["panel_dark"], fg="white",
            font=("Arial", 10, "bold"), pady=7
        ).pack(side="left", fill="x", expand=True, padx=(0, 5))
        tk.Button(
            buttons, text="Confirm Research", command=confirm,
            bg=self.colors["green"], fg="white",
            font=("Arial", 10, "bold"), pady=7
        ).pack(side="left", fill="x", expand=True, padx=(5, 0))

        dialog.update_idletasks()
        width = min(dialog.winfo_reqwidth(), int(screen_w * 0.92))
        height = min(dialog.winfo_reqheight(), int(screen_h * 0.92))
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2)
        dialog.geometry(f"{width}x{height}+{x}+{y}")

    def open_journal(self):
        """Open the discovery Journal: one unlocked entry per page."""
        lore = {
            "Species": self.load_journal_entries("species.txt"),
            "Research": self.load_journal_entries("research.txt"),
            "Crops": self.load_journal_entries("crops.txt"),
            "Products": self.load_journal_entries("products.txt"),
            "Items": self.load_journal_entries("items.txt"),
            "Achievements": self.load_journal_entries("achievements.txt"),
            "Events": self.load_journal_entries("events.txt"),
        }
        # Achievement definitions remain authoritative for achievement names;
        # achievements.txt supplies editable Journal text and falls back to
        # the built-in description if an entry is omitted.
        for achievement_name, achievement_data in self.get_achievement_definitions().items():
            lore["Achievements"].setdefault(
                achievement_name,
                achievement_data["description"]
            )

        # Gift definitions are authoritative for item names; create a useful
        # fallback entry even when the modder has not written lore yet.
        for item_name in self.get_gift_item_definitions():
            lore["Items"].setdefault(
                item_name,
                "A farm item you have discovered. Add custom lore for this "
                "entry in data/journal/items.txt."
            )
        for form, data in FORMS.items():
            lore["Species"].setdefault(form, data.get("description", ""))
        for job_name in self.researched_jobs:
            lore["Research"].setdefault(
                job_name,
                f"Research that unlocks the {job_name} job."
            )
        lore["Research"].pop("Farm Tours",None)
        lore["Research"]["Visitor Center"] = "Sell tickets, host attractions and recruit new volunteers. Ring the bell to open."
        lore["Research"].setdefault(
            "Sheep Dogs",
            (
                "Unlocks Male and Female Sheep Dog Farmhands. Sheep Dogs produce "
                "Labor, increase the Happiness of all Farmhands by 5%, and increase "
                "resource production from Cows, Chickens, Sheep, and Goats by 5%."
            )
        )

        discovered = self.get_discovered_journal_entries()
        from farm_commissions import journal
        for category, pages in journal(self).items():
            lore[category] = pages
            discovered[category] = set(pages)
        window = tf_panels.Page(self,'Journal','journal',close_text='Back to farm')
        journal_w = max(640,self.game_shell.winfo_width())
        journal_h = max(450,self.game_shell.winfo_height())
        category_bar = tk.Frame(window, bg=self.colors["panel_dark"])
        category_bar.pack(fill="x")
        body = tk.Frame(window, bg=self.colors["cream"])
        body.pack(fill="both", expand=True, padx=12, pady=10)
        nav = tk.Frame(window, bg=self.colors["panel"])
        nav.pack(side="bottom",before=body,fill="x", padx=12, pady=(0, 12))

        state = {"category": "Species", "index": 0, "image": None}

        image_label = tk.Label(body, bg=self.colors["cream"])
        image_label.pack(side="left", padx=18, pady=18)

        text_side = tk.Frame(body, bg=self.colors["cream"])
        text_side.pack(side="left", fill="both", expand=True, padx=(0,18), pady=18)
        title = tk.Label(
            text_side, bg=self.colors["cream"], fg=self.colors["dark_text"],
            font=("Arial", 18, "bold"), anchor="w"
        )
        title.pack(fill="x")
        title.config(wraplength=max(220,int(journal_w*.4)-60),justify='left')
        page_text=tf_panels.Reader(text_side,self.colors)
        page_text.pack(fill='both',expand=True,pady=(12,0))

        counter = tk.Label(
            nav, bg=self.colors["panel"], fg=self.colors["text"],
            font=("Arial", 9, "bold")
        )
        counter.pack(side="left", expand=True)

        def names_for_category():
            cat = state["category"]
            return [n for n in lore[cat] if n in discovered[cat]]

        # Journal active tab highlight v1
        category_buttons = {}

        archive = advertising_journal.Archive(self,window,body,state,counter)
        def render_page():
            for category, button in category_buttons.items():
                selected = category == state["category"]
                button.configure(
                    bg=self.colors["accent"] if selected else self.colors["panel_dark"],
                    fg="white",
                    activebackground=self.colors["accent"] if selected else self.colors["accent_light"],
                    activeforeground="white",
                    relief="sunken" if selected else "flat"
                )
            if archive.route():return
            names = names_for_category()
            if not names:
                title.config(text="No entries discovered yet")
                page_text.config(text="Discover something in this category to add its page to the Journal.")
                image_label.config(image="", text="???", font=("Arial", 28, "bold"),
                                   fg=self.colors["dark_text"])
                counter.config(text="0 discovered")
                return
            state["index"] %= len(names)
            name = names[state["index"]]
            title.config(text=name)
            page_text.config(text=lore[state["category"]].get(name, ""))
            image_path = self.get_journal_image(state["category"], name)
            state["image"] = None
            if image_path:
                try:
                    # Prefer the source image's native resolution. Only
                    # reduce it when needed to keep the Journal usable.
                    safe_image_width = max(250, int(journal_w * 0.58))
                    safe_image_height = max(160, journal_h - 220)
                    state["image"] = self.load_screen_fit_photo(
                        image_path,
                        safe_image_width,
                        safe_image_height
                    )
                except Exception:
                    state["image"] = None
            if state["image"]:
                image_label.config(image=state["image"], text="")
                image_label.image = state["image"]
            else:
                image_label.config(image="", text="No image", font=("Arial", 12, "bold"),
                                   fg=self.colors["dark_text"])
            counter.config(text=f"{state['index'] + 1} / {len(names)} discovered")

        def set_category(cat):
            state["category"] = cat
            state["index"] = 0
            render_page()

        for cat in dict.fromkeys((*(("Species", "Research", "Crops", "Products", "Items", "Achievements", "Events", "Advertising")), 'Commissions', 'Magazines')):
            category_button = tk.Button(
                category_bar, text=cat,
                command=lambda c=cat: set_category(c),
                bg=self.colors["panel_dark"], fg="white",
                activebackground=self.colors["accent_light"],
                activeforeground="white", relief="flat",
                font=("Arial", 10, "bold"), pady=6
            )
            category_buttons[cat] = category_button
            pos=len(category_buttons)-1
            category_bar.grid_columnconfigure(pos%5,weight=1,uniform='journal')
            category_button.grid(row=pos//5,column=pos%5,sticky='ew')

        tk.Button(
            nav, text="◀ Previous",
            command=lambda: (state.__setitem__("index", state["index"] - 1), render_page()),
            bg=self.colors["accent"], fg="white", font=("Arial", 10, "bold")
        ).pack(side="left")
        tk.Button(
            nav, text="Next ▶",
            command=lambda: (state.__setitem__("index", state["index"] + 1), render_page()),
            bg=self.colors["accent"], fg="white", font=("Arial", 10, "bold")
        ).pack(side="right")
        render_page()

        # A purchased Fabricator upgrade also changes an already-open job page.
        journal_upgrade = [self.fabricator.get("upgraded", False)]
        journal_refresh_id = [None]
        def refresh_fabricator_journal_icon():
            upgraded = self.fabricator.get("upgraded", False)
            if upgraded != journal_upgrade[0]:
                journal_upgrade[0] = upgraded
                render_page()
            journal_refresh_id[0] = window.after(500, refresh_fabricator_journal_icon)
        def stop_journal_refresh(event):
            if event.widget is window and journal_refresh_id[0] is not None:
                window.after_cancel(journal_refresh_id[0])
                journal_refresh_id[0] = None
        window.bind("<Destroy>", stop_journal_refresh, add="+")
        journal_refresh_id[0] = window.after(500, refresh_fabricator_journal_icon)

    # ========================================================
    # RIGHT PANEL
    # ========================================================

    def build_right_panel(
        self
    ):
        outer = tk.Frame(
            self.game_shell,
            bg=self.colors["panel"],
            width=420
        )

        outer.grid(
            row=3,
            column=2,
            sticky="nsew"
        )

        outer.grid_propagate(
            False
        )

        # Compact always-visible player slot above Farm Management.
        self.player_area = tk.Frame(
            outer,
            bg=self.colors["panel_dark"],
            highlightthickness=2,
            highlightbackground=self.colors["gold"]
        )
        self.player_area.pack(
            fill="x",
            padx=4,
            pady=(4, 6)
        )

        tk.Label(
            self.player_area,
            text="PLAYER",
            bg=self.colors["gold"],
            fg=self.colors["dark_text"],
            font=("Arial", 10, "bold"),
            pady=2
        ).pack(fill="x")

        self.player_card_host = tk.Frame(
            self.player_area,
            bg=self.colors["panel_dark"]
        )
        self.player_card_host.pack(fill="x")

        management_header = tk.Frame(
            outer,
            bg=self.colors["green"]
        )
        management_header.pack(fill="x")

        tk.Label(
            management_header,
            text="Farm Management",
            bg=self.colors["green"],
            fg="white",
            font=("Arial", 16, "bold"),
            pady=6
        ).pack(side="left", fill="x", expand=True)

        try:
            self.journal_icon = self.load_photo(
                "UI/journal.png",
                target_size=38
            )
        except (FileNotFoundError, tk.TclError):
            self.journal_icon = None

        self.journal_button = tk.Button(
            management_header,
            image=self.journal_icon if self.journal_icon else "",
            text="" if self.journal_icon else "Journal",
            command=self.safe_open_journal,
            bg=self.colors["green"],
            fg="white",
            activebackground=self.colors["accent_light"],
            activeforeground="white",
            relief="flat",
            bd=0,
            padx=5,
            pady=2
        )
        self.journal_button.pack(side="right", padx=(2, 5))

        tab_bar = tk.Frame(
            outer,
            bg=self.colors["panel_dark"]
        )

        tab_bar.pack(
            fill="x"
        )

        self.tabs = {}

        tab_names = [
            "Supply",
            "Upgrades",
            "Jobs",
            "Managers",
            "Items",
            "Sell"
        ]

        # Keep all Farm Management tabs in one guaranteed-visible row.
        # The taller Player card can squeeze a two-row tab bar on smaller
        # windows, which made the lower-row Managers/Items/Sell buttons
        # partially or completely unclickable.
        for name in tab_names:
            button = tk.Button(
                tab_bar,
                text=name,
                command=lambda n=name:
                    self.show_tab(n),
                bg=self.colors["panel_dark"],
                fg="white",
                activebackground=self.colors["accent_light"],
                activeforeground="white",
                bd=1,
                relief="flat",
                padx=3,
                pady=4,
                font=(
                    "Arial",
                    9,
                    "bold"
                )
            )

            button.pack(
                side="left",
                fill="x",
                expand=True,
                padx=1,
                pady=1
            )

            self.tabs[
                name
            ] = button

        # Always-visible Apartment occupancy strip.
        self.apartment_summary_frame = tk.Frame(
            outer,
            bg=self.colors["panel_dark"],
            padx=4,
            pady=3
        )
        self.apartment_summary_frame.pack(fill="x")

        self.apartment_summary_title = tk.Label(
            self.apartment_summary_frame,
            text="APARTMENTS",
            bg=self.colors["panel_dark"],
            fg=self.colors["gold"],
            font=("Arial", 8, "bold")
        )
        self.apartment_summary_title.pack(side="left", padx=(2, 6))

        self.apartment_summary_slots = tk.Frame(
            self.apartment_summary_frame,
            bg=self.colors["panel_dark"]
        )
        self.apartment_summary_slots.pack(side="left", fill="x", expand=True)

        self.right_content = tk.Frame(
            outer,
            bg=self.colors["panel"]
        )

        self.right_content.pack(
            fill="both",
            expand=True
        )

        # ----------------------------------------------------
        # SUPPLY TAB
        # ----------------------------------------------------

        self.supply_tab = tk.Frame(
            self.right_content,
            bg=self.colors["panel"]
        )

        self.serum_cost_label = tk.Label(
            self.supply_tab,
            text="",
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            font=(
                "Arial",
                13,
                "bold"
            ),
            pady=18
        )

        self.serum_cost_label.pack(
            fill="x",
            padx=12,
            pady=15
        )

        tk.Button(
            self.supply_tab,
            text="Buy TF Serum",
            command=
                self.buy_serum,
            bg=self.colors["accent"],
            fg="white",
            font=(
                "Arial",
                12,
                "bold"
            ),
            pady=10
        ).pack(
            fill="x",
            padx=12
        )

        # ----------------------------------------------------
        # UPGRADES TAB
        # ----------------------------------------------------

        self.upgrades_tab = tk.Frame(
            self.right_content,
            bg=self.colors["panel"]
        )

        # Research / Upgrades is divided into functional sections so the
        # list remains manageable as more research is added.
        self.upgrade_category_names = [
            "Productivity",
            "Housing",
            "Farmhands",
            "Items",
            "Seeds"
        ]
        self.upgrade_category_bar = tk.Frame(
            self.upgrades_tab,
            bg=self.colors["panel_dark"],
            padx=3,
            pady=3
        )
        self.upgrade_category_bar.pack(fill="x")
        self.upgrade_category_buttons = {}

        upgrades_holder = tk.Frame(
            self.upgrades_tab,
            bg=self.colors["panel"]
        )
        upgrades_holder.pack(fill="both", expand=True)

        self.upgrades_canvas = tk.Canvas(
            upgrades_holder,
            bg=self.colors["panel"],
            highlightthickness=0
        )
        self.upgrades_scrollbar = tk.Scrollbar(
            upgrades_holder,
            orient="vertical",
            command=self.upgrades_canvas.yview
        )
        self.upgrades_content = tk.Frame(
            self.upgrades_canvas,
            bg=self.colors["panel"]
        )
        self.upgrades_content.bind(
            "<Configure>",
            lambda e: self.upgrades_canvas.configure(
                scrollregion=self.upgrades_canvas.bbox("all")
            )
        )
        self.upgrades_window = self.upgrades_canvas.create_window(
            (0, 0),
            window=self.upgrades_content,
            anchor="nw"
        )
        self.upgrades_canvas.bind(
            "<Configure>",
            lambda e: self.upgrades_canvas.itemconfigure(
                self.upgrades_window,
                width=e.width
            )
        )
        self.upgrades_canvas.configure(
            yscrollcommand=self.upgrades_scrollbar.set
        )
        self.upgrades_canvas.pack(
            side="left",
            fill="both",
            expand=True
        )
        self.upgrades_scrollbar.pack(
            side="right",
            fill="y"
        )

        self.upgrades_canvas.bind(
            "<Enter>",
            lambda e: self.upgrades_canvas.bind_all(
                "<MouseWheel>",
                lambda event: self.upgrades_canvas.yview_scroll(
                    -3 if event.delta > 0 else 3,
                    "units"
                )
            )
        )
        self.upgrades_canvas.bind(
            "<Leave>",
            lambda e: self.upgrades_canvas.unbind_all("<MouseWheel>")
        )

        self.upgrade_section_frames = {}
        section_descriptions = {
            "Productivity": "Output, automation, and production efficiency research.",
            "Housing": "Apartment capacity and specialized species housing.",
            "Farmhands": "Farmhand forms, lactation, and character-focused research.",
            "Items": "Equipment, treats, and item unlock research.",
            "Seeds": "Research unusual crops before their seeds can be purchased or planted."
        }

        for section_name in self.upgrade_category_names:
            section_frame = tk.Frame(
                self.upgrades_content,
                bg=self.colors["panel"]
            )
            self.upgrade_section_frames[section_name] = section_frame

            tk.Label(
                section_frame,
                text=section_name.upper(),
                bg=self.colors["panel"],
                fg=self.colors["gold"],
                font=("Arial", 11, "bold"),
                pady=6
            ).pack(fill="x", padx=8, pady=(4, 0))

            tk.Label(
                section_frame,
                text=section_descriptions[section_name],
                bg=self.colors["panel"],
                fg=self.colors["text"],
                font=("Arial", 8),
                justify="center",
                wraplength=280,
                pady=2
            ).pack(fill="x", padx=10, pady=(0, 5))

        def show_upgrade_section(section_name):
            for name, frame in self.upgrade_section_frames.items():
                frame.pack_forget()
                button = self.upgrade_category_buttons.get(name)
                if button is not None:
                    button.config(
                        bg=self.colors["panel_dark"],
                        relief="flat",
                        bd=1
                    )

            frame = self.upgrade_section_frames.get(section_name)
            if frame is None:
                return

            frame.pack(fill="both", expand=True)
            active_button = self.upgrade_category_buttons.get(section_name)
            if active_button is not None:
                active_button.config(
                    bg=self.colors["accent"],
                    relief="sunken",
                    bd=2
                )

            self.upgrades_canvas.yview_moveto(0)
            self.upgrades_canvas.update_idletasks()
            self.upgrades_canvas.configure(
                scrollregion=self.upgrades_canvas.bbox("all")
            )

        self.show_upgrade_section = show_upgrade_section

        for section_name in self.upgrade_category_names:
            section_button = tk.Button(
                self.upgrade_category_bar,
                text=section_name,
                command=lambda name=section_name: self.show_upgrade_section(name),
                bg=self.colors["panel_dark"],
                fg="white",
                activebackground=self.colors["accent_light"],
                activeforeground="white",
                bd=1,
                relief="flat",
                padx=2,
                pady=4,
                font=("Arial", 8, "bold")
            )
            section_button.pack(
                side="left",
                fill="x",
                expand=True,
                padx=1
            )
            self.upgrade_category_buttons[section_name] = section_button

        self.refresh_seed_upgrade_tab_visibility()

        self.milking_upgrade_button = tk.Button(
            self.upgrade_section_frames["Productivity"],
            command=
                self.buy_milking_machine,
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            font=(
                "Arial",
                9,
                "bold"
            ),
            padx=8,
            pady=10,
            anchor="w",
            justify="left",
            wraplength=205
        )

        self.milking_upgrade_button.pack(
            fill="x",
            padx=12,
            pady=15
        )

        self.shears_upgrade_button = tk.Button(
            self.upgrade_section_frames["Productivity"],
            command=
                self.buy_safety_shears,
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            font=(
                "Arial",
                9,
                "bold"
            ),
            padx=8,
            pady=10,
            anchor="w",
            justify="left",
            wraplength=205
        )

        self.shears_upgrade_button.pack(
            fill="x",
            padx=12,
            pady=5
        )

        # Pixel-art upgrade icons
        self.upgrade_icon_refs = {}

        def make_upgrade_button(
            filename,
            command,
            repeatable=False,
            section="Productivity"
        ):
            # Demon's Touch uses a larger source portrait than the other
            # upgrade icons, so shrink it further to preserve text width.
            icon_subsample = (
                4
                if filename == "Upgrades/upgrade_demons_touch.png"
                else 2
            )
            icon = self.load_photo(
                filename,
                subsample=icon_subsample
            )
            self.upgrade_icon_refs[filename] = icon
            parent = self.upgrade_section_frames.get(
                section,
                self.upgrade_section_frames["Productivity"]
            )
            button = tk.Button(
                parent,
                image=icon,
                compound="left",
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                font=("Arial", 9, "bold"),
                padx=8,
                pady=7,
                anchor="w",
                justify="left",
                wraplength=175
            )
            button.image = icon
            button.config(
                command=lambda b=button, f=filename, c=command, r=repeatable:
                    self.confirm_research_with_art(f, b, c, repeatable=r)
            )
            button.pack(fill="x", padx=12, pady=5)
            return button

        # Put icons on the original upgrades too.
        milk_icon = self.load_photo("Upgrades/upgrade_milking_machine.png", subsample=2)
        shear_icon = self.load_photo("Upgrades/upgrade_safety_shears.png", subsample=2)
        self.upgrade_icon_refs["milk"] = milk_icon
        self.upgrade_icon_refs["shears"] = shear_icon
        self.milking_upgrade_button.config(
            image=milk_icon,
            compound="left",
            anchor="w",
            justify="left",
            wraplength=205
        )
        self.shears_upgrade_button.config(
            image=shear_icon,
            compound="left",
            anchor="w",
            justify="left",
            wraplength=205
        )
        self.milking_upgrade_button.config(
            command=lambda: self.confirm_research_with_art(
                "Upgrades/upgrade_milking_machine.png",
                self.milking_upgrade_button,
                self.buy_milking_machine,
                repeatable=True
            )
        )
        self.shears_upgrade_button.config(
            command=lambda: self.confirm_research_with_art(
                "Upgrades/upgrade_safety_shears.png",
                self.shears_upgrade_button,
                self.buy_safety_shears,
                repeatable=True
            )
        )

        # Keep the Man Milk unlock near the core production upgrades so it
        # remains easy to discover in the scrollable Upgrades list.
        self.man_milk_upgrade_button = make_upgrade_button(
            "Upgrades/upgrade_man_milk.png",
            self.buy_man_milk_upgrade,
            section="Farmhands"
        )

        self.reading_material_upgrade_button = make_upgrade_button(
            "Upgrades/upgrade_reading_material.png",
            self.buy_reading_material,
            repeatable=True,
            section="Items"
        )

        self.man_milker_upgrade_button = make_upgrade_button(
            "Upgrades/upgrade_man_milker.png",
            self.buy_man_milker,
            repeatable=True,
            section="Productivity"
        )

        self.player_autoclick_upgrade_button = make_upgrade_button(
            "Upgrades/upgrade_player_auto_clicker.png",
            self.buy_player_autoclick,
            repeatable=True
        )

        self.nesting_upgrade_button = make_upgrade_button(
            "Upgrades/upgrade_nesting_boxes.png", self.buy_nesting,
            repeatable=True
        )
        self.scale_upgrade_button = make_upgrade_button(
            "Upgrades/upgrade_scale_polisher.png", self.buy_scale_polisher,
            repeatable=True
        )
        self.output_upgrade_button = make_upgrade_button(
            "Upgrades/upgrade_farm_output.png", self.buy_farm_output,
            repeatable=True
        )

        self.farm_plot_research_button = make_upgrade_button(
            "Upgrades/upgrade_farm_plot.png",
            self.buy_farm_plot_research,
            repeatable=True,
            section="Productivity"
        )

        self.grove_upgrade = make_upgrade_button(
            "Upgrades/upgrade_exotics.png", lambda: _exo.purchase(self),
            section="Productivity"
        )
        _exo.links(self)
        self.happiness_upgrade_button = make_upgrade_button(
            "Upgrades/upgrade_apartment.png",
            self.buy_comfortable_barn,
            repeatable=True,
            section="Housing"
        )

        self.studio_upgrade = make_upgrade_button("Advertising/upgrade.png", lambda: advertising_studio.buy_studio(self), section="Productivity")
        advertising_studio.sync(self)
        self.vc_button_state = None
        self.visitor_upgrade = make_upgrade_button(
            "VisitorCenter/upgrade.png",
            lambda: visitor_center.buy(self),
            section="Productivity"
        )

        self.auto_farm_upgrade_button = make_upgrade_button(
            "Upgrades/upgrade_auto_farm.png",
            self.buy_auto_farm,
            repeatable=True
        )

        self.species_room_buttons = {
            "Cow": make_upgrade_button(
                "Upgrades/upgrade_cow_room.png",
                lambda: self.buy_species_room("Cow"),
                section="Housing"
            ),
            "Sheep": make_upgrade_button(
                "Upgrades/upgrade_sheep_room.png",
                lambda: self.buy_species_room("Sheep"),
                section="Housing"
            ),
            "Goat": make_upgrade_button(
                "Upgrades/upgrade_goat_room.png",
                lambda: self.buy_species_room("Goat"),
                section="Housing"
            ),
            "Demon": make_upgrade_button(
                "Upgrades/upgrade_demon_room.png",
                lambda: self.buy_species_room("Demon"),
                section="Housing"
            ),
            "Dragon": make_upgrade_button(
                "Upgrades/upgrade_dragon_room.png",
                lambda: self.buy_species_room("Dragon"),
                section="Housing"
            )
        }

        self.demon_touch_upgrade_button = make_upgrade_button(
            "Upgrades/upgrade_demons_touch.png",
            self.buy_demons_touch,
            repeatable=True
        )

        self.pineapple_treats_upgrade_button = make_upgrade_button(
            "Upgrades/upgrade_pineapple_treats.png",
            self.buy_pineapple_treats,
            section="Items"
        )

        self.livestream_cameras_upgrade_button = make_upgrade_button(
            "Upgrades/upgrade_live_streaming_cameras.png",
            self.buy_livestream_cameras,
            section="Items"
        )

        self.pretty_uniform_upgrade_button = make_upgrade_button(
            "Upgrades/upgrade_pretty_uniform.png",
            self.buy_pretty_uniforms,
            section="Items"
        )

        self.honey_production_upgrade_button = make_upgrade_button(
            "Upgrades/upgrade_honey_production.png",
            self.buy_honey_production,
            section="Farmhands"
        )

        self.human_lactation_upgrade_button = make_upgrade_button(
            "Upgrades/upgrade_human_lactation.png",
            self.buy_human_lactation,
            section="Farmhands"
        )

        self.lactation_upgrade_buttons = {}
        for species, lactation_data in LACTATION_RESEARCH.items():
            self.lactation_upgrade_buttons[species] = make_upgrade_button(
                lactation_data["image"],
                lambda species_name=species: self.buy_species_lactation(species_name),
                section="Farmhands"
            )

        self.farm_drone_upgrade_button = make_upgrade_button(
            "Upgrades/upgrade_farm_drone.png",
            self.buy_farm_drone,
            section="Farmhands"
        )

        self.sheep_dogs_upgrade_button = make_upgrade_button(
            "Upgrades/upgrade_sheep_dogs.png",
            self.buy_sheep_dogs,
            section="Farmhands"
        )

        self.drone_warehouse_upgrade_button = make_upgrade_button(
            "Upgrades/upgrade_drone_warehouse.png",
            self.buy_drone_warehouse,
            repeatable=True,
            section="Housing"
        )

        self.hive_upgrade_button = make_upgrade_button(
            "Upgrades/upgrade_hive.png",
            self.buy_hive,
            repeatable=True,
            section="Housing"
        )

        self.seed_recovery_upgrade_button = make_upgrade_button(
            "Upgrades/upgrade_seed_recovery.png", self.buy_seed_recovery,
            repeatable=True, section="Seeds"
        )

        self.vegetable_lamb_seed_upgrade_button = make_upgrade_button(
            "Farm/vegetable_lamb_seeds.png",
            self.buy_vegetable_lamb_research,
            section="Seeds"
        )
        self.bimberry_seed_upgrade_button = make_upgrade_button(
            "Farm/bimberry_seeds.png",
            self.buy_bimberry_research,
            section="Seeds"
        )
        self.mutato_seed_upgrade_button = make_upgrade_button(
            "Farm/mutato_basket.png",
            self.buy_mutato_research,
            section="Seeds"
        )
        self.refresh_special_seed_research_ui()

        # Farmhand upgrade grouping v1: general, then alphabetical by type.
        farmhand_groups = [
            ("General", [self.man_milk_upgrade_button]),
            ("Bees", [self.honey_production_upgrade_button]),
            ("Bimbosians", [self.lactation_upgrade_buttons.get("Bimbosian")]),
            ("Chickens", [self.lactation_upgrade_buttons.get("Chicken")]),
            ("Demons", [self.lactation_upgrade_buttons.get("Demon")]),
            ("Dragons", [self.lactation_upgrade_buttons.get("Dragon")]),
            ("Goats", [self.lactation_upgrade_buttons.get("Goat")]),
            ("Humans", [self.human_lactation_upgrade_button]),
            ("Latex Drones", [self.farm_drone_upgrade_button,
                              self.lactation_upgrade_buttons.get("Latex Drone")]),
            ("Sheep", [self.lactation_upgrade_buttons.get("Sheep")]),
            ("Sheep Dogs", [self.sheep_dogs_upgrade_button,
                            self.lactation_upgrade_buttons.get("Sheep Dog")]),
        ]
        farmhand_parent = self.upgrade_section_frames["Farmhands"]
        farmhand_pack_options = {}
        for _, buttons in farmhand_groups:
            for button in buttons:
                if button is not None and button.master == farmhand_parent:
                    options = button.pack_info()
                    options.pop("in", None)
                    farmhand_pack_options[button] = options
                    button.pack_forget()
        self.farmhand_research_headings = []
        for heading, buttons in farmhand_groups:
            buttons = [button for button in buttons if button in farmhand_pack_options]
            if not buttons:
                continue
            heading_widget = tk.Label(
                farmhand_parent, text=heading,
                bg=self.colors["panel_dark"], fg="white",
                font=("Arial", 10, "bold"), anchor="w", padx=8, pady=4
            )
            heading_widget.pack(fill="x", padx=12, pady=(10, 2))
            self.farmhand_research_headings.append((heading_widget, buttons))
            for button in buttons:
                button.pack(**farmhand_pack_options[button])

        # Start on the production-focused research section.
        self.show_upgrade_section("Productivity")

        # ----------------------------------------------------
        # JOBS TAB
        # ----------------------------------------------------

        self.jobs_tab = tk.Frame(
            self.right_content,
            bg=self.colors["panel"]
        )

        jobs_holder = tk.Frame(
            self.jobs_tab,
            bg=self.colors["panel"]
        )
        jobs_holder.pack(fill="both", expand=True)

        self.jobs_canvas = tk.Canvas(
            jobs_holder,
            bg=self.colors["panel"],
            highlightthickness=0
        )
        jobs_scrollbar = tk.Scrollbar(
            jobs_holder,
            orient="vertical",
            command=self.jobs_canvas.yview
        )
        self.jobs_content = tk.Frame(
            self.jobs_canvas,
            bg=self.colors["panel"]
        )
        self.jobs_content.bind(
            "<Configure>",
            lambda e: self.jobs_canvas.configure(
                scrollregion=self.jobs_canvas.bbox("all")
            )
        )
        self.jobs_window = self.jobs_canvas.create_window(
            (0, 0),
            window=self.jobs_content,
            anchor="nw"
        )
        self.jobs_canvas.bind(
            "<Configure>",
            lambda e: self.jobs_canvas.itemconfigure(
                self.jobs_window,
                width=e.width
            )
        )
        self.jobs_canvas.configure(
            yscrollcommand=jobs_scrollbar.set
        )
        self.jobs_canvas.pack(side="left", fill="both", expand=True)
        jobs_scrollbar.pack(side="right", fill="y")

        self.jobs_canvas.bind(
            "<Enter>",
            lambda e: self.jobs_canvas.bind_all(
                "<MouseWheel>",
                lambda event: self.jobs_canvas.yview_scroll(-1 if event.delta > 0 else 1, "pages")
            )
        )
        self.jobs_canvas.bind(
            "<Leave>",
            lambda e: self.jobs_canvas.unbind_all("<MouseWheel>")
        )

        tk.Label(
            self.jobs_content,
            text=(
                "Research jobs, then assign one to any Farmhand.\n"
                "Farmhands keep producing their normal resources.\n"
                "Jobs consume stored ingredients to make finished items."
            ),
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 9),
            justify="center",
            wraplength=280,
            pady=8
        ).pack(fill="x")

        self.job_buttons = {}
        self.job_icon_refs = {}

        for job_name, data in self.job_definitions.items():
            icon = self.load_photo(data["image"], target_size=96)
            self.job_icon_refs[job_name] = icon

            card = tk.Frame(
                self.jobs_content,
                bg=self.colors["cream"],
                padx=6,
                pady=6
            )
            card.pack(fill="x", padx=10, pady=5)

            tk.Label(
                card,
                image=icon,
                bg=self.colors["cream"]
            ).pack(side="left", padx=(0, 6))

            info = tk.Frame(card, bg=self.colors["cream"])
            info.pack(side="left", fill="both", expand=True)

            label = tk.Label(
                info,
                text="",
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                font=("Arial", 9, "bold"),
                justify="left",
                anchor="w"
            )
            label.pack(fill="x")

            button = tk.Button(
                info,
                text="",
                bg=self.colors["accent"],
                fg="white",
                font=("Arial", 9, "bold"),
                pady=4,
                command=lambda name=job_name:
                    self.job_action(name)
            )
            button.pack(fill="x", pady=(4, 0))

            self.job_buttons[job_name] = (label, button)

        # Harvesting is unlocked by Farm Plot research rather than bought
        # from the Jobs tab.
        self.harvesting_job_card = tk.Frame(
            self.jobs_content,
            bg=self.colors["cream"],
            padx=6,
            pady=6
        )
        harvesting_icon = self.load_photo(
            "Jobs/job_harvesting.png",
            target_size=96
        )
        self.job_icon_refs["Harvesting"] = harvesting_icon
        tk.Label(
            self.harvesting_job_card,
            image=harvesting_icon,
            bg=self.colors["cream"]
        ).pack(side="left", padx=(0, 6))

        harvesting_info = tk.Frame(
            self.harvesting_job_card,
            bg=self.colors["cream"]
        )
        harvesting_info.pack(side="left", fill="both", expand=True)

        self.harvesting_job_label = tk.Label(
            harvesting_info,
            text="",
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            font=("Arial", 9, "bold"),
            justify="left",
            anchor="w"
        )
        self.harvesting_job_label.pack(fill="x")

        self.harvesting_job_button = tk.Button(
            harvesting_info,
            text="UNLOCKED BY FARM PLOT RESEARCH — assign on Farmhand card",
            bg=self.colors["green"],
            fg="white",
            font=("Arial", 9, "bold"),
            pady=4,
            state="disabled"
        )
        self.harvesting_job_button.pack(fill="x", pady=(4, 0))
        self.harvesting_job_card.pack_forget()

        # Livestreamer is a special camera job rather than a crafting recipe.
        livestream_card = tk.Frame(
            self.jobs_content,
            bg=self.colors["cream"],
            padx=6,
            pady=6
        )
        livestream_card.pack(fill="x", padx=10, pady=5)
        self.livestreamer_job_card = livestream_card

        livestream_icon = self.load_photo(
            "Jobs/job_livestreamer.png",
            subsample=2
        )
        self.job_icon_refs["Livestreamer"] = livestream_icon
        tk.Label(
            livestream_card,
            image=livestream_icon,
            bg=self.colors["cream"]
        ).pack(side="left", padx=(0, 6))

        livestream_info = tk.Frame(
            livestream_card,
            bg=self.colors["cream"]
        )
        livestream_info.pack(side="left", fill="both", expand=True)

        self.livestreamer_job_label = tk.Label(
            livestream_info,
            text="",
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            font=("Arial", 9, "bold"),
            justify="left",
            anchor="w"
        )
        self.livestreamer_job_label.pack(fill="x")

        self.livestreamer_job_button = tk.Button(
            livestream_info,
            text="",
            bg=self.colors["accent"],
            fg="white",
            font=("Arial", 9, "bold"),
            pady=4,
            state="disabled"
        )
        self.livestreamer_job_button.pack(fill="x", pady=(4, 0))

        # ----------------------------------------------------
        # ITEMS TAB
        # ----------------------------------------------------

        self.items_tab = tk.Frame(
            self.right_content,
            bg=self.colors["panel"]
        )

        self.items_canvas = tk.Canvas(
            self.items_tab,
            bg=self.colors["panel"],
            highlightthickness=0
        )
        items_scrollbar = tk.Scrollbar(
            self.items_tab,
            orient="vertical",
            command=self.items_canvas.yview
        )
        self.items_content = tk.Frame(
            self.items_canvas,
            bg=self.colors["panel"]
        )
        items_window = self.items_canvas.create_window(
            (0, 0),
            window=self.items_content,
            anchor="nw"
        )
        self.items_canvas.configure(yscrollcommand=items_scrollbar.set)
        self.items_canvas.pack(side="left", fill="both", expand=True)
        items_scrollbar.pack(side="right", fill="y")
        self.items_content.bind(
            "<Configure>",
            lambda event: self.items_canvas.configure(
                scrollregion=self.items_canvas.bbox("all")
            )
        )
        self.items_canvas.bind(
            "<Configure>",
            lambda event: self.items_canvas.itemconfigure(
                items_window,
                width=event.width
            )
        )
        def scroll_items(event):
            direction = -1 if event.delta > 0 else 1
            self.items_canvas.yview_scroll(
                direction,
                "pages"
            )
            return "break"
        self.items_content.bind(
            "<Enter>",
            lambda event: self.items_canvas.bind_all("<MouseWheel>", scroll_items)
        )
        self.items_content.bind(
            "<Leave>",
            lambda event: self.items_canvas.unbind_all("<MouseWheel>")
        )


        tk.Label(
            self.items_content,
            text=(
                "Collars increase a Farmhand's Happiness.\n"
                "Every 2 Happiness gives +1% production.\n"
                "Only one collar can be equipped at a time."
            ),
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 9),
            justify="center",
            pady=8
        ).pack(fill="x")

        self.item_buttons = {}
        self.item_icon_refs = {}

        for item_name, data in self.get_gift_item_definitions().items():
            icon = self.load_photo(data["image"], target_size=82)
            self.item_icon_refs[item_name] = icon

            button = tk.Button(
                self.items_content,
                image=icon,
                compound="left",
                command=lambda name=item_name:
                    self.buy_gift_item(name),
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                font=("Arial", 9, "bold"),
                padx=6,
                pady=6,
                anchor="w",
                justify="left",
                wraplength=190
            )
            button.image = icon
            button.pack(fill="x", padx=10, pady=5)
            self.item_buttons[item_name] = button

        tk.Label(
            self.items_content,
            text=(
                "Most gifts can be given to Player or Farmhands. "
                "Pretty Uniforms are Female Farmhand-only; Support Gear "
                "is Male Farmhand-only. Different slots stack together."
            ),
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 9),
            wraplength=290,
            justify="center",
            pady=10
        ).pack(fill="x")

        # ----------------------------------------------------
        # MANAGERS TAB
        # ----------------------------------------------------

        self.managers_tab = tk.Frame(
            self.right_content,
            bg=self.colors["panel"]
        )

        tk.Label(
            self.managers_tab,
            text=(
                "Managers cost 1 TF Serum • auto-sell resources "
                "associated with their form"
            ),
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 7, "bold"),
            justify="center",
            wraplength=300,
            pady=3
        ).pack(fill="x")

        manager_holder = tk.Frame(
            self.managers_tab,
            bg=self.colors["panel"]
        )

        manager_holder.pack(
            fill="both",
            expand=True
        )

        self.manager_canvas = tk.Canvas(
            manager_holder,
            bg=self.colors["panel"],
            highlightthickness=0
        )

        manager_scrollbar = tk.Scrollbar(
            manager_holder,
            orient="vertical",
            command=
                self.manager_canvas.yview
        )

        self.manager_frame = tk.Frame(
            self.manager_canvas,
            bg=self.colors["panel"]
        )

        self.manager_frame.bind(
            "<Configure>",
            lambda e:
                self.manager_canvas.configure(
                    scrollregion=
                        self.manager_canvas.bbox(
                            "all"
                        )
                )
        )

        self.manager_window = (
            self.manager_canvas.create_window(
                (
                    0,
                    0
                ),
                window=
                    self.manager_frame,
                anchor="nw"
            )
        )

        self.manager_canvas.bind(
            "<Configure>",
            self.on_manager_canvas_configure
        )

        self.manager_canvas.configure(
            yscrollcommand=
                manager_scrollbar.set
        )

        self.manager_canvas.pack(
            side="left",
            fill="both",
            expand=True
        )

        manager_scrollbar.pack(
            side="right",
            fill="y"
        )

        # Exactly one complete Manager card occupies the Manager viewport.
        # Scrolling advances to the next/previous card by its real position,
        # so adding more manager definitions later does not require hardcoded
        # pixel heights.
        self.manager_scroll_index = 0
        self.manager_cards = []

        def scroll_managers_one(event):
            manager_count = len(self.manager_cards)
            if manager_count <= 0:
                return "break"

            direction = -1 if event.delta > 0 else 1
            self.manager_scroll_index = max(
                0,
                min(
                    manager_count - 1,
                    self.manager_scroll_index + direction
                )
            )
            self.scroll_to_manager_index(
                self.manager_scroll_index
            )
            return "break"

        self.manager_canvas.bind(
            "<Enter>",
            lambda event:
                self.manager_canvas.bind_all(
                    "<MouseWheel>",
                    scroll_managers_one
                )
        )
        self.manager_canvas.bind(
            "<Leave>",
            lambda event:
                self.manager_canvas.unbind_all(
                    "<MouseWheel>"
                )
        )

        # ----------------------------------------------------
        # SELL TAB
        # ----------------------------------------------------

        self.sell_tab = tk.Frame(
            self.right_content,
            bg=self.colors["panel"]
        )

        sell_holder = tk.Frame(
            self.sell_tab,
            bg=self.colors["panel"]
        )
        sell_holder.pack(fill="both", expand=True)

        self.sell_canvas = tk.Canvas(
            sell_holder,
            bg=self.colors["panel"],
            highlightthickness=0
        )
        self.sell_scrollbar = tk.Scrollbar(
            sell_holder,
            orient="vertical",
            command=self.sell_canvas.yview
        )
        self.sell_content = tk.Frame(
            self.sell_canvas,
            bg=self.colors["panel"]
        )
        self.sell_content.bind(
            "<Configure>",
            lambda e: self.sell_canvas.configure(
                scrollregion=self.sell_canvas.bbox("all")
            )
        )
        self.sell_window = self.sell_canvas.create_window(
            (0, 0),
            window=self.sell_content,
            anchor="nw"
        )
        self.sell_canvas.bind(
            "<Configure>",
            lambda e: self.sell_canvas.itemconfigure(
                self.sell_window,
                width=e.width
            )
        )
        self.sell_canvas.configure(
            yscrollcommand=self.sell_scrollbar.set
        )
        self.sell_canvas.pack(side="left", fill="both", expand=True)
        self.sell_scrollbar.pack(side="right", fill="y")

        self.sell_canvas.bind(
            "<Enter>",
            lambda e: self.sell_canvas.bind_all(
                "<MouseWheel>",
                lambda event: self.sell_canvas.yview_scroll(-1 if event.delta > 0 else 1, "pages")
            )
        )
        self.sell_canvas.bind(
            "<Leave>",
            lambda e: self.sell_canvas.unbind_all("<MouseWheel>")
        )

        self.sell_title_label = tk.Label(
            self.sell_content,
            text="Sell Harvested Products",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 12, "bold"),
            pady=8
        )
        self.sell_title_label.pack(fill="x")

        self.product_icon_files = {'Cow Milk': 'Items/product_cow_milk.png', 'Goat Milk': 'Items/product_goat_milk.png', 'Sheep Milk': 'Items/product_sheep_milk.png', 'Dragon Milk': 'Items/product_dragon_milk.png', 'Demon Milk': 'Items/product_demon_milk.png', 'Human Milk': 'Items/product_human_milk.png', 'Alien Milk': 'Items/product_alien_milk.png', 'Chicken Milk': 'Items/product_chicken_milk.png', 'Dog Milk': 'Items/product_dog_milk.png', 'Drone Nutritional Fluid': 'Items/product_drone_nutritional_fluid.png', 'Honey': 'Items/product_honey.png', 'Goat Cheese': 'Items/product_goat_cheese.png', 'Sheep Cheese': 'Items/product_sheep_cheese.png', 'Draconic Cheese': 'Items/product_draconic_cheese.png', 'Demonic Cheese': 'Items/product_demonic_cheese.png', 'Human Milk Cheese': 'Items/product_human_milk_cheese.png', 'Alien Cheese': 'Items/product_alien_cheese.png', 'Fowl Cheese': 'Items/product_fowl_cheese.png', 'Canine Cheese': 'Items/product_canine_cheese.png', 'Drone Nutritional Block': 'Items/product_drone_nutritional_block.png', 'Eggs': 'Items/product_eggs.png', 'Wool': 'Items/product_wool.png', 'Scales': 'Items/product_scales.png', 'Feathers': 'Items/product_feathers.png', 'Labor': 'Items/product_labor.png', 'Sweater': 'Jobs/job_knitting.png', 'A Dozen Eggs': 'Jobs/job_egg_packing.png', 'Cheese': 'Jobs/job_cheesemaking.png', 'Protein Shake': 'Items/crafted_protein_shake.png', 'Jewelry': 'Jobs/job_jewelry_crafting.png', 'Hay': 'Farm/hay_harvest.png', 'Carrots': 'Farm/carrot_harvest.png', 'Strawberries': 'Farm/strawberry_harvest.png', 'Corn': 'Farm/corn_harvest.png', 'Pumpkins': 'Farm/pumpkin_harvest.png', 'Meat': 'Farm/vegetable_lamb_harvest.png', 'Cloudberries': 'Farm/cloudberry_harvest.png', 'Dragon Peppers': 'Farm/dragon_pepper_harvest.png', 'Bimberries': 'Farm/bimberry_harvest.png', 'Succuberries': 'Farm/succuberry_harvest.png', 'Wheat': 'Farm/wheat_harvest.png', 'Cocoa Pods': 'Farm/cocoa_harvest.png', 'Garlic': 'Farm/garlic_harvest.png', 'Rice': 'Farm/rice_harvest.png', 'Sunflower Seeds': 'Farm/sunflower_harvest.png', 'Sugar Beets': 'Farm/sugar_beet_harvest.png', 'Potatoes': 'Farm/potato_harvest.png', 'Onions': 'Farm/onion_harvest.png', 'Tomatoes': 'Farm/tomato_harvest.png', 'Lettuce': 'Farm/lettuce_harvest.png', 'Cucumbers': 'Farm/cucumber_harvest.png', 'Strawberry Jam': 'Fabricator/strawberry_jam_stage_3.png', 'Cloudberry Jam': 'Fabricator/cloudberry_jam_stage_3.png', 'Bimberry Jam': 'Fabricator/bimberry_jam_stage_3.png', 'Succuberry Jam': 'Fabricator/succuberry_jam_stage_3.png', 'Dragon Pepper Jam': 'Fabricator/dragon_pepper_jam_stage_3.png', 'Pickled Corn': 'Fabricator/pickled_corn_stage_3.png', 'Pickled Pumpkin': 'Fabricator/pickled_pumpkin_stage_3.png', 'Pickled Carrots': 'Fabricator/pickled_carrots_stage_3.png', 'Apple': 'Items/product_apple.png', 'Orange': 'Items/product_orange.png', 'Lust Pear': 'Items/product_lust_pear.png', 'Coconut': 'Items/product_coconut.png', 'Bottled Maple Syrup': 'Items/product_bottled_maple_syrup.png', 'Raw Maple Syrup': 'Items/product_raw_maple_syrup.png'}

        self.product_icons = {}
        self.sell_resource_buttons = {}

        # Keep the global Sell All action at the top of the Sell tab.
        self.sell_everything_button = tk.Button(
            self.sell_content,
            text="SELL ALL PRODUCTS",
            command=self.sell_all_products,
            bg=self.colors["green"],
            fg="white",
            font=("Arial", 11, "bold"),
            padx=8,
            pady=12
        )
        self.sell_everything_button.pack(
            fill="x",
            padx=12,
            pady=(8, 4)
        )

        self.sell_all_value_label = tk.Label(
            self.sell_content,
            text="Total sell value: 0 Credits",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 9, "bold"),
            pady=4
        )
        self.sell_all_value_label.pack(
            fill="x",
            padx=12,
            pady=(0, 6)
        )

        for resource, price in self.resource_prices.items():
            icon = self.load_photo(
                self.product_icon_files.get(
                    resource,
                    "Items/item_bonus.png"
                ),
                subsample=2
            )
            self.product_icons[resource] = icon

            button = tk.Button(
                self.sell_content,
                image=icon,
                compound="left",
                text=(
                    f"Sell All {resource}\n"
                    f"{price} credits each"
                ),
                command=lambda r=resource:
                    self.sell_resource(r),
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                font=("Arial", 9, "bold"),
                padx=8,
                pady=8,
                anchor="w",
                justify="left",
                wraplength=205
            )
            button.image = icon
            button.pack(
                fill="x",
                padx=12,
                pady=5
            )
            self.sell_resource_buttons[resource] = button

            # Crafted Job products stay hidden until their research unlock.
            crafted_products = {
                data["product"]
                for data in self.job_definitions.values()
            }
            if resource in crafted_products:
                button.pack_forget()

            if (
                resource == "Honey"
                and not self.honey_production_unlocked
            ):
                button.pack_forget()
            if (
                resource in MILK_RESOURCES
                and not self.is_milk_resource_unlocked(resource)
            ):
                button.pack_forget()
            if (
                resource == "Human Milk Cheese"
                and not self.is_cheese_unlocked("Human Milk Cheese")
            ):
                button.pack_forget()
            if (
                resource == "Alien Cheese"
                and not self.is_cheese_unlocked("Alien Cheese")
            ):
                button.pack_forget()
            if (
                resource in (
                    "Fowl Cheese",
                    "Canine Cheese",
                    "Drone Nutritional Block"
                )
                and not self.is_cheese_unlocked(resource)
            ):
                button.pack_forget()

            crop_sell_unlocks = {'Hay': 'Hay Grass', 'Carrots': 'Carrot', 'Strawberries': 'Strawberry', 'Corn': 'Corn', 'Pumpkins': 'Pumpkin', 'Meat': 'Vegetable Lamb', 'Cloudberries': 'Cloudberry', 'Dragon Peppers': 'Dragon Pepper', 'Bimberries': 'Bimberry', 'Succuberries': 'Succuberry', 'Mutatoes': 'Mutato', 'Wheat': 'Wheat', 'Cocoa Pods': 'Cocoa', 'Garlic': 'Garlic', 'Rice': 'Rice', 'Sunflower Seeds': 'Sunflower', 'Sugar Beets': 'Sugar Beet', 'Potatoes': 'Potato', 'Onions': 'Onion', 'Tomatoes': 'Tomato', 'Lettuce': 'Lettuce', 'Cucumbers': 'Cucumber'}
            crop_name = crop_sell_unlocks.get(resource)
            if (
                crop_name is not None
                and self.harvested_crops.get(crop_name, 0) <= 0
            ):
                button.pack_forget()

        self.show_tab(
            "Supply"
        )

    def pin_sell_all_to_top(self):
        """Keep Sell All directly below the Sell tab heading, even after new items appear."""
        required = (
            "sell_content",
            "sell_title_label",
            "sell_everything_button",
            "sell_all_value_label"
        )
        if not all(hasattr(self, name) for name in required):
            return

        try:
            packed = self.sell_content.pack_slaves()
        except tk.TclError:
            return

        desired = [
            self.sell_title_label,
            self.sell_everything_button,
            self.sell_all_value_label
        ]
        if packed[:3] == desired:
            return

        try:
            self.sell_everything_button.pack_forget()
            self.sell_all_value_label.pack_forget()
            self.sell_everything_button.pack(
                fill="x",
                padx=12,
                pady=(8, 4),
                after=self.sell_title_label
            )
            self.sell_all_value_label.pack(
                fill="x",
                padx=12,
                pady=(0, 6),
                after=self.sell_everything_button
            )
        except tk.TclError:
            pass

    def show_tab(
        self,
        name
    ):
        pages = {
            "Supply":
                self.supply_tab,

            "Upgrades":
                self.upgrades_tab,

            "Jobs":
                self.jobs_tab,

            "Managers":
                self.managers_tab,

            "Items":
                self.items_tab,

            "Sell":
                self.sell_tab
        }

        for page in (
            pages.values()
        ):
            page.pack_forget()

        for button in (
            self.tabs.values()
        ):
            button.config(
                bg=self.colors["panel_dark"],
                relief="flat",
                bd=1
            )

        pages[
            name
        ].pack(
            fill="both",
            expand=True
        )

        self.tabs[
            name
        ].config(
            bg=self.colors["accent"],
            relief="sunken",
            bd=2
        )

    # ========================================================
    # JOBS
    # ========================================================

    def set_purchase_option_visible(self, widget, visible):
        """Hide prerequisite-locked rows and restore their original order."""
        if widget is None:
            return
        if not hasattr(widget, "_purchase_pack"):
            if not widget.winfo_manager():
                return
            widget._purchase_pack = dict(widget.pack_info())
            widget._purchase_pack.pop("in", None)
            parent = widget.master
            if not hasattr(parent, "_purchase_order"):
                parent._purchase_order = list(parent.pack_slaves())
            widget._purchase_order = parent._purchase_order
        if not visible:
            widget.pack_forget()
        elif not widget.winfo_manager():
            options = dict(widget._purchase_pack)
            order = widget._purchase_order
            later = order[order.index(widget) + 1:] if widget in order else []
            before = next((w for w in later if w.winfo_exists() and w.winfo_manager()), None)
            if before is not None:
                options["before"] = before
            widget.pack(**options)

    def refresh_purchase_option_visibility(self):
        """Progression gates only: prices and completed research stay visible."""
        gates = {
            "player_autoclick_upgrade_button": self.player_member is not None,
            "auto_farm_upgrade_button": self.auto_farm_available(),
            "reading_material_upgrade_button": self.man_milk_unlocked,
            "man_milker_upgrade_button": self.man_milk_unlocked,
            "demon_touch_upgrade_button": self.man_milk_unlocked,
            "drone_warehouse_upgrade_button": self.farm_drone_unlocked,
            "hive_upgrade_button": self.honey_production_unlocked,
            "pretty_uniform_upgrade_button": self.livestream_cameras_unlocked,
            "livestreamer_job_card": self.livestream_cameras_unlocked,
            "bimberry_seed_upgrade_button": "Bimbosian" in self.hired_managers,
            "seed_recovery_upgrade_button": self.farm_plot_unlocked,
        }
        for name, visible in gates.items():
            self.set_purchase_option_visible(getattr(self, name, None), visible)
        for species, button in getattr(self, "lactation_upgrade_buttons", {}).items():
            self.set_purchase_option_visible(button, self.is_lactation_research_available(species))
        for name, button in getattr(self, "item_buttons", {}).items():
            data = self.get_gift_item_definitions()[name]
            visible = (not data.get("requires_pretty_uniforms") or
                       (self.livestream_cameras_unlocked and self.pretty_uniforms_unlocked))
            self.set_purchase_option_visible(button, visible)
        for heading, buttons in getattr(self, "farmhand_research_headings", []):
            self.set_purchase_option_visible(heading, any(b.winfo_manager() for b in buttons))

    def refresh_job_unlock_ui(self):
        for job_name, data in self.job_definitions.items():
            product = data["product"]
            unlocked = job_name in self.researched_jobs

            if product in self.stat_frames:
                self.set_header_resource_visible(product, unlocked)

            button = self.sell_resource_buttons.get(product)
            if button is not None:
                if unlocked:
                    if not button.winfo_manager():
                        button.pack(
                            fill="x",
                            padx=12,
                            pady=5
                        )
                else:
                    button.pack_forget()

    def research_job(self, job_name):
        if job_name in self.researched_jobs:
            return

        data = self.job_definitions[job_name]
        cost = self.test_price(data["cost"])

        if self.credits < cost:
            messagebox.showwarning(
                "Not Enough Credits",
                f"Need {cost} credits to research {job_name}."
            )
            return

        self.credits -= cost
        self.researched_jobs.add(job_name)
        self.refresh_job_unlock_ui()
        if job_name == "Cheesemaking":
            self.refresh_cheese_unlock_ui()
        self.refresh_farm_members()
        self.refresh_managers()
        self.update_ui()

    def job_action(self, job_name):
        if job_name not in self.researched_jobs:
            self.research_job(job_name)
            return

    def choose_farmhand_for_job(self, job_name):
        if not self.farm_members:
            messagebox.showinfo(
                "No Farmhands",
                "Transform or hire a Farmhand first."
            )
            return

        data = self.job_definitions[job_name]

        window = tk.Toplevel(self.root)
        window.title(f"Assign Job — {job_name}")
        window.configure(bg=self.colors["panel"])
        window.geometry("440x520")

        tk.Label(
            window,
            text=(
                f"{job_name}\n"
                f"{data['source']} -> {data['product']}\n"
                "Assigned Farmhands keep 50% of that resource output "
                "and craft the other 50%."
            ),
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 10, "bold"),
            wraplength=400,
            justify="center",
            pady=10
        ).pack(fill="x", padx=10)

        holder = tk.Frame(window, bg=self.colors["panel"])
        holder.pack(fill="both", expand=True)

        canvas = tk.Canvas(
            holder,
            bg=self.colors["panel"],
            highlightthickness=0
        )
        scroll = tk.Scrollbar(
            holder,
            orient="vertical",
            command=canvas.yview
        )
        inside = tk.Frame(canvas, bg=self.colors["panel"])
        inside.bind(
            "<Configure>",
            lambda e: canvas.configure(
                scrollregion=canvas.bbox("all")
            )
        )
        canvas.create_window((0, 0), window=inside, anchor="nw")
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        for i, member in enumerate(self.farm_members):
            source_rate = self.get_member_source_rate(
                member,
                data["source"],
                ignore_job=True
            )
            current = member.job or "No Job"

            tk.Button(
                inside,
                text=(
                    f"{member.current_name} — {member.form_name} "
                    f"({member.current_gender})\n"
                    f"Current: {current} | "
                    f"{data['source']} rate: {self.format_number(source_rate)}/sec"
                ),
                command=lambda idx=i:
                    self.assign_job(idx, job_name, window),
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                font=("Arial", 9, "bold"),
                justify="left",
                anchor="w",
                padx=8,
                pady=7
            ).pack(fill="x", padx=8, pady=4)

    def choose_cheese_types(self, member):
        detail = self._tf_grid.detail
        if detail.member is member and detail.mode == 'card':
            return detail.cheeses(member, SPECIES_CHEESE_RECIPES)
        window = tk.Toplevel(self.root)
        window.title("Choose Cheese Types")
        window.transient(self.root)
        window.grab_set()
        tk.Label(
            window,
            text="Choose cheeses to make.\nEach additional type slows Cheesemaking by 10%.",
            font=("Arial", 11, "bold")
        ).pack(padx=18, pady=(14, 8))
        current = set(getattr(member, "cheese_types", ["Cow Cheese"]))
        vars_by_name = {}
        available_recipes = {
            name: recipe
            for name, recipe in SPECIES_CHEESE_RECIPES.items()
            if self.is_cheese_unlocked(name)
        }
        for name, (milk, output) in available_recipes.items():
            var = tk.BooleanVar(value=name in current)
            vars_by_name[name] = var
            tk.Checkbutton(
                window, text=f"{name}: 10 {milk} -> 1 {output}",
                variable=var, anchor="w"
            ).pack(fill="x", padx=18, pady=2)
        def apply():
            chosen=[name for name,var in vars_by_name.items() if var.get()]
            if not chosen:
                messagebox.showwarning("Choose Cheese", "Select at least one type.", parent=window)
                return
            member.cheese_types=chosen
            member.cheese_recipe_index=0
            window.destroy()
            self.refresh_farm_members()
            self.update_ui()
        tk.Button(window,text="Use Selected Cheeses",command=apply,
                  font=("Arial",10,"bold"),pady=6).pack(pady=(10,14))

    def set_member_job_from_dropdown(
        self,
        member_index,
        choice
    ):
        if member_index >= len(self.farm_members):
            return

        member = self.farm_members[member_index]

        if choice == "No Job":
            member.job = None
        elif choice in self.researched_jobs:
            member.job = choice
            if choice == "Cheesemaking":
                self.choose_cheese_types(member)
        else:
            return

        self.refresh_farm_members()
        self.refresh_managers()
        self.update_crop_ui(force=True)
        self.update_ui()

    def assign_job(self, member_index, job_name, window=None):
        if member_index >= len(self.farm_members):
            return

        member = self.farm_members[member_index]
        member.job = job_name
        if job_name == "Cheesemaking":
            self.choose_cheese_types(member)

        if window is not None and window.winfo_exists():
            window.destroy()

        self.refresh_farm_members()
        self.refresh_managers()
        self.update_ui()

    def remove_job(self, member_index):
        if member_index >= len(self.farm_members):
            return

        self.farm_members[member_index].job = None
        self.farm_members[member_index].job_progress = 0.0
        self.refresh_farm_members()
        self.update_ui()

    def get_member_source_rate(self, member, resource, ignore_job=False):
        base = 0.0

        if resource in member.production:
            base += (
                member.production[resource]
                * self.get_resource_multiplier(resource)
                * self.get_member_happiness_multiplier(member)
            )

        if (
            resource == "Man Milk"
            and self.man_milk_unlocked
            and member.current_gender == "Male"
        ):
            base += (
                self.get_man_milk_base()
                * self.get_resource_multiplier("Man Milk")
                * self.get_member_happiness_multiplier(member)
            )

        if (
            not ignore_job
            and member.job in self.job_definitions
            and self.job_definitions[member.job]["source"] == resource
        ):
            base *= 0.5

        return base

    def get_member_item_resource_multiplier(self, member, resource):
        """Multiply production bonuses from all gifts currently held."""
        multiplier = 1.0

        if self.member_has_item(member, "Fancy Cowbell"):
            if resource in MILK_RESOURCES:
                multiplier *= 1.05

        if self.member_has_item(member, "Premium Milk Bottle"):
            if resource in MILK_RESOURCES:
                multiplier *= 1.10

        if self.member_has_item(member, "Lucky Horseshoe"):
            multiplier *= 1.05

        if self.member_has_item(member, "Work Gloves"):
            if resource == "Labor":
                multiplier *= 1.15

        if (
            resource == "Labor"
            and self.member_has_support_gear(member)
        ):
            multiplier *= 1.10

        if (
            self.member_has_item(member, "Dragon Gemstone")
            and member.form_name == "Dragon"
            and resource == "Scales"
        ):
            multiplier *= 1.10

        if (
            self.member_has_item(member, "Golden Egg Charm")
            and member.form_name == "Chicken"
            and resource == "Eggs"
        ):
            multiplier *= 1.10

        if self.member_has_item(member, "Transformation Crystal"):
            multiplier *= 1.05

        if (
            self.member_has_item(member, "Personal Massager")
            and member.current_gender == "Male"
            and resource == "Man Milk"
        ):
            multiplier *= self.personal_massager["man_milk_multiplier"]

        return multiplier

    def get_latex_drone_boost_multiplier(self, member):
        """
        Each Latex Drone gives every other producing character +5% production.

        Bonuses stack additively. A Drone does not boost itself, but other
        Drones can boost it. A Latex Drone in the Player slot also counts.
        """
        drones = [
            resident
            for resident in self.farm_members
            if resident.form_name == "Latex Drone"
        ]

        if (
            self.player_member is not None
            and self.player_member.form_name == "Latex Drone"
        ):
            drones.append(self.player_member)

        other_drone_count = sum(
            1
            for drone in drones
            if drone is not member
        )

        return 1.0 + (0.05 * other_drone_count)

    def get_sheep_dog_livestock_boost_multiplier(self, member):
        """Each Sheep Dog gives Cow/Chicken/Sheep/Goat production +5%."""
        if member.form_name not in ("Cow", "Chicken", "Sheep", "Goat"):
            return 1.0
        sheep_dog_count = sum(
            1 for resident in self.farm_members
            if resident.form_name == "Sheep Dog"
        )
        if (
            self.player_member is not None
            and self.player_member.form_name == "Sheep Dog"
        ):
            sheep_dog_count += 1
        return 1.0 + (0.05 * sheep_dog_count)

    def get_member_raw_rates(self, member):
        """Return this Farmhand's normal raw-resource rates before Job reduction."""
        rates = {}
        drone_boost = self.get_latex_drone_boost_multiplier(member)
        sheep_dog_boost = self.get_sheep_dog_livestock_boost_multiplier(member)

        for resource, base in member.production.items():
            rates[resource] = (
                rates.get(resource, 0.0)
                + base
                * self.get_resource_multiplier(resource)
                * self.get_member_happiness_multiplier(member)
                * self.get_member_item_resource_multiplier(
                    member,
                    resource
                )
                * drone_boost
                * sheep_dog_boost
            )

        if (
            self.man_milk_unlocked
            and member.current_gender == "Male"
        ):
            rates["Man Milk"] = (
                rates.get("Man Milk", 0.0)
                + self.get_man_milk_base()
                * self.get_resource_multiplier("Man Milk")
                * self.get_member_happiness_multiplier(member)
                * self.get_member_item_resource_multiplier(
                    member,
                    "Man Milk"
                )
                * drone_boost
            )

        return {r: amount * manager_specs.raw_multiplier(self, member, r) * magazine_balance.production_multiplier(self, r, member.form_name, raw=True)
                for r, amount in rates.items()}

    def get_member_source_rate(self, member, resource, ignore_job=False):
        rate = self.get_member_raw_rates(member).get(resource, 0.0)

        if (
            not ignore_job
            and member.job in self.researched_jobs
            and member.job in self.job_definitions
        ):
            rate *= 0.5

        return rate

    def get_member_job_output_rate(self, member):
        """
        Return an estimated crafted-item rate for the UI.

        Jobs now use inventory recipes rather than converting 50% of the
        Farmhand's production directly into crafted goods. The Farmhand's
        normal raw production continues at 100%; crafting consumes stored
        ingredients whenever enough job effort and ingredients are available.
        """
        if (
            not member.job
            or member.job not in self.researched_jobs
            or member.job not in self.job_definitions
        ):
            return 0.0

        data = self.job_definitions[member.job]
        raw_rates = self.get_member_raw_rates(member)
        effort_rate = sum(raw_rates.values()) * 0.5
        if member.job == "Cheesemaking":
            selected = [n for n in getattr(member, "cheese_types", ["Cow Cheese"])
                        if n in SPECIES_CHEESE_RECIPES and self.is_cheese_unlocked(n)] or ["Cow Cheese"]
            multiplier = sum(manager_specs.crafted_multiplier(self, SPECIES_CHEESE_RECIPES[n][1], (SPECIES_CHEESE_RECIPES[n][0],)) * magazine_balance.production_multiplier(self, SPECIES_CHEESE_RECIPES[n][1], ingredients=(SPECIES_CHEESE_RECIPES[n][0],)) for n in selected) / len(selected)
            return effort_rate * max(0.1, 1.0 - 0.10 * (len(selected)-1)) * multiplier
        return effort_rate * manager_specs.crafted_multiplier(self, data["product"], (data["source"],)) * magazine_balance.production_multiplier(self, data["product"], ingredients=(data["source"],))

    def get_daily_member_key(self, member):
        role = (
            "Player"
            if member is self.player_member
            else ("Manager" if getattr(member, "is_manager", False) else "Farmhand")
        )
        return f"{role}|||{member.current_name}|||{member.form_name}"

    def record_daily_production(self, member, resource, amount):
        if amount <= 0:
            return
        self.daily_production_totals[resource] = (
            self.daily_production_totals.get(resource, 0.0) + amount
        )
        key = self.get_daily_member_key(member)
        member_totals = self.daily_member_production.setdefault(key, {})
        member_totals[resource] = member_totals.get(resource, 0.0) + amount

    def show_end_of_day_report(
        self,
        completed_day,
        totals,
        member_totals,
        crop_harvests=None,
        crop_sales=None,
        member_harvests=None
    ):
        """Show one scrollable production, crop-harvest, and sales ledger."""
        crop_harvests = crop_harvests or {}
        crop_sales = crop_sales or {}
        member_harvests = member_harvests or {}

        # Day rollover can happen while another report is still visible.
        # Queue later reports rather than discarding production history.
        if self.end_of_day_report_open:
            if not hasattr(self, "pending_day_reports"):
                self.pending_day_reports = []
            self.pending_day_reports.append(
                (
                    completed_day,
                    totals,
                    member_totals,
                    crop_harvests,
                    crop_sales,
                    member_harvests
                )
            )
            return

        self.end_of_day_report_open = True
        window = tf_panels.Page(self,f'End of Day {completed_day}   •   Production, Harvest & Sales','report',close_text='Continue')
        width=max(480,self.game_shell.winfo_width())
        canvas = tk.Canvas(window, bg=self.colors["panel"], highlightthickness=0)
        scrollbar = tk.Scrollbar(window, orient="vertical", command=canvas.yview)
        content = tk.Frame(canvas, bg=self.colors["panel"])
        content_window = canvas.create_window((0, 0), window=content, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=(0, 70))
        scrollbar.pack(side="right", fill="y", pady=(0, 70))
        content.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.bind(
            "<Configure>",
            lambda e: canvas.itemconfigure(content_window, width=e.width)
        )

        visitor_center.ledger(self, content, completed_day)
        total_box = tk.Frame(content, bg=self.colors["cream"], padx=10, pady=8)
        total_box.pack(fill="x", padx=8, pady=8)
        tk.Label(
            total_box, text="TOTAL PRODUCED",
            bg=self.colors["cream"], fg=self.colors["dark_text"],
            font=("Arial", 12, "bold")
        ).pack(anchor="w")
        produced_lines = [
            f"{name}: {self.format_number(amount)}"
            for name, amount in sorted(totals.items())
            if amount > 0
        ]
        tk.Label(
            total_box,
            text="\n".join(produced_lines) if produced_lines else "Nothing was produced today.",
            bg=self.colors["cream"], fg=self.colors["dark_text"],
            font=("Arial", 10), justify="left", anchor="w"
        ).pack(fill="x", pady=(5, 0))

        harvest_box = tk.Frame(
            content,
            bg=self.colors["cream"],
            padx=10,
            pady=8
        )
        harvest_box.pack(fill="x", padx=8, pady=4)
        tk.Label(
            harvest_box,
            text="CROPS HARVESTED",
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            font=("Arial", 12, "bold")
        ).pack(anchor="w")
        harvest_lines = []
        for crop_name, amount in sorted(crop_harvests.items()):
            if amount <= 0:
                continue
            definition = self.crop_definitions.get(crop_name, {})
            resource_name = definition.get("harvest_name", crop_name)
            harvest_lines.append(
                f"{crop_name}: {self.format_number(amount)} {resource_name}"
            )
        tk.Label(
            harvest_box,
            text=(
                "\n".join(harvest_lines)
                if harvest_lines
                else "No crops were harvested today."
            ),
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            font=("Arial", 10),
            justify="left",
            anchor="w"
        ).pack(fill="x", pady=(5, 0))

        sales_box = tk.Frame(
            content,
            bg=self.colors["cream"],
            padx=10,
            pady=8
        )
        sales_box.pack(fill="x", padx=8, pady=4)
        tk.Label(
            sales_box,
            text="CROPS SOLD",
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            font=("Arial", 12, "bold")
        ).pack(anchor="w")
        sale_lines = []
        for resource, sale in sorted(crop_sales.items()):
            amount = float(sale.get("amount", 0.0))
            credits = float(sale.get("credits", 0.0))
            if amount <= 0:
                continue
            sale_lines.append(
                f"{resource}: {self.format_number(amount)} sold • "
                f"{self.format_number(credits)} Credits"
            )
        tk.Label(
            sales_box,
            text=(
                "\n".join(sale_lines)
                if sale_lines
                else "No crops were sold today."
            ),
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            font=("Arial", 10),
            justify="left",
            anchor="w"
        ).pack(fill="x", pady=(5, 0))

        if member_harvests:
            farmhand_harvest_box = tk.Frame(
                content,
                bg=self.colors["cream"],
                padx=10,
                pady=8
            )
            farmhand_harvest_box.pack(fill="x", padx=8, pady=4)
            tk.Label(
                farmhand_harvest_box,
                text="HARVESTING FARMHANDS",
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                font=("Arial", 12, "bold")
            ).pack(anchor="w")

            for key, values in sorted(member_harvests.items()):
                role, name, form = (
                    key.split("|||", 2) + ["", "", ""]
                )[:3]
                crop_lines = [
                    f"{crop_name}: {self.format_number(amount)}"
                    for crop_name, amount in sorted(values.items())
                    if amount > 0
                ]
                if not crop_lines:
                    continue
                tk.Label(
                    farmhand_harvest_box,
                    text=(
                        f"{name} — {role} ({form})\n"
                        + " • ".join(crop_lines)
                    ),
                    bg=self.colors["cream"],
                    fg=self.colors["dark_text"],
                    font=("Arial", 9, "bold"),
                    justify="left",
                    anchor="w",
                    wraplength=max(400, width - 100)
                ).pack(fill="x", pady=(5, 0))

        for key, values in sorted(member_totals.items()):
            role, name, form = (key.split("|||", 2) + ["", "", ""])[:3]
            box = tk.Frame(content, bg=self.colors["cream"], padx=10, pady=7)
            box.pack(fill="x", padx=8, pady=4)
            tk.Label(
                box, text=f"{name} — {role} ({form})",
                bg=self.colors["cream"], fg=self.colors["dark_text"],
                font=("Arial", 10, "bold"), anchor="w"
            ).pack(fill="x")
            lines = [
                f"{resource}: {self.format_number(amount)}"
                for resource, amount in sorted(values.items())
                if amount > 0
            ]
            tk.Label(
                box, text=" • ".join(lines) if lines else "No production",
                bg=self.colors["cream"], fg=self.colors["dark_text"],
                font=("Arial", 9), justify="left", anchor="w",
                wraplength=max(400, width - 100)
            ).pack(fill="x", pady=(3, 0))

        footer = tk.Frame(window, bg=self.colors["panel"])
        footer.place(relx=0, rely=1, relwidth=1, anchor="sw")

        def sell_from_report():
            self.sell_all_products()

        def close_report():
            try:
                window.destroy()
            except tk.TclError:
                pass
            self.end_of_day_report_open = False
            pending = getattr(self, "pending_day_reports", [])
            if pending:
                report = pending.pop(0)
                self.root.after(50, lambda r=report: self.show_end_of_day_report(*r))

        tk.Button(
            footer, text="SELL ALL",
            command=sell_from_report,
            bg=self.colors["green"], fg="white",
            font=("Arial", 11, "bold"), pady=9
        ).pack(side="left", fill="x", expand=True, padx=(12, 6), pady=10)
        tk.Button(
            footer, text=f"Continue to Day {completed_day + 1}",
            command=close_report,
            bg=self.colors["accent"], fg="white",
            font=("Arial", 11, "bold"), pady=9
        ).pack(side="left", fill="x", expand=True, padx=(6, 12), pady=10)

        window.dismiss=close_report
        tf_panels.wheel(content,canvas)

    def add_member_production(self, member, delta_time=1.0):
        raw_rates = self.get_member_raw_rates(member)

        # Farmhands always keep their full normal raw-resource production.
        for resource, rate in raw_rates.items():
            produced = rate * delta_time
            self.resources[resource] += produced
            self.record_daily_production(member, resource, produced)
            if (
                resource == "Man Milk"
                and produced > 0
                and self.man_milk_production_start_day is None
            ):
                self.man_milk_production_start_day = self.current_day

        self._live_craft_step(member, raw_rates, delta_time)

    def _live_craft_step(self, member, raw_rates, delta_time):
        job_active = (
            member.job
            and member.job in self.researched_jobs
            and member.job in self.job_definitions
        )
        if not job_active:
            return

        data = self.job_definitions[member.job]
        source = data["source"]
        product = data["product"]
        required = data["input_amount"]

        # Cheesemaking can target multiple species recipes. One recipe runs
        # at full speed; each additional selected cheese slows total effort
        # by 10%, then completed crafts rotate through available selections.
        if member.job == "Cheesemaking":
            selected = [
                name for name in getattr(member, "cheese_types", ["Cow Cheese"])
                if (
                    name in SPECIES_CHEESE_RECIPES
                    and self.is_cheese_unlocked(name)
                )
            ] or ["Cow Cheese"]
            if not hasattr(member, "job_progress"):
                member.job_progress = 0.0
            speed = max(0.1, 1.0 - 0.10 * (len(selected) - 1))
            member.job_progress += sum(raw_rates.values()) * 0.5 * delta_time * speed
            idx = int(getattr(member, "cheese_recipe_index", 0))
            while member.job_progress >= 1.0:
                crafted = False
                for offset in range(len(selected)):
                    pick = (idx + offset) % len(selected)
                    milk, cheese = SPECIES_CHEESE_RECIPES[selected[pick]]
                    if self.resources.get(milk, 0) >= 10:
                        self.resources[milk] -= 10
                        output = manager_specs.crafted_yield(self, cheese, 1, (milk,)) * magazine_balance.production_multiplier(self, cheese, ingredients=(milk,))
                        self.resources[cheese] += output
                        self.record_daily_production(member, cheese, output)
                        member.job_progress -= 1.0
                        idx = (pick + 1) % len(selected)
                        crafted = True
                        break
                if not crafted:
                    break
            member.cheese_recipe_index = idx
            return

        # Job effort accumulates separately from inventory. One completed
        # effort unit attempts one recipe; if ingredients are missing, the
        # Farmhand waits with that completed work ready to go.
        if not hasattr(member, "job_progress"):
            member.job_progress = 0.0

        member.job_progress += sum(raw_rates.values()) * 0.5 * delta_time

        crafts_ready = int(member.job_progress)
        if crafts_ready <= 0:
            return

        crafts_from_inventory = int(self.resources[source] // required)
        crafts = min(crafts_ready, crafts_from_inventory)

        if crafts > 0:
            self.resources[source] -= crafts * required
            output = manager_specs.crafted_yield(self, product, crafts, (source,)) * magazine_balance.production_multiplier(self, product, ingredients=(source,))
            self.resources[product] += output
            self.record_daily_production(member, product, output)
            member.job_progress -= crafts

    # ========================================================
    # VOLUNTEERS
    # ========================================================

    def generate_backstory(self, volunteer):
        origin = random.choice(BACKSTORY_ORIGINS)
        job = random.choice(BACKSTORY_JOBS)
        reasons = list(BACKSTORY_REASONS)

        if volunteer.is_trans:
            reasons.extend(BACKSTORY_TRANS_REASONS)

        reason = random.choice(reasons)
        story = f"{volunteer.name} {origin} and previously {job}. {reason}"

        if volunteer.is_therian and volunteer.therian_animal:
            therian_line = random.choice(BACKSTORY_DESIRED_FORM_REASONS).format(
                animal=volunteer.therian_animal.lower()
            )
            story += " " + therian_line

        return story

    def get_desired_form_dialogue(self, member):
        """Return species-specific Desired Form lines for this transformation."""
        if not (
            getattr(member, "is_therian", False)
            and getattr(member, "therian_animal", None) == member.form_name
        ):
            return []

        gender_result = (
            "changed_gender"
            if member.original_gender != member.current_gender
            else "same_gender"
        )
        lines = DIALOGUE_DESIRED_FORM_SPECIES.get(
            (member.form_name, gender_result),
            []
        )

        values = {
            "species": member.form_name,
            "species_lower": member.form_name.lower(),
            "old_gender": member.original_gender,
            "new_gender": member.current_gender,
            "old_gender_lower": member.original_gender.lower(),
            "new_gender_lower": member.current_gender.lower(),
        }

        rendered = []
        for line in lines:
            try:
                rendered.append(line.format(**values))
            except (KeyError, IndexError, ValueError):
                # Keep custom dialogue usable even if it contains an
                # unrecognized brace sequence.
                rendered.append(line)
        return rendered

    def is_lactation_dialogue_enabled_for_form(self, form):
        """Return whether the form should receive production-specific dialogue."""
        if form == "Honey Bee":
            return bool(self.honey_production_unlocked)
        return self.is_lactation_unlocked(form)

    def get_lactation_sample_targets(self, speaker_form):
        """
        Return enabled cross-species tasting targets as (species, product) pairs.

        Keeping the species and product together prevents mismatches such as a
        Honey Bee being paired with a milk resource from another form.
        """
        candidates = []
        for form in CONDITIONAL_LACTATION_DIALOGUE_FORMS:
            if form == speaker_form:
                continue
            if not self.is_lactation_dialogue_enabled_for_form(form):
                continue

            if form == "Honey Bee":
                product = "Honey"
            else:
                product = SPECIES_MILK_RESOURCES.get(form)

            if product:
                candidates.append((form, product))

        return candidates

    def get_random_lactation_sample_target(self, speaker_form):
        """
        Choose a fresh enabled production species/product pair for tasting.

        The choice is made only when the tasting line is actually selected for
        display. When more than one target is available, the immediately prior
        target for that speaker form is excluded so the tasting dialogue does
        not appear stuck on the first random result.
        """
        candidates = self.get_lactation_sample_targets(speaker_form)
        if not candidates:
            return None

        history = getattr(self, "_last_lactation_sample_targets", {})
        last_target = history.get(speaker_form)
        if len(candidates) > 1 and last_target in candidates:
            candidates = [
                target for target in candidates
                if target != last_target
            ]

        target = random.choice(candidates)
        history[speaker_form] = target
        self._last_lactation_sample_targets = history
        return target

    def render_lactation_dialogue_lines(self, dialogue_lines, speaker_form):
        """
        Prepare lactation dialogue, deferring tasting randomization until display.

        Dynamic tasting lines are stored as lightweight tagged tuples rather
        than being randomized while the whole dialogue pool is assembled. This
        ensures a new species/product pair is chosen each time that tasting line
        actually comes up in the dialogue rotation.
        """
        rendered = []
        has_sample_target = bool(
            self.get_lactation_sample_targets(speaker_form)
        )
        for line in dialogue_lines:
            if (
                "{other_species}" in line
                or "{other_product}" in line
            ):
                if not has_sample_target:
                    continue
                rendered.append(
                    ("lactation_tasting", line, speaker_form)
                )
            else:
                rendered.append(line)
        return rendered

    def get_random_man_milk_sample_species(self, speaker_form):
        """Choose a different male-capable species for Man Milk tasting lines."""
        candidates = []
        for form in DIALOGUE_SPECIES:
            if form == speaker_form:
                continue
            form_data = FORMS.get(form, {})
            if form_data.get("female_only", False):
                continue
            candidates.append(form)

        return random.choice(candidates) if candidates else None

    def render_man_milk_dialogue_lines(self, dialogue_lines, speaker_form):
        """Fill dynamic species names in cross-species Man Milk dialogue."""
        rendered = []
        for line in dialogue_lines:
            if "{other_male_species}" in line:
                target = self.get_random_man_milk_sample_species(speaker_form)
                if target is None:
                    continue
                line = line.replace("{other_male_species}", target)
            rendered.append(line)
        return rendered

    def get_male_milk_sample_targets(self):
        """Return all enabled lactation-style targets for male tasting lines."""
        candidates = []
        for form in CONDITIONAL_LACTATION_DIALOGUE_FORMS:
            if not self.is_lactation_dialogue_enabled_for_form(form):
                continue

            if form == "Honey Bee":
                product = "Honey"
            else:
                product = SPECIES_MILK_RESOURCES.get(form)

            if product:
                candidates.append((form, product))

        return candidates

    def get_random_male_milk_sample_target(self):
        """
        Choose a fresh enabled species/product pair for male tasting dialogue.

        Unlike ordinary cross-species lactation dialogue, this intentionally
        allows the speaker's own species. When several targets are available,
        the immediately previous visible target is excluded to keep the tasting
        rotation varied.
        """
        candidates = self.get_male_milk_sample_targets()
        if not candidates:
            return None

        last_target = getattr(
            self, "_last_male_milk_sample_target", None
        )
        if len(candidates) > 1 and last_target in candidates:
            candidates = [
                target for target in candidates
                if target != last_target
            ]

        target = random.choice(candidates)
        self._last_male_milk_sample_target = target
        return target

    def render_male_milk_sampling_lines(self, dialogue_lines):
        """
        Prepare general male tasting dialogue for lazy target randomization.
        """
        rendered = []
        has_sample_target = bool(self.get_male_milk_sample_targets())
        for line in dialogue_lines:
            if (
                "{other_species}" in line
                or "{other_product}" in line
            ):
                if not has_sample_target:
                    continue
                rendered.append(
                    ("male_milk_tasting", line, None)
                )
            else:
                rendered.append(line)
        return rendered

    def resolve_dynamic_tasting_dialogue(self, option):
        """
        Resolve a deferred tasting dialogue option immediately before display.

        Static dialogue strings pass through unchanged. Dynamic lactation and
        male milk-sampling lines choose a fresh, correctly paired target here.
        """
        if not (
            isinstance(option, tuple)
            and len(option) == 3
        ):
            return option

        kind, template, speaker_form = option
        if kind == "lactation_tasting":
            target = self.get_random_lactation_sample_target(speaker_form)
        elif kind == "male_milk_tasting":
            target = self.get_random_male_milk_sample_target()
        else:
            return option

        if target is None:
            return None

        other_species, other_product = target
        return (
            template.replace("{other_species}", other_species)
            .replace("{other_product}", other_product)
        )


    def get_native_bimbosian_comment(self, member):
        # Dedicated dialogue route for Farmhands hired directly from the
        # Mothership. Native Bimbosians intentionally never enter the
        # transformed-Bimbosian dialogue pool, generic transformation/euphoria
        # pool, or desired-form pool. They still receive ordinary
        # non-transformation contextual lines such as Happiness, jobs, and
        # equipped collars.
        choices = list(DIALOGUE_BIMBOSIAN_NATIVE_GENERAL)

        if self.is_lactation_dialogue_enabled_for_form("Bimbosian"):
            choices.extend(
                self.render_lactation_dialogue_lines(
                    DIALOGUE_BIMBOSIAN_NATIVE_LACTATION,
                    "Bimbosian"
                )
            )

        if self.man_milk_unlocked:
            choices.extend(
                self.render_man_milk_dialogue_lines(
                    DIALOGUE_BIMBOSIAN_NATIVE_MAN_MILK,
                    "Bimbosian"
                )
            )

        happiness = self.get_member_happiness(member)
        if happiness >= 75:
            choices.extend(DIALOGUE_HIGH_HAPPINESS)
        elif happiness <= 35:
            choices.extend(DIALOGUE_LOW_HAPPINESS)

        if member.job:
            choices.extend(DIALOGUE_JOBS.get(member.job, []))
        if member.equipped_collar:
            choices.extend(DIALOGUE_COLLARS.get(member.equipped_collar, []))

        choices = [choice for choice in choices if choice]
        if len(choices) > 1 and member.last_comment:
            non_repeats = [
                choice for choice in choices
                if choice != member.last_comment
            ]
            if non_repeats:
                choices = non_repeats

        if choices:
            option = random.choice(choices)
            comment = self.resolve_dynamic_tasting_dialogue(option)
        else:
            comment = "The Mothership sends its regards."

        if not comment:
            comment = "The Mothership sends its regards."
        member.last_comment = comment
        return comment

    def get_member_comment(self, member):
        self.sync_legacy_item_state(member)

        if (
            member.form_name == "Bimbosian"
            and getattr(member, "is_native_bimbosian", False)
        ):
            return self.get_native_bimbosian_comment(member)

        # Latex Drones intentionally use a dedicated clinical route. They never
        # receive tasting/sampling dialogue for Nutritional Fluid or Man Milk.
        if member.form_name == "Latex Drone":
            choices = list(
                DIALOGUE_SPECIES_GENDER.get(
                    ("Latex Drone", member.current_gender),
                    DIALOGUE_SPECIES.get("Latex Drone", [])
                )
            )

            if self.is_lactation_dialogue_enabled_for_form("Latex Drone"):
                if member.current_gender == "Female":
                    choices.extend(
                        DIALOGUE_LACTATION_FEMALE.get("Latex Drone", [])
                    )
                elif member.current_gender == "Male":
                    choices.extend(
                        DIALOGUE_LACTATION_MALE.get("Latex Drone", [])
                    )

            if (
                member.current_gender == "Male"
                and self.man_milk_unlocked
            ):
                choices.extend(
                    DIALOGUE_MAN_MILK_LATEX_DRONE_MALE_PRODUCTION
                )

            choices.extend(DIALOGUE_HIGH_HAPPINESS)
            if member.transformation_happiness_bonus:
                choices.extend(DIALOGUE_TRANS_EUPHORIA)
            if member.therian_happiness_bonus:
                choices.extend(DIALOGUE_DESIRED_FORM_EUPHORIA)
                choices.extend(self.get_desired_form_dialogue(member))
            choices = [choice for choice in choices if choice]
            if len(choices) > 1 and member.last_comment:
                non_repeats = [
                    choice for choice in choices
                    if choice != member.last_comment
                ]
                if non_repeats:
                    choices = non_repeats
            comment = random.choice(choices) if choices else "Yes."
            member.last_comment = comment
            return comment

        choices = list(DIALOGUE_GENERIC)
        is_native_bimbosian = bool(
            member.form_name == "Bimbosian"
            and getattr(member, "is_native_bimbosian", False)
        )

        if is_native_bimbosian:
            choices.extend(DIALOGUE_BIMBOSIAN_NATIVE_GENERAL)
        else:
            choices.extend(
                DIALOGUE_SPECIES_GENDER.get(
                    (member.form_name, member.current_gender),
                    DIALOGUE_SPECIES.get(member.form_name, [])
                )
            )

        if (
            member.form_name == "Honey Bee"
            and not member.is_manager
            and "Honey Bee" in self.hired_managers
        ):
            queen_name = MANAGERS["Honey Bee"]["animal_name"]
            choices.extend(
                line.format(queen=queen_name)
                for line in DIALOGUE_BEE_WITH_QUEEN
            )

        lactation_dialogue_enabled = (
            self.is_lactation_dialogue_enabled_for_form(member.form_name)
        )
        if lactation_dialogue_enabled:
            if member.current_gender == "Female":
                lactation_lines = (
                    DIALOGUE_BIMBOSIAN_NATIVE_LACTATION
                    if is_native_bimbosian
                    else DIALOGUE_LACTATION_FEMALE.get(member.form_name, [])
                )
                choices.extend(
                    self.render_lactation_dialogue_lines(
                        lactation_lines,
                        member.form_name
                    )
                )
            elif member.current_gender == "Male":
                choices.extend(
                    self.render_lactation_dialogue_lines(
                        DIALOGUE_LACTATION_MALE.get(member.form_name, []),
                        member.form_name
                    )
                )

        # Once Man Milk is unlocked, all non-Bimbosian/non-Drone Farmhands use
        # the shared Man Milk reaction files. Males talk about their own
        # production/harvest as well as tasting; females only talk about tasting.
        # Bimbosians use their distinct affinity dialogue below.
        if (
            self.man_milk_unlocked
            and member.form_name != "Bimbosian"
        ):
            if member.current_gender == "Male":
                choices.extend(
                    self.render_man_milk_dialogue_lines(
                        DIALOGUE_MAN_MILK_MALE_PRODUCTION_SHARED,
                        member.form_name
                    )
                )
                choices.extend(
                    self.render_man_milk_dialogue_lines(
                        DIALOGUE_MAN_MILK_MALE_TASTING_SHARED,
                        member.form_name
                    )
                )
            else:
                choices.extend(
                    self.render_man_milk_dialogue_lines(
                        DIALOGUE_MAN_MILK_FEMALE_TASTING_SHARED,
                        member.form_name
                    )
                )

        # Every non-Drone male can sample any currently enabled lactation-style
        # resource, including his own species' product. Exact product naming is
        # preserved (Honey / Drone Nutritional Fluid instead of generic "Milk").
        if member.current_gender == "Male":
            choices.extend(
                self.render_male_milk_sampling_lines(
                    DIALOGUE_MILK_SAMPLING_MALE
                )
            )

        # Bimbosians are all female in their final form, but their original
        # gender is retained. Former-male Bimbosians therefore get a second,
        # especially enthusiastic set of Man Milk affinity lines.
        if (
            member.form_name == "Bimbosian"
            and self.man_milk_unlocked
        ):
            bimbosian_man_milk_lines = (
                DIALOGUE_BIMBOSIAN_NATIVE_MAN_MILK
                if is_native_bimbosian
                else DIALOGUE_BIMBOSIAN_MAN_MILK
            )
            choices.extend(
                self.render_man_milk_dialogue_lines(
                    bimbosian_man_milk_lines,
                    member.form_name
                )
            )
            if (
                not is_native_bimbosian
                and member.original_gender == "Male"
            ):
                choices.extend(DIALOGUE_BIMBOSIAN_MAN_MILK_FORMER_MALE)

        happiness = self.get_member_happiness(member)
        if happiness >= 75:
            choices.extend(DIALOGUE_HIGH_HAPPINESS)
        elif happiness <= 35:
            choices.extend(DIALOGUE_LOW_HAPPINESS)

        if member.transformation_happiness_bonus:
            choices.extend(DIALOGUE_TRANS_EUPHORIA)
        if member.therian_happiness_bonus:
            choices.extend(DIALOGUE_DESIRED_FORM_EUPHORIA)
            choices.extend(self.get_desired_form_dialogue(member))
        if member.job:
            choices.extend(DIALOGUE_JOBS.get(member.job, []))
        if member.equipped_collar:
            choices.extend(DIALOGUE_COLLARS.get(member.equipped_collar, []))

        choices = [choice for choice in choices if choice]
        if len(choices) > 1 and member.last_comment:
            non_repeats = [choice for choice in choices if choice != member.last_comment]
            if non_repeats:
                choices = non_repeats

        if choices:
            option = random.choice(choices)
            comment = self.resolve_dynamic_tasting_dialogue(option)
        else:
            comment = "..."

        if not comment:
            comment = "..."
        member.last_comment = comment
        return comment

    def random_name(
        self
    ):
        return (
            f"{random.choice(FIRST_NAMES)} "
            f"{random.choice(LAST_NAMES)}"
        )

    def random_farmhand_name(self, species, gender, fallback_name):
        """
        Build a random Farmhand name.

        Human Farmhands use the same Volunteer name lists. Their first name
        is selected from the requested gender's Volunteer pool when gendered
        sections are available; otherwise the normal Volunteer first-name
        list is used. Last names always come from the Volunteer last-name list.

        Non-Human Farmhands keep using the species/gender pools from
        data/farmhand_name_parts.txt.
        """
        if species == "Human":
            gendered_first_choices = FARMHAND_NAME_PARTS.get(
                ("Human", gender, "First"),
                []
            )
            first_choices = gendered_first_choices or FIRST_NAMES
            if not first_choices or not LAST_NAMES:
                return fallback_name
            return (
                f"{random.choice(first_choices)} "
                f"{random.choice(LAST_NAMES)}"
            )

        first_choices = FARMHAND_NAME_PARTS.get(
            (species, gender, "First"),
            []
        )
        last_choices = FARMHAND_NAME_PARTS.get(
            (species, gender, "Last"),
            []
        )

        if not first_choices or not last_choices:
            return fallback_name

        return (
            f"{random.choice(first_choices)} "
            f"{random.choice(last_choices)}"
        )

    def is_bimbosian_hiring_unlocked(self):
        """Mothership recruitment appears only after Queen Xilarxia joins."""
        return "Bimbosian" in self.hired_managers

    def show_left_recruitment_tab(self, tab_name):
        """Switch the Willing Volunteers panel between Volunteers and Hire."""
        if tab_name == "Hire" and not self.is_bimbosian_hiring_unlocked():
            return

        self.volunteer_tab_frame.pack_forget()
        self.bimbosian_hire_tab_frame.pack_forget()

        if tab_name == "Hire":
            self.left_recruitment_tab = "Hire"
            self.ensure_bimbosian_hire_offers()
            self.refresh_bimbosian_hire_offers()
            self.bimbosian_hire_tab_frame.pack(fill="both", expand=True)
            self.volunteer_left_tab_button.config(
                bg=self.colors["panel_dark"],
                fg=self.colors["text"]
            )
            self.bimbosian_hire_tab_button.config(
                bg=self.colors["accent_light"],
                fg=self.colors["dark_text"]
            )
        else:
            self.left_recruitment_tab = "Volunteers"
            self.volunteer_tab_frame.pack(fill="both", expand=True)
            self.volunteer_left_tab_button.config(
                bg=self.colors["accent_light"],
                fg=self.colors["dark_text"]
            )
            self.bimbosian_hire_tab_button.config(
                bg=self.colors["panel_dark"],
                fg=self.colors["text"]
            )

    def refresh_bimbosian_hire_tab_visibility(self):
        """
        Reveal the Hire tab only after the Bimbosian Queen has been hired.

        The tab is genuinely absent before that point rather than shown disabled,
        keeping the Mothership recruitment system hidden until its story unlock.
        """
        if not hasattr(self, "bimbosian_hire_tab_button"):
            return

        if self.is_bimbosian_hiring_unlocked():
            if not self.bimbosian_hire_tab_button.winfo_manager():
                self.bimbosian_hire_tab_button.pack(
                    side="left",
                    fill="x",
                    expand=True,
                    padx=(2, 4),
                    pady=4
                )
            self.ensure_bimbosian_hire_offers()
            self.refresh_bimbosian_hire_offers()
        else:
            self.bimbosian_hire_tab_button.pack_forget()
            if getattr(self, "left_recruitment_tab", "Volunteers") == "Hire":
                self.show_left_recruitment_tab("Volunteers")

    def generate_bimbosian_hire_offers(self):
        """Create one daily native-Bimbosian offer for every available portrait."""
        if not self.is_bimbosian_hiring_unlocked():
            return

        portraits = list(NATIVE_BIMBOSIAN_PORTRAITS)
        random.shuffle(portraits)

        offers = []
        used_names = set()

        for offer_number, portrait in enumerate(portraits, start=1):
            fallback = f"Bimbosian Recruit {offer_number}"
            name = fallback

            # The Bimbosian name pools currently provide far more combinations
            # than portraits. Try several times so a daily manifest never shows
            # duplicate names even if a custom data pack uses smaller pools.
            for _ in range(40):
                candidate = self.random_farmhand_name(
                    "Bimbosian",
                    "Female",
                    fallback
                )
                if candidate not in used_names:
                    name = candidate
                    break

            if name in used_names:
                suffix = offer_number
                while f"{name} {suffix}" in used_names:
                    suffix += 1
                name = f"{name} {suffix}"

            used_names.add(name)

            offers.append(
                {
                    "name": name,
                    "portrait": portrait,
                    # Clean 50-unit steps keep costs readable while honoring the
                    # requested 100–500 Man Milk range.
                    "cost": random.randrange(100, 501, 50)
                }
            )

        self.bimbosian_hire_offers = offers
        self.bimbosian_hire_offers_day = self.current_day
        self.refresh_bimbosian_hire_offers()

    def ensure_bimbosian_hire_offers(self):
        """Refresh the Mothership manifest when a new in-game day begins."""
        if not self.is_bimbosian_hiring_unlocked():
            return

        if self.bimbosian_hire_offers_day != self.current_day:
            self.generate_bimbosian_hire_offers()

    def refresh_bimbosian_hire_offers(self):
        """Render the current Mothership manifest in the Hire tab."""
        if not hasattr(self, "bimbosian_hire_cards_frame"):
            return

        for widget in self.bimbosian_hire_cards_frame.winfo_children():
            widget.destroy()

        if not self.is_bimbosian_hiring_unlocked():
            if hasattr(self, "bimbosian_hire_status_label"):
                self.bimbosian_hire_status_label.config(text="")
            return

        man_milk = self.resources.get("Man Milk", 0)
        self.bimbosian_hire_status_label.config(
            text=(
                f"Man Milk on hand: {self.format_number(man_milk)}\n"
                f"Day {self.current_day} Mothership Manifest"
            )
        )

        if not self.bimbosian_hire_offers:
            tk.Label(
                self.bimbosian_hire_cards_frame,
                text=(
                    "No Native Bimbosian recruits remain on today's manifest.\n"
                    "A new list arrives from the Mothership tomorrow."
                ),
                bg=self.colors["panel_dark"],
                fg=self.colors["text"],
                font=("Arial", 9, "bold"),
                justify="center",
                wraplength=260,
                padx=8,
                pady=20
            ).pack(fill="x", pady=4)
        else:
            for index, offer in enumerate(self.bimbosian_hire_offers):
                card = tk.Frame(
                    self.bimbosian_hire_cards_frame,
                    bg=self.colors["cream"],
                    padx=5,
                    pady=5,
                    highlightthickness=2,
                    highlightbackground=self.colors["gold"]
                )
                card.pack(fill="x", pady=3)

                photo = self.load_photo(
                    offer["portrait"],
                    target_size=68
                )
                portrait_label = tk.Label(
                    card,
                    image=photo,
                    bg=self.colors["cream"],
                    bd=2,
                    relief="ridge"
                )
                portrait_label.image = photo
                portrait_label.pack(side="left", padx=(0, 6))

                info = tk.Frame(card, bg=self.colors["cream"])
                info.pack(side="left", fill="both", expand=True)

                tk.Label(
                    info,
                    text=offer["name"],
                    bg=self.colors["accent"],
                    fg="white",
                    font=("Arial", 9, "bold"),
                    anchor="w",
                    padx=4,
                    pady=2
                ).pack(fill="x")

                tk.Label(
                    info,
                    text=(
                        "Native Bimbosian • Female\n"
                        f"Cost: {self.test_price(offer['cost'])} Man Milk"
                    ),
                    bg=self.colors["cream"],
                    fg=self.colors["dark_text"],
                    font=("Arial", 8),
                    justify="left",
                    anchor="w"
                ).pack(fill="x", pady=(3, 4))

                tk.Button(
                    info,
                    text=f"Hire — {self.test_price(offer['cost'])} Man Milk",
                    command=lambda idx=index:
                        self.hire_bimbosian_from_mothership(idx),
                    bg=self.colors["green"],
                    fg="white",
                    font=("Arial", 8, "bold"),
                    pady=3
                ).pack(fill="x")

        try:
            self.bimbosian_hire_canvas.update_idletasks()
            self.bimbosian_hire_canvas.configure(
                scrollregion=self.bimbosian_hire_canvas.bbox("all")
            )
        except tk.TclError:
            pass

    def hire_bimbosian_from_mothership(self, index):
        """Spend Man Milk to hire one native Bimbosian without TF Serum."""
        if not self.is_bimbosian_hiring_unlocked():
            return

        self.ensure_bimbosian_hire_offers()

        if not (0 <= index < len(self.bimbosian_hire_offers)):
            self.refresh_bimbosian_hire_offers()
            return

        offer = self.bimbosian_hire_offers[index]
        cost = self.test_price(int(offer["cost"]))

        apartment_after = self.get_apartment_occupancy_after_adding("Bimbosian")
        if apartment_after > self.get_farmhand_capacity():
            messagebox.showwarning(
                "Housing Full",
                (
                    "You do not have enough Apartment space for this recruit.\n\n"
                    f"Apartment: {self.get_apartment_occupancy()}/"
                    f"{self.get_farmhand_capacity()} occupied\n\n"
                    "Upgrade Apartment before hiring from the Mothership."
                )
            )
            return

        available_man_milk = float(self.resources.get("Man Milk", 0))
        if available_man_milk < cost:
            messagebox.showwarning(
                "Not Enough Man Milk",
                (
                    f"{offer['name']} requires {cost} Man Milk to hire.\n\n"
                    f"You currently have {self.format_number(available_man_milk)}."
                )
            )
            return

        confirmed = messagebox.askyesno(
            "Hire Native Bimbosian",
            (
                f"Hire {offer['name']} directly from the Bimbosian Mothership?\n\n"
                "Details: Native Bimbosian (Female)\n"
                f"Cost: {cost} Man Milk\n\n"
                "No TF Serum is required. Production and Happiness use the "
                "same rules as all Bimbosians."
            )
        )
        if not confirmed:
            return

        production = self.get_production_for_form(
            "Bimbosian",
            "Female"
        )
        new_member = FarmMember(
            original_name=offer["name"],
            current_name=offer["name"],
            original_gender="Female",
            form_name="Bimbosian",
            current_gender="Female",
            production=production,
            portrait=offer["portrait"],
            is_manager=False,
            auto_sell=None,
            transformation_happiness_bonus=0,
            therian_happiness_bonus=0,
            is_trans=False,
            is_therian=False,
            therian_animal=None,
            backstory=(
                f"{offer['name']} is a native Bimbosian recruited directly "
                "from the Mothership after Queen Xilarxia established relations "
                "with Trans-Farm."
            ),
            is_native_bimbosian=True
        )

        self.resources["Man Milk"] = available_man_milk - cost
        self.farm_members.append(new_member)
        self.bimbosian_hire_offers.pop(index)

        self.refresh_bimbosian_hire_offers()
        self.refresh_farm_members()
        self.update_ui()

    def get_daily_volunteer_pool_size(self):
        return self.base_daily_volunteer_pool + self.farm_tours_level

    def get_current_week(self):
        return ((max(1, self.current_day) - 1) // 7) + 1

    def ensure_volunteer_button_count(self, count):
        if not hasattr(self, "volunteer_buttons"):
            return
        while len(self.volunteer_buttons) < count:
            i = len(self.volunteer_buttons)
            button = tk.Button(
                self.volunteer_buttons_frame,
                command=lambda x=i: self.select_volunteer(x),
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                compound="left",
                anchor="w",
                justify="left",
                wraplength=205,
                font=("Arial", 9, "bold"),
                padx=6,
                pady=6
            )
            button.pack(fill="x", pady=3)
            self.volunteer_buttons.append(button)
        for i, button in enumerate(self.volunteer_buttons):
            if i < count:
                button.pack(fill="x", pady=3)
            else:
                button.pack_forget()

    def update_volunteer_pool_ui(self):
        if not hasattr(self, "volunteer_pool_status_label"):
            return
        week = self.get_current_week()
        reshuffle_ready = self.volunteer_reshuffle_week != week
        self.volunteer_pool_status_label.config(
            text=(
                f"Day {self.current_day}: {len(self.volunteers)}/"
                f"{self.get_daily_volunteer_pool_size()} Volunteers available • "
                f"Week {week}"
            )
        )
        self.volunteer_reshuffle_button.config(
            text=(
                "Reshuffle Volunteers — 1/1 This Week"
                if reshuffle_ready
                else "Reshuffle Used — Available Next Week"
            ),
            state=("normal" if reshuffle_ready else "disabled")
        )

    def reshuffle_volunteers(self):
        week = self.get_current_week()
        if self.volunteer_reshuffle_week == week:
            messagebox.showinfo(
                "Reshuffle Used",
                "You have already used this week's Volunteer reshuffle."
            )
            return
        self.volunteer_reshuffle_week = week
        self.generate_volunteers()
        self.update_volunteer_pool_ui()

    def start_new_volunteer_day(self):
        self.volunteer_pool_day = self.current_day
        self.generate_volunteers()
        if self.is_bimbosian_hiring_unlocked():
            self.generate_bimbosian_hire_offers()
        self.update_volunteer_pool_ui()

    # Volunteer pool preservation test
    def refresh_existing_volunteer_pool(self):
        """Refresh the display, never reroll or refill today's volunteers."""
        self.ensure_volunteer_button_count(len(self.volunteers))
        self.refresh_volunteer_buttons()
        self.update_volunteer_pool_ui()

    def _live_center_volunteer(self,name):
        gender = random.choice(
            [
                "Male",
                "Female"
            ]
        )

        portrait = random.choice(
            HUMAN_PORTRAITS[
                gender
            ]
        )

        desired_gender = random.choice(["Male", "Female"])

        is_therian = random.choice(
            [True, False]
        )

        therian_choices = [
            "Human",
            "Cow",
            "Chicken",
            "Dragon",
            "Sheep",
            "Demon",
            "Goat"
        ]

        female_only_desired_form_eligible = desired_gender == "Female"

        if (
            self.honey_production_unlocked
            and female_only_desired_form_eligible
        ):
            therian_choices.append("Honey Bee")

        # Bimbosian desired forms also require a female preference.
        if (
            "Bimbosian" in self.hired_managers
            and female_only_desired_form_eligible
        ):
            therian_choices.append("Bimbosian")

        if self.farm_drone_unlocked:
            therian_choices.append("Latex Drone")
        if self.sheep_dogs_unlocked:
            therian_choices.append("Sheep Dog")

        therian_animal = (
            random.choice(therian_choices)
            if is_therian
            else None
        )

        volunteer = Volunteer(
            name,
            gender,
            portrait,
            desired_gender=desired_gender,
            is_therian=is_therian,
            therian_animal=therian_animal
        )
        advertising_studio.adjust(self, volunteer)
        return volunteer

    def generate_volunteers(
        self
    ):
        self.volunteers = []

        used = set()

        for _ in range(self.get_daily_volunteer_pool_size()):

            while True:

                name = (
                    self.random_name()
                )

                if name not in used:

                    used.add(
                        name
                    )

                    break

            gender = random.choice(
                [
                    "Male",
                    "Female"
                ]
            )

            portrait = random.choice(
                HUMAN_PORTRAITS[
                    gender
                ]
            )

            desired_gender = random.choice(["Male", "Female"])

            is_therian = random.choice(
                [True, False]
            )

            therian_choices = [
                "Human",
                "Cow",
                "Chicken",
                "Dragon",
                "Sheep",
                "Demon",
                "Goat"
            ]

            female_only_desired_form_eligible = desired_gender == "Female"

            if (
                self.honey_production_unlocked
                and female_only_desired_form_eligible
            ):
                therian_choices.append("Honey Bee")

            # Bimbosian desired forms also require a female preference.
            if (
                "Bimbosian" in self.hired_managers
                and female_only_desired_form_eligible
            ):
                therian_choices.append("Bimbosian")

            if self.farm_drone_unlocked:
                therian_choices.append("Latex Drone")
            if self.sheep_dogs_unlocked:
                therian_choices.append("Sheep Dog")

            therian_animal = (
                random.choice(therian_choices)
                if is_therian
                else None
            )

            volunteer = Volunteer(
                name,
                gender,
                portrait,
                desired_gender=desired_gender,
                is_therian=is_therian,
                therian_animal=therian_animal
            )
            advertising_studio.adjust(self, volunteer)
            volunteer.backstory = self.generate_backstory(volunteer)
            self.volunteers.append(volunteer)

        self.selected_volunteer_index = None

        self.rename_variable.set(
            ""
        )

        self.male_variable.set(
            False
        )

        self.female_variable.set(
            False
        )

        self.ensure_volunteer_button_count(len(self.volunteers))
        self.refresh_volunteer_buttons()
        self.update_volunteer_pool_ui()

        # A newly generated batch starts at the top of the volunteer list.
        self.volunteer_canvas.update_idletasks()
        self.volunteer_canvas.configure(
            scrollregion=self.volunteer_canvas.bbox("all")
        )
        self.volunteer_canvas.yview_moveto(0)

        self.selected_volunteer_label.config(
            text=(
                "No volunteer selected."
            )
        )
        self.volunteer_detail_canvas.update_idletasks()
        self.volunteer_detail_canvas.configure(
            scrollregion=self.volunteer_detail_canvas.bbox("all")
        )
        self.volunteer_detail_canvas.yview_moveto(0)

        self.update_form_description()

    def refresh_volunteer_buttons(
        self
    ):
        for (
            i,
            volunteer
        ) in enumerate(
            self.volunteers
        ):

            _exo.roll(self,volunteer)
            photo = self.load_photo(
                volunteer.portrait,
                subsample=4
            )

            self.volunteer_buttons[
                i
            ].config(
                image=photo,
                text=(
                    f"  {volunteer.name}\n"
                    f"  Gender: {volunteer.gender}"
                    + (f"\n  Desired gender: {volunteer.desired_gender}" if volunteer.desired_gender else "")
                    + (
                        f"\n  Desired Form: {volunteer.therian_animal}"
                        if volunteer.is_therian
                        else ""
                    )
                ),
                bg=self.colors["cream"]
            )

            self.volunteer_buttons[
                i
            ].image = photo

    def select_volunteer(
        self,
        index
    ):
        if not (0 <= index < len(self.volunteers)):
            self.selected_volunteer_index = None
            return

        self.selected_volunteer_index = index

        for (
            i,
            button
        ) in enumerate(
            self.volunteer_buttons
        ):

            button.config(
                bg=(
                    self.colors[
                        "accent_light"
                    ]
                    if i == index
                    else
                    self.colors[
                        "cream"
                    ]
                )
            )

        volunteer = (
            self.volunteers[
                index
            ]
        )

        self.rename_variable.set(
            ""
        )

        self.male_variable.set(
            False
        )

        self.female_variable.set(
            False
        )

        self.selected_volunteer_label.config(
            text=(
                f"Selected: "
                f"{volunteer.name}\n"
                f"Original gender: "
                f"{volunteer.gender}\n"
                + (f"Desired gender: {volunteer.desired_gender} (+50 Happiness if chosen)\n" if volunteer.desired_gender else "")
                + (
                    (
                        "Desired Form: Erotiarbor (+50% production in the Green House)"
                        if _exo.match(volunteer) else
                        "Wants to stay human "
                        "(+50 Happiness when remaining Human)"
                        if volunteer.therian_animal == "Human"
                        else (
                            f"Desired Form: {volunteer.therian_animal} "
                            "(+50 Happiness when becoming this animal)"
                        )
                    )
                    if volunteer.is_therian
                    else "Desired Form: No"
                )
                + "\n\nBackground:\n"
                + volunteer.backstory
            )
        )
        self.volunteer_detail_canvas.update_idletasks()
        self.volunteer_detail_canvas.configure(
            scrollregion=self.volunteer_detail_canvas.bbox("all")
        )
        self.volunteer_detail_canvas.yview_moveto(0)

        self.update_form_description()

    # ========================================================
    # GENDER
    # ========================================================

    def select_male(
        self
    ):
        if self.male_variable.get():

            self.female_variable.set(
                False
            )

        self.update_form_description()

    def select_female(
        self
    ):
        if self.female_variable.get():

            self.male_variable.set(
                False
            )

        self.update_form_description()

    def get_resulting_gender(
        self,
        volunteer,
        form
    ):
        if FORMS[
            form
        ][
            "female_only"
        ]:
            return "Female"

        if self.male_variable.get():

            return "Male"

        if self.female_variable.get():

            return "Female"

        return volunteer.gender

    def update_form_description(
        self,
        *args
    ):
        form = self.form_variable.get()
        data = FORMS[form]

        if data["female_only"]:
            self.male_checkbox.config(state="disabled")
            self.female_checkbox.config(state="disabled")
            self.male_variable.set(False)
            self.female_variable.set(True)
            result = "Female"

            self.gender_help.config(
                text="This animal form is female-only."
            )
        else:
            self.male_checkbox.config(state="normal")
            self.female_checkbox.config(state="normal")

            if self.selected_volunteer_index is None:
                result = "Original volunteer gender"
            else:
                result = self.get_resulting_gender(
                    self.volunteers[
                        self.selected_volunteer_index
                    ],
                    form
                )

            self.gender_help.config(
                text=(
                    "Choose Male or Female, or leave both blank "
                    "to keep the volunteer's original gender."
                )
            )

        self.form_description.config(
            text=(
                f"{data['description']}\n"
                f"Resulting gender: {result}"
                + (" (+50 Happiness)" if self.selected_volunteer_index is not None
                   and self.volunteers[self.selected_volunteer_index].gender_bonus(result) else "")
            )
        )

    # ========================================================
    # PRODUCTION
    # ========================================================

    def get_production_for_form(
        self,
        form,
        gender
    ):
        """
        Build the base per-harvest production for a form.

        Every species and gender contributes 1 Labor. A female who is actively
        lactating contributes 0.5 Labor instead, while also producing 1 unit of
        her species lactation resource. Other species products (Eggs, Wool,
        Scales, Feathers, Honey) remain additive.
        """
        production = {"Labor": 1.0}

        lactation_resource = SPECIES_MILK_RESOURCES.get(form)
        is_lactating = bool(
            gender == "Female"
            and lactation_resource
            and self.is_lactation_unlocked(form)
        )
        if is_lactating:
            production["Labor"] = 0.5
            production[lactation_resource] = 1.0

        if form == "Chicken":
            production["Feathers"] = 1.0
            if gender == "Female":
                production["Eggs"] = 1.0

        elif form == "Dragon":
            production["Scales"] = 1.0
            if gender == "Female":
                production["Eggs"] = 1.0

        elif form == "Sheep":
            production["Wool"] = 1.0

        elif form == "Honey Bee":
            if gender == "Female":
                production["Honey"] = 1.0

        return production


    # ========================================================
    # PLAYER TRANSFORMATION ADD-ON
    # ========================================================

    def open_player_setup(self):
        if self.player_member is not None:
            messagebox.showinfo(
                "Player Already Transformed",
                "You can only create the Player character once."
            )
            return

        if self.tf_serum < 1:
            messagebox.showwarning(
                "No TF Serum",
                "You need 1 TF Serum to transform yourself."
            )
            return

        if (
            self.player_setup_window is not None
            and self.player_setup_window.winfo_exists()
        ):
            self.player_setup_window.lift()
            self.player_setup_window.focus_force()
            return

        window = tk.Toplevel(self.root)
        self.player_setup_window = window
        window.title("Player Transformation")
        window.configure(bg=self.colors["panel"])
        setup_height = min(900, max(680, window.winfo_screenheight() - 100))
        window.geometry(f"760x{setup_height}")
        window.transient(self.root)

        tk.Label(
            window,
            text="Use TF Serum on Yourself",
            bg=self.colors["accent"],
            fg="white",
            font=("Arial", 15, "bold"),
            pady=10
        ).pack(fill="x")

        tk.Label(
            window,
            text=(
                "Choose your name, gender before and after transformation, and "
                "species. Human uses Human Farmhand portraits; transformed forms use "
                "portraits for the selected unlocked species and resulting gender. "
                "Transgender and Desired Form each grant their normal Farmhand bonus."
            ),
            bg=self.colors["panel"],
            fg=self.colors["text"],
            wraplength=660,
            justify="center",
            pady=10
        ).pack(fill="x", padx=12)

        # Keep the Player confirmation control outside the expanding form.
        # Packing this footer first reserves its space even on shorter screens.
        confirm_footer = tk.Frame(window, bg=self.colors["panel"])
        confirm_footer.pack(side="bottom", fill="x", padx=18, pady=(4, 14))

        confirm_player_button = tk.Button(
            confirm_footer,
            text="Confirm Player Choice — Use 1 TF Serum",
            command=lambda: create_player(),
            bg=self.colors["green"],
            fg="white",
            font=("Arial", 11, "bold"),
            pady=8
        )
        confirm_player_button.pack(fill="x")

        form = tk.Frame(window, bg=self.colors["panel"])
        form.pack(fill="both", expand=True, padx=18, pady=8)

        def labeled_row(label_text):
            row = tk.Frame(form, bg=self.colors["panel"])
            row.pack(fill="x", pady=5)
            tk.Label(
                row,
                text=label_text,
                bg=self.colors["panel"],
                fg=self.colors["text"],
                width=22,
                anchor="w"
            ).pack(side="left")
            return row

        original_name_var = tk.StringVar()
        row = labeled_row("Name before:")
        tk.Entry(row, textvariable=original_name_var).pack(
            side="left", fill="x", expand=True
        )

        current_name_var = tk.StringVar()
        row = labeled_row("Name after:")
        current_name_entry = tk.Entry(row, textvariable=current_name_var)
        current_name_entry.pack(side="left", fill="x", expand=True)

        auto_new_name_var = tk.BooleanVar(value=False)
        row = labeled_row("New name:")
        tk.Checkbutton(
            row,
            text="Let game choose from the matching name pools",
            variable=auto_new_name_var,
            bg=self.colors["panel"],
            fg=self.colors["text"],
            selectcolor=self.colors["panel_dark"],
            activebackground=self.colors["panel"],
            activeforeground=self.colors["text"]
        ).pack(side="left")

        original_gender_var = tk.StringVar(value="Male")
        row = labeled_row("Gender before:")
        tk.OptionMenu(
            row,
            original_gender_var,
            "Male",
            "Female"
        ).pack(side="left")

        result_gender_var = tk.StringVar(value="Female")
        row = labeled_row("Gender after:")
        tk.OptionMenu(
            row,
            result_gender_var,
            "Male",
            "Female"
        ).pack(side="left")

        # Player setup may choose every species, even when that species'
        # normal transformation research has not been purchased yet. Choosing
        # a research-gated species for the Player grants that research for free
        # when the Player is actually created.
        # Player setup may choose every species, including Bimbosian.
        # Selecting a gated form for the Player grants its normal unlock
        # automatically when Player creation is confirmed.
        available_player_forms = ["Human"] + [
            form for form in FORMS.keys()
            if form != "Human"
        ]
        animal_var = tk.StringVar(
            value=(available_player_forms[0] if available_player_forms else "")
        )
        row = labeled_row("Species:")
        tk.OptionMenu(
            row,
            animal_var,
            *available_player_forms
        ).pack(side="left")

        transgender_var = tk.BooleanVar(value=False)
        desired_form_var = tk.BooleanVar(value=False)

        row = labeled_row("Player traits:")
        tk.Checkbutton(
            row,
            text="Transgender",
            variable=transgender_var,
            bg=self.colors["panel"],
            fg=self.colors["text"],
            selectcolor=self.colors["panel_dark"],
            activebackground=self.colors["panel"],
            activeforeground=self.colors["text"]
        ).pack(side="left", padx=(0, 14))
        tk.Checkbutton(
            row,
            text="Desired Form",
            variable=desired_form_var,
            bg=self.colors["panel"],
            fg=self.colors["text"],
            selectcolor=self.colors["panel_dark"],
            activebackground=self.colors["panel"],
            activeforeground=self.colors["text"]
        ).pack(side="left")

        source_var = tk.StringVar(value="farmhand")
        row = labeled_row("Player portrait:")
        tk.Radiobutton(
            row,
            text="Built-in portrait",
            variable=source_var,
            value="farmhand",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            selectcolor=self.colors["panel_dark"],
            activebackground=self.colors["panel"],
            activeforeground=self.colors["text"]
        ).pack(side="left", padx=(0, 10))
        tk.Radiobutton(
            row,
            text="Upload custom",
            variable=source_var,
            value="upload",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            selectcolor=self.colors["panel_dark"],
            activebackground=self.colors["panel"],
            activeforeground=self.colors["text"]
        ).pack(side="left")

        portrait_var = tk.StringVar()
        portrait_paths = {}
        row = labeled_row("Player image:")
        portrait_menu = tk.OptionMenu(row, portrait_var, "")
        portrait_menu.pack(side="left", fill="x", expand=True, padx=(0, 6))

        tk.Button(
            row,
            text="Random",
            command=lambda: randomize_portrait(),
            bg=self.colors["blue"],
            fg="white",
            font=("Arial", 8, "bold"),
            padx=8,
            pady=2
        ).pack(side="left")

        photo_path_var = tk.StringVar()
        row = labeled_row("Custom image:")
        photo_entry = tk.Entry(
            row,
            textvariable=photo_path_var,
            state="readonly"
        )
        photo_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))

        preview_holder = tk.Frame(
            form,
            bg=self.colors["panel_dark"],
            width=340,
            height=340,
            bd=3,
            relief="ridge"
        )
        preview_holder.pack(pady=12)
        preview_holder.pack_propagate(False)

        preview = tk.Label(
            preview_holder,
            bg=self.colors["panel_dark"],
            fg=self.colors["text"],
            text="Portrait preview",
            font=("Arial", 11, "bold"),
            wraplength=280,
            justify="center"
        )
        preview.place(relx=0.5, rely=0.5, anchor="center")

        selected_photo = {"path": None, "image": None}

        def update_preview(*args):
            if source_var.get() == "upload":
                image = selected_photo.get("image")
                if image is not None:
                    preview.config(image=image, text="")
                    preview.image = image
                else:
                    preview.config(
                        image="",
                        text="Upload a square PNG portrait"
                    )
                    preview.image = None
                return

            chosen = portrait_paths.get(portrait_var.get())
            if not chosen:
                preview.config(image="", text="No Farmhand portrait available")
                preview.image = None
                return

            try:
                photo = self.load_photo(chosen, target_size=320)
                preview.config(image=photo, text="")
                preview.image = photo
            except Exception:
                preview.config(image="", text="Preview unavailable")
                preview.image = None

        def randomize_portrait():
            """Show a random built-in portrait matching current species/gender."""
            names = list(portrait_paths.keys())
            if not names:
                return
            portrait_var.set(random.choice(names))
            source_var.set("farmhand")
            update_preview()

        def refresh_portraits(*args):
            selected_species = animal_var.get()
            selected_gender = result_gender_var.get()
            key = (selected_species, selected_gender)

            # Human Players use Human Farmhand portraits. Transformed Players
            # use only portraits matching the selected unlocked species/gender.
            if selected_species == "Human":
                farmhand_choices = discover_human_farmhand_portraits(
                    selected_gender
                )
            else:
                # Player creation intentionally allows every species, including
                # research-gated forms. Their research is granted for free only
                # after the Player creation is confirmed.
                farmhand_choices = list(ANIMAL_PORTRAITS.get(key, []))

            portrait_paths.clear()
            for path in farmhand_choices:
                label = f"{selected_species} — {os.path.basename(path)}"
                portrait_paths[label] = path

            menu = portrait_menu["menu"]
            menu.delete(0, "end")

            names = list(portrait_paths.keys())
            for name in names:
                menu.add_command(
                    label=name,
                    command=lambda value=name: (
                        portrait_var.set(value),
                        source_var.set("farmhand"),
                        update_preview()
                    )
                )

            if names:
                # Start on a random valid portrait whenever the selected
                # species/resulting gender refreshes. The OptionMenu still
                # contains every matching portrait so the Player can freely
                # choose another one, or switch to Upload custom.
                portrait_var.set(random.choice(names))
            else:
                portrait_var.set("")
            update_preview()

        def choose_photo():
            path = filedialog.askopenfilename(
                parent=window,
                title="Choose Player Photo",
                filetypes=[
                    ("PNG Images", "*.png"),
                    ("All Files", "*.*")
                ]
            )
            if not path:
                return

            if not path.lower().endswith(".png"):
                messagebox.showwarning(
                    "PNG Required",
                    "Player photos must be PNG files so Trans-Farm can load them without extra dependencies.",
                    parent=window
                )
                return

            try:
                image = tk.PhotoImage(file=path)
                if image.width() != image.height():
                    raise ValueError(
                        f"Photo must be square. Selected image is "
                        f"{image.width()}x{image.height()}."
                    )

                target_size = 320
                width = image.width()
                if width != target_size:
                    best_zoom = 1
                    best_subsample = 1
                    best_error = abs(width - target_size)
                    for zoom in range(1, 9):
                        for subsample in range(1, 17):
                            candidate = width * zoom / subsample
                            error = abs(candidate - target_size)
                            if error < best_error:
                                best_error = error
                                best_zoom = zoom
                                best_subsample = subsample
                    if best_zoom != 1:
                        image = image.zoom(best_zoom, best_zoom)
                    if best_subsample != 1:
                        image = image.subsample(
                            best_subsample,
                            best_subsample
                        )

                selected_photo["path"] = path
                selected_photo["image"] = image
                photo_path_var.set(os.path.basename(path))
                source_var.set("upload")
                update_preview()
            except (tk.TclError, ValueError) as exc:
                selected_photo["path"] = None
                selected_photo["image"] = None
                photo_path_var.set("")
                source_var.set("upload")
                update_preview()
                messagebox.showerror(
                    "Photo Error",
                    str(exc),
                    parent=window
                )

        tk.Button(
            row,
            text="Upload Photo",
            command=choose_photo,
            bg=self.colors["blue"],
            fg="white",
            font=("Arial", 9, "bold"),
            padx=10
        ).pack(side="left")

        animal_var.trace_add("write", refresh_portraits)
        result_gender_var.trace_add("write", refresh_portraits)
        portrait_var.trace_add("write", update_preview)
        source_var.trace_add("write", update_preview)
        refresh_portraits()

        status = tk.Label(
            form,
            text=(
                "Hidden cheat: while this window is open, press Tab three "
                "times quickly to choose a Manager as your Player."
            ),
            bg=self.colors["panel_dark"],
            fg=self.colors["cream"],
            wraplength=650,
            justify="center",
            padx=8,
            pady=7
        )
        status.pack(fill="x", pady=(4, 8))

        def create_player():
            original_name = original_name_var.get().strip()
            if not original_name:
                messagebox.showwarning(
                    "Name Required",
                    "Enter the Player's name before transformation.",
                    parent=window
                )
                return

            form_name = animal_var.get()
            result_gender = result_gender_var.get()
            original_gender = original_gender_var.get()
            if FORMS.get(form_name, {}).get("female_only", False):
                result_gender = "Female"
                result_gender_var.set("Female")

            if auto_new_name_var.get():
                current_name = self.random_farmhand_name(
                    form_name,
                    result_gender,
                    original_name
                )
                current_name_var.set(current_name)
            else:
                current_name = current_name_var.get().strip()
                if not current_name:
                    messagebox.showwarning(
                        "Name Required",
                        "Enter the Player's name after transformation, or enable "
                        "the option to let the game choose one.",
                        parent=window
                    )
                    return

            if source_var.get() == "upload":
                source_photo = selected_photo["path"]
                if not source_photo:
                    messagebox.showerror(
                        "Photo Required",
                        "Upload a square PNG photo or choose a built-in Human/Farmhand portrait.",
                        parent=window
                    )
                    return

                player_asset_dir = os.path.join(ASSET_DIR, "Player")
                os.makedirs(player_asset_dir, exist_ok=True)
                safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", current_name).strip("_")
                if not safe_name:
                    safe_name = "player"
                filename = (
                    f"player_{safe_name}_{int(time.time() * 1000)}.png"
                )
                destination = os.path.join(player_asset_dir, filename)

                try:
                    shutil.copyfile(source_photo, destination)
                except OSError as exc:
                    messagebox.showerror(
                        "Photo Import Failed",
                        f"Could not copy the Player photo into the game assets:\n{exc}",
                        parent=window
                    )
                    return

                portrait = f"Player/{filename}"
            else:
                portrait = portrait_paths.get(portrait_var.get())
                if not portrait:
                    messagebox.showerror(
                        "Portrait Required",
                        "Choose an available Human/Farmhand portrait or upload a custom PNG.",
                        parent=window
                    )
                    return

            production = self.get_production_for_form(
                form_name,
                result_gender
            )

            player = FarmMember(
                original_name=original_name,
                current_name=current_name,
                original_gender=original_gender,
                form_name=form_name,
                current_gender=result_gender,
                production=production,
                portrait=portrait,
                # Player identity checkboxes use the same established
                # +50 Happiness euphoria bonuses as Farmhands.
                transformation_happiness_bonus=(
                    50 if transgender_var.get() else 0
                ),
                therian_happiness_bonus=(
                    50 if desired_form_var.get() else 0
                ),
                is_trans=transgender_var.get(),
                is_therian=desired_form_var.get(),
                therian_animal=(
                    form_name if desired_form_var.get() else None
                ),
                backstory=(
                    "Player character. This slot only produces resources "
                    "through manual portrait clicks."
                )
            )

            self.player_member = player
            self.player_manager_species = None

            # Choosing a research-gated Player species unlocks its normal
            # research for free, so future Farmhands may use that species too.
            granted_player_research = None
            if form_name == "Honey Bee" and not self.honey_production_unlocked:
                self.honey_production_unlocked = True
                granted_player_research = "Honey Production"
                self.set_header_resource_visible("Honey", True)
            elif form_name == "Latex Drone" and not self.farm_drone_unlocked:
                self.farm_drone_unlocked = True
                granted_player_research = "Farm Drone"
            elif form_name == "Sheep Dog" and not self.sheep_dogs_unlocked:
                self.sheep_dogs_unlocked = True
                granted_player_research = "Sheep Dogs"
            elif form_name == "Bimbosian":
                # Player creation follows the established free-unlock rule:
                # choosing Bimbosian immediately establishes first contact
                # and unlocks the form for future Volunteer transformations.
                self.bimbosian_contact_unlocked = True
                self.bimbosian_event_discovered = True
                self.hired_managers.add("Bimbosian")
                self.manager_last_activity["Bimbosian"] = (
                    "Bimbosian contact established through the Player."
                )
                granted_player_research = "Bimbosian Contact"
                # First contact exposes Bimbosian Lactation research; Alien
                # Milk itself stays locked until that research is completed.
                self.refresh_lactation_resource_ui()
                self.refresh_cheese_unlock_ui()

            self.tf_serum -= 1
            self.first_serum_available_for_player = False

            if granted_player_research is not None:
                self.refresh_honey_bee_form_menu()
                self.refresh_existing_volunteer_pool()
                self.refresh_managers()
                self.refresh_farm_members()

            self.selected_volunteer_index = None
            if hasattr(self, "selected_volunteer_label"):
                self.selected_volunteer_label.config(
                    text="No volunteer selected."
                )
            if hasattr(self, "volunteer_buttons"):
                self.refresh_volunteer_buttons()

            self.close_player_setup()
            self.render_player_card()
            self.refresh_farm_members()
            self.update_ui()

        def player_setup_tab(event=None):
            self.player_setup_tab_count += 1

            if self.player_setup_tab_reset_job is not None:
                try:
                    window.after_cancel(
                        self.player_setup_tab_reset_job
                    )
                except Exception:
                    pass

            if self.player_setup_tab_count >= 3:
                self.player_setup_tab_count = 0
                self.player_setup_tab_reset_job = None
                window.after_idle(
                    lambda: self.open_player_manager_picker(window)
                )
            else:
                self.player_setup_tab_reset_job = window.after(
                    2000,
                    self.reset_player_setup_tab_count
                )
            return None

        window.bind(
            "<KeyRelease-Tab>",
            player_setup_tab,
            add="+"
        )
        window.protocol(
            "WM_DELETE_WINDOW",
            self.close_player_setup
        )
        window.focus_force()

    def reset_player_setup_tab_count(self):
        self.player_setup_tab_count = 0
        self.player_setup_tab_reset_job = None

    def close_player_setup(self):
        if self.player_setup_tab_reset_job is not None:
            try:
                self.root.after_cancel(
                    self.player_setup_tab_reset_job
                )
            except Exception:
                pass

        self.reset_player_setup_tab_count()

        if (
            self.player_setup_window is not None
            and self.player_setup_window.winfo_exists()
        ):
            self.player_setup_window.destroy()

        self.player_setup_window = None

    def open_player_manager_picker(self, setup_window):
        if self.player_member is not None:
            return

        picker = tk.Toplevel(setup_window)
        picker.title("Hidden Player Manager Selection")
        picker.configure(bg=self.colors["panel"])
        picker.geometry("760x900")
        picker.transient(setup_window)

        tk.Label(
            picker,
            text="Play as a Manager",
            bg=self.colors["accent"],
            fg="white",
            font=("Arial", 14, "bold"),
            pady=10
        ).pack(fill="x")

        tk.Label(
            picker,
            text=(
                "Choosing a transformed Manager places that character in the "
                "player slot and counts them as hired for free. Managers may be "
                "chosen even when their species research or event is still locked; "
                "required unlocks are granted for free. One TF Serum is consumed. "
                "Their Auto-Sell service starts OFF and can be purchased later from "
                "that Manager's menu."
            ),
            bg=self.colors["panel"],
            fg=self.colors["text"],
            wraplength=620,
            justify="center",
            pady=8
        ).pack(fill="x", padx=12)

        available = [
            species
            for species, manager in MANAGERS.items()
            if (
                not manager.get("human_only", False)
                and not manager.get("manager_only", False)
                and species not in self.hired_managers
            )
        ]

        if not available:
            tk.Label(
                picker,
                text="No transformed Managers are available.",
                bg=self.colors["panel"],
                fg=self.colors["text"],
                pady=20
            ).pack(fill="x")
            return

        # Scrollable manager selector so every Manager remains reachable
        # as more species/managers are added.
        holder = tk.Frame(
            picker,
            bg=self.colors["panel"]
        )
        holder.pack(
            fill="both",
            expand=True,
            padx=8,
            pady=(0, 8)
        )

        canvas = tk.Canvas(
            holder,
            bg=self.colors["panel"],
            highlightthickness=0
        )
        scrollbar = tk.Scrollbar(
            holder,
            orient="vertical",
            command=canvas.yview
        )
        content = tk.Frame(
            canvas,
            bg=self.colors["panel"]
        )

        content.bind(
            "<Configure>",
            lambda event: canvas.configure(
                scrollregion=canvas.bbox("all")
            )
        )

        window_id = canvas.create_window(
            (0, 0),
            window=content,
            anchor="nw"
        )

        canvas.bind(
            "<Configure>",
            lambda event: canvas.itemconfigure(
                window_id,
                width=event.width
            )
        )

        canvas.configure(
            yscrollcommand=scrollbar.set
        )
        canvas.pack(
            side="left",
            fill="both",
            expand=True
        )
        scrollbar.pack(
            side="right",
            fill="y"
        )

        # Mouse wheel only affects this picker while the pointer is over it.
        def _bind_picker_wheel(event=None):
            canvas.bind_all(
                "<MouseWheel>",
                lambda wheel_event: canvas.yview_scroll(
                    -1 if wheel_event.delta > 0 else 1,
                    "units"
                )
            )

        def _unbind_picker_wheel(event=None):
            canvas.unbind_all("<MouseWheel>")

        canvas.bind("<Enter>", _bind_picker_wheel)
        canvas.bind("<Leave>", _unbind_picker_wheel)
        content.bind("<Enter>", _bind_picker_wheel)
        content.bind("<Leave>", _unbind_picker_wheel)

        for species in available:
            manager = MANAGERS[species]
            photo = self.load_photo(
                manager["animal_portrait"],
                target_size=240
            )

            button = tk.Button(
                content,
                image=photo,
                compound="left",
                text=(
                    f"  {manager['animal_name']}\n"
                    f"  {manager['animal_gender']} {manager['form']}\n"
                    f"  Manager: {species}"
                ),
                command=lambda s=species, w=picker:
                    self.create_player_from_manager(s, w),
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                font=("Arial", 11, "bold"),
                anchor="w",
                justify="left",
                padx=6,
                pady=4
            )
            button.image = photo
            button.pack(
                fill="x",
                padx=10,
                pady=4
            )

        canvas.update_idletasks()
        canvas.configure(
            scrollregion=canvas.bbox("all")
        )
        canvas.yview_moveto(0)

    def create_player_from_manager(self, species, picker=None):
        if MANAGERS.get(species, {}).get("manager_only", False):
            return
        if self.player_member is not None:
            messagebox.showinfo(
                "Player Slot Occupied",
                "You can only create the Player character once."
            )
            return

        if self.tf_serum < 1:
            messagebox.showwarning(
                "No TF Serum",
                "You need 1 TF Serum for the Player transformation."
            )
            return

        manager = MANAGERS[species]
        if manager.get("human_only", False):
            return

        production = self.get_production_for_form(
            manager["form"],
            manager["animal_gender"]
        )

        self.player_member = FarmMember(
            original_name=manager["human_name"],
            current_name=manager["animal_name"],
            original_gender=manager["human_gender"],
            form_name=manager["form"],
            current_gender=manager["animal_gender"],
            production=production,
            portrait=manager["animal_portrait"],
            is_manager=True,
            auto_sell=manager["auto_sell"],
            transformation_happiness_bonus=(
                50
                if manager["human_gender"] != manager["animal_gender"]
                else 0
            ),
            therian_happiness_bonus=50,
            is_trans=bool(manager.get("is_trans", False)),
            is_therian=bool(manager.get("is_therian", True)),
            therian_animal=manager["form"],
            backstory=(
                f"Player character using the {species} Manager identity. "
                "Production from this slot is manual-click only."
            )
        )
        self.player_manager_species = species
        self.player_manager_autosell_unlocked = False

        # Hidden Manager Player selection follows the same free-unlock rule as
        # normal Player creation: choosing a locked species grants its research.
        granted_player_research = None
        manager_form = manager["form"]
        if manager_form == "Honey Bee" and not self.honey_production_unlocked:
            self.honey_production_unlocked = True
            granted_player_research = "Honey Production"
            self.set_header_resource_visible("Honey", True)
        elif manager_form in ("Latex Drone", "Latex Wolf") and not self.farm_drone_unlocked: # Rain player unlock test
            self.farm_drone_unlocked = True
            granted_player_research = "Farm Drone"
        elif manager_form == "Sheep Dog" and not self.sheep_dogs_unlocked:
            self.sheep_dogs_unlocked = True
            granted_player_research = "Sheep Dogs"
        elif manager_form == "Bimbosian":
            self.bimbosian_contact_unlocked = True
            self.bimbosian_event_discovered = True
            granted_player_research = "Bimbosian Contact"
            # First contact exposes Bimbosian Lactation research; Alien
            # Milk itself stays locked until that research is completed.
            self.refresh_lactation_resource_ui()
            self.refresh_cheese_unlock_ui()

        self.hired_managers.add(species)
        self.manager_last_activity[species] = "Player character."
        self.sync_player_manager_identity()
        self.tf_serum -= 1
        self.first_serum_available_for_player = False

        if granted_player_research is not None:
            self.refresh_honey_bee_form_menu()
            self.refresh_existing_volunteer_pool()
            self.refresh_managers()
            self.refresh_farm_members()

        # Player setup is a separate workflow from Volunteer recruitment.
        # Clear any stale Volunteer selection left behind from before the
        # Player picker was opened.
        self.selected_volunteer_index = None
        if hasattr(self, "selected_volunteer_label"):
            self.selected_volunteer_label.config(
                text="No volunteer selected."
            )
        if hasattr(self, "volunteer_buttons"):
            self.refresh_volunteer_buttons()

        # Immediately populate the dedicated player roster slot before
        # dismissing the picker/setup windows.
        self.render_player_card()

        if picker is not None and picker.winfo_exists():
            picker.destroy()
        self.close_player_setup()

        self.refresh_managers()
        self.render_player_card()
        self.refresh_farm_members()
        self.update_ui()

        # Tk can still report a 1px/old Manager viewport while the hidden
        # Player setup dialogs are being destroyed. Rebuild once geometry
        # settles so the Player Manager immediately shows Activate Auto-Sell.
        self.root.after_idle(self.refresh_player_manager_menu)
        self.root.after(100, self.refresh_player_manager_menu)

    def refresh_player_manager_menu(self):
        """Refresh the chosen Player Manager card after Player setup closes."""
        if not self.player_manager_species:
            return

        try:
            self.refresh_managers()
            self.root.update_idletasks()

            # Keep the chosen Manager in view after rebuilding the cards.
            manager_species = list(MANAGERS.keys())
            if self.player_manager_species in manager_species:
                self.scroll_to_manager_index(
                    manager_species.index(self.player_manager_species)
                )
        except tk.TclError:
            pass

    def harvest_player(self, label):
        if self.player_member is None:
            return

        # Exactly one second of output per click. The player is intentionally
        # excluded from game_loop, so this is the only production source.
        self.add_member_production(
            self.player_member,
            1.0
        )

        self.flash_player_click(label)
        self.update_ui()

    def flash_player_click(self, label=None):
        """Show a brief visual press on the Player portrait for any click."""
        if label is None:
            label = getattr(self, "player_portrait_label", None)

        if label is None:
            return

        try:
            if not label.winfo_exists():
                return

            label.configure(
                relief="sunken",
                bd=4
            )
            label.after(
                140,
                lambda widget=label: self.reset_player_click_visual(widget)
            )
        except tk.TclError:
            pass

    def reset_player_click_visual(self, label):
        try:
            if label.winfo_exists():
                label.configure(
                    relief="ridge",
                    bd=2
                )
        except tk.TclError:
            pass

    def get_player_production_display_text(self):
        """Display the same raw rates used by manual Player harvesting."""
        member = self.player_member
        rates = self.get_member_raw_rates(member) if member is not None else {}
        return "Production: " + (" | ".join(
            f"{resource}: +{self.format_number(rate)}/click"
            for resource, rate in rates.items() if rate > 0
        ) or "No current production")

    def refresh_player_production_display(self):
        """Refresh in place after research, gifts and production modifiers."""
        label = getattr(self, "player_production_label", None)
        if label is None or not label.winfo_exists() or self.player_member is None:
            return
        text = self.get_player_production_display_text()
        if label.cget("text") != text:
            label.config(text=text)

    def render_player_card(self):
        """Render the Player using the same compact character-card language."""
        if not hasattr(self, "player_card_host"):
            return

        for widget in self.player_card_host.winfo_children():
            widget.destroy()

        if self.player_member is None:
            tk.Label(
                self.player_card_host,
                text="No Player",
                bg=self.colors["panel_dark"],
                fg=self.colors["text"],
                font=("Arial", 9),
                pady=7
            ).pack(fill="x")
            return

        member = self.player_member
        self.sync_legacy_item_state(member)
        self.sync_player_manager_identity()

        card = tk.Frame(
            self.player_card_host,
            bg=self.colors["cream"],
            padx=4,
            pady=4,
            highlightthickness=2,
            highlightbackground=self.colors["gold"]
        )
        card.pack(fill="x", padx=4, pady=4)

        top = tk.Frame(
            card,
            bg=self.colors["cream"]
        )
        top.pack(fill="x")

        photo = self.load_photo(
            member.portrait,
            target_size=82
        )
        portrait = tk.Label(
            top,
            image=photo,
            bg=self.colors["cream"],
            cursor="hand2",
            bd=2,
            relief="ridge"
        )
        portrait.image = photo
        portrait.pack(side="left", padx=(0, 7))
        self.player_portrait_label = portrait
        portrait.bind(
            "<Button-1>",
            lambda event, label=portrait:
                self.harvest_player(label)
        )

        identity = tk.Frame(
            top,
            bg=self.colors["cream"]
        )
        identity.pack(
            side="left",
            fill="both",
            expand=True
        )

        tk.Label(
            identity,
            text=member.current_name,
            bg=self.colors["accent"],
            fg="white",
            font=("Arial", 10, "bold"),
            anchor="w",
            padx=5,
            pady=2
        ).pack(fill="x")

        tk.Label(
            identity,
            text=(
                f"{member.form_name} • {member.current_gender}\n"
                f"Original: {member.original_name} "
                f"({member.original_gender})"
            ),
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            font=("Arial", 8, "bold"),
            justify="left",
            anchor="w",
            wraplength=210,
            pady=2
        ).pack(fill="x")

        self.player_production_label = tk.Label(
            card,
            text=self.get_player_production_display_text(),
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            font=("Arial", 7, "bold"),
            justify="left",
            anchor="w",
            wraplength=390
        )
        self.player_production_label.pack(fill="x", pady=(2, 1))

        player_items = self.get_member_gifted_items(member)
        items_text = (
            ", ".join(player_items)
            if player_items
            else "None"
        )

        autoclick_interval = self.get_player_autoclick_interval()
        autoclick_text = (
            f"Auto-click: every {self.format_number(autoclick_interval)} sec"
            if autoclick_interval is not None
            else "Auto-click: Off"
        )

        tk.Label(
            card,
            text=(
                f"Happiness: {self.get_member_happiness(member)} | "
                f"{autoclick_text}\n"
                f"Gifts: {items_text}"
            ),
            bg=self.colors["accent_light"],
            fg=self.colors["dark_text"],
            font=("Arial", 7, "bold"),
            justify="left",
            anchor="w",
            wraplength=390,
            padx=4,
            pady=2
        ).pack(fill="x", pady=(1, 2))

        actions = tk.Frame(
            card,
            bg=self.colors["cream"]
        )
        actions.pack(fill="x")

        player_manager_species = self.player_manager_species
        if (
            player_manager_species
            and self.is_player_manager_species(player_manager_species)
        ):
            if self.player_manager_autosell_unlocked:
                auto_sell_text = (
                    "Auto-Sell: ACTIVE | "
                    f"{self.get_manager_sell_rate(player_manager_species)} items/sec "
                    f"(Level {self.get_manager_sell_level(player_manager_species)})"
                )
                auto_sell_bg = self.colors["green"]
                auto_sell_command = lambda: None
                auto_sell_state = "disabled"
            else:
                auto_sell_text = (
                    "Activate Auto-Sell — "
                    f"{self.test_price(self.player_manager_autosell_cost(player_manager_species))} Credits"
                )
                auto_sell_bg = self.colors["accent"]
                auto_sell_command = (
                    lambda s=player_manager_species:
                        self.unlock_player_manager_autosell(s)
                )
                auto_sell_state = "normal"

            tk.Button(
                actions,
                text=auto_sell_text,
                command=auto_sell_command,
                state=auto_sell_state,
                bg=auto_sell_bg,
                fg="white",
                font=("Arial", 8, "bold"),
                pady=3
            ).pack(
                side="left",
                fill="x",
                expand=True,
                padx=(0, 2)
            )

        tk.Button(
            actions,
            text="Give",
            command=self.choose_collar_for_player,
            bg=self.colors["blue"],
            fg="white",
            font=("Arial", 8, "bold"),
            pady=3
        ).pack(
            side="left",
            fill="x",
            expand=True,
            padx=(2, 0)
        )

    # ========================================================
    # TRANSFORM VOLUNTEER
    # ========================================================

    def transform_selected_volunteer(
        self
    ):
        if self.tf_serum < 1:

            messagebox.showwarning(
                "No Serum",
                (
                    "You need a TF Serum to transform a Farmhand."
                    + (
                        "\n\nYour starting TF Serum was used for the Player. "
                        "Purchase another TF Serum from Supply first."
                        if self.player_member is not None
                        else ""
                    )
                )
            )

            return

        if (
            self.selected_volunteer_index
            is None
        ):

            messagebox.showwarning(
                "Choose a Volunteer",
                (
                    "Select a volunteer first."
                )
            )

            return

        if not (
            0 <= self.selected_volunteer_index < len(self.volunteers)
        ):
            self.selected_volunteer_index = None
            messagebox.showwarning(
                "Choose a Volunteer",
                "That Volunteer selection is no longer valid. Please select one again."
            )
            self.refresh_volunteer_buttons()
            return

        volunteer = (
            self.volunteers[
                self.selected_volunteer_index
            ]
        )

        form = (
            self.form_variable.get()
        )

        apartment_after = self.get_apartment_occupancy_after_adding(form)
        if apartment_after > self.get_farmhand_capacity():
            specialized_hint = ""
            if form == "Latex Drone":
                specialized_hint = (
                    "\n\nBuy another Drone Warehouse to house 50 more "
                    "Latex Drones without Apartment slots."
                )
            elif form == "Honey Bee":
                specialized_hint = (
                    "\n\nBuy another Hive to house 50 more Honey Bees "
                    "without Apartment slots."
                )

            messagebox.showwarning(
                "Housing Full",
                (
                    "You do not have enough housing for this Farmhand.\n\n"
                    f"Apartment: {self.get_apartment_occupancy()}/"
                    f"{self.get_farmhand_capacity()} occupied"
                    + specialized_hint
                    + "\n\nUpgrade Apartment or specialized housing first."
                )
            )
            return

        if form == "Latex Drone" and not self.farm_drone_unlocked:
            messagebox.showwarning(
                "Farm Drone Required",
                "Unlock Farm Drone before creating Latex Drone Farmhands."
            )
            return

        if form == "Honey Bee":
            if not self.honey_production_unlocked:
                messagebox.showwarning(
                    "Honey Production Required",
                    "Unlock Honey Production before creating Honey Bee Farmhands."
                )
                return

            female_only_desired_form_eligible = (volunteer.desired_gender or volunteer.gender) == "Female"

            if not female_only_desired_form_eligible:
                messagebox.showwarning(
                    "Honey Bee Eligibility",
                    (
                        "Honey Bee is a female-only transformation.\n\n"
                        "Requires a volunteer whose desired gender is Female."
                    )
                )
                return

        gender = (
            self.get_resulting_gender(
                volunteer,
                form
            )
        )

        requested_name = (
            self.rename_variable
            .get()
            .strip()
        )

        if requested_name:
            # A typed name always wins.
            name = requested_name
        elif self.random_farmhand_name_variable.get():
            # Random naming is opt-in and uses the final species/gender pools.
            name = self.random_farmhand_name(
                form,
                gender,
                volunteer.name
            )
        else:
            # Blank + unchecked keeps the Volunteer character's original name.
            name = volunteer.name

        production = (
            self.get_production_for_form(
                form,
                gender
            )
        )

        trans_happiness_bonus = volunteer.gender_bonus(gender)

        therian_happiness_bonus = (
            50
            if (
                volunteer.is_therian
                and form == volunteer.therian_animal
            )
            else 0
        )

        confirmed = (
            messagebox.askyesno(
                "Confirm Transformation",
                (
                    f"{volunteer.name} -> "
                    f"{name}\n"
                    f"Form: {form}\n"
                    f"Gender: "
                    f"{volunteer.gender} -> "
                    f"{gender}\n"
                    + (
                        "\nGender Euphoria: +50 Happiness\n"
                        if trans_happiness_bonus
                        else "\n"
                    )
                    + (
                        "Desired Form Euphoria: +50 Happiness\n"
                        if therian_happiness_bonus
                        else ""
                    )
                    + (
                        "\nCost: 1 TF Serum.\n"
                        "Transform this volunteer?"
                    )
                )
            )
        )

        if not confirmed:

            return

        if form == "Human":
            portrait_choices = human_farmhand_portraits_for_volunteer(
                volunteer.portrait,
                gender
            )
            if not portrait_choices:
                messagebox.showerror(
                    "Transformation Error",
                    (
                        "No matching Human Farmhand portraits are available for "
                        "this Volunteer's portrait set and resulting gender.\n\n"
                        "The TF Serum was NOT consumed."
                    )
                )
                return
            portrait = random.choice(portrait_choices)
        else:
            portrait = None

        portrait_key = (
            form,
            gender
        )

        if form != "Human" and portrait_key not in ANIMAL_PORTRAITS:
            messagebox.showerror(
                "Transformation Error",
                (
                    "No portrait is configured for "
                    f"{gender} {form}.\n\n"
                    "The TF Serum was NOT consumed."
                )
            )
            return

        portrait_choices = (
            ANIMAL_PORTRAITS[portrait_key]
            if form != "Human"
            else portrait_choices
        )

        if not portrait_choices:
            messagebox.showerror(
                "Transformation Error",
                (
                    "No portrait files are available for "
                    f"{gender} {form}.\n\n"
                    "The TF Serum was NOT consumed."
                )
            )
            return

        if form != "Human":
            portrait = random.choice(
                portrait_choices
            )

        new_member = FarmMember(
            volunteer.name,
            name,
            volunteer.gender,
            form,
            gender,
            production,
            portrait,
            transformation_happiness_bonus=
                trans_happiness_bonus,
            therian_happiness_bonus=
                therian_happiness_bonus,
            is_trans=volunteer.is_trans,
            is_therian=volunteer.is_therian,
            therian_animal=volunteer.therian_animal,
            backstory=volunteer.backstory
        )

        # Only consume Serum after every transformation requirement
        # has been validated and the new resident object exists.
        self.farm_members.append(
            new_member
        )
        self.tf_serum -= 1
        self.first_serum_available_for_player = False

        # Hiring consumes only the selected Volunteer. Do not immediately
        # generate a replacement; open slots remain empty until the next day
        # begins or the player explicitly reshuffles the Volunteer pool.
        hired_index = self.selected_volunteer_index
        if 0 <= hired_index < len(self.volunteers):
            self.volunteers.pop(hired_index)
        self.selected_volunteer_index = None
        self.rename_variable.set("")
        self.male_variable.set(False)
        self.female_variable.set(False)
        self.ensure_volunteer_button_count(len(self.volunteers))
        self.refresh_volunteer_buttons()
        self.update_volunteer_pool_ui()
        self.selected_volunteer_label.config(text="No volunteer selected.")
        self.update_form_description()

        self.refresh_farm_members()

        self.update_ui()

    # ========================================================
    # MANAGERS
    # ========================================================

    def manager_credit_cost(self, species):
        costs = {
            "Cow": 250,
            "Chicken": 300,
            "Dragon": 750,
            "Sheep": 400,
            "Demon": 1500,
            "Honey Bee": 1200,
            "Bimbosian": 2500
        }
        return costs.get(species, 500)

    def is_player_manager_species(self, species):
        """Return True when this Manager identity is currently the Player."""
        if (
            self.player_manager_species is not None
            and species == self.player_manager_species
        ):
            return True

        player = self.player_member
        manager = MANAGERS.get(species, {})
        if player is None or manager.get("human_only", False):
            return False

        # Exact Manager identity matching also supports older saves where the
        # Player's is_manager/player_manager_species fields were absent.
        return bool(
            getattr(player, "form_name", None) == manager.get("form")
            and getattr(player, "current_name", None) == manager.get("animal_name")
            and (
                not manager.get("animal_portrait")
                or getattr(player, "portrait", None) == manager.get("animal_portrait")
            )
        )

    def sync_player_manager_identity(self):
        """Repair Player-Manager state from the Player character itself."""
        if self.player_member is None:
            return None

        for species, manager in MANAGERS.items():
            if manager.get("human_only", False):
                continue

            if (
                getattr(self.player_member, "form_name", None) == manager.get("form")
                and getattr(self.player_member, "current_name", None) == manager.get("animal_name")
                and (
                    not manager.get("animal_portrait")
                    or getattr(self.player_member, "portrait", None) == manager.get("animal_portrait")
                )
            ):
                self.player_manager_species = species
                self.player_member.is_manager = True
                self.hired_managers.add(species)
                if self.manager_last_activity.get(species) == "Waiting to be hired.":
                    self.manager_last_activity[species] = "Player character."
                return species

        return None

    def player_manager_autosell_cost(self, species):
        """Credit cost to activate Auto-Sell for a Manager used as Player."""
        return self.manager_credit_cost(species)

    def unlock_player_manager_autosell(self, species):
        if not self.is_player_manager_species(species):
            return

        if self.player_manager_autosell_unlocked:
            return

        cost = self.test_price(self.player_manager_autosell_cost(species))
        if self.credits < cost:
            messagebox.showwarning(
                "Not Enough Credits",
                f"Need {cost} Credits to activate this Manager's Auto-Sell."
            )
            return

        manager = MANAGERS.get(species, {})
        confirmed = messagebox.askyesno(
            "Activate Auto-Sell",
            (
                f"Activate Auto-Sell for "
                f"{manager.get('animal_name', species)} "
                f"for {cost} Credits?\n\n"
                "Once activated, this Manager will automatically sell "
                "their assigned resources."
            )
        )
        if not confirmed:
            return

        self.credits -= cost
        self.player_manager_autosell_unlocked = True
        self.manager_last_activity[species] = "Auto-Sell activated."
        self.render_player_card()
        self.refresh_managers()
        self.update_ui()

    def get_manager_sell_level(self, species):
        return self.manager_sell_levels.get(species, 1)

    def get_manager_sell_rate(self, species):
        # Auto-Sell speed scales by level:
        # Level 1 = 5 items/sec, Level 2 = 10, Level 3 = 15, etc.
        return 5 * self.get_manager_sell_level(species)

    def manager_sell_upgrade_cost(self, species):
        level = self.get_manager_sell_level(species)
        base_costs = {
            "Cow": 200,
            "Chicken": 200,
            "Dragon": 350,
            "Sheep": 250,
            "Demon": 500
        }
        base = base_costs.get(species, 250)
        return int(base * (1.75 ** (level - 1)))

    def upgrade_manager_sell_speed(self, species):
        if species not in self.hired_managers:
            tf_panels.notice(self,
                "Auto-Sell Locked",
                "Hire this Manager and activate Auto-Sell before upgrading its speed."
            )
            return

        cost = self.test_price(self.manager_sell_upgrade_cost(species))

        if self.credits < cost:
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {cost} Credits for this Auto-Sell speed upgrade."
            )
            return

        self.credits -= cost
        self.manager_sell_levels[species] = (
            self.get_manager_sell_level(species) + 1
        )

        self.refresh_managers()
        self.update_ui()

    def on_manager_canvas_configure(self, event):
        """Keep one manager card fitted to the visible Manager viewport."""
        try:
            self.manager_canvas.itemconfig(
                self.manager_window,
                width=event.width
            )
        except tk.TclError:
            return

        # Manager cards size themselves to their actual contents. The canvas
        # scrolls when a full card is taller than the available viewport,
        # preventing controls/dashboard content from being clipped away.

        try:
            self.manager_frame.update_idletasks()
            self.manager_canvas.configure(
                scrollregion=self.manager_canvas.bbox("all")
            )
            self.scroll_to_manager_index(
                getattr(self, "manager_scroll_index", 0)
            )
        except tk.TclError:
            pass

    def scroll_to_manager_index(self, index):
        """Scroll to the exact top of one Manager card."""
        cards = getattr(self, "manager_cards", [])
        if not cards:
            return

        index = max(0, min(len(cards) - 1, index))
        self.manager_scroll_index = index

        try:
            self.manager_canvas.update_idletasks()
            total_height = max(
                1,
                self.manager_frame.winfo_reqheight()
            )
            target_y = max(0, cards[index].winfo_y())
            self.manager_canvas.yview_moveto(
                min(1.0, target_y / total_height)
            )
        except tk.TclError:
            pass

    def refresh_managers(
        self
    ):
        # Keep Player-Manager identity authoritative before rendering cards.
        self.sync_player_manager_identity()

        # Preserve whichever Manager the player is currently viewing.
        # Hiring or upgrading that Manager should rebuild the card in place,
        # not jump the Manager canvas back to the first entry.
        focused_manager_index = getattr(
            self,
            "manager_scroll_index",
            0
        )

        self.manager_cards = []

        for widget in self.manager_frame.winfo_children():
            widget.destroy()

        for species, manager in MANAGERS.items():
            if species == "Sheep Dog" and not self.sheep_dogs_unlocked:
                continue
            if (
                species == "Honey Bee"
                and not self.honey_production_unlocked
            ):
                continue
            if (
                species == "Bimbosian"
                and not self.bimbosian_contact_unlocked
            ):
                continue

            is_player_manager = self.is_player_manager_species(species)
            hired = (
                species in self.hired_managers
                or is_player_manager
            )
            human_only = manager.get("human_only", False)
            single_portrait = (species == "Bimbosian")

            # A fixed-height card keeps one Manager's complete information
            # together in the viewport instead of splitting it while scrolling.
            card = tk.Frame(
                self.manager_frame,
                bg=self.colors["cream"],
                padx=5,
                pady=4,
                height=250,
                highlightthickness=2,
                highlightbackground=self.colors["gold"]
            )
            card.pack(
                fill="x",
                padx=6,
                pady=4
            )
            # Allow the card to grow to the height required by its
            # portraits, controls and dashboard. The Manager canvas handles
            # scrolling, so clipping the card is unnecessary.
            card.pack_propagate(True)
            self.manager_cards.append(card)

            portrait_row = tk.Frame(
                card,
                bg=self.colors["cream"],
                height=66
            )
            portrait_row.pack(fill="x")
            portrait_row.pack_propagate(True)

            human_photo = self.load_photo(
                manager["human_portrait"],
                target_size=131
            )
            human_label = tk.Label(
                portrait_row,
                image=human_photo,
                bg=self.colors["cream"],
                bd=2,
                relief="ridge"
            )
            human_label.image = human_photo

            if human_only:
                human_label.pack(
                    side="left",
                    padx=(2, 7),
                    pady=1
                )

                identity_text = (
                    f"{manager['human_name']} "
                    f"({manager['human_gender']})\n"
                    "Human Business Manager"
                )

                animal_label = None
            elif single_portrait:
                # Queen Xilarxia is already a Bimbosian when encountered.
                # Her Manager card therefore shows one portrait rather than
                # the normal human-to-transformed portrait pair.
                animal_photo = self.load_photo(
                    manager["animal_portrait"],
                    target_size=131
                )
                animal_label = tk.Label(
                    portrait_row,
                    image=animal_photo,
                    bg=self.colors["cream"],
                    bd=2,
                    relief="ridge"
                )
                animal_label.image = animal_photo
                animal_label.pack(
                    side="left",
                    padx=(2, 7),
                    pady=1
                )

                identity_text = (
                    f"{manager['animal_name']} "
                    f"({manager['animal_gender']} {manager['form']})"
                )
            else:
                human_label.pack(
                    side="left",
                    padx=(2, 3),
                    pady=1
                )

                tk.Label(
                    portrait_row,
                    text="→",
                    bg=self.colors["cream"],
                    fg=self.colors["dark_text"],
                    font=("Arial", 11, "bold")
                ).pack(
                    side="left",
                    padx=2
                )

                animal_photo = self.load_photo(
                    manager["animal_portrait"],
                    target_size=131
                )
                animal_label = tk.Label(
                    portrait_row,
                    image=animal_photo,
                    bg=self.colors["cream"],
                    bd=2,
                    relief="ridge"
                )
                animal_label.image = animal_photo
                animal_label.pack(
                    side="left",
                    padx=(3, 7),
                    pady=1
                )

                identity_text = (
                    f"{manager['human_name']} "
                    f"({manager['human_gender']})\n"
                    f"→ {manager['animal_name']} "
                    f"({manager['animal_gender']} {manager['form']})"
                )

            tk.Label(
                card,
                text=identity_text,
                bg=self.colors["accent"],
                fg="white",
                font=("Arial", 7, "bold"),
                justify="left",
                anchor="w",
                wraplength=280
            ).pack(
                fill="x",
                padx=2,
                pady=(3, 2)
            )

            manager_chat_label = tk.Label(
                card,
                text=(
                    f'“{self.manager_chat_comments.get(species, "")}”'
                    if self.manager_chat_comments.get(species, "")
                    else ""
                ),
                bg=(
                    self.colors["panel_dark"]
                    if self.manager_chat_comments.get(species, "")
                    else self.colors["cream"]
                ),
                fg=self.colors["text"],
                font=("Arial", 7, "italic"),
                justify="left",
                anchor="w",
                wraplength=300,
                padx=4,
                pady=2
            )
            manager_chat_label.pack(
                fill="x",
                pady=(2, 2)
            )

            auto_text = "Auto-sells: All unlocked sellable products"

            current_rate = self.get_manager_sell_rate(species)
            current_level = self.get_manager_sell_level(species)

            if (
                is_player_manager
                and not self.player_manager_autosell_unlocked
            ):
                auto_text = "Auto-Sell: OFF — purchase activation below"

            tk.Label(
                card,
                text=(
                    auto_text
                    + "\n"
                    + (
                        f"Auto-Sell speed: {current_rate} items/resource/sec "
                        f"(Level {current_level})"
                        if (
                            hired
                            and not (
                                species == self.player_manager_species
                                and not self.player_manager_autosell_unlocked
                            )
                        )
                        else (
                            "Sell speed locked until Auto-Sell is activated"
                            if is_player_manager
                            and not self.player_manager_autosell_unlocked
                            else "Starting Auto-Sell speed: 5 items/resource/sec (Level 1)"
                        )
                    )
                ),
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                font=("Arial", 6),
                anchor="w",
                justify="left",
                wraplength=292
            ).pack(
                fill="x",
                pady=(0, 1)
            )

            player_manager_autosell_locked = (
                is_player_manager
                and not self.player_manager_autosell_unlocked
            )

            if is_player_manager:
                # This Manager identity is the Player character. Show that
                # explicitly instead of presenting the normal HIRED status.
                # Auto-Sell activation remains on the Player card.
                hire_text = "PLAYER"
                manager_action = (lambda: None)
                manager_action_state = "disabled"
            elif manager.get("pretransformed", False):
                hire_text = (
                    "HIRED"
                    if hired
                    else (f"Hire — {self.test_price(QUEEN_HIRE_MAN_MILK):,} Man Milk" if species == "Bimbosian"
                          else f"Hire — {self.test_price(self.manager_credit_cost(species))} Credits")
                )
                manager_action = (
                    lambda s=species:
                        self.hire_manager(s)
                )
                manager_action_state = (
                    "disabled"
                    if hired
                    else "normal"
                )
            elif human_only:
                if hired:
                    hire_text = "UNLOCKED"
                else:
                    hire_text = (
                        "Unlock — "
                        f"{self.test_price(self.manager_credit_cost(species))} Credits"
                    )
                manager_action = (
                    lambda s=species:
                        self.hire_manager(s)
                )
                manager_action_state = (
                    "disabled"
                    if hired
                    else "normal"
                )
            else:
                hire_text = (
                    "HIRED"
                    if hired
                    else (
                        "Hire — 1 TF Serum + "
                        f"{self.test_price(self.manager_credit_cost(species))} Credits"
                    )
                )
                manager_action = (
                    lambda s=species:
                        self.hire_manager(s)
                )
                manager_action_state = (
                    "disabled"
                    if hired
                    else "normal"
                )

            manager_actions = tk.Frame(
                card,
                bg=self.colors["cream"]
            )
            manager_actions.pack(
                fill="x",
                pady=(2, 2)
            )

            tk.Button(
                manager_actions,
                text=hire_text,
                command=manager_action,
                state=manager_action_state,
                bg=(
                    self.colors["green"]
                    if hired
                    else self.colors["accent"]
                ),
                fg="white",
                font=("Arial", 7, "bold"),
                padx=4,
                pady=2
            ).pack(
                side="left",
                fill="x",
                expand=True,
                padx=(0, 2)
            )

            tk.Button(
                manager_actions,
                text=(
                    f"Auto-Sell Lv {current_level} → {current_level + 1}\n"
                    f"{current_rate} → {current_rate + 5}/sec"
                ),
                command=lambda s=species:
                    self.upgrade_manager_sell_speed(s),
                state=(
                    "normal"
                    if (
                        hired
                        and not (
                            is_player_manager
                            and not self.player_manager_autosell_unlocked
                        )
                    )
                    else "disabled"
                ),
                bg=self.colors["blue"],
                fg="white",
                font=("Arial", 7, "bold"),
                justify="center",
                padx=4,
                pady=2
            ).pack(
                side="left",
                fill="x",
                expand=True,
                padx=2
            )

            tk.Button(
                manager_actions,
                text="Chat",
                command=lambda s=species, chat_label=manager_chat_label:
                    self.chat_with_manager(s, chat_label),
                state=(
                    "normal"
                    if hired
                    else "disabled"
                ),
                bg=self.colors["accent"],
                fg="white",
                font=("Arial", 7, "bold"),
                padx=4,
                pady=2
            ).pack(
                side="left",
                fill="x",
                expand=True,
                padx=(2, 0)
            )

            manager_specs.panel(self, card, species)

            # Use the lower half of the one-manager viewport as a live,
            # data-driven performance dashboard.
            dashboard = tk.Frame(
                card,
                bg=self.colors["panel_dark"],
                padx=5,
                pady=4
            )
            dashboard.pack(
                fill="both",
                expand=True,
                pady=(2, 0)
            )

            tk.Label(
                dashboard,
                text="MANAGER DASHBOARD",
                bg=self.colors["panel_dark"],
                fg=self.colors["gold"],
                font=("Arial", 8, "bold")
            ).pack(fill="x")

            handled_resources = self.get_manager_sell_resources(species)
            breakdown_lines = [f"{len(handled_resources)} sellable products • storage reserves protected"]

            dashboard_auto_text = (
                "AUTO-SELL: OFF\nPurchase activation above."
                if (
                    is_player_manager
                    and not self.player_manager_autosell_unlocked
                )
                else "AUTO-SELL\n" + "\n".join(breakdown_lines)
            )

            tk.Label(
                dashboard,
                text=dashboard_auto_text,
                bg=self.colors["panel_dark"],
                fg=self.colors["text"],
                font=("Arial", 7),
                justify="left",
                anchor="w",
                wraplength=300
            ).pack(fill="x", pady=(3, 4))

            tk.Label(
                dashboard,
                text=(
                    "LIFETIME PERFORMANCE\n"
                    f"Items sold: "
                    f"{self.manager_lifetime_items_sold.get(species, 0)}\n"
                    f"Credits earned: "
                    f"{self.format_number(self.manager_lifetime_credits_earned.get(species, 0.0))}"
                ),
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                font=("Arial", 7, "bold"),
                justify="left",
                anchor="w",
                padx=4,
                pady=3
            ).pack(fill="x", pady=(0, 4))


            # Manager portrait layout v1: 87px, responsive card contents.
            # Manager portrait layout v2: 131px, visible portraits only.
            def fit_manager_row(event, row=portrait_row):
                side = "left" if event.width >= 320 else "top"
                if getattr(row, "_portrait_side", None) != side:
                    row._portrait_side = side
                    for child in row.pack_slaves():
                        child.pack_configure(side=side)
            portrait_row.bind("<Configure>", fit_manager_row, add="+")

            def fit_manager_actions(event, row=manager_actions):
                side = "left" if event.width >= 330 else "top"
                if getattr(row, "_action_side", None) != side:
                    row._action_side = side
                    for child in row.pack_slaves():
                        child.pack_configure(side=side, fill="x", expand=True,
                                             padx=2, pady=2)
            manager_actions.bind("<Configure>", fit_manager_actions, add="+")

            def wrap_manager_text(widget):
                # Bind each text widget to its actual allocated width.
                if isinstance(widget, (tk.Label, tk.Button)) and widget.cget("text"):
                    def fit_text(event, label=widget):
                        width = max(1, event.width - 16)
                        if str(label.cget("wraplength")) != str(width):
                            label.configure(wraplength=width)
                    widget.bind("<Configure>", fit_text, add="+")
                for child in widget.winfo_children():
                    wrap_manager_text(child)
            wrap_manager_text(card)

        # Restore the Manager that was focused before this refresh.
        if self.manager_cards:
            self.manager_scroll_index = max(
                0,
                min(
                    len(self.manager_cards) - 1,
                    focused_manager_index
                )
            )

        # Fit the newly rebuilt cards to the currently visible viewport.
        try:
            self.on_manager_canvas_configure(
                type(
                    "_ManagerResize",
                    (),
                    {
                        "width": self.manager_canvas.winfo_width(),
                        "height": self.manager_canvas.winfo_height()
                    }
                )()
            )
        except tk.TclError:
            pass

        # Queen Xilarxia is the story gate for direct Mothership recruitment.
        self.refresh_bimbosian_hire_tab_visibility()

    def get_manager_species_for_member(self, member):
        """Return the Manager species represented by a FarmMember, if any."""
        if not getattr(member, "is_manager", False):
            return None

        exact_matches = []
        form_matches = []

        for species, manager in MANAGERS.items():
            if getattr(member, "form_name", None) != manager.get("form"):
                continue

            form_matches.append(species)

            name_matches = (
                getattr(member, "current_name", None)
                == manager.get(
                    "human_name"
                    if manager.get("human_only", False)
                    else "animal_name"
                )
            )
            portrait_matches = (
                not manager.get(
                    "human_portrait"
                    if manager.get("human_only", False)
                    else "animal_portrait"
                )
                or getattr(member, "portrait", None)
                == manager.get(
                    "human_portrait"
                    if manager.get("human_only", False)
                    else "animal_portrait"
                )
            )

            if name_matches or portrait_matches:
                exact_matches.append(species)

        if exact_matches:
            return exact_matches[0]

        if len(form_matches) == 1:
            return form_matches[0]

        return None

    def get_manager_comment(self, species):
        """Render one line from the dedicated Manager dialogue pool."""
        manager = MANAGERS.get(species)
        if not manager:
            return None

        display_name = (
            manager.get("human_name", "Manager")
            if manager.get("human_only", False)
            else manager.get("animal_name", "Manager")
        )
        lines = list(MANAGER_DIALOGUE_GENERIC)
        lines.extend(MANAGER_DIALOGUE_SPECIES.get(species, []))

        # Managers participate in the same conditional production chatter as
        # other residents when their final form/gender supports it.
        manager_gender = manager.get("animal_gender")
        if (
            manager_gender
            and self.is_lactation_dialogue_enabled_for_form(species)
        ):
            if manager_gender == "Female":
                lines.extend(
                    self.render_lactation_dialogue_lines(
                        DIALOGUE_LACTATION_FEMALE.get(species, []),
                        species
                    )
                )
            elif manager_gender == "Male":
                lines.extend(
                    self.render_lactation_dialogue_lines(
                        DIALOGUE_LACTATION_MALE.get(species, []),
                        species
                    )
                )

        if self.man_milk_unlocked:
            if species == "Latex Drone":
                if manager_gender == "Male":
                    lines.extend(DIALOGUE_MAN_MILK_LATEX_DRONE_MALE_PRODUCTION)
            elif species == "Bimbosian":
                lines.extend(DIALOGUE_BIMBOSIAN_MANAGER_MAN_MILK)
            elif manager_gender in {"Male", "Female"}:
                if manager_gender == "Male":
                    lines.extend(
                        self.render_man_milk_dialogue_lines(
                            DIALOGUE_MAN_MILK_MALE_PRODUCTION_SHARED,
                            species
                        )
                    )
                    lines.extend(
                        self.render_man_milk_dialogue_lines(
                            DIALOGUE_MAN_MILK_MALE_TASTING_SHARED,
                            species
                        )
                    )
                else:
                    lines.extend(
                        self.render_man_milk_dialogue_lines(
                            DIALOGUE_MAN_MILK_FEMALE_TASTING_SHARED,
                            species
                        )
                    )

        lines = [line for line in lines if line]
        if not lines:
            return None

        option = random.choice(lines)
        comment = self.resolve_dynamic_tasting_dialogue(option)
        if not comment:
            return None
        return comment.format(name=display_name)

    def chat_with_manager(self, species, dialogue_label):
        """Use dedicated Manager dialogue and keep it under the profile row."""
        if species not in self.hired_managers:
            return

        comment = self.get_manager_comment(species)
        if not comment:
            return

        self.manager_chat_comments[species] = comment
        if dialogue_label is not None and dialogue_label.winfo_exists():
            dialogue_label.config(
                text=f'“{comment}”',
                bg=self.colors["panel_dark"]
            )

    def hire_manager(
        self,
        species
    ):
        if species in self.hired_managers:
            return

        manager = MANAGERS[species]
        credit_cost = self.test_price(self.manager_credit_cost(species))

        if (
            species == "Honey Bee"
            and not self.honey_production_unlocked
        ):
            messagebox.showinfo(
                "Manager Locked",
                "Unlock Honey Production before hiring the Honey Bee Queen."
            )
            return
        if (
            species == "Sheep Dog"
            and not self.sheep_dogs_unlocked
        ):
            messagebox.showinfo(
                "Manager Locked",
                "Research Sheep Dogs before hiring the Sheep Dog Manager."
            )
            return
        if (
            species == "Bimbosian"
            and not self.bimbosian_contact_unlocked
        ):
            messagebox.showinfo(
                "Manager Locked",
                "Queen Xilarxia has not contacted Trans-Farm yet."
            )
            return

        # Queen Xilarxia arrives already Bimbosian, so hiring her does not
        # consume TF Serum.
        if manager.get("pretransformed", False):
            payment_cost = self.test_price(QUEEN_HIRE_MAN_MILK) if species == "Bimbosian" else credit_cost
            payment_name = "Man Milk" if species == "Bimbosian" else "Credits"
            balance = self.resources.get("Man Milk", 0) if species == "Bimbosian" else self.credits
            if balance < payment_cost:
                messagebox.showwarning(
                    f"Not Enough {payment_name}",
                    f"Hiring {manager['animal_name']} requires {payment_cost:,} {payment_name}."
                )
                return

            confirmed = messagebox.askyesno(
                "Hire Queen Xilarxia",
                (
                    f"Accept Queen Xilarxia's management offer for "
                    f"{payment_cost:,} {payment_name}?\n\n"
                    "Hiring her unlocks Bimbosian transformations for Volunteers, "
                    "direct Mothership hiring under Willing Volunteers, and introduces "
                    "Alien Milk and Alien Cheese to the farm."
                )
            )
            if not confirmed:
                return

            production = self.get_production_for_form(
                manager["form"],
                manager["animal_gender"]
            )
            new_manager = FarmMember(
                original_name=manager["human_name"],
                current_name=manager["animal_name"],
                original_gender=manager["human_gender"],
                form_name=manager["form"],
                current_gender=manager["animal_gender"],
                production=production,
                portrait=manager["animal_portrait"],
                is_manager=True,
                auto_sell=manager["auto_sell"],
                transformation_happiness_bonus=0,
                therian_happiness_bonus=0,
                is_trans=False,
                is_therian=False,
                therian_animal=None,
                backstory=(
                    "Queen Xilarxia of the Bimbosian Empire joined Trans-Farm "
                    "after making contact to establish a Man Milk trade agreement."
                )
            )
            self.farm_members.append(new_manager)
            if species == "Bimbosian":
                self.resources["Man Milk"] -= payment_cost
            else:
                self.credits -= payment_cost
            self.hired_managers.add(species)
            self.manager_last_activity[species] = "Bimbosian trade established."

            # Her arrival unlocks the transformation form and makes Bimbosian
            # Lactation research available. Alien Milk remains research-gated.
            self.refresh_lactation_resource_ui()
            self.refresh_honey_bee_form_menu()
            self.refresh_cheese_unlock_ui()
            self.refresh_managers()
            self.refresh_farm_members()
            self.update_ui()

            if "Bimbosian Invaders!" not in self.unlocked_achievements:
                self.unlocked_achievements.add("Bimbosian Invaders!")
                self.achievement_alert_queue.append("Bimbosian Invaders!")
                if not self.achievement_alert_active:
                    self.show_next_achievement_alert()
            return

        # Human-only Managers, if added by mods, require Credits only.
        if manager.get("human_only", False):
            if self.credits < credit_cost:
                messagebox.showwarning(
                    "Not Enough Credits",
                    (
                        f"Unlocking {manager['human_name']} requires "
                        f"{credit_cost} Credits."
                    )
                )
                return

            confirmed = messagebox.askyesno(
                "Unlock Business Manager",
                (
                    f"Unlock {manager['human_name']} for "
                    f"{credit_cost} Credits?\n\n"
                    "He remains Human and automatically sells "
                    "all goods produced by researched Jobs."
                )
            )

            if not confirmed:
                return

            self.credits -= credit_cost
            self.hired_managers.add(species)
            self.refresh_managers()
            self.update_ui()
            return

        # Transformation Managers require both Serum and Credits.
        if self.tf_serum < 1:
            messagebox.showwarning(
                "No TF Serum",
                "Hiring this manager requires 1 TF Serum."
            )
            return

        if self.credits < credit_cost:
            messagebox.showwarning(
                "Not Enough Credits",
                (
                    f"Hiring this manager requires "
                    f"{credit_cost} Credits plus 1 TF Serum."
                )
            )
            return

        confirmed = messagebox.askyesno(
            "Hire Manager",
            (
                f"{manager['human_name']} will become "
                f"{manager['animal_name']}.\n\n"
                f"Form: {manager['animal_gender']} "
                f"{manager['form']}\n"
                "Auto-sells: All unlocked sellable products\n"
                + (
                    "Gender Euphoria: +50 Happiness\n"
                    if manager["human_gender"]
                    != manager["animal_gender"]
                    else ""
                )
                + (
                    f"Desired Form: {manager['form']}\n"
                    "Desired Form Euphoria: +50 Happiness\n"
                )
                + (
                    f"\nCost: 1 TF Serum + "
                    f"{credit_cost} Credits.\n"
                    "Hire this Manager?"
                )
            )
        )

        if not confirmed:
            return

        production = self.get_production_for_form(
            manager["form"],
            manager["animal_gender"]
        )

        new_manager = FarmMember(
            original_name=manager["human_name"],
            current_name=manager["animal_name"],
            original_gender=manager["human_gender"],
            form_name=manager["form"],
            current_gender=manager["animal_gender"],
            production=production,
            portrait=manager["animal_portrait"],
            is_manager=True,
            auto_sell=manager["auto_sell"],
            transformation_happiness_bonus=(
                50
                if manager["human_gender"]
                != manager["animal_gender"]
                else 0
            ),
            therian_happiness_bonus=50,
            is_trans=bool(manager.get("is_trans", False)),
            is_therian=bool(manager.get("is_therian", True)),
            therian_animal=manager["form"],
            backstory=(
                f"{manager['human_name']} joined Trans-Farm as a manager and "
                f"became {manager['animal_name']}, a {manager['animal_gender']} "
                f"{manager['form']}."
            )
        )

        # Consume payment only after the transformed Manager object exists.
        self.farm_members.append(new_manager)
        self.tf_serum -= 1
        self.first_serum_available_for_player = False
        self.credits -= credit_cost
        self.hired_managers.add(species)

        self.refresh_managers()
        self.refresh_farm_members()
        self.update_ui()

    # ========================================================
    # MANAGER AUTO-SELL
    # ========================================================

    def get_manager_sell_resources(self, species):
        return manager_specs.sellable(self, MILK_RESOURCES, set(SPECIES_CHEESE_BY_FORM.values()))

    def process_manager_auto_sell(self):
        """
        Auto-sell in Manager order and attribute every sale to the Manager
        who performed it. This supports the Manager dashboard while keeping
        total sell capacity equivalent to the previous combined-capacity model.
        """
        active_species = []

        for species in MANAGERS:
            if (
                species in self.hired_managers
                or species == self.player_manager_species
            ):
                active_species.append(species)

        for species in active_species:
            manager = MANAGERS.get(species, {})

            # A Manager selected as the Player does not receive free Auto-Sell.
            # Their service is activated separately from the Manager menu.
            if (
                self.is_player_manager_species(species)
                and not self.player_manager_autosell_unlocked
            ):
                self.manager_last_activity[species] = (
                    "Auto-Sell is OFF. Purchase activation in the Manager menu."
                )
                continue

            if (
                species == self.player_manager_species
                and manager.get("human_only", False)
                and species not in self.hired_managers
            ):
                continue

            rate = self.get_manager_sell_rate(species)
            sold_total = 0
            earned_total = 0.0
            activity_parts = []

            for resource in self.get_manager_sell_resources(species):
                if resource not in self.resource_prices:
                    continue

                reserve = int(self.resource_stores.get(resource, 0))
                available = max(
                    0,
                    int(self.resources.get(resource, 0)) - reserve
                )
                from nova_beyond import demand as nova_demand
                amount = min(available, nova_demand(self,resource,rate))
                if amount <= 0:
                    continue

                earned = amount * self.resource_prices[resource]
                self.resources[resource] -= amount
                self.credits += earned
                self.record_resource_sale(resource, amount)
                sold_total += amount
                earned_total += earned
                activity_parts.append(
                    f"{amount} {resource}"
                )

            if sold_total > 0:
                self.manager_lifetime_items_sold[species] = (
                    self.manager_lifetime_items_sold.get(species, 0)
                    + sold_total
                )
                self.manager_lifetime_credits_earned[species] = (
                    self.manager_lifetime_credits_earned.get(species, 0.0)
                    + earned_total
                )
                self.manager_last_activity[species] = (
                    "Sold "
                    + ", ".join(activity_parts)
                    + f" → +{self.format_number(earned_total)} Credits"
                )
            else:
                resources = self.get_manager_sell_resources(species)
                self.manager_last_activity[species] = (
                    "Waiting for stock: "
                    + ", ".join(resources)
                    if resources
                    else "No sellable resources unlocked yet."
                )

    # ========================================================
    # RESIDENT CARDS
    # ========================================================

    def refresh_farm_members(self):
        grid = getattr(self, '_tf_grid', None)
        if grid is not None:
            grid.invalidate()

    def harvest_member(
        self,
        index,
        label
    ):
        if index >= len(
            self.farm_members
        ):

            return

        member = (
            self.farm_members[
                index
            ]
        )


        # One click harvests one second of the member's production,
        # including any assigned crafting job.
        self.add_member_production(
            member,
            1.0
        )

        if label is not None:
            self.jiggle(label)

        self.update_ui()

    def chat_with_member(self, index, dialogue_label):
        """
        Generate a contextual line and keep it beneath the member portrait.

        The label lives inside the member card, so it remains visible until a
        later Chat click replaces it and naturally scrolls off-screen together
        with that Farmhand's profile.
        """
        if index >= len(self.farm_members):
            return

        member = self.farm_members[index]

        # Managers can also appear in the Farmhand window. Keep their identity
        # and dialogue routing intact there instead of treating them as ordinary
        # members of their species. This is especially important for
        # Queen Mellifera and Queen Xilarxia.
        manager_species = self.get_manager_species_for_member(member)
        if manager_species is not None:
            comment = self.get_manager_comment(manager_species)
            if comment:
                member.last_comment = comment
        else:
            comment = self.get_member_comment(member)

        if not comment:
            return

        if dialogue_label is not None and dialogue_label.winfo_exists():
            dialogue_label.config(
                text=f'“{comment}”',
                bg=self.colors["panel_dark"]
            )

    def float_dialogue_from_portrait(self, portrait_widget, text):
        """
        Show borderless dialogue above a portrait, move it upward, and fade it.

        A small Toplevel is used so the words can float over the portrait/card
        without changing the resident-card layout.
        """
        if (
            portrait_widget is None
            or not portrait_widget.winfo_exists()
        ):
            return

        bubble = tk.Toplevel(self.root)
        bubble.overrideredirect(True)

        try:
            bubble.attributes("-topmost", True)
        except tk.TclError:
            pass

        bubble_label = tk.Label(
            bubble,
            text=text,
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            font=("Arial", 10, "bold"),
            justify="center",
            wraplength=230,
            padx=10,
            pady=6,
            relief="solid",
            bd=1
        )
        bubble_label.pack()

        bubble.update_idletasks()
        portrait_widget.update_idletasks()

        start_x = (
            portrait_widget.winfo_rootx()
            + portrait_widget.winfo_width() // 2
            - bubble.winfo_reqwidth() // 2
        )
        start_y = (
            portrait_widget.winfo_rooty()
            + 18
        )

        total_steps = 36
        rise_pixels = 82

        def animate(step=0):
            if not bubble.winfo_exists():
                return

            if step >= total_steps:
                bubble.destroy()
                return

            progress = step / total_steps
            y = int(start_y - (rise_pixels * progress))

            bubble.geometry(
                f"+{int(start_x)}+{y}"
            )

            # Fade the whole floating dialogue window where supported.
            alpha = max(0.05, 1.0 - progress)
            try:
                bubble.attributes("-alpha", alpha)
            except tk.TclError:
                pass

            bubble.after(45, lambda: animate(step + 1))

        animate()

    def jiggle(
        self,
        label
    ):
        offsets = [
            -8,
            8,
            -7,
            7,
            -5,
            5,
            -3,
            3,
            0
        ]

        def step(
            position=0
        ):
            if (
                not label.winfo_exists()
                or
                position >= len(offsets)
            ):

                return

            label.place_configure(
                relx=0.5,
                rely=0.5,
                x=offsets[
                    position
                ],
                y=0,
                anchor="center"
            )

            label.after(
                28,
                lambda:
                    step(
                        position + 1
                    )
            )

        step()

    # ========================================================
    # UPGRADES
    # ========================================================

    def get_resource_multiplier(
        self,
        resource
    ):
        if resource in MILK_RESOURCES or resource == "Honey":
            specific = 2 ** self.milking_machine_level
        elif resource == "Wool":
            specific = 2 ** self.safety_shears_level
        elif resource == "Eggs":
            specific = 2 ** self.nesting_level
        elif resource == "Scales":
            specific = 2 ** self.scale_polisher_level
        else:
            specific = 1

        if resource == "Man Milk":
            specific *= self.get_reading_material_multiplier()
            specific *= self.get_man_milker_multiplier()

        return specific * (1.25 ** self.farm_output_level)

    def milking_machine_cost(
        self
    ):
        return int(
            100
            * (
                2
                ** self.milking_machine_level
            )
        )

    def safety_shears_cost(
        self
    ):
        return int(
            100
            * (
                2
                ** self.safety_shears_level
            )
        )

    def buy_milking_machine(
        self
    ):
        cost = (
            self.test_price(self.milking_machine_cost())
        )

        if self.credits < cost:

            tf_panels.notice(self,
                "Not Enough Credits",
                (
                    f"Need {cost} credits."
                )
            )

            return

        self.credits -= cost

        self.milking_machine_level += 1

        self.refresh_farm_members()

        self.update_ui()

    def buy_safety_shears(
        self
    ):
        cost = (
            self.test_price(self.safety_shears_cost())
        )

        if self.credits < cost:

            tf_panels.notice(self,
                "Not Enough Credits",
                (
                    f"Need {cost} credits."
                )
            )

            return

        self.credits -= cost

        self.safety_shears_level += 1

        self.refresh_farm_members()

        self.update_ui()

    def nesting_cost(self):
        return int(125 * (2 ** self.nesting_level))

    def scale_polisher_cost(self):
        return int(150 * (2 ** self.scale_polisher_level))

    def farm_output_cost(self):
        return int(250 * (2 ** self.farm_output_level))

    def buy_nesting(self):
        cost = self.test_price(self.nesting_cost())
        if self.credits < cost:
            tf_panels.notice(self,"Not Enough Credits", f"Need {cost} credits.")
            return
        self.credits -= cost
        self.nesting_level += 1
        self.refresh_farm_members()
        self.update_ui()

    def buy_scale_polisher(self):
        cost = self.test_price(self.scale_polisher_cost())
        if self.credits < cost:
            tf_panels.notice(self,"Not Enough Credits", f"Need {cost} credits.")
            return
        self.credits -= cost
        self.scale_polisher_level += 1
        self.refresh_farm_members()
        self.update_ui()

    def buy_farm_output(self):
        cost = self.test_price(self.farm_output_cost())
        if self.credits < cost:
            tf_panels.notice(self,"Not Enough Credits", f"Need {cost} credits.")
            return
        self.credits -= cost
        self.farm_output_level += 1
        self.refresh_farm_members()
        self.update_ui()

    def player_autoclick_cost(self):
        return int(250 * (2 ** self.player_autoclick_level))

    def get_player_autoclick_interval(self):
        if self.player_autoclick_level <= 0:
            return None

        return max(
            1.0,
            60.0 / (2 ** (self.player_autoclick_level - 1))
        )

    def buy_player_autoclick(self):
        if self.player_member is None:
            tf_panels.notice(self,
                "No Player",
                "Transform the player before buying Player Auto-Clicker upgrades."
            )
            return

        # Once the interval reaches one second, further levels would have no
        # gameplay effect, so Level 7 is the practical cap.
        if (
            self.player_autoclick_level > 0
            and self.get_player_autoclick_interval() <= 1.0
        ):
            return

        cost = self.test_price(self.player_autoclick_cost())
        if self.credits < cost:
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {cost} credits."
            )
            return

        self.credits -= cost
        self.player_autoclick_level += 1
        self.player_autoclick_elapsed = 0.0

        # The Player card contains its own Auto-click status label, so it
        # must be rebuilt when the upgrade level changes.
        self.render_player_card()
        self.update_ui()

    # ========================================================
    # HAPPINESS + ITEMS
    # ========================================================

    def get_hired_farmhand_count(self):
        """Count ordinary transformed Farmhands, excluding Player and Managers."""
        return sum(
            1
            for member in self.farm_members
            if not getattr(member, "is_manager", False)
        )

    def get_species_farmhand_count(self, form_name):
        """Count ordinary Farmhands of one final form."""
        return sum(
            1
            for member in self.farm_members
            if (
                not getattr(member, "is_manager", False)
                and member.form_name == form_name
            )
        )

    def get_drone_warehouse_capacity(self):
        return self.drone_warehouse_level * SPECIAL_STORAGE_CAPACITY

    def get_hive_capacity(self):
        return self.hive_level * SPECIAL_STORAGE_CAPACITY

    def get_special_storage_used(self, form_name):
        count = self.get_species_farmhand_count(form_name)

        if form_name == "Latex Drone":
            return min(count, self.get_drone_warehouse_capacity())

        if form_name == "Honey Bee":
            return min(count, self.get_hive_capacity())

        return 0

    def get_apartment_occupancy(self):
        """
        Return ordinary Farmhands currently consuming Apartment slots.

        Latex Drones are housed in Drone Warehouses first; Honey Bees are
        housed in Hives first. Any overflow still consumes Apartment slots.
        """
        total = self.get_hired_farmhand_count()
        stored_drones = self.get_special_storage_used("Latex Drone")
        stored_bees = self.get_special_storage_used("Honey Bee")
        return max(0, total - stored_drones - stored_bees)

    def get_apartment_occupancy_after_adding(self, form_name):
        """Predict Apartment usage after adding one ordinary Farmhand."""
        total = self.get_hired_farmhand_count() + 1

        drone_count = self.get_species_farmhand_count("Latex Drone")
        bee_count = self.get_species_farmhand_count("Honey Bee")

        if form_name == "Latex Drone":
            drone_count += 1
        elif form_name == "Honey Bee":
            bee_count += 1

        stored_drones = min(
            drone_count,
            self.get_drone_warehouse_capacity()
        )
        stored_bees = min(
            bee_count,
            self.get_hive_capacity()
        )

        return max(
            0,
            total - stored_drones - stored_bees
        )

    def get_farmhand_capacity(self):
        """Apartment capacity: one base slot plus one per Apartment level."""
        return 1 + self.comfortable_barn_level

    def _tf_build_one(self,host,i,member):
        # Farmhand portraits v1: 131px with matching card spacing.
        card = tk.Frame(
            host,
            bg=self.colors["cream"],
            padx=6,
            pady=4,
            height=340,
            highlightthickness=2,
            highlightbackground=self.colors["gold"]
        )
        card.pack_propagate(False)

        card.pack(
            fill="both", expand=True,
            padx=6,
            pady=4
        )

        # Keep the portrait and its persistent chat line in the same
        # scrolling column. Dialogue therefore stays directly under the
        # profile picture and naturally leaves the viewport with the card.
        portrait_column = tk.Frame(
            card,
            bg=self.colors["cream"],
            width=176
        )
        portrait_column.pack(
            side="left",
            fill="y",
            padx=(0, 8)
        )
        portrait_column.pack_propagate(False)

        portrait_holder = tk.Frame(
            portrait_column,
            bg=self.colors["cream"],
            width=135,
            height=135
        )

        portrait_holder.pack(
            side="top",
            pady=(0, 3)
        )

        portrait_holder.pack_propagate(
            False
        )

        photo = self.load_photo(
            member.portrait,
            target_size=131
        )

        image_label = tk.Label(
            portrait_holder,
            image=photo,
            bg=self.colors["cream"],
            cursor="hand2",
            bd=2,
            relief="ridge"
        )

        image_label.image = photo
        image_label._detail_photo = photo

        image_label.place(
            relx=0.5,
            rely=0.5,
            anchor="center"
        )

        image_label.bind(
            "<Button-1>",
            lambda event,
            idx=member,
            label=image_label:
                self.harvest_member(
                    tf_live_grid.live_index(self, idx),
                    label
                )
        )

        member_chat_label = tk.Label(
            portrait_column,
            text=(
                f'“{member.last_comment}”'
                if member.last_comment
                else ""
            ),
            bg=(
                self.colors["panel_dark"]
                if member.last_comment
                else self.colors["cream"]
            ),
            fg=self.colors["text"],
            font=("Arial", 7, "italic"),
            anchor="n",
            justify="center",
            wraplength=164,
            padx=4,
            pady=3
        )
        member_chat_label.pack(
            side="top",
            fill="x"
        )

        info = tk.Frame(
            card,
            bg=self.colors["cream"]
        )

        info.pack(
            side="left",
            fill="both",
            expand=True
        )

        display_form_name = (
            "Native Bimbosian"
            if getattr(member, "is_native_bimbosian", False)
            else member.form_name
        )
        title = (
            f"{member.current_name} — "
            f"{display_form_name} "
            f"({member.current_gender})"
        )

        if member.is_manager:

            title = (
                "★ Manager — "
                + title
            )

        tk.Label(
            info,
            text=title,
            bg=self.colors["accent"],
            fg="white",
            font=(
                "Arial",
                10,
                "bold"
            ),
            anchor="w",
            padx=5,
            pady=2
        ).pack(
            fill="x",
            pady=(0, 2)
        )

        original_detail_text = (
            "Origin: Native Bimbosian (Mothership)"
            if getattr(member, "is_native_bimbosian", False)
            else (
                f"Original: {member.original_name} "
                f"({member.original_gender})"
            )
        )

        tk.Label(
            info,
            text=original_detail_text,
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            anchor="w"
        ).pack(
            fill="x",
            pady=(0, 1)
        )

        if member.backstory and not member.is_manager:
            tk.Label(
                info,
                text="Background: " + member.backstory,
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                anchor="w",
                justify="left",
                wraplength=700,
                font=("Arial", 7, "italic")
            ).pack(fill="x", pady=(0, 1))

        parts = []

        for (
            resource,
            base
        ) in member.production.items():

            rate = (
                base
                * self.get_resource_multiplier(
                    resource
                )
                * self.get_member_happiness_multiplier(
                    member
                )
            )

            if getattr(member, "is_manager", False):
                production_text = (
                    f"+{self.format_number(rate)}/sec"
                )
            else:
                auto_interval = self.get_auto_farm_interval()
                if auto_interval is None:
                    production_text = (
                        f"+{self.format_number(rate)}/click"
                    )
                else:
                    production_text = (
                        f"+{self.format_number(rate)}/auto-harvest "
                        f"({self.format_number(auto_interval)} sec)"
                    )

            parts.append(
                f"{resource}: {production_text}"
            )

        tk.Label(
            info,
            text=(
                "Production: "
                + " | ".join(
                    parts
                )
            ),
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            anchor="w"
        ).pack(
            fill="x",
            pady=(0, 1)
        )

        if member.is_manager:
            manager_species = None

            for key, manager_data in MANAGERS.items():
                if manager_data.get("human_only", False):
                    continue

                if (
                    manager_data.get("animal_name") == member.current_name
                    and manager_data.get("form") == member.form_name
                ):
                    manager_species = key
                    break

            sell_rate_text = (
                f" | {self.get_manager_sell_rate(manager_species)} items/sec"
                if manager_species
                else ""
            )
            manager_sell_resources = (
                self.get_manager_sell_resources(manager_species)
                if manager_species
                else list(member.auto_sell)
            )

            tk.Label(
                info,
                text=(
                    "Auto-sells: All sellable products"
                    + sell_rate_text
                ),
                bg=self.colors["orange"],
                fg="white",
                font=("Arial", 7, "bold"),
                pady=1
            ).pack(
                fill="x",
                pady=(0, 1)
            )


        job_row = tk.Frame(
            info,
            bg=self.colors["cream"]
        )
        job_row.pack(fill="x", pady=(0, 1))

        tk.Label(
            job_row,
            text="Job:",
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            font=("Arial", 8, "bold")
        ).pack(side="left", padx=(0, 4))

        available_jobs = (
            ["No Job"]
            + sorted(job for job in self.researched_jobs
                     if job != "Fabricator Operator" or self.fabricator.get("unlocked", False))
        )
        current_job = (
            member.job
            if member.job in self.researched_jobs
            else "No Job"
        )
        job_variable = tk.StringVar(
            value=current_job
        )

        job_menu = tk.OptionMenu(
            job_row,
            job_variable,
            *available_jobs,
            command=lambda choice, idx=member:
                self.set_member_job_from_dropdown(
                    tf_live_grid.live_index(self, idx),
                    choice
                )
        )
        job_menu._live_variable = job_variable
        job_menu.config(
            bg=self.colors["blue"],
            fg="white",
            font=("Arial", 8, "bold"),
            highlightthickness=0
        )
        job_menu.pack(
            side="left",
            fill="x",
            expand=True
        )

        if (
            member.job == "Harvesting"
            and "Harvesting" in self.researched_jobs
        ):
            tk.Label(
                info,
                text="Job: Harvesting | Harvests ripe crops, tree fruit and syrup from installed taps",
                bg=self.colors["green"],
                fg="white",
                font=("Arial", 9, "bold"),
                pady=3
            ).pack(fill="x", pady=(0, 4))

        elif member.job == "Fabricator Operator" and member.job in self.researched_jobs:
            tk.Label(
                info,
                text="Job: Fabricator Operator | Runs queued recipes and collects finished items",
                bg=self.colors["blue"], fg="white",
                font=("Arial", 9, "bold"), pady=3,
                wraplength=300
            ).pack(fill="x", pady=(0, 4))

        elif (
            member.job in self.job_definitions
            and member.job in self.researched_jobs
        ):
            job_data = self.job_definitions[member.job]
            job_rate = self.get_member_job_output_rate(member)

            tk.Label(
                info,
                text=(
                    f"Job: {member.job} | "
                    f"50% normal output -> {job_data['product']} | "
                    f"+{self.format_number(job_rate)}/sec"
                ),
                bg=self.colors["blue"],
                fg="white",
                font=("Arial", 9, "bold"),
                pady=3
            ).pack(fill="x", pady=(0, 4))

        elif (
            member.job == "Livestreamer"
            and self.livestream_cameras_unlocked
        ):
            tk.Label(
                info,
                text=(
                    "Job: Livestreamer | "
                    f"+{LIVESTREAMER_BONUS_CREDITS_PER_MINUTE} "
                    "Credits/min camera bonus"
                ),
                bg=self.colors["green"],
                fg="white",
                font=("Arial", 9, "bold"),
                pady=3
            ).pack(fill="x", pady=(0, 4))

        happiness = self.get_member_happiness(member)
        happiness_bonus = (
            self.get_member_happiness_multiplier(member) - 1.0
        ) * 100.0

        equipped_text = (
            member.equipped_collar
            if member.equipped_collar
            else "No Collar"
        )

        if member.transformation_happiness_bonus:
            equipped_text += " | Gender Euphoria +50"

        if member.therian_happiness_bonus:
            equipped_text += " | Desired Form Euphoria +50"

        tk.Label(
            info,
            text=(
                f"Happiness: {happiness} "
                f"(+{happiness_bonus:.0f}% production) | "
                f"{equipped_text}"
            ),
            bg=self.colors["accent_light"],
            fg=self.colors["dark_text"],
            font=("Arial", 8, "bold"),
            pady=2
        ).pack(fill="x", pady=(0, 2))

        action_row = tk.Frame(
            info,
            bg=self.colors["cream"]
        )
        # Bottom-pack the action strip so Give/Chat remain visible even
        # when names, production text, gifts, or future status text grow.
        action_row.pack(
            side="bottom",
            fill="x",
            pady=(1, 0)
        )

        tk.Button(
            action_row,
            text="Give",
            command=lambda idx=member:
                self._tf_grid.detail.gifts(idx),
            bg=self.colors["blue"],
            fg="white",
            font=("Arial", 10, "bold"),
            pady=7
        ).pack(side="left", fill="x", expand=True, padx=(0, 2))

        tk.Button(
            action_row,
            text="Chat",
            command=lambda idx=member, chat_label=member_chat_label:
                self.chat_with_member(tf_live_grid.live_index(self, idx), chat_label),
            bg=self.colors["green"],
            fg="white",
            font=("Arial", 10, "bold"),
            pady=7
        ).pack(side="left", fill="x", expand=True, padx=(2, 0))


    refresh_apartment_summary = tf_live_grid.apartment_summary

    def comfortable_barn_cost(self):
        return int(
            200
            * (1.8 ** self.comfortable_barn_level)
        )

    def buy_comfortable_barn(self):
        cost = self.test_price(self.comfortable_barn_cost())

        if self.credits < cost:
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {cost} credits."
            )
            return

        self.credits -= cost
        self.comfortable_barn_level += 1

        self.refresh_farm_members()
        self.update_ui()

    def auto_farm_cost(self):
        # Cheap to start, then scales steeply as automation approaches 1/sec.
        return int(250 * (3 ** self.auto_farm_level))

    def get_auto_farm_interval(self):
        if self.auto_farm_level <= 0:
            return None

        return max(
            1.0,
            60.0 / (2 ** (self.auto_farm_level - 1))
        )

    def auto_farm_available(self):
        """Unlock with one ordinary Farmhand or any non-Player Manager."""
        if self.get_hired_farmhand_count() >= 1:
            return True

        return any(
            (
                species in self.hired_managers
                and not self.is_player_manager_species(species)
            )
            for species in MANAGERS
        )

    def buy_auto_farm(self):
        if not self.auto_farm_available():
            tf_panels.notice(self,
                "Auto Farm Locked",
                (
                    "Auto Farm unlocks after you hire one Farmhand "
                    "or a non-Player Manager."
                )
            )
            return

        current_interval = self.get_auto_farm_interval()
        if current_interval is not None and current_interval <= 1.0:
            return

        cost = self.test_price(self.auto_farm_cost())
        if self.credits < cost:
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {cost} Credits for Auto Farm."
            )
            return

        next_level = self.auto_farm_level + 1
        next_interval = max(
            1.0,
            60.0 / (2 ** (next_level - 1))
        )
        self.credits -= cost
        self.auto_farm_level = next_level
        self.auto_farm_elapsed = 0.0
        self.refresh_farm_members()
        self.update_ui()

    def member_passive_production_enabled(self, member):
        """Only Managers produce continuously; Auto Farm uses timed harvests."""
        return getattr(member, "is_manager", False)

    def species_room_cost(self, species):
        """One-time room upgrades use a shared premium housing price."""
        return 1500

    def buy_species_room(self, species):
        if species not in self.species_room_unlocks:
            return
        if self.species_room_unlocks[species]:
            return

        cost = self.test_price(self.species_room_cost(species))
        if self.credits < cost:
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {cost} Credits for the {species} Room."
            )
            return

        self.credits -= cost
        self.species_room_unlocks[species] = True

        self.render_player_card()
        self.refresh_farm_members()
        self.refresh_managers()
        self.update_ui()

    def get_item_happiness_bonus(self, member, item_name, data):
        bonus = data.get("happiness", 0)

        if item_name == "Cow Plushie" and member.form_name == "Cow":
            bonus += 5

        if (
            item_name == "Grooming Brush"
            and member.form_name in ("Sheep", "Goat")
        ):
            bonus += 10

        if (
            item_name == "Animal Treat Bag"
            and getattr(member, "is_therian", False)
            and getattr(member, "therian_animal", None) == member.form_name
        ):
            bonus += 10

        if item_name == "You are Valid Book":
            if getattr(member, "is_trans", False):
                bonus += 15
            if getattr(member, "is_therian", False):
                bonus += 15

        if (
            item_name == "Transformation Crystal"
            and (
                getattr(member, "is_trans", False)
                or getattr(member, "is_therian", False)
            )
        ):
            bonus += 10

        return bonus

    def get_lactation_happiness_bonus(self, member):
        """
        Female Farmhands gain +50 Happiness when their species production
        system is active. Honey Bees use Honey Production for this check.

        Latex Drones are excluded because their Happiness is fixed at 200.
        """
        if (
            member.form_name == "Latex Drone"
            or member.current_gender != "Female"
        ):
            return 0

        if member.form_name == "Honey Bee":
            enabled = self.honey_production_unlocked
        else:
            enabled = self.is_lactation_unlocked(member.form_name)

        return 50 if enabled else 0

    def get_bimbosian_man_milk_happiness_bonus(self, member):
        """
        Bimbosians gain Happiness from stored Man Milk.

        Resources have no fixed storage ceiling, so 100 stored Man Milk is
        treated as 100% for this affinity bonus: 1 stored unit = +1 Happiness,
        capped at +100. The bonus falls again if the stored amount is spent or
        sold.
        """
        if (
            member.form_name != "Bimbosian"
            or not self.man_milk_unlocked
        ):
            return 0

        stored_man_milk = max(
            0.0,
            float(self.resources.get("Man Milk", 0))
        )
        return min(100.0, stored_man_milk)

    def get_member_happiness(self, member):
        # Latex Drones remain permanently and exactly at 200 Happiness.
        if member.form_name == "Latex Drone":
            return 200

        happiness = (
            member.transformation_happiness_bonus
            + member.therian_happiness_bonus
            + self.get_lactation_happiness_bonus(member)
            + self.get_bimbosian_man_milk_happiness_bonus(member)
            + (
                10
                if (
                    self.man_milk_unlocked
                    and member.current_gender == "Male"
                )
                else 0
            )
        )

        self.sync_legacy_item_state(member)
        definitions = self.get_gift_item_definitions()

        for item_name in self.get_member_gifted_items(member):
            data = definitions.get(item_name)
            if data:
                happiness += self.get_item_happiness_bonus(
                    member,
                    item_name,
                    data
                )

        # A purchased species room increases the character's complete
        # Happiness total, including euphoria and equipped-item bonuses.
        if self.species_room_unlocks.get(member.form_name, False):
            happiness *= 1.5

        # Every Sheep Dog increases all Farmhands' total Happiness by 5%.
        # Bonuses stack additively and Sheep Dogs benefit from the pack as well.
        sheep_dog_count = sum(
            1 for resident in self.farm_members
            if resident.form_name == "Sheep Dog"
        )
        if (
            self.player_member is not None
            and self.player_member.form_name == "Sheep Dog"
        ):
            sheep_dog_count += 1
        happiness *= 1.0 + (0.05 * sheep_dog_count)

        # Happiness is intentionally uncapped.
        return max(0, manager_specs.happiness(self, member, happiness))

    def get_member_happiness_multiplier(self, member):
        # Every 2 Happiness = +1% production with no upper cap.
        # Examples: 100 Happiness = x1.50, 200 Happiness = x2.00.
        happiness = self.get_member_happiness(member)
        return 1.0 + (happiness / 200.0)

    def get_gift_item_definitions(self):
        """Return all giftable items keyed by their shop/inventory name."""
        definitions = {
            name: data
            for name, data in self.collar_types.items()
        }
        definitions["Personal Massager"] = self.personal_massager
        definitions.update(self.gift_items)
        return definitions

    def is_normal_farmhand(self, member):
        """True only for ordinary Farmhands, excluding Player and Managers."""
        return (
            member in self.farm_members
            and not getattr(member, "is_manager", False)
        )

    def member_can_equip_item(self, member, item_name):
        data = self.get_gift_item_definitions().get(item_name, {})
        if data.get("farmhand_only") and not self.is_normal_farmhand(member):
            return False
        required_gender = data.get("required_gender")
        if required_gender and member.current_gender != required_gender:
            return False
        return True

    def get_item_equip_restriction(self, member, item_name):
        data = self.get_gift_item_definitions().get(item_name, {})
        if data.get("farmhand_only") and not self.is_normal_farmhand(member):
            return "Farmhands only"
        required_gender = data.get("required_gender")
        if required_gender and member.current_gender != required_gender:
            return f"{required_gender} Farmhands only"
        return ""

    def get_item_slot(self, item_name):
        data = self.get_gift_item_definitions().get(item_name, {})
        return data.get("slot", item_name)

    def sync_legacy_item_state(self, member):
        """Keep older save/runtime fields compatible with the generic slots."""
        if not hasattr(member, "equipped_items"):
            member.equipped_items = {}

        if getattr(member, "equipped_collar", None):
            member.equipped_items["collar"] = member.equipped_collar

        if getattr(member, "has_personal_massager", False):
            member.equipped_items["personal_massager"] = "Personal Massager"

        member.equipped_collar = member.equipped_items.get("collar")
        member.has_personal_massager = (
            member.equipped_items.get("personal_massager")
            == "Personal Massager"
        )

    def member_has_item(self, member, item_name):
        self.sync_legacy_item_state(member)
        slot = self.get_item_slot(item_name)
        return member.equipped_items.get(slot) == item_name

    def get_member_gifted_items(self, member):
        self.sync_legacy_item_state(member)
        return list(member.equipped_items.values())

    def give_item_to_member(
        self,
        member,
        item_name,
        window=None,
        refresh_callback=None
    ):
        """Give one owned item to a character, respecting one item per slot."""
        definitions = self.get_gift_item_definitions()
        if item_name not in definitions:
            return

        if not self.member_can_equip_item(member, item_name):
            restriction = self.get_item_equip_restriction(member, item_name)
            messagebox.showwarning(
                "Cannot Equip Item",
                f"{item_name} is restricted to {restriction}."
            )
            return

        self.sync_legacy_item_state(member)
        slot = self.get_item_slot(item_name)
        current = member.equipped_items.get(slot)

        if current == item_name:
            return

        if self.item_inventory.get(item_name, 0) <= 0:
            messagebox.showwarning(
                "No Item",
                f"You do not own a spare {item_name}."
            )
            return

        # Replacing an item in the same slot returns the old one to inventory.
        if current:
            self.item_inventory[current] = (
                self.item_inventory.get(current, 0) + 1
            )

        self.item_inventory[item_name] -= 1
        member.equipped_items[slot] = item_name
        import tf_cheats
        tf_cheats.sync_equipment(member)

        self.render_player_card()
        self.refresh_farm_members()
        self.update_ui()

        if refresh_callback:
            refresh_callback()

    def remove_item_from_member(
        self,
        member,
        item_name,
        window=None,
        refresh_callback=None
    ):
        self.sync_legacy_item_state(member)
        slot = self.get_item_slot(item_name)

        if member.equipped_items.get(slot) != item_name:
            return

        self.item_inventory[item_name] = (
            self.item_inventory.get(item_name, 0) + 1
        )
        del member.equipped_items[slot]
        import tf_cheats
        tf_cheats.sync_equipment(member)

        self.render_player_card()
        self.refresh_farm_members()
        self.update_ui()

        if refresh_callback:
            refresh_callback()

    def _tf_inline_gifts(self, member, content, header):
        self.sync_legacy_item_state(member)
        window = content
        gift_rows = {}

        def refresh_gift_panel():
            if not window.winfo_exists():
                return
            self.sync_legacy_item_state(member)
            header.configure(text=(f"Give Items to {member.current_name}  "
                                   f"Happiness: {self.get_member_happiness(member)}"))
            definitions = self.get_gift_item_definitions()
            for name in list(gift_rows):
                if name not in definitions:
                    gift_rows.pop(name)[0].destroy()
            for item_name, data in definitions.items():
                if item_name not in gift_rows:
                    row = tk.Frame(content, bg=self.colors["cream"], padx=6, pady=6)
                    row.pack(fill="x", padx=6, pady=5)
                    icon_label = tk.Label(row, bg=self.colors["cream"])
                    icon_label.pack(side="left", padx=(0, 8))
                    info = tk.Frame(row, bg=self.colors["cream"])
                    info.pack(side="left", fill="both", expand=True)
                    details = tk.Label(info, bg=self.colors["cream"],
                                       fg=self.colors["dark_text"], font=("Arial", 9, "bold"),
                                       justify="left", anchor="w", wraplength=220)
                    details.pack(fill="x")
                    action = tk.Button(info, fg="white", font=("Arial", 9, "bold"), pady=4)
                    action.pack(fill="x", pady=(4, 0))
                    gift_rows[item_name] = (row, icon_label, details, action, None)
                row, icon_label, details, action, image_path = gift_rows[item_name]
                if image_path != data["image"]:
                    icon = self.load_photo(data["image"], target_size=72)
                    icon_label.configure(image=icon)
                    icon_label.image = icon
                    gift_rows[item_name] = (row, icon_label, details, action, data["image"])
                slot = self.get_item_slot(item_name)
                current = member.equipped_items.get(slot)
                owned = self.item_inventory.get(item_name, 0)
                restriction = self.get_item_equip_restriction(member, item_name)
                lines = [item_name, data.get("description", f"+{data.get('happiness', 0)} Happiness"),
                         f"Owned: {owned}"]
                if restriction:
                    lines.append(f"Unavailable: {restriction}")
                details.configure(text="  ".join(lines))
                if current == item_name:
                    action.configure(text="Return", state="normal", bg=self.colors["orange"],
                        command=lambda name=item_name: self.remove_item_from_member(
                            member, name, window, refresh_gift_panel))
                else:
                    note = f"Replaces {current}" if current else "Available slot"
                    action.configure(text=f"Give — {note}", bg=self.colors["blue"],
                        state="normal" if owned > 0 and not restriction else "disabled",
                        command=lambda name=item_name: self.give_item_to_member(
                            member, name, window, refresh_gift_panel))


        refresh_gift_panel()

    def open_give_items_window(self, member):
        """Persistent shared Give window for Player and Farmhands."""
        self.sync_legacy_item_state(member)

        window = tk.Toplevel(self.root)
        window.title(f"Give Items — {member.current_name}")
        window.configure(bg=self.colors["panel"])
        window.geometry("470x650")
        window.minsize(420, 500)

        header = tk.Label(
            window,
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 12, "bold"),
            pady=10
        )
        header.pack(fill="x", padx=12)

        tk.Label(
            window,
            text=(
                "Give as many different items as you want. "
                "One item may occupy each item slot; collars share one "
                "collar slot. Press Exit when finished."
            ),
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 9),
            wraplength=420,
            justify="center",
            pady=4
        ).pack(fill="x", padx=12)

        canvas = tk.Canvas(
            window,
            bg=self.colors["panel"],
            highlightthickness=0
        )
        scrollbar = tk.Scrollbar(
            window,
            orient="vertical",
            command=canvas.yview
        )
        content = tk.Frame(canvas, bg=self.colors["panel"])
        content_window = canvas.create_window(
            (0, 0),
            window=content,
            anchor="nw"
        )
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(8, 0),
            pady=(8, 55)
        )
        scrollbar.pack(
            side="right",
            fill="y",
            pady=(8, 55)
        )

        content.bind(
            "<Configure>",
            lambda event: canvas.configure(
                scrollregion=canvas.bbox("all")
            )
        )
        canvas.bind(
            "<Configure>",
            lambda event: canvas.itemconfigure(
                content_window,
                width=event.width
            )
        )

        gift_rows = {}

        def refresh_gift_panel():
            if not window.winfo_exists():
                return
            self.sync_legacy_item_state(member)
            header.configure(text=(f"Give Items to {member.current_name}\n"
                                   f"Happiness: {self.get_member_happiness(member)}"))
            definitions = self.get_gift_item_definitions()
            for name in list(gift_rows):
                if name not in definitions:
                    gift_rows.pop(name)[0].destroy()
            for item_name, data in definitions.items():
                if item_name not in gift_rows:
                    row = tk.Frame(content, bg=self.colors["cream"], padx=6, pady=6)
                    row.pack(fill="x", padx=6, pady=5)
                    icon_label = tk.Label(row, bg=self.colors["cream"])
                    icon_label.pack(side="left", padx=(0, 8))
                    info = tk.Frame(row, bg=self.colors["cream"])
                    info.pack(side="left", fill="both", expand=True)
                    details = tk.Label(info, bg=self.colors["cream"],
                                       fg=self.colors["dark_text"], font=("Arial", 9, "bold"),
                                       justify="left", anchor="w", wraplength=220)
                    details.pack(fill="x")
                    action = tk.Button(info, fg="white", font=("Arial", 9, "bold"), pady=4)
                    action.pack(fill="x", pady=(4, 0))
                    gift_rows[item_name] = (row, icon_label, details, action, None)
                row, icon_label, details, action, image_path = gift_rows[item_name]
                if image_path != data["image"]:
                    icon = self.load_photo(data["image"], target_size=72)
                    icon_label.configure(image=icon)
                    icon_label.image = icon
                    gift_rows[item_name] = (row, icon_label, details, action, data["image"])
                slot = self.get_item_slot(item_name)
                current = member.equipped_items.get(slot)
                owned = self.item_inventory.get(item_name, 0)
                restriction = self.get_item_equip_restriction(member, item_name)
                lines = [item_name, data.get("description", f"+{data.get('happiness', 0)} Happiness"),
                         f"Owned: {owned}"]
                if restriction:
                    lines.append(f"Unavailable: {restriction}")
                details.configure(text="\n".join(lines))
                if current == item_name:
                    action.configure(text="Return", state="normal", bg=self.colors["orange"],
                        command=lambda name=item_name: self.remove_item_from_member(
                            member, name, window, refresh_gift_panel))
                else:
                    note = f"Replaces {current}" if current else "Available slot"
                    action.configure(text=f"Give — {note}", bg=self.colors["blue"],
                        state="normal" if owned > 0 and not restriction else "disabled",
                        command=lambda name=item_name: self.give_item_to_member(
                            member, name, window, refresh_gift_panel))


        exit_bar = tk.Frame(
            window,
            bg=self.colors["panel_dark"],
            padx=10,
            pady=8
        )
        exit_bar.place(
            relx=0,
            rely=1,
            relwidth=1,
            anchor="sw"
        )

        tk.Button(
            exit_bar,
            text="Exit Gift Panel",
            command=window.destroy,
            bg=self.colors["orange"],
            fg="white",
            font=("Arial", 10, "bold"),
            pady=7
        ).pack(fill="x")

        refresh_gift_panel()

    def buy_gift_item(self, item_name):
        data = self.get_gift_item_definitions().get(item_name)
        if not data:
            return

        if data.get("requires_pretty_uniforms") and (
            not self.livestream_cameras_unlocked
            or not self.pretty_uniforms_unlocked
        ):
            messagebox.showwarning(
                "Pretty Uniform Locked",
                "Unlock Live Streaming Cameras and then the Pretty Uniform upgrade first."
            )
            return

        cost = self.test_price(data["cost"])
        if self.credits < cost:
            messagebox.showwarning(
                "Not Enough Credits",
                f"Need {cost} credits."
            )
            return

        self.credits -= cost
        self.item_inventory[item_name] = (
            self.item_inventory.get(item_name, 0) + 1
        )
        self.render_player_card()
        self.update_ui()

    def buy_personal_massager(self):
        self.buy_gift_item("Personal Massager")

    def give_personal_massager(self, member, window=None):
        self.give_item_to_member(
            member,
            "Personal Massager",
            window
        )

    def buy_collar(self, collar_name):
        self.buy_gift_item(collar_name)

    def choose_collar_for_player(self):
        if self.player_member is None:
            messagebox.showinfo(
                "No Player",
                "Transform the player before giving items."
            )
            return
        self.open_give_items_window(self.player_member)

    def equip_player_collar(self, collar_name, window=None):
        if self.player_member is None:
            return
        self.give_item_to_member(
            self.player_member,
            collar_name,
            window
        )

    def unequip_player_collar(self, window=None):
        if self.player_member is None:
            return
        self.sync_legacy_item_state(self.player_member)
        current = self.player_member.equipped_items.get("collar")
        if current:
            self.remove_item_from_member(
                self.player_member,
                current,
                window
            )

    def choose_collar_for_member(self, member_index):
        if member_index >= len(self.farm_members):
            return
        self.open_give_items_window(
            self.farm_members[member_index]
        )

    def equip_collar(self, member_index, collar_name, window=None):
        if member_index >= len(self.farm_members):
            return
        self.give_item_to_member(
            self.farm_members[member_index],
            collar_name,
            window
        )

    def unequip_collar(self, member_index, window=None):
        if member_index >= len(self.farm_members):
            return
        member = self.farm_members[member_index]
        self.sync_legacy_item_state(member)
        current = member.equipped_items.get("collar")
        if current:
            self.remove_item_from_member(
                member,
                current,
                window
            )

    def reading_material_cost(self):
        """Reading Material scales in price while remaining capped at 10."""
        return int(500 * (1.5 ** self.reading_material_level))

    def get_reading_material_multiplier(self):
        """Each level adds 10% Man Milk production, up to +100%."""
        level = max(0, min(10, self.reading_material_level))
        return 1.0 + (0.10 * level)

    def buy_reading_material(self):
        if not self.man_milk_unlocked:
            tf_panels.notice(self,
                "Man Milk Locked",
                "Unlock Man Milk Production first."
            )
            return

        if self.reading_material_level >= 10:
            return

        cost = self.test_price(self.reading_material_cost())
        if self.credits < cost:
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {cost} credits."
            )
            return

        self.credits -= cost
        self.reading_material_level += 1
        self.refresh_farm_members()
        self.update_ui()

    def man_milker_cost(self):
        """Man Milker scales in price while remaining capped at 10."""
        return int(500 * (1.5 ** self.man_milker_level))

    def get_man_milker_multiplier(self):
        """Each level adds 10% Man Milk production, up to +100%."""
        level = max(0, min(10, self.man_milker_level))
        return 1.0 + (0.10 * level)

    def buy_man_milker(self):
        if not self.man_milk_unlocked:
            tf_panels.notice(self,
                "Man Milk Locked",
                "Unlock Man Milk Production first."
            )
            return

        if self.man_milker_level >= 10:
            return

        cost = self.test_price(self.man_milker_cost())
        if self.credits < cost:
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {cost} credits."
            )
            return

        self.credits -= cost
        self.man_milker_level += 1
        self.refresh_farm_members()
        self.update_ui()

    def demons_touch_cost(self):
        return int(
            1500 * (1.6 ** self.demon_touch_level)
        )

    def buy_demons_touch(self):
        if not self.man_milk_unlocked:
            tf_panels.notice(self,
                "Man Milk Locked",
                "Unlock Man Milk Production first."
            )
            return

        cost = self.test_price(self.demons_touch_cost())

        if self.credits < cost:
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {cost} credits."
            )
            return

        self.credits -= cost
        self.demon_touch_level += 1
        self.update_ui()

    def get_man_milk_base(self):
        return 1 + manager_specs.man_milk(self) + 2 * self.demon_touch_level

    # ========================================================
    # ECONOMY UPGRADES
    # ========================================================

    def buy_pineapple_treats(self):
        """Increase Protein Shake sale value by 50% permanently."""
        if self.pineapple_treats_unlocked:
            return

        if self.credits < self.test_price(PINEAPPLE_TREATS_COST):
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {self.test_price(PINEAPPLE_TREATS_COST)} credits."
            )
            return

        self.credits -= self.test_price(PINEAPPLE_TREATS_COST)
        self.pineapple_treats_unlocked = True

        # Base price is 18, so the upgraded price becomes 27.
        self.resource_prices["Protein Shake"] = int(
            round(self.resource_prices["Protein Shake"] * 1.5)
        )
        self.update_ui()

    def buy_livestream_cameras(self):
        """Unlock passive viewer revenue based on active Farmhands."""
        if self.livestream_cameras_unlocked:
            return

        if self.credits < self.test_price(LIVESTREAM_CAMERAS_COST):
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {self.test_price(LIVESTREAM_CAMERAS_COST)} credits."
            )
            return

        self.credits -= self.test_price(LIVESTREAM_CAMERAS_COST)
        self.livestream_cameras_unlocked = True
        self.researched_jobs.add("Livestreamer")
        self.refresh_farm_members()
        self.update_ui()

    def is_lactation_unlocked(self, form):
        """Return whether a form's female lactation production is active."""
        if form == "Cow":
            return True
        if form == "Human":
            return bool(self.human_lactation_unlocked)

        unlocked = bool(self.lactation_unlocks.get(form, False))
        if not unlocked:
            return False

        # Late-game species must still have their underlying form progression.
        if form == "Bimbosian":
            return "Bimbosian" in self.hired_managers
        if form == "Latex Drone":
            return self.farm_drone_unlocked
        if form == "Sheep Dog":
            return self.sheep_dogs_unlocked
        return True

    def is_lactation_research_available(self, form):
        """Return whether progression has exposed a species lactation project."""
        if form == "Bimbosian":
            return "Bimbosian" in self.hired_managers
        if form == "Latex Drone":
            return self.farm_drone_unlocked
        if form == "Sheep Dog":
            return self.sheep_dogs_unlocked
        return form in FORMS

    def is_milk_resource_unlocked(self, milk_name):
        """
        Return whether a lactation resource can currently be produced.

        The method name is kept for compatibility with cheese logic even
        though Drone Nutritional Fluid intentionally is not named "Milk".
        """
        for form, resource in SPECIES_MILK_RESOURCES.items():
            if resource == milk_name:
                return self.is_lactation_unlocked(form)
        return False

    def sync_lactation_production(self, forms=None):
        """Rebuild production dictionaries after lactation/research changes."""
        form_filter = set(forms) if forms is not None else None
        for member in self.farm_members:
            if form_filter is None or member.form_name in form_filter:
                member.production = self.get_production_for_form(
                    member.form_name,
                    member.current_gender
                )
        if self.player_member is not None:
            if form_filter is None or self.player_member.form_name in form_filter:
                self.player_member.production = self.get_production_for_form(
                    self.player_member.form_name,
                    self.player_member.current_gender
                )

    def refresh_lactation_resource_ui(self):
        """Show only lactation resources whose research/state is unlocked."""
        for form, resource in SPECIES_MILK_RESOURCES.items():
            visible = self.is_lactation_unlocked(form)
            if resource in getattr(self, "stat_frames", {}):
                self.set_header_resource_visible(resource, visible)

            button = getattr(self, "sell_resource_buttons", {}).get(resource)
            if button is not None:
                if visible:
                    if not button.winfo_manager():
                        button.pack(fill="x", padx=12, pady=5)
                else:
                    button.pack_forget()

    def buy_species_lactation(self, form):
        """Research one non-Cow, non-Human species lactation unlock."""
        data = LACTATION_RESEARCH.get(form)
        if data is None:
            return
        if self.lactation_unlocks.get(form, False):
            return
        if not self.is_lactation_research_available(form):
            tf_panels.notice(self,
                f"{data['name']} Locked",
                f"Unlock the {form} form before researching {data['name']}."
            )
            return
        if self.credits < self.test_price(LACTATION_RESEARCH_COST):
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {self.test_price(LACTATION_RESEARCH_COST)} credits."
            )
            return

        self.credits -= self.test_price(LACTATION_RESEARCH_COST)
        self.lactation_unlocks[form] = True
        self.sync_lactation_production({form})
        self.refresh_lactation_resource_ui()
        self.refresh_cheese_unlock_ui()
        self.refresh_farm_members()
        self.refresh_managers()
        self.update_ui()

    def is_cheese_unlocked(self, cheese_name):
        """
        Cheese recipes require only Cheesemaking plus their source milk.

        Individual cheese varieties are intentionally not researched. When a
        new milk source becomes available, its matching cheese recipe becomes
        available automatically if Cheesemaking has already been researched.
        """
        recipe_name = "Cow Cheese" if cheese_name == "Cheese" else cheese_name
        recipe = SPECIES_CHEESE_RECIPES.get(recipe_name)
        if recipe is None or "Cheesemaking" not in self.researched_jobs:
            return False
        milk_name, _output_name = recipe
        return self.is_milk_resource_unlocked(milk_name)

    def refresh_cheese_unlock_ui(self):
        """Keep cheese resources hidden until their progression unlock."""
        visibility = {
            "Cheese": self.is_cheese_unlocked("Cheese"),
            "Goat Cheese": self.is_cheese_unlocked("Goat Cheese"),
            "Sheep Cheese": self.is_cheese_unlocked("Sheep Cheese"),
            "Draconic Cheese": self.is_cheese_unlocked("Draconic Cheese"),
            "Demonic Cheese": self.is_cheese_unlocked("Demonic Cheese"),
            "Human Milk Cheese": self.is_cheese_unlocked("Human Milk Cheese"),
            "Alien Cheese": self.is_cheese_unlocked("Alien Cheese"),
            "Fowl Cheese": self.is_cheese_unlocked("Fowl Cheese"),
            "Canine Cheese": self.is_cheese_unlocked("Canine Cheese"),
            "Drone Nutritional Block": self.is_cheese_unlocked("Drone Nutritional Block")
        }

        for resource, visible in visibility.items():
            if resource in self.stat_frames:
                self.set_header_resource_visible(resource, visible)

            button = self.sell_resource_buttons.get(resource)
            if button is not None:
                if visible:
                    if not button.winfo_manager():
                        button.pack(
                            fill="x",
                            padx=12,
                            pady=5
                        )
                else:
                    button.pack_forget()

    def get_available_transformation_forms(self):
        """Return forms currently unlocked for normal transformations."""
        forms = list(FORMS.keys())
        if not self.honey_production_unlocked:
            forms = [form for form in forms if form != "Honey Bee"]
        if not self.farm_drone_unlocked:
            forms = [form for form in forms if form != "Latex Drone"]
        if not self.sheep_dogs_unlocked:
            forms = [form for form in forms if form != "Sheep Dog"]
        if "Bimbosian" not in self.hired_managers:
            forms = [form for form in forms if form != "Bimbosian"]
        return forms

    def sync_human_lactation_production(self):
        """Compatibility wrapper for older callers."""
        self.sync_lactation_production({"Human"})

    def buy_human_lactation(self):
        """Unlock Human Milk production for female Human Farmhands."""
        if self.human_lactation_unlocked:
            return
        cost = self.test_price(LACTATION_RESEARCH_COST)
        if self.credits < cost:
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {cost} credits."
            )
            return

        self.credits -= cost
        self.human_lactation_unlocked = True
        self.sync_lactation_production({"Human"})
        self.refresh_lactation_resource_ui()
        self.refresh_cheese_unlock_ui()
        self.refresh_farm_members()
        self.update_ui()

    def buy_honey_production(self):
        """Unlock Honey Bee transformations and Honey production."""
        if self.honey_production_unlocked:
            return
        cost = self.test_price(2000)
        if self.credits < cost:
            tf_panels.notice(self,"Not Enough Credits", f"Need {cost} credits.")
            return
        self.credits -= cost
        self.honey_production_unlocked = True
        self.refresh_honey_bee_form_menu()
        self.refresh_existing_volunteer_pool()
        self.refresh_managers()
        self.set_header_resource_visible("Honey", True)
        self.update_ui()

    def refresh_honey_bee_form_menu(self):
        """Refresh all upgrade-gated transformation choices."""
        if not hasattr(self, "form_option_menu"):
            return
        menu = self.form_option_menu["menu"]
        menu.delete(0, "end")
        forms = self.get_available_transformation_forms()
        for form in forms:
            menu.add_command(
                label=form,
                command=tk._setit(self.form_variable, form, self.update_form_description)
            )
        if _exo.owned(self):
            menu.add_command(label="Erotiarbor…",command=lambda:_exo.volunteer(self))
        if self.form_variable.get() not in forms:
            self.form_variable.set(forms[0])
            self.update_form_description()

    def buy_farm_drone(self):
        """Unlock Latex Drone transformations and Drone desired form Volunteers."""
        if self.farm_drone_unlocked:
            return
        if self.credits < self.test_price(FARM_DRONE_COST):
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {self.test_price(FARM_DRONE_COST)} credits."
            )
            return
        self.credits -= self.test_price(FARM_DRONE_COST)
        self.farm_drone_unlocked = True
        self.refresh_honey_bee_form_menu()
        self.refresh_existing_volunteer_pool()
        self.update_ui()

    def buy_sheep_dogs(self):
        """Unlock Sheep Dog transformations and their farmwide support bonuses."""
        if self.sheep_dogs_unlocked:
            return
        cost = self.test_price(2000)
        if self.credits < cost:
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {cost} credits."
            )
            return
        self.credits -= cost
        self.sheep_dogs_unlocked = True
        self.refresh_honey_bee_form_menu()
        self.refresh_existing_volunteer_pool()
        self.refresh_farm_members()
        self.refresh_managers()
        self.update_ui()

    def buy_drone_warehouse(self):
        """Add 50 Latex Drone housing slots after Farm Drone is unlocked."""
        if not self.farm_drone_unlocked:
            tf_panels.notice(self,
                "Drone Warehouse Locked",
                "Unlock Farm Drone before buying Drone Warehouses."
            )
            return

        if self.credits < self.test_price(DRONE_WAREHOUSE_COST):
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {self.test_price(DRONE_WAREHOUSE_COST)} credits."
            )
            return

        self.credits -= self.test_price(DRONE_WAREHOUSE_COST)
        self.drone_warehouse_level += 1
        self.refresh_apartment_summary()
        self.update_ui()

    def buy_hive(self):
        """Add 50 Honey Bee housing slots after Honey Production is unlocked."""
        if not self.honey_production_unlocked:
            tf_panels.notice(self,
                "Hive Locked",
                "Unlock Honey Production before buying Hives."
            )
            return

        if self.credits < self.test_price(HIVE_COST):
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {self.test_price(HIVE_COST)} credits."
            )
            return

        self.credits -= self.test_price(HIVE_COST)
        self.hive_level += 1
        self.refresh_apartment_summary()
        self.update_ui()

    def buy_pretty_uniforms(self):
        """Unlock Pretty Uniform variants after Live Streaming Cameras."""
        if not self.livestream_cameras_unlocked:
            tf_panels.notice(self,
                "Live Streaming Cameras Required",
                "Unlock Live Streaming Cameras first."
            )
            return

        if self.pretty_uniforms_unlocked:
            return

        cost = self.test_price(2500)
        if self.credits < cost:
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {cost} credits."
            )
            return

        self.credits -= cost
        self.pretty_uniforms_unlocked = True
        self.update_ui()

    def member_has_pretty_uniform(self, member):
        self.sync_legacy_item_state(member)
        return (
            self.is_normal_farmhand(member)
            and member.current_gender == "Female"
            and member.equipped_items.get("pretty_uniform") in (
                "Pretty Uniform - Pink",
                "Pretty Uniform - Blue",
                "Pretty Uniform - Lavender"
            )
        )

    def member_has_support_gear(self, member):
        self.sync_legacy_item_state(member)
        return (
            self.is_normal_farmhand(member)
            and member.current_gender == "Male"
            and member.equipped_items.get("support_gear") in (
                "Support Gear - Green",
                "Support Gear - Purple",
                "Support Gear - Red"
            )
        )

    def get_livestream_farmhand_count(self):
        """Managers are excluded; this income is specifically per Farmhand."""
        return sum(
            1
            for member in self.farm_members
            if not member.is_manager
        )

    def get_livestreamer_count(self):
        if not self.livestream_cameras_unlocked:
            return 0

        return sum(
            1
            for member in self.farm_members
            if (
                not member.is_manager
                and member.job == "Livestreamer"
            )
        )

    def get_livestream_credit_rate_per_second(self):
        if not self.livestream_cameras_unlocked:
            return 0.0

        base_per_minute = (
            self.get_livestream_farmhand_count()
            * LIVESTREAM_CREDITS_PER_MINUTE_PER_FARMHAND
        )
        livestreamer_bonus_per_minute = 0.0
        for member in self.farm_members:
            if (
                not member.is_manager
                and member.job == "Livestreamer"
            ):
                member_bonus = LIVESTREAMER_BONUS_CREDITS_PER_MINUTE
                if (
                    self.member_has_pretty_uniform(member)
                    or self.member_has_support_gear(member)
                ):
                    member_bonus *= 1.5
                livestreamer_bonus_per_minute += member_bonus

        return (
            base_per_minute
            + livestreamer_bonus_per_minute
        ) / 60.0

    # ========================================================
    # MAN MILK UNLOCK
    # ========================================================

    def buy_man_milk_upgrade(self):
        if self.man_milk_unlocked:
            return

        cost = self.test_price(1000)
        if self.credits < cost:
            tf_panels.notice(self,
                "Not Enough Credits",
                f"Need {cost} credits."
            )
            return

        self.credits -= cost
        self.man_milk_unlocked = True

        # Only becomes sellable after the upgrade.
        self.resource_prices["Man Milk"] = 10

        self.unlock_man_milk_ui()
        self.refresh_farm_members()
        self.update_ui()

    def unlock_man_milk_ui(self):
        if not self.man_milk_unlocked:
            return

        # Reveal the previously hidden top-bar resource.
        if "Man Milk" in self.stat_frames:
            self.set_header_resource_visible("Man Milk", True)

        # Add the Sell entry only after the upgrade is purchased.
        if "Man Milk" not in self.sell_resource_buttons:
            icon = self.load_photo(
                "Items/product_man_milk.png",
                subsample=2
            )
            self.product_icons["Man Milk"] = icon
            self.product_icon_files["Man Milk"] = (
                "Items/product_man_milk.png"
            )

            button = tk.Button(
                self.sell_content,
                image=icon,
                compound="left",
                text="Sell All Man Milk",
                command=lambda: self.sell_resource("Man Milk"),
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                font=("Arial", 9, "bold"),
                padx=8,
                pady=8,
                anchor="w",
                justify="left",
                wraplength=205
            )
            button.image = icon
            # Dynamic sell entries always stay below the global Sell All controls.
            button.pack(
                fill="x",
                padx=12,
                pady=5
            )
            self.sell_resource_buttons["Man Milk"] = button

    # ========================================================
    # CHEAT MODE
    # ========================================================

    def reset_cheat_tab_count(self):
        self.cheat_tab_count = 0
        self.cheat_tab_reset_job = None

    def handle_cheat_tab(self, event=None):
        if (
            self.player_setup_window is not None
            and self.player_setup_window.winfo_exists()
        ):
            return None

        self.cheat_tab_count += 1

        if self.cheat_tab_reset_job is not None:
            try:
                self.root.after_cancel(
                    self.cheat_tab_reset_job
                )
            except Exception:
                pass

        if self.cheat_tab_count >= 3:
            self.reset_cheat_tab_count()
            self.root.after_idle(
                self.open_cheat_menu
            )
        else:
            # Three Tab releases within 2 seconds count as the secret trigger.
            self.cheat_tab_reset_job = self.root.after(
                2000,
                self.reset_cheat_tab_count
            )

        # Do not block normal Tab focus traversal.
        return None

    def open_cheat_menu(self):
        import tf_cheats
        if self.cheat_window is not None and self.cheat_window.winfo_exists():
            if tf_panels.stack(self)[-1] is self.cheat_window:self.cheat_window.focus_set()
            return
        window = self.cheat_window = tf_cheats.Menu(self)
        messagebox = window
        # Scrollable body: the cheat menu has grown taller than many displays.
        # Keep the title/instructions fixed and put the actual controls inside
        # a Canvas-backed frame with a normal vertical scrollbar.
        cheat_scroll_holder = tk.Frame(
            window,
            bg=self.colors["panel"]
        )
        cheat_scroll_holder.pack(
            fill="both",
            expand=True
        )

        cheat_scroll_canvas = tk.Canvas(
            cheat_scroll_holder,
            bg=self.colors["panel"],
            highlightthickness=0,
            borderwidth=0
        )
        cheat_scrollbar = tk.Scrollbar(
            cheat_scroll_holder,
            orient="vertical",
            command=cheat_scroll_canvas.yview
        )
        cheat_scroll_content = tk.Frame(
            cheat_scroll_canvas,
            bg=self.colors["panel"]
        )

        cheat_scroll_window = cheat_scroll_canvas.create_window(
            (0, 0),
            window=cheat_scroll_content,
            anchor="nw"
        )
        cheat_scroll_canvas.configure(
            yscrollcommand=cheat_scrollbar.set
        )

        def refresh_cheat_scroll_region(event=None):
            cheat_scroll_canvas.configure(
                scrollregion=cheat_scroll_canvas.bbox("all")
            )

        def fit_cheat_scroll_width(event):
            cheat_scroll_canvas.itemconfigure(
                cheat_scroll_window,
                width=event.width
            )

        cheat_scroll_content.bind(
            "<Configure>",
            refresh_cheat_scroll_region
        )
        cheat_scroll_canvas.bind(
            "<Configure>",
            fit_cheat_scroll_width
        )

        cheat_scroll_canvas.pack(
            side="left",
            fill="both",
            expand=True
        )
        cheat_scrollbar.pack(
            side="right",
            fill="y"
        )

        section = window.sections(cheat_scroll_content,cheat_scroll_canvas)
        cheat_scroll_content = section['Supplies']
        crop_growth.add_cheats(self, cheat_scroll_content)
        window.resource_editor(cheat_scroll_content,SPECIES_MILK_RESOURCES,SPECIES_CHEESE_RECIPES)
        add_discount_controls(self, cheat_scroll_content)
        window.visitors(section['Visitors'])
        form = tk.Frame(
            cheat_scroll_content,
            bg=self.colors["panel"]
        )
        form.pack(
            fill="x",
            padx=18,
            pady=(5, 8)
        )

        tk.Label(
            form,
            text="Credits:",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 10, "bold")
        ).grid(
            row=0,
            column=0,
            sticky="w",
            pady=5
        )

        credits_var = tk.StringVar(
            value="0"
        )
        tk.Entry(
            form,
            textvariable=credits_var,
            width=22
        ).grid(
            row=0,
            column=1,
            padx=8,
            pady=5
        )

        credits_buttons = tk.Frame(
            form,
            bg=self.colors["panel"]
        )
        credits_buttons.grid(
            row=0,
            column=2,
            sticky="w",
            padx=(2, 0),
            pady=5
        )

        def add_cheat_credits(amount):
            self.credits += float(amount)
            credits_var.set("0")
            self.update_ui()

        for amount in (100, 1000, 10000):
            tk.Button(
                credits_buttons,
                text=f"{amount:,}",
                command=lambda value=amount: add_cheat_credits(value),
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                activebackground=self.colors["accent_light"],
                relief="raised",
                padx=5,
                pady=2
            ).pack(
                side="left",
                padx=2
            )

        tk.Label(
            form,
            text="TF Serums:",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 10, "bold")
        ).grid(
            row=1,
            column=0,
            sticky="w",
            pady=5
        )

        serum_var = tk.StringVar(
            value="0"
        )
        tk.Entry(
            form,
            textvariable=serum_var,
            width=22
        ).grid(
            row=1,
            column=1,
            padx=8,
            pady=5
        )

        serum_buttons = tk.Frame(
            form,
            bg=self.colors["panel"]
        )
        serum_buttons.grid(
            row=1,
            column=2,
            sticky="w",
            padx=(2, 0),
            pady=5
        )

        def add_cheat_serum(amount):
            self.tf_serum += int(amount)
            serum_var.set("0")
            self.update_ui()

        for amount in (5, 10, 15):
            tk.Button(
                serum_buttons,
                text=str(amount),
                command=lambda value=amount: add_cheat_serum(value),
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                activebackground=self.colors["accent_light"],
                relief="raised",
                padx=7,
                pady=2
            ).pack(
                side="left",
                padx=2
            )

        def apply_values():
            try:
                credits = float(
                    credits_var.get().strip()
                )
                serums = int(
                    serum_var.get().strip()
                )
            except ValueError:
                messagebox.showerror(
                    "Invalid Cheat Values",
                    (
                        "Credits must be a number and "
                        "TF Serums must be a whole number."
                    ),
                    parent=window
                )
                return

            if credits < 0 or serums < 0:
                messagebox.showerror(
                    "Invalid Cheat Values",
                    "Cheat values cannot be negative.",
                    parent=window
                )
                return

            self.credits += credits
            self.tf_serum += serums
            credits_var.set("0")
            serum_var.set("0")
            self.update_ui()

            messagebox.showinfo(
                "Cheat Amounts Added",
                (
                    f"Added {self.format_number(credits)} Credits and "
                    f"{serums} TF Serums.\n\n"
                    f"New total: {self.format_number(self.credits)} Credits, "
                    f"{self.tf_serum} TF Serums."
                ),
                parent=window
            )

        tk.Button(
            cheat_scroll_content,
            text="Add Credits / Serums",
            command=apply_values,
            bg=self.colors["green"],
            fg="white",
            font=("Arial", 10, "bold"),
            pady=6
        ).pack(
            fill="x",
            padx=18,
            pady=(0, 8)
        )

        window.time_controls(section['Time'])
        window.security(section['Security'])
        cheat_scroll_content = section['People']
        window.farmhands(cheat_scroll_content,globals())
        volunteer_cheat_box = tk.LabelFrame(
            cheat_scroll_content,
            text=" Generate Volunteer(s) ",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 10, "bold"),
            padx=8,
            pady=7
        )
        volunteer_cheat_box.pack(
            fill="x",
            padx=18,
            pady=(0, 8)
        )

        volunteer_cheat_top = tk.Frame(
            volunteer_cheat_box,
            bg=self.colors["panel"]
        )
        volunteer_cheat_top.pack(fill="x")

        tk.Label(
            volunteer_cheat_top,
            text="Count:",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 9, "bold")
        ).pack(side="left")

        cheat_volunteer_count_var = tk.StringVar(value="1")
        tk.Entry(
            volunteer_cheat_top,
            textvariable=cheat_volunteer_count_var,
            width=5
        ).pack(side="left", padx=(5, 12))

        tk.Label(
            volunteer_cheat_top,
            text="Gender:",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 9, "bold")
        ).pack(side="left")

        cheat_volunteer_male_var = tk.BooleanVar(value=True)
        cheat_volunteer_female_var = tk.BooleanVar(value=True)

        def make_visible_cheat_checkbox(parent, label, variable, **pack_options):
            """
            Create a checkbox whose checked state stays unmistakably visible.

            Some Tk/Windows theme combinations draw the native indicator with
            almost no contrast after it is clicked. Using an indicator-less
            Checkbutton plus a persistent Unicode box keeps the state readable
            without changing the underlying BooleanVar behavior.
            """
            text_var = tk.StringVar()

            checkbox = tk.Checkbutton(
                parent,
                textvariable=text_var,
                variable=variable,
                indicatoron=False,
                onvalue=True,
                offvalue=False,
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                activebackground=self.colors["accent_light"],
                activeforeground=self.colors["dark_text"],
                selectcolor=self.colors["accent_light"],
                font=("Arial", 9, "bold"),
                padx=5,
                pady=2,
                bd=1
            )

            def sync_checkbox(*_args):
                checked = bool(variable.get())
                text_var.set(
                    f"{'☑' if checked else '☐'} {label}"
                )
                checkbox.config(
                    relief=("sunken" if checked else "raised"),
                    bg=(
                        self.colors["accent_light"]
                        if checked
                        else self.colors["cream"]
                    )
                )

            variable.trace_add("write", sync_checkbox)
            sync_checkbox()
            checkbox.pack(**pack_options)
            return checkbox

        make_visible_cheat_checkbox(
            volunteer_cheat_top,
            "Male",
            cheat_volunteer_male_var,
            side="left",
            padx=(4, 2)
        )

        make_visible_cheat_checkbox(
            volunteer_cheat_top,
            "Female",
            cheat_volunteer_female_var,
            side="left",
            padx=2
        )

        cheat_desired_gender = tk.StringVar(value="Random")
        tk.Label(volunteer_cheat_top, text="Desired gender").pack(side="left", padx=(10, 2))
        tk.OptionMenu(volunteer_cheat_top, cheat_desired_gender,
                      "Random", "Male", "Female").pack(side="left")

        volunteer_cheat_bottom = tk.Frame(
            volunteer_cheat_box,
            bg=self.colors["panel"]
        )
        volunteer_cheat_bottom.pack(fill="x", pady=(5, 0))

        cheat_volunteer_desired_var = tk.BooleanVar(value=False)
        make_visible_cheat_checkbox(
            volunteer_cheat_bottom,
            "Desired Form",
            cheat_volunteer_desired_var,
            side="left"
        )

        desired_form_choices = list(FORMS.keys())
        cheat_volunteer_desired_form_var = tk.StringVar(
            value=(
                desired_form_choices[0]
                if desired_form_choices
                else "Human"
            )
        )
        desired_form_picker = SearchableOption(
            volunteer_cheat_bottom,
            cheat_volunteer_desired_form_var,
            *desired_form_choices
        )
        desired_form_picker.config(
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            activebackground=self.colors["accent_light"],
            width=16,
            anchor="w"
        )
        desired_form_picker["menu"].config(
            bg=self.colors["cream"],
            fg=self.colors["dark_text"]
        )
        desired_form_picker.pack(side="left", padx=(5, 8))

        def generate_cheat_volunteers():
            try:
                count = int(cheat_volunteer_count_var.get().strip())
            except ValueError:
                messagebox.showerror(
                    "Invalid Volunteer Count",
                    "Volunteer count must be a whole number.",
                    parent=window
                )
                return

            if count < 1 or count > 50:
                messagebox.showerror(
                    "Invalid Volunteer Count",
                    "Generate between 1 and 50 Volunteers at a time.",
                    parent=window
                )
                return

            genders = []
            if cheat_volunteer_male_var.get():
                genders.append("Male")
            if cheat_volunteer_female_var.get():
                genders.append("Female")

            if not genders:
                messagebox.showinfo(
                    "Choose Volunteer Gender",
                    "Check Male, Female, or both before generating Volunteers.",
                    parent=window
                )
                return

            has_desired_form = cheat_volunteer_desired_var.get()
            desired_form = (
                cheat_volunteer_desired_form_var.get()
                if has_desired_form
                else None
            )

            if has_desired_form and desired_form not in FORMS:
                messagebox.showerror(
                    "Invalid Desired Form",
                    "Choose a valid Desired Form.",
                    parent=window
                )
                return

            if desired_form:
                tf_cheats.require(self,['form::'+desired_form])
            used_names = {
                volunteer.name
                for volunteer in self.volunteers
            }
            created = []

            for _ in range(count):
                for _attempt in range(200):
                    name = self.random_name()
                    if name not in used_names:
                        used_names.add(name)
                        break
                else:
                    name = f"Test Volunteer {len(self.volunteers) + len(created) + 1}"

                gender = random.choice(genders)
                portrait_choices = HUMAN_PORTRAITS.get(gender, [])
                if not portrait_choices:
                    messagebox.showerror(
                        "Volunteer Portrait Error",
                        f"No Human Volunteer portraits are configured for {gender}.",
                        parent=window
                    )
                    return

                volunteer = Volunteer(
                    name=name,
                    gender=gender,
                    portrait=random.choice(portrait_choices),
                    desired_gender=(random.choice(["Male", "Female"])
                                    if cheat_desired_gender.get() == "Random"
                                    else cheat_desired_gender.get()),
                    is_therian=has_desired_form,
                    therian_animal=desired_form
                )
                volunteer.backstory = self.generate_backstory(volunteer)
                created.append(volunteer)

            self.volunteers.extend(created)
            self.ensure_volunteer_button_count(len(self.volunteers))
            self.refresh_volunteer_buttons()
            self.update_volunteer_pool_ui()

            if hasattr(self, "volunteer_canvas"):
                self.volunteer_canvas.update_idletasks()
                self.volunteer_canvas.configure(
                    scrollregion=self.volunteer_canvas.bbox("all")
                )
                self.volunteer_canvas.yview_moveto(0)

            summary = (
                f"Generated {len(created)} Volunteer"
                f"{'' if len(created) == 1 else 's'}.\n"
                f"Gender pool: {', '.join(genders)}\n"
                f"Desired gender: {cheat_desired_gender.get()}\n"
                + (
                    f"Desired Form: {desired_form}"
                    if has_desired_form
                    else "Desired Form: No"
                )
            )
            messagebox.showinfo(
                "Volunteers Generated",
                summary,
                parent=window
            )

        tk.Button(
            volunteer_cheat_bottom,
            text="Generate Volunteer(s)",
            command=generate_cheat_volunteers,
            bg=self.colors["green"],
            fg="white",
            font=("Arial", 9, "bold"),
            padx=10,
            pady=4
        ).pack(side="right")

        cheat_scroll_content = section['Events & QA']
        qa_box = tk.LabelFrame(
            cheat_scroll_content,
            text=" QA / Bug Testing ",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 10, "bold"),
            padx=8,
            pady=7
        )
        qa_box.pack(
            fill="x",
            padx=18,
            pady=(0, 8)
        )

        tk.Label(
            qa_box,
            text=(
                "Edit Farmhands, force transformations, inspect dialogue/state, "
                "toggle research, and run regression scenarios."
            ),
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 9),
            justify="left",
            wraplength=610
        ).pack(fill="x", pady=(0, 5))

        tk.Button(
            qa_box,
            text="Open QA Toolkit",
            command=self.open_qa_toolkit,
            bg=self.colors["blue"],
            fg="white",
            font=("Arial", 10, "bold"),
            pady=6
        ).pack(fill="x")

        cheat_scroll_content = section['Supplies']
        give_box = tk.LabelFrame(
            cheat_scroll_content,
            text=" Give Products / Items ",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 10, "bold"),
            padx=8,
            pady=8
        )
        give_box.pack(
            fill="x",
            padx=18,
            pady=(0, 8)
        )

        give_button = tk.Button(
            give_box,
            text="Choose Products / Items to Give ▼",
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            activebackground=self.colors["accent_light"],
            relief="raised",
            anchor="w",
            padx=8,
            pady=5
        )
        give_button.pack(fill="x")

        give_list_holder = tk.Frame(
            give_box,
            bg=self.colors["panel"]
        )
        give_list_visible = tk.BooleanVar(value=False)
        give_canvas = tk.Canvas(
            give_list_holder,
            bg=self.colors["cream"],
            highlightthickness=1,
            highlightbackground=self.colors["accent_light"],
            height=210
        )
        give_scrollbar = tk.Scrollbar(
            give_list_holder,
            orient="vertical",
            command=give_canvas.yview
        )
        give_canvas.configure(yscrollcommand=give_scrollbar.set)
        give_list_frame = tk.Frame(
            give_canvas,
            bg=self.colors["cream"]
        )
        give_canvas_window = give_canvas.create_window(
            (0, 0),
            window=give_list_frame,
            anchor="nw"
        )

        def update_give_scroll_region(event=None):
            give_canvas.configure(
                scrollregion=give_canvas.bbox("all")
            )
            give_canvas.itemconfigure(
                give_canvas_window,
                width=give_canvas.winfo_width()
            )

        give_list_frame.bind(
            "<Configure>",
            update_give_scroll_region
        )
        give_canvas.bind(
            "<Configure>",
            update_give_scroll_region
        )

        give_vars = {}
        give_options = []

        # Everything produced/stored by the farm. Keep all milks together,
        # with Man Milk beside the normal milk testing options.
        cheat_milk_order = [
            "Cow Milk",
            "Goat Milk",
            "Sheep Milk",
            "Dragon Milk",
            "Demon Milk",
            "Human Milk",
            "Chicken Milk",
            "Dog Milk",
            "Drone Nutritional Fluid",
            "Man Milk",
            "Alien Milk"
        ]
        added_cheat_resources = set()
        for resource_name in cheat_milk_order:
            if resource_name in self.resources:
                give_options.append(
                    (f"resource::{resource_name}", f"Farm Product: {resource_name}")
                )
                added_cheat_resources.add(resource_name)

        for resource_name in self.resources:
            if resource_name in added_cheat_resources:
                continue
            give_options.append(
                (f"resource::{resource_name}", f"Farm Product: {resource_name}")
            )

        # Every gift/equipment item currently registered by the game.
        for item_name in self.item_inventory:
            give_options.append(
                (f"item::{item_name}", f"Gift / Item: {item_name}")
            )

        for key, label in give_options:
            var = tk.BooleanVar(value=False)
            give_vars[key] = var
            tk.Checkbutton(
                give_list_frame,
                text=label,
                variable=var,
                onvalue=True,
                offvalue=False,
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                activebackground=self.colors["accent_light"],
                activeforeground=self.colors["dark_text"],
                selectcolor=self.colors["cream"],
                anchor="w",
                justify="left",
                padx=7,
                pady=2
            ).pack(fill="x", anchor="w")

        def show_give_list():
            if give_list_visible.get():
                return
            # Keep the cheat window compact by showing one large checklist
            # at a time.
            try:
                hide_research_list()
            except (NameError, UnboundLocalError):
                pass
            give_list_holder.pack(fill="x", pady=(4, 0))
            give_canvas.pack(side="left", fill="both", expand=True)
            give_scrollbar.pack(side="right", fill="y")
            give_list_visible.set(True)
            give_button.config(text="Choose Products / Items to Give ▲")

        def hide_give_list():
            if not give_list_visible.get():
                return
            give_list_holder.pack_forget()
            give_list_visible.set(False)
            give_button.config(text="Choose Products / Items to Give ▼")

        def toggle_give_list():
            if give_list_visible.get():
                hide_give_list()
            else:
                show_give_list()

        give_button.config(command=toggle_give_list)

        give_controls = tk.Frame(
            give_box,
            bg=self.colors["panel"]
        )
        give_controls.pack(fill="x", pady=(7, 0))

        tk.Label(
            give_controls,
            text="Quantity each:",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 9, "bold")
        ).pack(side="left")

        give_quantity_var = tk.StringVar(value="100")
        tk.Entry(
            give_controls,
            textvariable=give_quantity_var,
            width=9
        ).pack(side="left", padx=6)

        def grant_selected_items():
            try:
                quantity = int(give_quantity_var.get().strip())
            except ValueError:
                messagebox.showerror(
                    "Invalid Quantity",
                    "Give quantity must be a whole number.",
                    parent=window
                )
                return

            if quantity <= 0:
                messagebox.showerror(
                    "Invalid Quantity",
                    "Give quantity must be greater than zero.",
                    parent=window
                )
                return

            selected = [
                key for key, var in give_vars.items()
                if var.get()
            ]
            if not selected:
                messagebox.showinfo(
                    "Nothing Selected",
                    "Choose at least one product or item first.",
                    parent=window
                )
                return

            tf_cheats.items(self,selected,SPECIES_MILK_RESOURCES,SPECIES_CHEESE_RECIPES)
            granted_resources = 0
            granted_items = 0

            for key in selected:
                category, name = key.split("::", 1)
                if category == "resource" and name in self.resources:
                    self.resources[name] += quantity
                    granted_resources += 1
                elif category == "item" and name in self.item_inventory:
                    self.item_inventory[name] += quantity
                    granted_items += 1

            self.render_player_card()
            self.refresh_farm_members()
            self.update_ui()

            for var in give_vars.values():
                var.set(False)

            messagebox.showinfo(
                "Items Granted",
                (
                    f"Added {quantity} each to "
                    f"{granted_resources} farm product"
                    f"{'' if granted_resources == 1 else 's'} and "
                    f"{granted_items} gift/item"
                    f"{'' if granted_items == 1 else 's'}."
                ),
                parent=window
            )

        tk.Button(
            give_controls,
            text="Give Selected",
            command=grant_selected_items,
            bg=self.colors["green"],
            fg="white",
            font=("Arial", 9, "bold"),
            padx=10,
            pady=4
        ).pack(side="left", padx=5)

        def select_all_give_options():
            for var in give_vars.values():
                var.set(True)

        tk.Button(
            give_controls,
            text="Select All",
            command=select_all_give_options,
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            font=("Arial", 9, "bold"),
            padx=8,
            pady=4
        ).pack(side="left", padx=5)

        cheat_scroll_content = section['Research']
        research_box = tk.LabelFrame(
            cheat_scroll_content,
            text=" Free Research ",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 10, "bold"),
            padx=8,
            pady=8
        )
        research_box.pack(
            fill="x",
            padx=18,
            pady=(0, 8)
        )

        # A Menubutton with checkbuttons acts as a compact drop-down
        # checklist. The menu stays open while items are toggled.
        research_button = tk.Button(
            research_box,
            text="Choose Research to Grant ▼",
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            activebackground=self.colors["accent_light"],
            relief="raised",
            anchor="w",
            padx=8,
            pady=5
        )
        research_button.pack(fill="x")

        # Research entries available to the testing cheat menu.
        # Keep this list independent from the visual checklist so every
        # entry is created before the panel is opened.
        research_options = [
            ("exotics", "Exotics Green House"),
            ("studio_owned", advertising_studio.STUDIO["name"]),
            ("milking_machine", "Milking Machine"),
            ("safety_shears", "Safety Shears"),
            ("nesting", "Nesting Boxes"),
            ("scale_polisher", "Scale Polisher"),
            ("farm_output", "Farm Expansion / Output"),
            ("visitor_owned", "Visitor Center"),
            ("apartment", "Apartment spaces"),
            ("auto_farm", "Auto Farm"),
            ("player_autoclick", "Player Auto-Clicker"),
            ("man_milk", "Man Milk"),
            ("reading_material", "Reading Material"),
            ("man_milker", "Man Milker"),
            ("demon_touch", "Demon's Touch"),
            ("pineapple_treats", "Pineapple Treats"),
            ("livestream_cameras", "Live Streaming Cameras + Livestreamer"),
            ("pretty_uniforms", "Pretty Uniform"),
            ("honey_production", "Honey Production"),
            ("human_lactation", "Human Lactation"),
            ("lactation::Goat", "Goat Lactation"),
            ("lactation::Sheep", "Sheep Lactation"),
            ("lactation::Dragon", "Dragon Lactation"),
            ("lactation::Demon", "Demon Lactation"),
            ("lactation::Bimbosian", "Bimbosian Lactation"),
            ("lactation::Chicken", "Chicken Lactation"),
            ("lactation::Sheep Dog", "Dog Lactation"),
            ("lactation::Latex Drone", "Latex Drone Lactation"),
            ("farm_drone", "Farm Drone"),
            ("sheep_dogs", "Sheep Dogs"),
            ("drone_warehouse", "Drone Warehouse"),
            ("hive", "Hive"),
            ("cow_room", "Cow Room"),
            ("sheep_room", "Sheep Room"),
            ("goat_room", "Goat Room"),
            ("demon_room", "Demon Room"),
            ("dragon_room", "Dragon Room"),
        ]

        # Repeatable Research gets an independent level selector in Cheat Mode.
        # Capped upgrades are clamped to their real gameplay maximum.
        repeatable_research_caps = {
            "milking_machine": None,
            "safety_shears": None,
            "nesting": None,
            "scale_polisher": None,
            "farm_output": None,
            "apartment": None,
            "auto_farm": 7,
            "player_autoclick": 7,
            "reading_material": 10,
            "man_milker": 10,
            "demon_touch": None,
            "drone_warehouse": None,
            "hive": None,
        }

        # Jobs are Research too. Pull them from the live job definitions so
        # future jobs automatically appear in the cheat list.
        for job_name in dict.fromkeys([*self.job_definitions,"Harvesting","Fabricator Operator"]):
            if job_name=="Livestreamer":continue
            research_options.append(
                (
                    f"job::{job_name}",
                    f"Job: {job_name}"
                )
            )

        research_vars = {}
        research_level_vars = {}

        # Use an inline collapsible checklist instead of a popup/Toplevel.
        # This avoids borderless-window positioning bugs and still allows
        # multiple Research items to be checked without closing the list.
        research_list_holder = tk.Frame(
            research_box,
            bg=self.colors["panel"]
        )
        research_list_visible = tk.BooleanVar(value=False)

        research_canvas = tk.Canvas(
            research_list_holder,
            bg=self.colors["cream"],
            highlightthickness=1,
            highlightbackground=self.colors["accent_light"],
            height=210
        )
        research_scrollbar = tk.Scrollbar(
            research_list_holder,
            orient="vertical",
            command=research_canvas.yview
        )
        research_canvas.configure(
            yscrollcommand=research_scrollbar.set
        )

        research_list_frame = tk.Frame(
            research_canvas,
            bg=self.colors["cream"]
        )
        research_canvas_window = research_canvas.create_window(
            (0, 0),
            window=research_list_frame,
            anchor="nw"
        )

        def update_research_scroll_region(event=None):
            research_canvas.configure(
                scrollregion=research_canvas.bbox("all")
            )
            research_canvas.itemconfigure(
                research_canvas_window,
                width=research_canvas.winfo_width()
            )

        research_list_frame.bind(
            "<Configure>",
            update_research_scroll_region
        )
        research_canvas.bind(
            "<Configure>",
            update_research_scroll_region
        )

        def show_research_list():
            if research_list_visible.get():
                return
            hide_give_list()
            research_list_holder.pack(
                fill="x",
                pady=(4, 0)
            )
            research_canvas.pack(
                side="left",
                fill="both",
                expand=True
            )
            research_scrollbar.pack(
                side="right",
                fill="y"
            )
            research_list_visible.set(True)
            research_button.config(
                text="Choose Research to Grant ▲"
            )

        def hide_research_list():
            if not research_list_visible.get():
                return
            research_list_holder.pack_forget()
            research_list_visible.set(False)
            research_button.config(
                text="Choose Research to Grant ▼"
            )

        def toggle_research_list():
            if research_list_visible.get():
                hide_research_list()
            else:
                show_research_list()

        research_button.config(
            command=toggle_research_list
        )

        for key, label in research_options:
            var = tk.BooleanVar(value=False)
            research_vars[key] = var

            research_row = tk.Frame(
                research_list_frame,
                bg=self.colors["cream"]
            )
            research_row.pack(
                fill="x",
                anchor="w"
            )

            tk.Checkbutton(
                research_row,
                text=label,
                variable=var,
                onvalue=True,
                offvalue=False,
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                activebackground=self.colors["accent_light"],
                activeforeground=self.colors["dark_text"],
                selectcolor=self.colors["cream"],
                anchor="w",
                justify="left",
                padx=7,
                pady=2
            ).pack(
                side="left",
                fill="x",
                expand=True,
                anchor="w"
            )

            if key in repeatable_research_caps:
                level_var = tk.StringVar(value="1")
                research_level_vars[key] = level_var
                tk.Label(
                    research_row,
                    text="Levels:",
                    bg=self.colors["cream"],
                    fg=self.colors["dark_text"],
                    font=("Arial", 8)
                ).pack(
                    side="left",
                    padx=(4, 2)
                )
                tk.Spinbox(
                    research_row,
                    from_=1,
                    to=999,
                    textvariable=level_var,
                    width=4,
                    justify="center"
                ).pack(
                    side="left",
                    padx=(0, 7)
                )

        def collapse_research_on_other_click(event):
            if not research_list_visible.get():
                return

            widget = event.widget

            # Keep open for the dropdown button, checklist itself,
            # its scrollbar/canvas, and any descendant checkbox.
            current = widget
            while current is not None:
                if current in (
                    research_button,
                    research_list_holder,
                    research_canvas,
                    research_scrollbar,
                    research_list_frame
                ):
                    return
                try:
                    current = current.master
                except Exception:
                    break

            hide_research_list()

        window.bind(
            "<Button-1>",
            collapse_research_on_other_click,
            add="+"
        )

        selection_label = tk.Label(
            research_box,
            text="0 selected",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 8)
        )
        selection_label.pack(
            fill="x",
            pady=(4, 0)
        )

        def update_research_selection_count(*args):
            selected_count = sum(
                1
                for var in research_vars.values()
                if var.get()
            )
            selection_label.config(
                text=f"{selected_count} selected"
            )

        for var in research_vars.values():
            var.trace_add(
                "write",
                update_research_selection_count
            )

        def grant_selected_research():
            selected = [
                key
                for key, var in research_vars.items()
                if var.get()
            ]

            if not selected:
                messagebox.showinfo(
                    "No Research Selected",
                    "Choose at least one Research item first.",
                    parent=window
                )
                return

            # Validate every repeatable level entry before changing game state,
            # so one bad field cannot leave the cheat grant half-applied.
            selected_levels = {}
            for key in selected:
                if key not in research_level_vars:
                    selected_levels[key] = 1
                    continue
                try:
                    amount = int(research_level_vars[key].get().strip())
                except ValueError:
                    messagebox.showerror(
                        "Invalid Research Levels",
                        "Repeatable Research levels must be whole numbers.",
                        parent=window
                    )
                    return
                if amount < 1:
                    messagebox.showerror(
                        "Invalid Research Levels",
                        "Repeatable Research levels must be at least 1.",
                        parent=window
                    )
                    return
                selected_levels[key] = amount

            granted = []
            granted_repeatable_levels = 0
            tf_cheats.require(self,selected)

            for key in selected:
                amount = selected_levels.get(key, 1)
                actual_added = amount

                if key == "exotics":
                    _exo.grant(self, True)
                    granted.append(key)
                    continue
                if key == "milking_machine":
                    self.milking_machine_level += amount
                elif key == "safety_shears":
                    self.safety_shears_level += amount
                elif key == "nesting":
                    self.nesting_level += amount
                elif key == "scale_polisher":
                    self.scale_polisher_level += amount
                elif key == "farm_output":
                    self.farm_output_level += amount
                elif key == "studio_owned":
                    self.studio_owned = True
                elif key == "visitor_owned":
                    self.visitor_owned = True
                    visitor_center.sync(self)
                elif key == "apartment":
                    self.comfortable_barn_level += amount
                elif key == "auto_farm":
                    old_level = self.auto_farm_level
                    self.auto_farm_level = min(
                        7,
                        self.auto_farm_level + amount
                    )
                    self.auto_farm_elapsed = 0.0
                    actual_added = self.auto_farm_level - old_level
                elif key == "player_autoclick":
                    old_level = self.player_autoclick_level
                    self.player_autoclick_level = min(
                        7,
                        self.player_autoclick_level + amount
                    )
                    self.player_autoclick_elapsed = 0.0
                    actual_added = self.player_autoclick_level - old_level
                elif key == "man_milk":
                    self.man_milk_unlocked = True
                    self.resource_prices["Man Milk"] = 10
                elif key == "reading_material":
                    old_level = self.reading_material_level
                    self.reading_material_level = min(
                        10,
                        self.reading_material_level + amount
                    )
                    actual_added = self.reading_material_level - old_level
                elif key == "man_milker":
                    old_level = self.man_milker_level
                    self.man_milker_level = min(
                        10,
                        self.man_milker_level + amount
                    )
                    actual_added = self.man_milker_level - old_level
                elif key == "demon_touch":
                    self.demon_touch_level += amount
                elif key == "pineapple_treats":
                    self.pineapple_treats_unlocked = True
                    self.resource_prices["Protein Shake"] = 27
                elif key == "livestream_cameras":
                    self.livestream_cameras_unlocked = True
                elif key == "pretty_uniforms":
                    # Grant the item Research directly; also satisfy its normal
                    # prerequisite so the resulting test state is usable.
                    self.livestream_cameras_unlocked = True
                    self.pretty_uniforms_unlocked = True
                elif key == "honey_production":
                    self.honey_production_unlocked = True
                elif key == "human_lactation":
                    self.human_lactation_unlocked = True
                elif key.startswith("lactation::"):
                    species = key.split("::", 1)[1]
                    if species in self.lactation_unlocks:
                        self.lactation_unlocks[species] = True
                    else:
                        continue
                elif key == "farm_drone":
                    self.farm_drone_unlocked = True
                elif key == "sheep_dogs":
                    self.sheep_dogs_unlocked = True
                elif key == "drone_warehouse":
                    self.farm_drone_unlocked = True
                    self.drone_warehouse_level += amount
                elif key == "hive":
                    self.honey_production_unlocked = True
                    self.hive_level += amount
                elif key == "cow_room":
                    self.species_room_unlocks["Cow"] = True
                elif key == "sheep_room":
                    self.species_room_unlocks["Sheep"] = True
                elif key == "goat_room":
                    self.species_room_unlocks["Goat"] = True
                elif key == "demon_room":
                    self.species_room_unlocks["Demon"] = True
                elif key == "dragon_room":
                    self.species_room_unlocks["Dragon"] = True
                elif key.startswith("job::"):
                    self.researched_jobs.add(
                        key.split("::", 1)[1]
                    )
                else:
                    continue

                granted.append(key)
                if key in repeatable_research_caps:
                    granted_repeatable_levels += max(0, actual_added)

            if self.man_milk_unlocked:
                self.unlock_man_milk_ui()

            self.refresh_job_unlock_ui()
            # Rebuild all UI areas whose availability can be affected by Research.
            self.sync_lactation_production()
            self.refresh_honey_bee_form_menu()
            self.refresh_lactation_resource_ui()
            self.refresh_cheese_unlock_ui()
            self.render_player_card()
            self.refresh_farm_members()
            self.refresh_managers()
            self.refresh_apartment_summary()
            self.update_ui()

            # Clear selections after granting so another click cannot
            # accidentally add repeatable levels again.
            for var in research_vars.values():
                var.set(False)
            for level_var in research_level_vars.values():
                level_var.set("1")

            detail = ""
            if granted_repeatable_levels:
                detail = (
                    f"\nRepeatable levels added: "
                    f"{granted_repeatable_levels}."
                )

            messagebox.showinfo(
                "Research Granted",
                (
                    f"Granted {len(granted)} selected Research item"
                    + ("" if len(granted) == 1 else "s")
                    + " for free."
                    + detail
                ),
                parent=window
            )

        tk.Button(
            research_box,
            text="Grant Selected Research",
            command=grant_selected_research,
            bg=self.colors["blue"],
            fg="white",
            font=("Arial", 10, "bold"),
            pady=6
        ).pack(
            fill="x",
            pady=(7, 0)
        )

        cheat_scroll_content = section['Events & QA']
        event_box = tk.LabelFrame(
            cheat_scroll_content,
            text=" Trigger Event ",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 10, "bold"),
            padx=8,
            pady=7
        )
        event_box.pack(
            fill="x",
            padx=18,
            pady=(0, 8)
        )

        cheat_event_names = [
            "A call from Beyond"
        ]
        cheat_event_names = list(cheat_event_names) + ["Intruders"]
        event_var = tk.StringVar(value=cheat_event_names[0])
        event_picker = SearchableOption(
            event_box,
            event_var,
            *cheat_event_names
        )
        event_picker.config(
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            activebackground=self.colors["accent_light"],
            width=28,
            anchor="w"
        )
        event_picker["menu"].config(
            bg=self.colors["cream"],
            fg=self.colors["dark_text"]
        )
        event_picker.pack(
            side="left",
            fill="x",
            expand=True,
            padx=(0, 7)
        )

        def trigger_cheat_event():
            event_name = event_var.get()
            if event_name == "Intruders":
                security_integration.event(self, force=True, replay=True)
                self.update_ui()
                return

            if event_name == "A call from Beyond":
                # Grant every current prerequisite for the event, then satisfy
                # its immediate trigger condition so testers do not need to wait.
                self.man_milk_unlocked = True
                self.resource_prices["Man Milk"] = 10
                self.resources["Man Milk"] = max(
                    self.resources.get("Man Milk", 0),
                    1001
                )
                if self.man_milk_production_start_day is None:
                    self.man_milk_production_start_day = self.current_day

                self.unlock_man_milk_ui()
                self.bimbosian_contact_unlocked = True
                self.bimbosian_event_discovered = True
                self.refresh_farm_members()
                self.refresh_managers()
                self.update_ui()

                # Cheat triggering is repeatable, even after discovery.
                self.show_bimbosian_contact_event()
                return

            messagebox.showwarning(
                "Unknown Event",
                f"No cheat setup is registered for {event_name}.",
                parent=window
            )

        tk.Button(
            event_box,
            text="Grant Requirements + Trigger",
            command=trigger_cheat_event,
            bg=self.colors["blue"],
            fg="white",
            font=("Arial", 9, "bold"),
            padx=8,
            pady=4
        ).pack(side="left")

        cheat_scroll_content = section['Events & QA']
        achievement_box = tk.LabelFrame(
            cheat_scroll_content,
            text=" Give Achievements ",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Arial", 10, "bold"),
            padx=8,
            pady=7
        )
        achievement_box.pack(
            fill="x",
            padx=18,
            pady=(0, 8)
        )

        achievement_button = tk.Button(
            achievement_box,
            text="Choose Achievements to Grant ▼",
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            activebackground=self.colors["accent_light"],
            relief="raised",
            anchor="w",
            padx=8,
            pady=5
        )
        achievement_button.pack(fill="x")

        achievement_list_holder = tk.Frame(
            achievement_box,
            bg=self.colors["panel"]
        )
        achievement_list_visible = tk.BooleanVar(value=False)
        achievement_canvas = tk.Canvas(
            achievement_list_holder,
            bg=self.colors["cream"],
            highlightthickness=1,
            highlightbackground=self.colors["accent_light"],
            height=180
        )
        achievement_scrollbar = tk.Scrollbar(
            achievement_list_holder,
            orient="vertical",
            command=achievement_canvas.yview
        )
        achievement_canvas.configure(
            yscrollcommand=achievement_scrollbar.set
        )
        achievement_list_frame = tk.Frame(
            achievement_canvas,
            bg=self.colors["cream"]
        )
        achievement_canvas_window = achievement_canvas.create_window(
            (0, 0),
            window=achievement_list_frame,
            anchor="nw"
        )

        def update_achievement_scroll_region(event=None):
            achievement_canvas.configure(
                scrollregion=achievement_canvas.bbox("all")
            )
            achievement_canvas.itemconfigure(
                achievement_canvas_window,
                width=achievement_canvas.winfo_width()
            )

        achievement_list_frame.bind(
            "<Configure>",
            update_achievement_scroll_region
        )
        achievement_canvas.bind(
            "<Configure>",
            update_achievement_scroll_region
        )

        achievement_vars = {}
        for achievement_name in self.get_achievement_definitions():
            var = tk.BooleanVar(value=False)
            achievement_vars[achievement_name] = var
            already = achievement_name in self.unlocked_achievements
            tk.Checkbutton(
                achievement_list_frame,
                text=(
                    f"{achievement_name}"
                    + ("  (already unlocked)" if already else "")
                ),
                variable=var,
                onvalue=True,
                offvalue=False,
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                activebackground=self.colors["accent_light"],
                activeforeground=self.colors["dark_text"],
                selectcolor=self.colors["cream"],
                anchor="w",
                justify="left",
                padx=7,
                pady=2
            ).pack(fill="x", anchor="w")

        def show_achievement_list():
            if achievement_list_visible.get():
                return
            achievement_list_holder.pack(fill="x", pady=(4, 0))
            achievement_canvas.pack(
                side="left",
                fill="both",
                expand=True
            )
            achievement_scrollbar.pack(
                side="right",
                fill="y"
            )
            achievement_list_visible.set(True)
            achievement_button.config(
                text="Choose Achievements to Grant ▲"
            )

        def hide_achievement_list():
            if not achievement_list_visible.get():
                return
            achievement_list_holder.pack_forget()
            achievement_list_visible.set(False)
            achievement_button.config(
                text="Choose Achievements to Grant ▼"
            )

        def toggle_achievement_list():
            if achievement_list_visible.get():
                hide_achievement_list()
            else:
                show_achievement_list()

        achievement_button.config(command=toggle_achievement_list)

        def grant_selected_achievements():
            selected = [
                name
                for name, var in achievement_vars.items()
                if var.get()
            ]
            if not selected:
                messagebox.showinfo(
                    "No Achievements Selected",
                    "Choose at least one achievement first.",
                    parent=window
                )
                return

            granted = []
            already_unlocked = []
            for achievement_name in selected:
                if achievement_name in self.unlocked_achievements:
                    already_unlocked.append(achievement_name)
                    continue
                self.unlocked_achievements.add(achievement_name)
                self.achievement_alert_queue.append(achievement_name)
                granted.append(achievement_name)

            for var in achievement_vars.values():
                var.set(False)

            if (
                self.achievement_alert_queue
                and not self.achievement_alert_active
            ):
                self.show_next_achievement_alert()

            messagebox.showinfo(
                "Achievements Granted",
                (
                    f"Granted {len(granted)} achievement"
                    f"{'' if len(granted) == 1 else 's'}."
                    + (
                        f"\n{len(already_unlocked)} selected achievement"
                        f"{'' if len(already_unlocked) == 1 else 's'} "
                        "were already unlocked."
                        if already_unlocked
                        else ""
                    )
                ),
                parent=window
            )

        tk.Button(
            achievement_box,
            text="Grant Selected Achievements",
            command=grant_selected_achievements,
            bg=self.colors["green"],
            fg="white",
            font=("Arial", 9, "bold"),
            pady=5
        ).pack(
            fill="x",
            pady=(6, 0)
        )


        add_checklist_search(give_list_holder, give_list_frame)
        add_checklist_search(research_list_holder, research_list_frame)
        add_checklist_search(achievement_list_holder, achievement_list_frame)

        window.select("Time")

    def open_qa_toolkit(self):
        """
        Open a developer-facing QA panel.

        The toolkit intentionally edits live game state. It is reachable only
        from Cheat Mode and is designed for reproducing edge cases without
        rebuilding a save by hand.
        """
        if (
            self.qa_window is not None
            and self.qa_window.winfo_exists()
        ):
            self.qa_window.lift()
            self.qa_window.focus_force()
            return

        qa = tk.Toplevel(self.root)
        self.qa_window = qa
        qa.title("Trans-Farm QA Toolkit")
        qa.configure(bg=self.colors["panel"])
        qa.geometry("980x800")
        qa.minsize(860, 680)
        qa.transient(self.root)

        header = tk.Frame(qa, bg=self.colors["accent"])
        header.pack(fill="x")
        tk.Label(
            header,
            text="QA TOOLKIT",
            bg=self.colors["accent"],
            fg="white",
            font=("Arial", 16, "bold"),
            pady=9
        ).pack(side="left", padx=12)
        tk.Label(
            header,
            text="Live-state developer controls — changes are immediate",
            bg=self.colors["accent"],
            fg="white",
            font=("Arial", 9)
        ).pack(side="right", padx=12)

        notebook = ttk.Notebook(qa)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)

        editor_tab = tk.Frame(notebook, bg=self.colors["panel"])
        transform_tab = tk.Frame(notebook, bg=self.colors["panel"])
        dialogue_tab = tk.Frame(notebook, bg=self.colors["panel"])
        research_tab = tk.Frame(notebook, bg=self.colors["panel"])
        state_tab = tk.Frame(notebook, bg=self.colors["panel"])
        scenarios_tab = tk.Frame(notebook, bg=self.colors["panel"])

        notebook.add(editor_tab, text="Farmhand Editor")
        notebook.add(transform_tab, text="Transformation")
        notebook.add(dialogue_tab, text="Dialogue")
        notebook.add(research_tab, text="Research / Unlocks")
        notebook.add(state_tab, text="State Inspector")
        notebook.add(scenarios_tab, text="Test Scenarios")

        def qa_visible_toggle(parent, label, variable, **grid_options):
            """High-contrast QA toggle that keeps its checked state obvious."""
            text_var = tk.StringVar()
            button = tk.Checkbutton(
                parent,
                textvariable=text_var,
                variable=variable,
                indicatoron=False,
                onvalue=True,
                offvalue=False,
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                activebackground=self.colors["accent_light"],
                activeforeground=self.colors["dark_text"],
                selectcolor=self.colors["accent_light"],
                font=("Arial", 9, "bold"),
                padx=7,
                pady=4,
                bd=1
            )

            def sync(*_args):
                checked = bool(variable.get())
                text_var.set(f"{'☑' if checked else '☐'} {label}")
                button.config(
                    relief=("sunken" if checked else "raised"),
                    bg=(
                        self.colors["accent_light"]
                        if checked
                        else self.colors["cream"]
                    )
                )

            variable.trace_add("write", sync)
            sync()
            button.grid(**grid_options)
            return button

        def make_option(parent, variable, choices, width=20):
            safe_choices = list(choices) or [""]
            menu = SearchableOption(parent, variable, *safe_choices)
            menu.config(
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                activebackground=self.colors["accent_light"],
                width=width,
                anchor="w"
            )
            menu["menu"].config(
                bg=self.colors["cream"],
                fg=self.colors["dark_text"]
            )
            return menu

        def choose_qa_portrait(form, gender, member=None):
            if form == "Human":
                choices = discover_human_farmhand_portraits(gender)
            else:
                choices = list(ANIMAL_PORTRAITS.get((form, gender), []))

            if (
                member is not None
                and member.form_name == form
                and member.current_gender == gender
                and member.portrait in choices
            ):
                return member.portrait

            return random.choice(choices) if choices else None

        def refresh_game_surfaces():
            self.sync_lactation_production()
            self.refresh_honey_bee_form_menu()
            self.refresh_lactation_resource_ui()
            self.refresh_cheese_unlock_ui()
            self.refresh_farm_members()
            self.refresh_managers()
            self.refresh_apartment_summary()
            self.update_ui()

        def member_label(index, member):
            flags = []
            if getattr(member, "is_manager", False):
                flags.append("Manager")
            if getattr(member, "is_trans", False):
                flags.append("Trans")
            if getattr(member, "is_therian", False):
                flags.append("Desired")
            suffix = f" — {', '.join(flags)}" if flags else ""
            return (
                f"{index + 1}. {member.current_name} "
                f"[{member.current_gender} {member.form_name}]{suffix}"
            )

        def rebuild_member_selector(option_menu, variable, mapping, include_managers=True):
            mapping.clear()
            for index, member in enumerate(self.farm_members):
                if not include_managers and getattr(member, "is_manager", False):
                    continue
                mapping[member_label(index, member)] = index

            option_menu.set_choices(list(mapping) or ['No Farmhands'])
            if mapping:
                if variable.get() not in mapping:variable.set(next(iter(mapping)))
            else:variable.set('No Farmhands')

        def selected_member(mapping, variable):
            index = mapping.get(variable.get())
            if index is None or not (0 <= index < len(self.farm_members)):
                return None, None
            return index, self.farm_members[index]

        # ----------------------------------------------------
        # FARMHAND EDITOR
        # ----------------------------------------------------
        tk.Label(
            editor_tab,
            text=(
                "Directly edit a non-manager Farmhand. This is intended for "
                "reproducing save/state combinations that would be slow to reach normally."
            ),
            bg=self.colors["panel"],
            fg=self.colors["text"],
            justify="left",
            wraplength=880,
            pady=8
        ).grid(row=0, column=0, columnspan=4, sticky="ew", padx=12)

        editor_select_var = tk.StringVar(value="No Farmhands")
        editor_map = {}
        editor_selector = make_option(
            editor_tab,
            editor_select_var,
            ["No Farmhands"],
            width=48
        )
        editor_selector.grid(
            row=1, column=0, columnspan=3, sticky="ew",
            padx=12, pady=(2, 8)
        )

        editor_tab.grid_columnconfigure(1, weight=1)
        editor_tab.grid_columnconfigure(2, weight=1)

        editor_current_name_var = tk.StringVar()
        editor_original_gender_var = tk.StringVar(value="Female")
        editor_current_gender_var = tk.StringVar(value="Female")
        editor_form_var = tk.StringVar(value="Human")
        editor_trans_var = tk.BooleanVar(value=False)
        editor_desired_var = tk.BooleanVar(value=False)
        editor_desired_form_var = tk.StringVar(value="Human")
        editor_job_var = tk.StringVar(value="(None)")

        editor_fields = [
            ("Current name:", editor_current_name_var),
        ]
        for row, (label, variable) in enumerate(editor_fields, start=2):
            tk.Label(
                editor_tab, text=label,
                bg=self.colors["panel"], fg=self.colors["text"],
                font=("Arial", 9, "bold")
            ).grid(row=row, column=0, sticky="w", padx=12, pady=4)
            tk.Entry(
                editor_tab, textvariable=variable
            ).grid(row=row, column=1, columnspan=2, sticky="ew", padx=8, pady=4)

        tk.Label(
            editor_tab, text="Original gender:",
            bg=self.colors["panel"], fg=self.colors["text"],
            font=("Arial", 9, "bold")
        ).grid(row=3, column=0, sticky="w", padx=12, pady=4)
        make_option(
            editor_tab,
            editor_original_gender_var,
            ["Male", "Female"],
            width=16
        ).grid(row=3, column=1, sticky="w", padx=8, pady=4)

        tk.Label(
            editor_tab, text="Current gender:",
            bg=self.colors["panel"], fg=self.colors["text"],
            font=("Arial", 9, "bold")
        ).grid(row=4, column=0, sticky="w", padx=12, pady=4)
        make_option(
            editor_tab,
            editor_current_gender_var,
            ["Male", "Female"],
            width=16
        ).grid(row=4, column=1, sticky="w", padx=8, pady=4)

        tk.Label(
            editor_tab, text="Species / form:",
            bg=self.colors["panel"], fg=self.colors["text"],
            font=("Arial", 9, "bold")
        ).grid(row=5, column=0, sticky="w", padx=12, pady=4)
        make_option(
            editor_tab,
            editor_form_var,
            list(FORMS.keys()),
            width=20
        ).grid(row=5, column=1, sticky="w", padx=8, pady=4)

        qa_visible_toggle(
            editor_tab, "Trans", editor_trans_var,
            row=6, column=0, sticky="w", padx=12, pady=5
        )
        qa_visible_toggle(
            editor_tab, "Has Desired Form", editor_desired_var,
            row=6, column=1, sticky="w", padx=8, pady=5
        )
        make_option(
            editor_tab,
            editor_desired_form_var,
            list(FORMS.keys()),
            width=20
        ).grid(row=6, column=2, sticky="w", padx=8, pady=5)

        tk.Label(
            editor_tab, text="Job:",
            bg=self.colors["panel"], fg=self.colors["text"],
            font=("Arial", 9, "bold")
        ).grid(row=7, column=0, sticky="w", padx=12, pady=4)
        make_option(
            editor_tab,
            editor_job_var,
            ["(None)"] + list(self.job_definitions.keys()),
            width=22
        ).grid(row=7, column=1, sticky="w", padx=8, pady=4)

        editor_status = tk.Label(
            editor_tab,
            text="Select a Farmhand and load their current state.",
            bg=self.colors["panel_dark"],
            fg=self.colors["gold"],
            justify="left",
            anchor="w",
            wraplength=880,
            padx=8,
            pady=7
        )
        editor_status.grid(
            row=10, column=0, columnspan=4, sticky="ew",
            padx=12, pady=(8, 12)
        )

        def load_editor_member():
            _index, member = selected_member(editor_map, editor_select_var)
            if member is None:
                editor_status.config(text="No editable Farmhand is available.")
                return
            editor_current_name_var.set(member.current_name)
            editor_original_gender_var.set(member.original_gender)
            editor_current_gender_var.set(member.current_gender)
            editor_form_var.set(member.form_name)
            editor_trans_var.set(bool(getattr(member, "is_trans", False)))
            editor_desired_var.set(bool(getattr(member, "is_therian", False)))
            editor_desired_form_var.set(
                getattr(member, "therian_animal", None) or member.form_name
            )
            editor_job_var.set(getattr(member, "job", None) or "(None)")
            editor_status.config(
                text=(
                    f"Loaded {member.current_name}. Original identity: "
                    f"{member.original_name}, {member.original_gender}. "
                    "Managers are intentionally excluded from direct identity editing."
                )
            )

        def apply_editor_member():
            _index, member = selected_member(editor_map, editor_select_var)
            if member is None:
                messagebox.showinfo(
                    "No Farmhand",
                    "There is no editable non-manager Farmhand selected.",
                    parent=qa
                )
                return

            form = editor_form_var.get()
            current_gender = editor_current_gender_var.get()
            if FORMS.get(form, {}).get("female_only", False):
                current_gender = "Female"
                editor_current_gender_var.set("Female")

            portrait = choose_qa_portrait(form, current_gender, member)
            if portrait is None:
                messagebox.showerror(
                    "Portrait Missing",
                    f"No QA portrait is available for {current_gender} {form}.",
                    parent=qa
                )
                return

            import tf_cheats
            tf_cheats.require(self,["form::"+form])
            name = editor_current_name_var.get().strip() or member.current_name
            member.current_name = name
            member.original_gender = editor_original_gender_var.get()
            member.current_gender = current_gender
            member.form_name = form
            member.production = self.get_production_for_form(form, current_gender)
            member.portrait = portrait
            member.is_trans = bool(editor_trans_var.get())
            member.is_therian = bool(editor_desired_var.get())
            member.therian_animal = (
                editor_desired_form_var.get()
                if member.is_therian
                else None
            )
            member.transformation_happiness_bonus = (
                50
                if member.is_trans
                and member.original_gender != member.current_gender
                else 0
            )
            member.therian_happiness_bonus = (
                50
                if member.is_therian
                and member.therian_animal == member.form_name
                else 0
            )
            member.job = (
                None
                if editor_job_var.get() == "(None)"
                else editor_job_var.get()
            )
            if member.job:
                tf_cheats.require(self,['job::'+member.job])
                self.researched_jobs.add(member.job)
            member.job_progress = 0.0
            member.last_comment = ""

            refresh_game_surfaces()
            refresh_all_selectors()
            editor_status.config(
                text=(
                    f"Applied QA state to {member.current_name}: "
                    f"{member.original_gender} → {member.current_gender} "
                    f"{member.form_name}; Trans={member.is_trans}; "
                    f"Desired={member.therian_animal or 'None'}; "
                    f"Job={member.job or 'None'}."
                )
            )

        editor_buttons = tk.Frame(editor_tab, bg=self.colors["panel"])
        editor_buttons.grid(
            row=8, column=0, columnspan=4, sticky="ew",
            padx=12, pady=8
        )
        tk.Button(
            editor_buttons,
            text="Load Selected",
            command=load_editor_member,
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            font=("Arial", 9, "bold"),
            pady=5
        ).pack(side="left", fill="x", expand=True, padx=(0, 4))
        tk.Button(
            editor_buttons,
            text="Apply Farmhand State",
            command=apply_editor_member,
            bg=self.colors["green"],
            fg="white",
            font=("Arial", 9, "bold"),
            pady=5
        ).pack(side="left", fill="x", expand=True, padx=(4, 0))

        # ----------------------------------------------------
        # TRANSFORMATION TESTER
        # ----------------------------------------------------
        tk.Label(
            transform_tab,
            text=(
                "Force an exact transformation state without spending Serum or "
                "checking progression/housing. Use this for dialogue and production edge cases."
            ),
            bg=self.colors["panel"],
            fg=self.colors["text"],
            justify="left",
            wraplength=880,
            pady=8
        ).grid(row=0, column=0, columnspan=4, sticky="ew", padx=12)

        transform_tab.grid_columnconfigure(1, weight=1)
        transform_tab.grid_columnconfigure(2, weight=1)

        transform_select_var = tk.StringVar(value="No Farmhands")
        transform_map = {}
        transform_selector = make_option(
            transform_tab,
            transform_select_var,
            ["No Farmhands"],
            width=48
        )
        transform_selector.grid(
            row=1, column=0, columnspan=3, sticky="ew",
            padx=12, pady=(2, 10)
        )

        transform_start_gender_var = tk.StringVar(value="Male")
        transform_target_gender_var = tk.StringVar(value="Female")
        transform_form_var = tk.StringVar(value="Cow")
        transform_trans_var = tk.BooleanVar(value=True)
        transform_desired_match_var = tk.BooleanVar(value=False)

        transform_rows = [
            ("Starting/original gender:", transform_start_gender_var, ["Male", "Female"]),
            ("Target gender:", transform_target_gender_var, ["Male", "Female"]),
            ("Target species/form:", transform_form_var, list(FORMS.keys())),
        ]
        for row, (label, variable, choices) in enumerate(transform_rows, start=2):
            tk.Label(
                transform_tab,
                text=label,
                bg=self.colors["panel"],
                fg=self.colors["text"],
                font=("Arial", 9, "bold")
            ).grid(row=row, column=0, sticky="w", padx=12, pady=5)
            make_option(
                transform_tab,
                variable,
                choices,
                width=22
            ).grid(row=row, column=1, sticky="w", padx=8, pady=5)

        qa_visible_toggle(
            transform_tab, "Trans", transform_trans_var,
            row=5, column=0, sticky="w", padx=12, pady=7
        )
        qa_visible_toggle(
            transform_tab, "Desired Form = target", transform_desired_match_var,
            row=5, column=1, sticky="w", padx=8, pady=7
        )

        transform_status = tk.Label(
            transform_tab,
            text="No forced transformation has been run.",
            bg=self.colors["panel_dark"],
            fg=self.colors["gold"],
            justify="left",
            anchor="w",
            wraplength=880,
            padx=8,
            pady=7
        )
        transform_status.grid(
            row=7, column=0, columnspan=4, sticky="ew",
            padx=12, pady=10
        )

        def force_transformation():
            _index, member = selected_member(transform_map, transform_select_var)
            if member is None:
                messagebox.showinfo(
                    "No Farmhand",
                    "Select a non-manager Farmhand first.",
                    parent=qa
                )
                return

            form = transform_form_var.get()
            target_gender = transform_target_gender_var.get()
            if FORMS.get(form, {}).get("female_only", False):
                target_gender = "Female"
                transform_target_gender_var.set("Female")

            portrait = choose_qa_portrait(form, target_gender, member)
            if portrait is None:
                messagebox.showerror(
                    "Portrait Missing",
                    f"No portrait is available for {target_gender} {form}.",
                    parent=qa
                )
                return

            import tf_cheats
            tf_cheats.require(self,["form::"+form])
            member.original_gender = transform_start_gender_var.get()
            member.current_gender = target_gender
            member.form_name = form
            member.production = self.get_production_for_form(form, target_gender)
            member.portrait = portrait
            member.is_trans = bool(transform_trans_var.get())
            member.is_therian = bool(transform_desired_match_var.get())
            member.therian_animal = form if member.is_therian else None
            member.transformation_happiness_bonus = (
                50
                if member.is_trans
                and member.original_gender != member.current_gender
                else 0
            )
            member.therian_happiness_bonus = 50 if member.is_therian else 0
            member.last_comment = ""

            refresh_game_surfaces()
            refresh_all_selectors()
            transform_status.config(
                text=(
                    f"Forced {member.current_name}: "
                    f"{member.original_gender} → {member.current_gender} "
                    f"{member.form_name}. "
                    f"Gender euphoria={member.transformation_happiness_bonus}; "
                    f"Desired-form euphoria={member.therian_happiness_bonus}."
                )
            )

        tk.Button(
            transform_tab,
            text="Force Transformation",
            command=force_transformation,
            bg=self.colors["orange"],
            fg="white",
            font=("Arial", 10, "bold"),
            pady=7
        ).grid(
            row=6, column=0, columnspan=3, sticky="ew",
            padx=12, pady=7
        )

        # ----------------------------------------------------
        # DIALOGUE DEBUGGER
        # ----------------------------------------------------
        tk.Label(
            dialogue_tab,
            text=(
                "Inspect the exact dialogue route and manually sample individual pools. "
                "Use “Send to Profile Chat” to place the sampled line under that character's portrait."
            ),
            bg=self.colors["panel"],
            fg=self.colors["text"],
            justify="left",
            wraplength=880,
            pady=8
        ).pack(fill="x", padx=12)

        dialogue_select_var = tk.StringVar(value="No Farmhands")
        dialogue_map = {}
        dialogue_selector = make_option(
            dialogue_tab,
            dialogue_select_var,
            ["No Farmhands"],
            width=52
        )
        dialogue_selector.pack(fill="x", padx=12, pady=(2, 8))

        dialogue_route_label = tk.Label(
            dialogue_tab,
            text="Dialogue route: no Farmhand selected.",
            bg=self.colors["panel_dark"],
            fg=self.colors["gold"],
            justify="left",
            anchor="w",
            wraplength=900,
            padx=8,
            pady=7
        )
        dialogue_route_label.pack(fill="x", padx=12, pady=(0, 7))

        dialogue_output = tk.Text(
            dialogue_tab,
            height=8,
            wrap="word",
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            font=("Arial", 10),
            padx=8,
            pady=8
        )
        dialogue_output.pack(fill="both", expand=False, padx=12, pady=(0, 8))
        dialogue_output.configure(state="disabled")

        dialogue_last_line = {"text": ""}

        def set_dialogue_output(text):
            dialogue_last_line["text"] = text or ""
            dialogue_output.configure(state="normal")
            dialogue_output.delete("1.0", "end")
            dialogue_output.insert("1.0", text or "(No line available.)")
            dialogue_output.configure(state="disabled")

        def dialogue_source_description(member):
            manager_species = self.get_manager_species_for_member(member)
            if manager_species is not None:
                slug = manager_species.lower().replace(" ", "_")
                return (
                    f"MANAGER ROUTE: {manager_species}\n"
                    "Files/pools: "
                    + all_dialogue_path("manager", "generic.txt")
                    + " + "
                    + species_dialogue_path(
                        manager_species, "manager", "general.txt"
                    )
                )

            slug = member.form_name.lower().replace(" ", "_")
            if member.form_name in SINGLE_GENDER_DIALOGUE_SPECIES:
                species_file = species_dialogue_path(
                    member.form_name, "general", "base.txt"
                )
            else:
                species_file = (
                    species_dialogue_path(
                        member.form_name,
                        "general",
                        f"{member.current_gender.lower()}.txt"
                    )
                    + " (fallback: "
                    + species_dialogue_path(
                        member.form_name, "general", "base.txt"
                    )
                    + ")"
                )

            pools = [
                all_dialogue_path("general", "generic.txt"),
                species_file,
            ]
            happiness = self.get_member_happiness(member)
            if happiness >= 75:
                pools.append(all_dialogue_path("happiness", "high.txt"))
            elif happiness <= 35:
                pools.append(all_dialogue_path("happiness", "low.txt"))
            if getattr(member, "transformation_happiness_bonus", 0):
                pools.append(all_dialogue_path("transformation", "gender_euphoria.txt"))
            if getattr(member, "therian_happiness_bonus", 0):
                branch = (
                    "changed_gender"
                    if member.original_gender != member.current_gender
                    else "same_gender"
                )
                pools.append(all_dialogue_path("desired_form", "euphoria.txt"))
                pools.append(
                    species_dialogue_path(
                        member.form_name,
                        "desired_form",
                        f"{branch}.txt"
                    )
                )
            if getattr(member, "job", None):
                pools.append(
                    all_dialogue_path(
                        "jobs",
                        member.job.lower().replace(" ", "_") + ".txt"
                    )
                )
            if getattr(member, "equipped_collar", None):
                pools.append(
                    all_dialogue_path(
                        "collars",
                        member.equipped_collar.lower()
                        .replace(" collar", "")
                        .replace(" ", "_")
                        + ".txt"
                    )
                )
            return "FARMHAND ROUTE\nFiles/pools:\n• " + "\n• ".join(pools)

        def refresh_dialogue_route():
            _index, member = selected_member(dialogue_map, dialogue_select_var)
            if member is None:
                dialogue_route_label.config(
                    text="Dialogue route: no Farmhand selected."
                )
                return
            dialogue_route_label.config(
                text=dialogue_source_description(member)
            )

        def render_desired_pool_line(member, branch):
            lines = list(
                DIALOGUE_DESIRED_FORM_SPECIES.get(
                    (member.form_name, branch),
                    []
                )
            )
            if not lines:
                return None

            new_gender = member.current_gender
            if branch == "same_gender":
                old_gender = new_gender
            else:
                old_gender = "Female" if new_gender == "Male" else "Male"

            values = {
                "species": member.form_name,
                "species_lower": member.form_name.lower(),
                "old_gender": old_gender,
                "new_gender": new_gender,
                "old_gender_lower": old_gender.lower(),
                "new_gender_lower": new_gender.lower(),
            }
            line = random.choice(lines)
            try:
                return line.format(**values)
            except (KeyError, IndexError, ValueError):
                return line

        def sample_dialogue(kind):
            _index, member = selected_member(dialogue_map, dialogue_select_var)
            if member is None:
                set_dialogue_output("Select a Farmhand first.")
                return

            refresh_dialogue_route()
            manager_species = self.get_manager_species_for_member(member)
            line = None

            if kind == "routed":
                if manager_species is not None:
                    line = self.get_manager_comment(manager_species)
                else:
                    line = self.get_member_comment(member)

            elif kind == "species":
                choices = list(
                    DIALOGUE_SPECIES_GENDER.get(
                        (member.form_name, member.current_gender),
                        DIALOGUE_SPECIES.get(member.form_name, [])
                    )
                )
                line = random.choice(choices) if choices else None

            elif kind == "desired_same":
                line = render_desired_pool_line(member, "same_gender")

            elif kind == "desired_changed":
                line = render_desired_pool_line(member, "changed_gender")

            elif kind == "manager":
                if manager_species is not None:
                    line = self.get_manager_comment(manager_species)
                else:
                    line = (
                        "This character is not routing as a Manager. "
                        "That is useful evidence if you expected a Manager route."
                    )

            set_dialogue_output(line or "(Selected pool has no dialogue lines.)")

        dialogue_buttons = tk.Frame(dialogue_tab, bg=self.colors["panel"])
        dialogue_buttons.pack(fill="x", padx=12, pady=5)
        for label, kind in (
            ("Routed Random", "routed"),
            ("Species", "species"),
            ("Desired: Same Gender", "desired_same"),
            ("Desired: Changed Gender", "desired_changed"),
            ("Manager", "manager"),
        ):
            tk.Button(
                dialogue_buttons,
                text=label,
                command=lambda value=kind: sample_dialogue(value),
                bg=self.colors["cream"],
                fg=self.colors["dark_text"],
                font=("Arial", 8, "bold"),
                padx=5,
                pady=5
            ).pack(side="left", fill="x", expand=True, padx=2)

        def send_debug_line_to_chat():
            _index, member = selected_member(dialogue_map, dialogue_select_var)
            if member is None or not dialogue_last_line["text"]:
                return
            member.last_comment = dialogue_last_line["text"]
            manager_species = self.get_manager_species_for_member(member)
            if manager_species is not None:
                self.manager_chat_comments[manager_species] = dialogue_last_line["text"]
            self.refresh_farm_members()
            self.refresh_managers()

        tk.Button(
            dialogue_tab,
            text="Send Sampled Line to Profile Chat",
            command=send_debug_line_to_chat,
            bg=self.colors["green"],
            fg="white",
            font=("Arial", 9, "bold"),
            pady=6
        ).pack(fill="x", padx=12, pady=(5, 10))

        # ----------------------------------------------------
        # RESEARCH / UNLOCK CONTROLS
        # ----------------------------------------------------
        tk.Label(
            research_tab,
            text=(
                "Select one or more research/unlock states. Grant sets boolean "
                "unlocks on or repeatable research to at least level 1; Revoke clears them."
            ),
            bg=self.colors["panel"],
            fg=self.colors["text"],
            justify="left",
            wraplength=880,
            pady=8
        ).pack(fill="x", padx=12)

        research_query = tk.StringVar(master=qa)
        research_search_row = tk.Frame(research_tab, bg=self.colors['panel'])
        research_search_row.pack(fill='x',padx=12,pady=4)
        tk.Label(research_search_row,text='Search research:',bg=self.colors['panel'],fg='white').pack(side='left')
        ttk.Entry(research_search_row,textvariable=research_query).pack(side='left',fill='x',expand=True,padx=4)
        ttk.Button(research_search_row,text='Clear',command=lambda:research_query.set('')).pack(side='left')
        research_list = tk.Listbox(
            research_tab,
            selectmode="extended",
            exportselection=False,
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            height=17
        )
        research_scroll = tk.Scrollbar(
            research_tab,
            orient="vertical",
            command=research_list.yview
        )
        research_list.configure(yscrollcommand=research_scroll.set)
        research_scroll.pack(side="right", fill="y", padx=(0, 12), pady=(0, 6))
        research_list.pack(fill="both", expand=True, padx=(12, 0), pady=(0, 6))

        research_entries = [
            ("exotics:grove", "Exotics Green House"),
            ("bool:visitor_owned", "Visitor Center"),
            ("bool:studio_owned", advertising_studio.STUDIO["name"]),
            ("level:milking_machine_level", "Milking Machine"),
            ("level:safety_shears_level", "Safety Shears"),
            ("level:nesting_level", "Nesting Boxes"),
            ("level:scale_polisher_level", "Scale Polisher"),
            ("level:farm_output_level", "Farm Expansion / Output"),
            ("level:comfortable_barn_level", "Apartment"),
            ("level:auto_farm_level", "Auto Farm"),
            ("level:player_autoclick_level", "Player Auto-Clicker"),
            ("bool:man_milk_unlocked", "Man Milk"),
            ("level:reading_material_level", "Reading Material"),
            ("level:man_milker_level", "Man Milker"),
            ("level:demon_touch_level", "Demon's Touch"),
            ("bool:pineapple_treats_unlocked", "Pineapple Treats"),
            ("bool:livestream_cameras_unlocked", "Live Streaming Cameras"),
            ("bool:pretty_uniforms_unlocked", "Pretty Uniform"),
            ("bool:honey_production_unlocked", "Honey Production"),
            ("bool:human_lactation_unlocked", "Human Lactation"),
            ("lactation:Goat", "Goat Lactation"),
            ("lactation:Sheep", "Sheep Lactation"),
            ("lactation:Dragon", "Dragon Lactation"),
            ("lactation:Demon", "Demon Lactation"),
            ("lactation:Bimbosian", "Bimbosian Lactation"),
            ("lactation:Chicken", "Chicken Lactation"),
            ("lactation:Sheep Dog", "Dog Lactation"),
            ("lactation:Latex Drone", "Latex Drone Lactation"),
            ("bool:farm_drone_unlocked", "Farm Drone"),
            ("bool:sheep_dogs_unlocked", "Sheep Dogs"),
            ("level:drone_warehouse_level", "Drone Warehouse"),
            ("level:hive_level", "Hive"),
            ("room:Cow", "Cow Room"),
            ("room:Sheep", "Sheep Room"),
            ("room:Goat", "Goat Room"),
            ("room:Demon", "Demon Room"),
            ("room:Dragon", "Dragon Room"),
            ("event:bimbosian_contact", "Bimbosian Contact"),
        ]
        for job_name in self.job_definitions:
            research_entries.append((f"job:{job_name}", f"Job: {job_name}"))

        research_visible = list(research_entries)
        def filter_qa_research(*_):
            # Only visible selections are acted on after a search changes.
            research_visible[:] = [entry for entry in research_entries if matches(entry[1],research_query.get())]
            research_list.delete(0,'end')
            for _key,label in research_visible:research_list.insert('end',label)
        research_query.trace_add('write',filter_qa_research)
        filter_qa_research()

        research_status = tk.Label(
            research_tab,
            text="",
            bg=self.colors["panel_dark"],
            fg=self.colors["gold"],
            justify="left",
            anchor="w",
            wraplength=900,
            padx=8,
            pady=7
        )
        research_status.pack(fill="x", padx=12, pady=(0, 8))

        def research_key_enabled(key):
            if key == "exotics:grove":return _exo.owned(self)
            category, value = key.split(":", 1)
            if category == "level":
                return getattr(self, value, 0) > 0
            if category == "bool":
                return bool(getattr(self, value, False))
            if category == "lactation":
                return bool(self.lactation_unlocks.get(value, False))
            if category == "room":
                return bool(self.species_room_unlocks.get(value, False))
            if category == "job":
                return value in self.researched_jobs
            if category == "event":
                return bool(self.bimbosian_contact_unlocked)
            return False

        def set_research_key(key, enabled):
            if key == "exotics:grove":return _exo.grant(self, enabled)
            if enabled:
                import tf_cheats
                category, name = key.split(':',1)
                code = name.removesuffix('_unlocked').removesuffix('_level')
                if category in ('job','lactation'):code = category+'::'+name
                if category=='event':code='man_milk'
                tf_cheats.require(self,[code])
            category, value = key.split(":", 1)
            if category == "level" and value == "man_milker_level":
                self.man_milker_level = min(10, max(1, self.man_milker_level)) if enabled else 0
            elif category == "level":
                setattr(
                    self,
                    value,
                    max(1, int(getattr(self, value, 0)))
                    if enabled
                    else 0
                )
            elif category == "bool":
                setattr(self, value, bool(enabled))
                if value == "visitor_owned":visitor_center.sync(self)
                if value == "pineapple_treats_unlocked" and enabled:
                    self.resource_prices["Protein Shake"] = 27
                if value == "pretty_uniforms_unlocked" and enabled:
                    self.livestream_cameras_unlocked = True
            elif category == "lactation":
                if value in self.lactation_unlocks:
                    self.lactation_unlocks[value] = bool(enabled)
            elif category == "room":
                self.species_room_unlocks[value] = bool(enabled)
            elif category == "job":
                if enabled:
                    self.researched_jobs.add(value)
                else:
                    self.researched_jobs.discard(value)
                    for member in self.farm_members:
                        if getattr(member, "job", None) == value:
                            member.job = None
                            member.job_progress = 0.0
            elif category == "event":
                self.bimbosian_contact_unlocked = bool(enabled)
                self.bimbosian_event_discovered = bool(enabled)

        def refresh_research_status():
            enabled_labels = [
                label
                for key, label in research_entries
                if research_key_enabled(key)
            ]
            cheeses = [
                cheese
                for cheese in (
                    "Cheese",
                    "Goat Cheese",
                    "Sheep Cheese",
                    "Draconic Cheese",
                    "Demonic Cheese",
                    "Human Milk Cheese",
                    "Alien Cheese",
                    "Fowl Cheese",
                    "Canine Cheese",
                    "Drone Nutritional Block",
                )
                if self.is_cheese_unlocked(cheese)
            ]
            forms = self.get_available_transformation_forms()
            research_status.config(
                text=(
                    f"Enabled research/unlocks: {len(enabled_labels)}\n"
                    f"Available transformation forms: {', '.join(forms)}\n"
                    f"Derived cheese recipes: {', '.join(cheeses) if cheeses else 'None'}"
                )
            )

        def apply_research_selection(enabled):
            selected = list(research_list.curselection())
            if not selected:
                messagebox.showinfo(
                    "No Research Selected",
                    "Select one or more research/unlock entries first.",
                    parent=qa
                )
                return
            for position in selected:
                set_research_key(research_visible[position][0], enabled)
            refresh_game_surfaces()
            refresh_research_status()

        research_buttons = tk.Frame(research_tab, bg=self.colors["panel"])
        research_buttons.pack(fill="x", padx=12, pady=(0, 8))
        tk.Button(
            research_buttons,
            text="Grant / Enable Selected",
            command=lambda: apply_research_selection(True),
            bg=self.colors["green"],
            fg="white",
            font=("Arial", 9, "bold"),
            pady=5
        ).pack(side="left", fill="x", expand=True, padx=(0, 3))
        tk.Button(
            research_buttons,
            text="Revoke / Disable Selected",
            command=lambda: apply_research_selection(False),
            bg=self.colors["orange"],
            fg="white",
            font=("Arial", 9, "bold"),
            pady=5
        ).pack(side="left", fill="x", expand=True, padx=3)

        def set_all_research(enabled):
            if not enabled and not messagebox.askyesno(
                "Reset Research / Unlocks",
                (
                    "Clear all QA-listed research and unlock states?\n\n"
                    "This can remove jobs from Farmhands and is intended only "
                    "for testing locked-state behavior."
                ),
                parent=qa
            ):
                return
            for key, _label in research_entries:
                set_research_key(key, enabled)
            refresh_game_surfaces()
            refresh_research_status()

        tk.Button(
            research_buttons,
            text="Unlock All",
            command=lambda: set_all_research(True),
            bg=self.colors["blue"],
            fg="white",
            font=("Arial", 9, "bold"),
            pady=5
        ).pack(side="left", fill="x", expand=True, padx=3)
        tk.Button(
            research_buttons,
            text="Reset All",
            command=lambda: set_all_research(False),
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            font=("Arial", 9, "bold"),
            pady=5
        ).pack(side="left", fill="x", expand=True, padx=(3, 0))

        # ----------------------------------------------------
        # STATE INSPECTOR
        # ----------------------------------------------------
        tk.Label(
            state_tab,
            text=(
                "Read the live internal state used by production, desired-form "
                "bonuses, jobs, and dialogue routing."
            ),
            bg=self.colors["panel"],
            fg=self.colors["text"],
            justify="left",
            wraplength=880,
            pady=8
        ).pack(fill="x", padx=12)

        state_select_var = tk.StringVar(value="No Farmhands")
        state_map = {}
        state_selector = make_option(
            state_tab,
            state_select_var,
            ["No Farmhands"],
            width=52
        )
        state_selector.pack(fill="x", padx=12, pady=(2, 8))

        state_output = tk.Text(
            state_tab,
            wrap="word",
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            font=("Courier New", 9),
            padx=9,
            pady=9
        )
        state_output.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        state_output.configure(state="disabled")

        def inspect_selected_member():
            _index, member = selected_member(state_map, state_select_var)
            if member is None:
                report = "No Farmhand selected."
            else:
                manager_species = self.get_manager_species_for_member(member)
                desired_match = bool(
                    getattr(member, "is_therian", False)
                    and getattr(member, "therian_animal", None) == member.form_name
                )
                gender_changed = member.original_gender != member.current_gender
                lactation_resource = SPECIES_MILK_RESOURCES.get(member.form_name)
                lactation_unlocked = self.is_lactation_unlocked(member.form_name)
                actively_lactating = bool(
                    member.current_gender == "Female"
                    and lactation_resource
                    and lactation_unlocked
                )
                branch = (
                    "changed_gender"
                    if gender_changed
                    else "same_gender"
                )
                if manager_species is not None:
                    dialogue_route = (
                        f"Manager: {manager_species} -> "
                        + species_dialogue_path(
                            manager_species, "manager", "general.txt"
                        )
                    )
                else:
                    if member.form_name in SINGLE_GENDER_DIALOGUE_SPECIES:
                        species_file = species_dialogue_path(
                            member.form_name, "general", "base.txt"
                        )
                    else:
                        species_file = species_dialogue_path(
                            member.form_name,
                            "general",
                            f"{member.current_gender.lower()}.txt"
                        )
                    dialogue_route = f"Farmhand -> {species_file}"
                    if desired_match:
                        dialogue_route += (
                            "\nDesired branch -> "
                            + species_dialogue_path(
                                member.form_name,
                                "desired_form",
                                f"{branch}.txt"
                            )
                        )

                report = "\n".join([
                    f"Current Name: {member.current_name}",
                    f"Original Name: {member.original_name}",
                    f"Species/Form: {member.form_name}",
                    f"Original Gender: {member.original_gender}",
                    f"Current Gender: {member.current_gender}",
                    f"Gender Changed: {gender_changed}",
                    f"Lactation Resource: {lactation_resource}",
                    f"Lactation Unlocked: {lactation_unlocked}",
                    f"Actively Lactating: {actively_lactating}",
                    f"Trans: {bool(getattr(member, 'is_trans', False))}",
                    f"Desired Form Trait: {bool(getattr(member, 'is_therian', False))}",
                    f"Desired Form: {getattr(member, 'therian_animal', None)}",
                    f"Desired Match: {desired_match}",
                    f"Transformation Happiness Bonus: {getattr(member, 'transformation_happiness_bonus', 0)}",
                    f"Desired Form Happiness Bonus: {getattr(member, 'therian_happiness_bonus', 0)}",
                    f"Current Happiness: {self.get_member_happiness(member)}",
                    f"Manager Flag: {bool(getattr(member, 'is_manager', False))}",
                    f"Resolved Manager Species: {manager_species}",
                    f"Production: {member.production}",
                    f"Job: {getattr(member, 'job', None)}",
                    f"Job Progress: {getattr(member, 'job_progress', 0.0)}",
                    f"Equipped Items: {getattr(member, 'equipped_items', {})}",
                    f"Portrait: {member.portrait}",
                    f"Last Chat: {getattr(member, 'last_comment', '')}",
                    "",
                    "Dialogue Routing:",
                    dialogue_route,
                ])

            state_output.configure(state="normal")
            state_output.delete("1.0", "end")
            state_output.insert("1.0", report)
            state_output.configure(state="disabled")

        tk.Button(
            state_tab,
            text="Refresh State",
            command=inspect_selected_member,
            bg=self.colors["blue"],
            fg="white",
            font=("Arial", 9, "bold"),
            pady=6
        ).pack(fill="x", padx=12, pady=(0, 10))

        # ----------------------------------------------------
        # REGRESSION TEST SCENARIOS
        # ----------------------------------------------------
        tk.Label(
            scenarios_tab,
            text=(
                "One-click setup for common regression cases. Scenario-generated "
                "characters are added to the live farm and are deliberately easy to identify."
            ),
            bg=self.colors["panel"],
            fg=self.colors["text"],
            justify="left",
            wraplength=880,
            pady=8
        ).pack(fill="x", padx=12)

        scenario_result = tk.Label(
            scenarios_tab,
            text="Choose a scenario.",
            bg=self.colors["panel_dark"],
            fg=self.colors["gold"],
            justify="left",
            anchor="w",
            wraplength=900,
            padx=8,
            pady=8
        )
        scenario_result.pack(fill="x", padx=12, pady=(0, 8))

        scenario_buttons = tk.Frame(scenarios_tab, bg=self.colors["panel"])
        scenario_buttons.pack(fill="both", expand=True, padx=12, pady=4)
        scenario_buttons.grid_columnconfigure(0, weight=1)
        scenario_buttons.grid_columnconfigure(1, weight=1)

        def unique_qa_name(base):
            used = {member.current_name for member in self.farm_members}
            if base not in used:
                return base
            number = 2
            while f"{base} {number}" in used:
                number += 1
            return f"{base} {number}"

        def add_qa_farmhand(
            base_name,
            original_gender,
            form,
            current_gender,
            is_trans,
            desired
        ):
            if FORMS.get(form, {}).get("female_only", False):
                current_gender = "Female"
            portrait = choose_qa_portrait(form, current_gender)
            if portrait is None:
                raise RuntimeError(
                    f"No portrait available for {current_gender} {form}"
                )
            current_name = unique_qa_name(base_name)
            member = FarmMember(
                original_name=current_name + " (Volunteer)",
                current_name=current_name,
                original_gender=original_gender,
                form_name=form,
                current_gender=current_gender,
                production=self.get_production_for_form(form, current_gender),
                portrait=portrait,
                transformation_happiness_bonus=(
                    50
                    if is_trans and original_gender != current_gender
                    else 0
                ),
                therian_happiness_bonus=50 if desired else 0,
                is_trans=is_trans,
                is_therian=desired,
                therian_animal=form if desired else None,
                backstory="QA scenario Farmhand generated by Cheat Mode."
            )
            self.farm_members.append(member)
            return member

        def ensure_qa_manager(species):
            for member in self.farm_members:
                if self.get_manager_species_for_member(member) == species:
                    return member

            manager = MANAGERS[species]
            if species == "Honey Bee":
                self.honey_production_unlocked = True
            if species == "Bimbosian":
                self.bimbosian_contact_unlocked = True
                self.bimbosian_event_discovered = True

            member = FarmMember(
                original_name=manager["human_name"],
                current_name=manager["animal_name"],
                original_gender=manager["human_gender"],
                form_name=manager["form"],
                current_gender=manager["animal_gender"],
                production=self.get_production_for_form(
                    manager["form"],
                    manager["animal_gender"]
                ),
                portrait=manager["animal_portrait"],
                is_manager=True,
                auto_sell=manager.get("auto_sell", []),
                transformation_happiness_bonus=(
                    50
                    if manager.get("is_trans", False)
                    and manager["human_gender"] != manager["animal_gender"]
                    else 0
                ),
                therian_happiness_bonus=(
                    50 if manager.get("is_therian", False) else 0
                ),
                is_trans=bool(manager.get("is_trans", False)),
                is_therian=bool(manager.get("is_therian", False)),
                therian_animal=(
                    manager["form"]
                    if manager.get("is_therian", False)
                    else None
                ),
                backstory="QA scenario Manager."
            )
            self.farm_members.append(member)
            self.hired_managers.add(species)
            self.manager_last_activity[species] = "QA scenario manager enabled."
            return member

        def finish_scenario(message):
            refresh_game_surfaces()
            refresh_all_selectors()
            refresh_research_status()
            scenario_result.config(text=message)

        def scenario_bimbosian_changed():
            member = add_qa_farmhand(
                "QA Desired Bimbosian",
                "Male",
                "Bimbosian",
                "Female",
                True,
                True
            )
            lines = self.get_desired_form_dialogue(member)
            sample = random.choice(lines) if lines else "(no desired-form line loaded)"
            member.last_comment = sample
            finish_scenario(
                "Created male-origin Trans volunteer → Female Bimbosian with "
                f"Desired Form matched.\nSample changed-gender line: {sample}"
            )

        def scenario_desired_same():
            member = add_qa_farmhand(
                "QA Desired Cow",
                "Female",
                "Cow",
                "Female",
                False,
                True
            )
            lines = self.get_desired_form_dialogue(member)
            sample = random.choice(lines) if lines else "(no desired-form line loaded)"
            member.last_comment = sample
            finish_scenario(
                "Created Female → Female Cow with Desired Form matched.\n"
                f"Sample same-gender line: {sample}"
            )

        def scenario_lactation_labor():
            self.lactation_unlocks["Goat"] = True
            member = add_qa_farmhand(
                "QA Lactating Goat",
                "Female",
                "Goat",
                "Female",
                False,
                False
            )
            self.sync_lactation_production({"Goat"})
            finish_scenario(
                "Enabled Goat Lactation and created a Female Goat.\n"
                f"Production: {member.production}\n"
                "Expected base: Labor 0.5 + Goat Milk 1."
            )

        def scenario_manager_dialogue(species):
            member = ensure_qa_manager(species)
            line = self.get_manager_comment(species) or "(no manager dialogue loaded)"
            member.last_comment = line
            self.manager_chat_comments[species] = line
            finish_scenario(
                f"{member.current_name} is present and resolved through the "
                f"{species} Manager route.\nSample: {line}"
            )

        def scenario_cheese_baseline():
            self.researched_jobs.add("Cheesemaking")
            self.human_lactation_unlocked = False
            for species in self.lactation_unlocks:
                self.lactation_unlocks[species] = False
            self.sync_lactation_production()
            cheeses = [
                cheese
                for cheese in (
                    "Cheese", "Goat Cheese", "Sheep Cheese",
                    "Draconic Cheese", "Demonic Cheese",
                    "Human Milk Cheese", "Alien Cheese",
                    "Fowl Cheese", "Canine Cheese",
                    "Drone Nutritional Block"
                )
                if self.is_cheese_unlocked(cheese)
            ]
            finish_scenario(
                "Enabled Cheesemaking with Human Lactation disabled.\n"
                "Derived available cheeses: "
                + (", ".join(cheeses) if cheeses else "None")
            )

        def scenario_alien_cheese():
            ensure_qa_manager("Bimbosian")
            self.lactation_unlocks["Bimbosian"] = True
            self.researched_jobs.add("Cheesemaking")
            self.sync_lactation_production({"Bimbosian"})
            finish_scenario(
                "Enabled Queen Xilarxia + Bimbosian Lactation + Cheesemaking.\n"
                f"Alien Milk unlocked: {self.is_milk_resource_unlocked('Alien Milk')}\n"
                f"Alien Cheese unlocked: {self.is_cheese_unlocked('Alien Cheese')}"
            )

        scenario_specs = [
            (
                "Desired Bimbosian: Male → Female",
                scenario_bimbosian_changed,
                "Creates the exact changed-gender Desired Form dialogue case."
            ),
            (
                "Desired Cow: Female → Female",
                scenario_desired_same,
                "Creates a same-gender Desired Form control case."
            ),
            (
                "Queen Xilarxia Manager Dialogue",
                lambda: scenario_manager_dialogue("Bimbosian"),
                "Ensures Queen Xilarxia routes to alien-origin Manager dialogue."
            ),
            (
                "Queen Mellifera Manager Dialogue",
                lambda: scenario_manager_dialogue("Honey Bee"),
                "Ensures Queen Mellifera routes to Honey Bee Manager dialogue."
            ),
            (
                "Cheesemaking Dependency Baseline",
                scenario_cheese_baseline,
                "Tests cheese derivation from source-milk availability."
            ),
            (
                "Alien Milk + Cheesemaking",
                scenario_alien_cheese,
                "Tests Alien Cheese becoming available without separate cheese research."
            ),
            (
                "Lactation Labor Rule",
                scenario_lactation_labor,
                "Creates a lactating Female Goat to verify 0.5 Labor + milk production."
            ),
        ]

        for row, (label, command, help_text) in enumerate(scenario_specs):
            column = row % 2
            grid_row = row // 2
            holder = tk.LabelFrame(
                scenario_buttons,
                text=f" {label} ",
                bg=self.colors["panel"],
                fg=self.colors["text"],
                font=("Arial", 9, "bold"),
                padx=7,
                pady=7
            )
            holder.grid(
                row=grid_row,
                column=column,
                sticky="nsew",
                padx=4,
                pady=4
            )
            tk.Label(
                holder,
                text=help_text,
                bg=self.colors["panel"],
                fg=self.colors["text"],
                justify="left",
                wraplength=390
            ).pack(fill="x", pady=(0, 6))
            tk.Button(
                holder,
                text="Run Scenario",
                command=command,
                bg=self.colors["blue"],
                fg="white",
                font=("Arial", 9, "bold"),
                pady=5
            ).pack(fill="x")

        # ----------------------------------------------------
        # SHARED SELECTOR REFRESH
        # ----------------------------------------------------
        def refresh_all_selectors():
            rebuild_member_selector(
                editor_selector,
                editor_select_var,
                editor_map,
                include_managers=False
            )
            rebuild_member_selector(
                transform_selector,
                transform_select_var,
                transform_map,
                include_managers=False
            )
            rebuild_member_selector(
                dialogue_selector,
                dialogue_select_var,
                dialogue_map,
                include_managers=True
            )
            rebuild_member_selector(
                state_selector,
                state_select_var,
                state_map,
                include_managers=True
            )
            refresh_dialogue_route()

        controls = tk.Frame(qa, bg=self.colors["panel"])
        controls.pack(fill="x", padx=10, pady=(0, 10))
        tk.Button(
            controls,
            text="Refresh QA Selectors / State",
            command=lambda: (
                refresh_all_selectors(),
                refresh_research_status(),
                inspect_selected_member()
            ),
            bg=self.colors["cream"],
            fg=self.colors["dark_text"],
            font=("Arial", 9, "bold"),
            pady=5
        ).pack(side="left", fill="x", expand=True, padx=(0, 4))

        def close_qa():
            self.qa_window = None
            qa.destroy()

        tk.Button(
            controls,
            text="Close QA Toolkit",
            command=close_qa,
            bg=self.colors["orange"],
            fg="white",
            font=("Arial", 9, "bold"),
            pady=5
        ).pack(side="left", fill="x", expand=True, padx=(4, 0))

        qa.protocol("WM_DELETE_WINDOW", close_qa)

        refresh_all_selectors()
        refresh_research_status()
        inspect_selected_member()

    # ========================================================
    # SERUM
    # ========================================================

    def serum_cost(
        self
    ):
        return int(
            SERUM_BASE_COST
            * (
                1.35
                ** self.serums_purchased
            )
        )

    def buy_serum(
        self
    ):
        cost = (
            self.test_price(self.serum_cost())
        )

        if self.credits < cost:

            messagebox.showwarning(
                "Not Enough Credits",
                (
                    f"Need {cost} credits."
                )
            )

            return

        self.credits -= cost

        self.tf_serum += 1

        self.serums_purchased += 1

        self.update_ui()

    # ========================================================
    # SELL
    # ========================================================

    def sell_all_products(
        self
    ):
        total_credits = 0
        total_units = 0

        crafted_products = {
            data["product"]
            for data in self.job_definitions.values()
        }
        researched_products = {
            data["product"]
            for name, data in self.job_definitions.items()
            if name in self.researched_jobs
        }

        for resource, price in self.resource_prices.items():
            if (
                resource in crafted_products
                and resource not in researched_products
            ):
                continue
            if (
                resource in MILK_RESOURCES
                and not self.is_milk_resource_unlocked(resource)
            ):
                continue
            if resource in (
                "Cheese",
                "Goat Cheese",
                "Sheep Cheese",
                "Draconic Cheese",
                "Demonic Cheese",
                "Human Milk Cheese",
                "Alien Cheese",
                "Fowl Cheese",
                "Canine Cheese",
                "Drone Nutritional Block"
            ) and not self.is_cheese_unlocked(resource):
                continue

            reserve = int(self.resource_stores.get(resource, 0))
            amount = max(
                0,
                int(self.resources[resource]) - reserve
            )

            if amount > 0:
                self.resources[resource] -= amount
                self.record_resource_sale(resource, amount)
                total_credits += amount * price
                total_units += amount

        if total_units <= 0:
            messagebox.showinfo(
                "Nothing to Sell",
                "There are no whole harvested products to sell."
            )
            return

        self.credits += total_credits
        self.update_ui()

    def sell_resource(
        self,
        resource
    ):
        if (
            resource in MILK_RESOURCES
            and not self.is_milk_resource_unlocked(resource)
        ):
            messagebox.showwarning(
                "Lactation Resource Locked",
                "Research this species' Lactation project before selling this resource."
            )
            return

        if resource in (
            "Cheese",
            "Goat Cheese",
            "Sheep Cheese",
            "Draconic Cheese",
            "Demonic Cheese",
            "Human Milk Cheese",
            "Alien Cheese",
            "Fowl Cheese",
            "Canine Cheese",
            "Drone Nutritional Block"
        ) and not self.is_cheese_unlocked(resource):
            messagebox.showwarning(
                "Cheese Locked",
                "Unlock this cheese before selling it."
            )
            return

        reserve = int(self.resource_stores.get(resource, 0))
        amount = max(
            0,
            int(self.resources[resource]) - reserve
        )

        if amount <= 0:

            messagebox.showinfo(
                "Nothing to Sell",
                (
                    f"No whole units of {resource} are available above "
                    f"your Stores reserve of {reserve}."
                )
            )

            return

        self.resources[
            resource
        ] -= amount
        self.record_resource_sale(resource, amount)

        self.credits += (
            amount
            * self.resource_prices[
                resource
            ]
        )

        self.update_ui()

    # ========================================================
    # GAME LOOP
    # ========================================================

    def get_resource_rate(
        self,
        resource
    ):
        total = 0.0

        product_to_job = {
            data["product"]: name
            for name, data in self.job_definitions.items()
        }

        auto_farm_interval = self.get_auto_farm_interval()

        for member in self.farm_members:
            if (
                not getattr(member, "is_manager", False)
                and auto_farm_interval is None
            ):
                continue

            job_active = (
                member.job
                and member.job in self.researched_jobs
                and member.job in self.job_definitions
            )

            if resource in product_to_job:
                if (
                    job_active
                    and member.job == product_to_job[resource]
                ):
                    total += self.get_member_job_output_rate(member)
                continue

            raw_rate = self.get_member_raw_rates(member).get(
                resource,
                0.0
            )
            if (
                not getattr(member, "is_manager", False)
                and auto_farm_interval is not None
            ):
                raw_rate /= auto_farm_interval
            total += raw_rate

        return total


    def bimbosian_contact_ready(self):
        """True once the Man Milk trade has attracted Bimbosian attention."""
        if self.bimbosian_contact_unlocked:
            return False

        # A large stockpile can attract them immediately.
        if self.resources.get("Man Milk", 0) > 1000:
            return True

        # Otherwise they make contact after a full in-game week of production.
        if self.man_milk_production_start_day is not None:
            return (
                self.current_day
                >= self.man_milk_production_start_day + 7
            )

        return False

    def check_bimbosian_contact_event(self):
        if not self.bimbosian_contact_ready():
            return

        self.bimbosian_contact_unlocked = True
        self.bimbosian_event_discovered = True
        self.refresh_managers()
        self.show_bimbosian_contact_event()

    def show_bimbosian_contact_event(self):
        """Display the first-contact artwork until the player clicks it away."""
        if (
            self.bimbosian_event_window is not None
            and self.bimbosian_event_window.winfo_exists()
        ):
            self.bimbosian_event_window.lift()
            return

        window = tk.Toplevel(self.root)
        self.bimbosian_event_window = window
        window.title("A call from Beyond")
        window.configure(bg="black")
        window.transient(self.root)
        window.attributes("-topmost", True)

        try:
            image = self.load_screen_fit_photo(
                "Events/event_call_from_beyond.png",
                window.winfo_screenwidth() * 0.86,
                window.winfo_screenheight() * 0.70
            )
        except Exception:
            image = None

        if image is not None:
            label = tk.Label(
                window,
                image=image,
                bg="black",
                cursor="hand2"
            )
            label.image = image
            label.pack()
        else:
            label = tk.Label(
                window,
                text=(
                    "A call from Beyond\n\n"
                    "Queen Xilarxia of the Bimbosian Empire wants to make a deal."
                ),
                bg=self.colors["panel_dark"],
                fg=self.colors["text"],
                font=("Arial", 16, "bold"),
                padx=30,
                pady=30,
                cursor="hand2"
            )
            label.pack()

        dialogue_box = tk.Label(
            window,
            text=(
                "Greetings Earthling! We come in peace, "
                "We wish to trade for Man Milk!"
            ),
            bg=self.colors["panel_dark"],
            fg=self.colors["gold"],
            font=("Arial", 13, "bold"),
            wraplength=max(460, int(window.winfo_screenwidth() * 0.72)),
            justify="center",
            padx=18,
            pady=12,
            bd=3,
            relief="ridge",
            cursor="hand2"
        )
        dialogue_box.pack(fill="x", padx=8, pady=(6, 0))

        tk.Label(
            window,
            text="Click to continue",
            bg="black",
            fg="white",
            font=("Arial", 10, "bold"),
            pady=6
        ).pack(fill="x")

        def close_event(event=None):
            try:
                window.destroy()
            except tk.TclError:
                pass
            self.bimbosian_event_window = None
            self.refresh_managers()

        label.bind("<Button-1>", close_event)
        dialogue_box.bind("<Button-1>", close_event)
        window.bind("<Button-1>", close_event)
        window.protocol("WM_DELETE_WINDOW", close_event)
        window.update_idletasks()
        w = window.winfo_reqwidth()
        h = window.winfo_reqheight()
        x = max(0, (window.winfo_screenwidth() - w) // 2)
        y = max(0, (window.winfo_screenheight() - h) // 2)
        window.geometry(f"+{x}+{y}")

    def game_loop(
        self
    ):
        now = time.time()
        delta_time = now - self.last_tick
        self.last_tick = now

        if getattr(self, "_skip_active", False) or getattr(self, "game_paused", False):
            self.last_auto_sell = now
            self.root.after(100, self.game_loop)
            return

        # Keep the UI on a real-time timer. Only simulation work is scaled.
        remaining=min(5.0,max(0.0,delta_time))*getattr(self,"_live_speed",1)
        while remaining>1e-9:
            delta_time=min(1.0,remaining)
            remaining-=delta_time
            # Farm Plot crops grow in real time while the game is running.
            self.process_crop_growth(delta_time)
            if _exo.owned(self):_exo.o.advance(self, delta_time)

            if getattr(self,"_freeze_clock",False):
                # Keep the security revenue hook and visitor activity running.
                self.advance_day_clock(0.0)
                if self.visitor_owned:visitor_center.tick(self,delta_time)
            else:
                self.advance_day_clock(delta_time)

            # Transformed Managers retain continuous passive production.
            for member in self.farm_members:
                if getattr(member, "is_manager", False):
                    self.add_member_production(
                        member,
                        delta_time
                    )

            # Auto Farm mirrors Player Auto-Clicker: each trigger performs one
            # second-worth of production for every ordinary Farmhand.
            auto_farm_interval = self.get_auto_farm_interval()
            if auto_farm_interval is not None:
                self.auto_farm_elapsed += delta_time
                while self.auto_farm_elapsed >= auto_farm_interval:
                    for member in self.farm_members:
                        if not getattr(member, "is_manager", False):
                            self.add_member_production(
                                member,
                                1.0
                            )
                    self.auto_farm_elapsed -= auto_farm_interval
            else:
                self.auto_farm_elapsed = 0.0

            # Player Auto-Clicker performs the same one-tick harvest as a manual
            # portrait click, but never triggers the portrait animation.
            player_autoclick_interval = self.get_player_autoclick_interval()
            if (
                self.player_member is not None
                and player_autoclick_interval is not None
            ):
                self.player_autoclick_elapsed += delta_time
                while self.player_autoclick_elapsed >= player_autoclick_interval:
                    self.add_member_production(
                        self.player_member,
                        1.0
                    )
                    self.player_autoclick_elapsed -= player_autoclick_interval
            else:
                self.player_autoclick_elapsed = 0.0

            # Live Streaming Cameras generate continuous viewer revenue.
            if self.livestream_cameras_unlocked:
                livestream_earned = (
                    self.get_livestream_credit_rate_per_second()
                    * delta_time
                )
                self.credits += livestream_earned
                self.lifetime_livestream_credits += livestream_earned

            self._sale_elapsed=getattr(self,"_sale_elapsed",0.0)+delta_time
            if self._sale_elapsed>=1.0-1e-9:
                self.process_manager_auto_sell()
                self._sale_elapsed=max(0.0,self._sale_elapsed-1.0)
                self.last_auto_sell=now

        self.update_ui()

        self.check_achievements()
        self.check_bimbosian_contact_event()

        self.root.after(
            100,
            self.game_loop
        )

    # ========================================================
    # DISPLAY
    # ========================================================

    def update_ui(
        self
    ):
        self.refresh_player_production_display()
        _tf_rates = tf_live_grid.resource_snapshot(self)
        self.serum_label.config(
            text=str(
                self.tf_serum
            )
        )

        self.credit_label.config(
            text=
                self.format_number(
                    self.credits
                )
        )

        self.refresh_seed_upgrade_tab_visibility()
        self.refresh_special_seed_research_ui()
        self.refresh_crop_choice_states()

        if (
            getattr(self, "seed_shop_window", None) is not None
            and self.seed_shop_window.winfo_exists()
        ):
            self.refresh_seed_shop()

        if (
            hasattr(self, "bimbosian_hire_status_label")
            and self.is_bimbosian_hiring_unlocked()
        ):
            self.bimbosian_hire_status_label.config(
                text=(
                    f"Man Milk on hand: "
                    f"{self.format_number(self.resources.get('Man Milk', 0))}\n"
                    f"Day {self.current_day} Mothership Manifest"
                )
            )

        for (
            label,
            resource
        ) in [
            (
                self.cow_milk_label,
                "Cow Milk"
            ),
            (
                self.goat_milk_label,
                "Goat Milk"
            ),
            (
                self.sheep_milk_label,
                "Sheep Milk"
            ),
            (
                self.dragon_milk_label,
                "Dragon Milk"
            ),
            (
                self.demon_milk_label,
                "Demon Milk"
            ),
            (
                self.human_milk_label,
                "Human Milk"
            ),
            (
                self.alien_milk_label,
                "Alien Milk"
            ),
            (
                self.chicken_milk_label,
                "Chicken Milk"
            ),
            (
                self.dog_milk_label,
                "Dog Milk"
            ),
            (
                self.drone_fluid_label,
                "Drone Nutritional Fluid"
            ),
            (
                self.honey_label,
                "Honey"
            ),
            (self.goat_cheese_label, "Goat Cheese"),
            (self.sheep_cheese_label, "Sheep Cheese"),
            (self.draconic_cheese_label, "Draconic Cheese"),
            (self.demonic_cheese_label, "Demonic Cheese"),
            (self.human_milk_cheese_label, "Human Milk Cheese"),
            (self.alien_cheese_label, "Alien Cheese"),
            (self.fowl_cheese_label, "Fowl Cheese"),
            (self.canine_cheese_label, "Canine Cheese"),
            (self.drone_nutritional_block_label, "Drone Nutritional Block"),
            (
                self.egg_label,
                "Eggs"
            ),
            (
                self.wool_label,
                "Wool"
            ),
            (
                self.scale_label,
                "Scales"
            ),
            (
                self.feather_label,
                "Feathers"
            ),
            (
                self.labor_label,
                "Labor"
            ),
            (self.hay_label, "Hay"),
            (self.carrots_label, "Carrots"),
            (self.strawberries_label, "Strawberries"),
            (self.corn_label, "Corn"),
            (self.pumpkins_label, "Pumpkins"),
            (self.meat_label, "Meat"),
            (self.cloudberries_label, "Cloudberries"),
            (self.dragon_peppers_label, "Dragon Peppers"),
            (self.bimberries_label, "Bimberries"),
            (self.succuberries_label, "Succuberries")
        ] + [(label, resource) for resource, label in self.expansion_crop_labels.items()]:

            label.config(
                text=(
                    f"{self.format_number(self.resources[resource])}\n"
                    f"+{self.format_number(_tf_rates.get(resource, 0.0))}/sec"
                )
            )

        crop_resource_unlocks = {'Hay': 'Hay Grass', 'Carrots': 'Carrot', 'Strawberries': 'Strawberry', 'Corn': 'Corn', 'Pumpkins': 'Pumpkin', 'Meat': 'Vegetable Lamb', 'Cloudberries': 'Cloudberry', 'Dragon Peppers': 'Dragon Pepper', 'Bimberries': 'Bimberry', 'Succuberries': 'Succuberry', 'Mutatoes': 'Mutato', 'Wheat': 'Wheat', 'Cocoa Pods': 'Cocoa', 'Garlic': 'Garlic', 'Rice': 'Rice', 'Sunflower Seeds': 'Sunflower', 'Sugar Beets': 'Sugar Beet', 'Potatoes': 'Potato', 'Onions': 'Onion', 'Tomatoes': 'Tomato', 'Lettuce': 'Lettuce', 'Cucumbers': 'Cucumber'}
        for resource_name, crop_name in crop_resource_unlocks.items():
            if resource_name in self.stat_frames:
                self.set_header_resource_visible(
                    resource_name,
                    (
                        self.harvested_crops.get(crop_name, 0) > 0
                        or self.resources.get(resource_name, 0) > 0
                    )
                )

        if hasattr(self, "honey_label"):
            self.set_header_resource_visible(
                "Honey",
                self.honey_production_unlocked
            )
        if hasattr(self, "human_milk_label"):
            self.refresh_lactation_resource_ui()
        if hasattr(self, "alien_cheese_label"):
            self.set_header_resource_visible(
                "Alien Cheese",
                self.is_cheese_unlocked("Alien Cheese")
            )
        if hasattr(self, "fowl_cheese_label"):
            self.set_header_resource_visible(
                "Fowl Cheese",
                self.is_cheese_unlocked("Fowl Cheese")
            )
        if hasattr(self, "canine_cheese_label"):
            self.set_header_resource_visible(
                "Canine Cheese",
                self.is_cheese_unlocked("Canine Cheese")
            )
        if hasattr(self, "drone_nutritional_block_label"):
            self.set_header_resource_visible(
                "Drone Nutritional Block",
                self.is_cheese_unlocked("Drone Nutritional Block")
            )

        if hasattr(self, "player_transform_button"):
            player_option_available = (
                self.player_member is None
                and self.tf_serum >= 1
            )
            self.player_transform_button.config(
                state=("normal" if player_option_available else "disabled"),
                text=(
                    "Use 1 TF Serum on Yourself"
                    if player_option_available
                    else (
                        "Player Slot Occupied"
                        if self.player_member is not None
                        else "Need 1 TF Serum for Player"
                    )
                )
            )

        self.serum_cost_label.config(
            text=(
                "Next TF Serum\n"
                f"{self.test_price(self.serum_cost())} Credits"
            )
        )

        self.milking_upgrade_button.config(
            text=(
                "Milking Machines\n"
                "x2 Lactation Resources + Honey Production\n"
                f"Level "
                f"{self.milking_machine_level} | "
                f"Cost "
                f"{self.test_price(self.milking_machine_cost())}"
            )
        )

        self.shears_upgrade_button.config(
            text=(
                "Safety Shears\n"
                "x2 Wool Production\n"
                f"Level "
                f"{self.safety_shears_level} | "
                f"Cost "
                f"{self.test_price(self.safety_shears_cost())}"
            )
        )

        player_interval = self.get_player_autoclick_interval()
        player_autoclick_maxed = (
            player_interval is not None
            and player_interval <= 1.0
        )

        if self.player_autoclick_level <= 0:
            autoclick_speed_text = "Level 0 | Off"
        else:
            autoclick_speed_text = (
                f"Level {self.player_autoclick_level} | "
                f"1 click every {self.format_number(player_interval)} sec"
            )

        self.player_autoclick_upgrade_button.config(
            text=(
                "Player Auto-Clicker\n"
                "Automatically harvests the Player\n"
                f"{autoclick_speed_text}\n"
                + (
                    "MAX LEVEL"
                    if player_autoclick_maxed
                    else f"Next Cost {self.test_price(self.player_autoclick_cost())} Credits"
                )
            ),
            state=(
                "disabled"
                if self.player_member is None or player_autoclick_maxed
                else "normal"
            )
        )

        self.nesting_upgrade_button.config(
            text=f"Improved Nesting\nx2 Egg Production\nLevel {self.nesting_level} | Cost {self.test_price(self.nesting_cost())}"
        )
        self.scale_upgrade_button.config(
            text=f"Scale Polisher\nx2 Scale Production\nLevel {self.scale_polisher_level} | Cost {self.test_price(self.scale_polisher_cost())}"
        )
        self.output_upgrade_button.config(
            text=f"Farm Expansion\n+25% ALL Production\nLevel {self.farm_output_level} | Cost {self.test_price(self.farm_output_cost())}"
        )

        farmhand_count = self.get_apartment_occupancy()
        farmhand_capacity = self.get_farmhand_capacity()
        self.happiness_upgrade_button.config(
            text=(
                "Apartment\n"
                "+1 Farmhand capacity per upgrade\n"
                f"Apartment: {farmhand_count}/{farmhand_capacity} occupied\n"
                f"Level {self.comfortable_barn_level} | "
                f"Cost {self.test_price(self.comfortable_barn_cost())} Credits"
            )
        )
        self.refresh_apartment_summary()

        visitor_center.sync(self)
        self.update_volunteer_pool_ui()

        auto_farm_available = self.auto_farm_available()
        auto_farm_interval = self.get_auto_farm_interval()
        auto_farm_maxed = (
            auto_farm_interval is not None
            and auto_farm_interval <= 1.0
        )

        if not auto_farm_available and self.auto_farm_level <= 0:
            self.auto_farm_upgrade_button.config(
                text=(
                    "Auto Farm\n"
                    "LOCKED\n"
                    "Requires 1 Farmhand or a non-Player Manager"
                ),
                state="disabled"
            )
        else:
            if self.auto_farm_level <= 0:
                speed_text = "Level 0 | Off"
            else:
                speed_text = (
                    f"Level {self.auto_farm_level} | "
                    f"1 harvest every "
                    f"{self.format_number(auto_farm_interval)} sec"
                )

            self.auto_farm_upgrade_button.config(
                text=(
                    "Auto Farm\n"
                    "Automatically harvests all ordinary Farmhands\n"
                    f"{speed_text}\n"
                    + (
                        "MAX LEVEL"
                        if auto_farm_maxed
                        else f"Next Cost {self.test_price(self.auto_farm_cost())} Credits"
                    )
                ),
                state=("disabled" if auto_farm_maxed else "normal")
            )

        for species, button in self.species_room_buttons.items():
            unlocked = self.species_room_unlocks.get(species, False)
            button.config(
                text=(
                    f"{species} Room\n"
                    "+50% Happiness for this species\n"
                    + (
                        "UNLOCKED"
                        if unlocked
                        else f"Cost {self.test_price(self.species_room_cost(species))} Credits"
                    )
                ),
                state=("disabled" if unlocked else "normal")
            )

        self.demon_touch_upgrade_button.config(
            text=(
                "Demon's Touch\n"
                "+2 Man Milk generation\n"
                "to every Male Farmhand\n"
                "per level\n"
                f"Level {self.demon_touch_level} | "
                f"Cost {self.test_price(self.demons_touch_cost())}"
            ),
            state=(
                "normal"
                if self.man_milk_unlocked
                else "disabled"
            )
        )

        self.pineapple_treats_upgrade_button.config(
            text=(
                "Pineapple Treats\n"
                "+50% Protein Shake sell price\n"
                + (
                    f"UNLOCKED — Protein Shakes sell for "
                    f"{self.resource_prices['Protein Shake']} Credits"
                    if self.pineapple_treats_unlocked
                    else f"Cost {self.test_price(PINEAPPLE_TREATS_COST)} Credits"
                )
            ),
            state=(
                "disabled"
                if self.pineapple_treats_unlocked
                else "normal"
            )
        )

        livestream_count = self.get_livestream_farmhand_count()
        livestreamer_count = self.get_livestreamer_count()
        livestream_per_minute = (
            livestream_count
            * LIVESTREAM_CREDITS_PER_MINUTE_PER_FARMHAND
            + livestreamer_count
            * LIVESTREAMER_BONUS_CREDITS_PER_MINUTE
        )
        self.livestream_cameras_upgrade_button.config(
            text=(
                "Live Streaming Cameras\n"
                "10 Credits/min per Farmhand\n"
                "Livestreamer: +5 Credits/min each\n"
                + (
                    f"UNLOCKED — {livestream_count} Farmhands | "
                    f"{livestreamer_count} Livestreamers | "
                    f"+{livestream_per_minute} Credits/min"
                    if self.livestream_cameras_unlocked
                    else f"Cost {self.test_price(LIVESTREAM_CAMERAS_COST)} Credits"
                )
            ),
            state=(
                "disabled"
                if self.livestream_cameras_unlocked
                else "normal"
            )
        )

        if self.human_lactation_unlocked:
            self.human_lactation_upgrade_button.config(
                text=(
                    "Human Lactation\nUNLOCKED\n"
                    "Female Human Farmhands: Human Milk + 0.5 Labor\n"
                    "Human Milk Cheese available with Cheesemaking"
                ),
                state="disabled"
            )
        else:
            self.human_lactation_upgrade_button.config(
                text=(
                    "Human Lactation\n"
                    "Female Humans produce Human Milk + 0.5 Labor\n"
                    "Also unlocks Human Milk Cheese with Cheesemaking\n"
                    f"Cost {self.test_price(LACTATION_RESEARCH_COST)} Credits"
                ),
                state="normal"
            )

        for species, button in self.lactation_upgrade_buttons.items():
            data = LACTATION_RESEARCH[species]
            unlocked = self.lactation_unlocks.get(species, False)
            available = self.is_lactation_research_available(species)
            resource = data["resource"]
            cheese_name = SPECIES_CHEESE_BY_FORM.get(species)

            if unlocked:
                detail = (
                    f"Female {species} Farmhands: {resource} + 0.5 Labor"
                )
                if cheese_name:
                    detail += f"\n{cheese_name} available with Cheesemaking"
                button.config(
                    text=f"{data['name']}\nUNLOCKED\n{detail}",
                    state="disabled"
                )
            elif not available:
                button.config(
                    text=(
                        f"{data['name']}\nLOCKED\n"
                        f"Unlock the {species} form first"
                    ),
                    state="disabled"
                )
            else:
                detail = f"Female {species} Farmhands produce {resource} + 0.5 Labor"
                if cheese_name:
                    detail += f"\nAlso unlocks {cheese_name} with Cheesemaking"
                button.config(
                    text=(
                        f"{data['name']}\n{detail}\n"
                        f"Cost {self.test_price(LACTATION_RESEARCH_COST)} Credits"
                    ),
                    state="normal"
                )

        if self.honey_production_unlocked:
            self.honey_production_upgrade_button.config(
                text="Honey Production\nUNLOCKED\nHoney Bee form available",
                state="disabled"
            )
        else:
            self.honey_production_upgrade_button.config(
                text=f"Honey Production\nUnlock Honey Bee + Honey\nCost {self.test_price(2000)} Credits",
                state="normal"
            )

        self.sheep_dogs_upgrade_button.config(
            text=(
                "Sheep Dogs\n"
                "Unlocks Male + Female Sheep Dog Farmhands\n"
                "Each: +5% Happiness to all Farmhands\n"
                "+5% Cow/Chicken/Sheep/Goat resource production\n"
                + ("UNLOCKED" if self.sheep_dogs_unlocked else f"Cost {self.test_price(2000)} Credits")
            ),
            state=("disabled" if self.sheep_dogs_unlocked else "normal")
        )

        if self.farm_drone_unlocked:
            self.farm_drone_upgrade_button.config(
                text=(
                    "Farm Drone\nUNLOCKED\n"
                    "Latex Drone form + Drone desired forms available"
                ),
                state="disabled"
            )
        else:
            self.farm_drone_upgrade_button.config(
                text=(
                    "Farm Drone\n"
                    "Unlock Male/Female Latex Drones\n"
                    "200 Happiness • Produces Labor\n"
                    "+5% production to every other character per Drone\n"
                    f"Cost {self.test_price(FARM_DRONE_COST)} Credits"
                ),
                state="normal"
            )

        drone_count = self.get_species_farmhand_count("Latex Drone")
        drone_capacity = self.get_drone_warehouse_capacity()
        if not self.farm_drone_unlocked:
            self.drone_warehouse_upgrade_button.config(
                text=(
                    "Drone Warehouse\nLOCKED\n"
                    "Requires Farm Drone"
                ),
                state="disabled"
            )
        else:
            self.drone_warehouse_upgrade_button.config(
                text=(
                    "Drone Warehouse\n"
                    "+50 Latex Drone housing\n"
                    f"Drones: {drone_count}/{drone_capacity} specialized slots\n"
                    f"Warehouses: {self.drone_warehouse_level} | "
                    f"Cost {self.test_price(DRONE_WAREHOUSE_COST)} Credits"
                ),
                state="normal"
            )

        bee_count = self.get_species_farmhand_count("Honey Bee")
        bee_capacity = self.get_hive_capacity()
        if not self.honey_production_unlocked:
            self.hive_upgrade_button.config(
                text=(
                    "Hive\nLOCKED\n"
                    "Requires Honey Production"
                ),
                state="disabled"
            )
        else:
            self.hive_upgrade_button.config(
                text=(
                    "Hive\n"
                    "+50 Honey Bee housing\n"
                    f"Bees: {bee_count}/{bee_capacity} specialized slots\n"
                    f"Hives: {self.hive_level} | "
                    f"Cost {self.test_price(HIVE_COST)} Credits"
                ),
                state="normal"
            )

        if self.pretty_uniforms_unlocked:
            self.pretty_uniform_upgrade_button.config(
                text=(
                    "Pretty Uniform\nUNLOCKED\n"
                    "Pink • Blue • Lavender available in Items"
                ),
                state="disabled"
            )
        elif not self.livestream_cameras_unlocked:
            self.pretty_uniform_upgrade_button.config(
                text=(
                    "Pretty Uniform\nLOCKED\n"
                    "Requires Live Streaming Cameras"
                ),
                state="disabled"
            )
        else:
            self.pretty_uniform_upgrade_button.config(
                text=(
                    "Pretty Uniform\nUnlock 3 colors in Items\n"
                    "+50% Livestreamer job earnings when worn\n"
                    f"Cost {self.test_price(2500)} Credits"
                ),
                state="normal"
            )

        self.refresh_cheese_unlock_ui()


        reading_level = max(0, min(10, self.reading_material_level))
        reading_bonus = reading_level * 10
        self.reading_material_upgrade_button.config(
            text=(
                "Reading Material\n"
                + (
                    "MAX LEVEL — Man Milk +100%"
                    if reading_level >= 10
                    else (
                        f"Level {reading_level}/10 — Man Milk +{reading_bonus}%\n"
                        f"Next: +{reading_bonus + 10}% | "
                        f"Cost {self.test_price(self.reading_material_cost())} Credits"
                    )
                )
            ),
            state=(
                "disabled"
                if reading_level >= 10
                else "normal"
            )
        )

        milker_level = max(0, min(10, self.man_milker_level))
        milker_bonus = milker_level * 10
        self.man_milker_upgrade_button.config(
            text=(
                "Man Milker\n"
                + (
                    "LOCKED — Requires Man Milk Production"
                    if not self.man_milk_unlocked
                    else "MAX LEVEL — Man Milk +100%"
                    if milker_level >= 10
                    else (
                        f"Level {milker_level}/10 — Man Milk +{milker_bonus}%\n"
                        f"Next: +{milker_bonus + 10}% | "
                        f"Cost {self.test_price(self.man_milker_cost())} Credits"
                    )
                )
            ),
            state=(
                "disabled"
                if not self.man_milk_unlocked or milker_level >= 10
                else "normal"
            )
        )

        self.man_milk_upgrade_button.config(
            text=(
                "Man Milk Production\n"
                + (
                    "UNLOCKED — Male Farmhands produce Man Milk "
                    "and gain +10 Happiness"
                    if self.man_milk_unlocked
                    else (
                        "Unlock Man Milk for all Male Farmhands\n"
                        f"+10 Happiness to Male Farmhands | Cost {self.test_price(1000)}"
                    )
                )
            ),
            state=(
                "disabled"
                if self.man_milk_unlocked
                else "normal"
            )
        )

        if self.man_milk_unlocked:
            self.man_milk_label.config(
                text=(
                    f"{self.format_number(self.resources['Man Milk'])}\n"
                    f"+{self.format_number(_tf_rates.get('Man Milk', 0.0))}/sec"
                )
            )

        definitions = self.get_gift_item_definitions()
        for item_name, button in self.item_buttons.items():
            data = definitions[item_name]
            description = data.get(
                "description",
                f"+{data.get('happiness', 0)} Happiness"
            )
            is_uniform_locked = (
                data.get("requires_pretty_uniforms", False)
                and (
                    not self.livestream_cameras_unlocked
                    or not self.pretty_uniforms_unlocked
                )
            )
            button.config(
                text=(
                    f"{item_name}\n"
                    f"{description}\n"
                    + (
                        "LOCKED — requires Live Streaming Cameras + Pretty Uniform upgrade"
                        if is_uniform_locked
                        else (
                            f"Cost: {self.test_price(data['cost'])} Credits\n"
                            f"Owned: {self.item_inventory.get(item_name, 0)}"
                        )
                    )
                ),
                state=("disabled" if is_uniform_locked else "normal")
            )

        for job_name, widgets in self.job_buttons.items():
            label, button = widgets
            data = self.job_definitions[job_name]
            assigned = sum(
                1
                for member in self.farm_members
                if member.job == job_name
            )

            label.config(
                text=(
                    f"{job_name}\n"
                    f"{data['input_amount']} {data['source']} -> "
                    f"1 {data['product']} | Assigned: {assigned}\n"
                    + (
                        f"Ready: {int(self.resources[data['source']])}/"
                        f"{data['input_amount']} {data['source']}"
                        if assigned > 0
                        else ""
                    )
                )
            )

            if job_name in self.researched_jobs:
                button.config(
                    text="RESEARCHED — assign on Farmhand card",
                    state="disabled"
                )
            else:
                button.config(
                    text=f"Research — {self.test_price(data['cost'])} Credits",
                    state="normal"
                )

        livestreamer_assigned = self.get_livestreamer_count()
        self.livestreamer_job_label.config(
            text=(
                "Livestreamer\n"
                "+5 Credits/min to Live Streaming Cameras | "
                f"Assigned: {livestreamer_assigned}"
            )
        )
        self.livestreamer_job_button.config(
            text=(
                "UNLOCKED — assign on Farmhand card"
                if self.livestream_cameras_unlocked
                else "LOCKED — purchase Live Streaming Cameras"
            ),
            state="disabled"
        )

        self.refresh_job_unlock_ui()
        self.refresh_purchase_option_visibility()

        crafted_labels = {
            "Sweater": self.sweater_label,
            "A Dozen Eggs": self.dozen_eggs_label,
            "Cheese": self.cheese_label,
            "Protein Shake": self.protein_shake_label,
            "Jewelry": self.jewelry_label
        }

        for product, label in crafted_labels.items():
            label.config(
                text=(
                    f"{self.format_number(self.resources[product])}\n"
                    f"+{self.format_number(_tf_rates.get(product, 0.0))}/sec"
                )
            )

        if hasattr(self, "sell_resource_buttons"):
            honey_button = self.sell_resource_buttons.get("Honey")
            if honey_button is not None:
                if self.honey_production_unlocked:
                    if not honey_button.winfo_manager():
                        honey_button.pack(
                            fill="x",
                            padx=12,
                            pady=5
                        )
                else:
                    honey_button.pack_forget()

        if hasattr(self, "sell_resource_buttons"):
            crop_sell_unlocks = {'Hay': 'Hay Grass', 'Carrots': 'Carrot', 'Strawberries': 'Strawberry', 'Corn': 'Corn', 'Pumpkins': 'Pumpkin', 'Meat': 'Vegetable Lamb', 'Cloudberries': 'Cloudberry', 'Dragon Peppers': 'Dragon Pepper', 'Bimberries': 'Bimberry', 'Succuberries': 'Succuberry', 'Mutatoes': 'Mutato', 'Wheat': 'Wheat', 'Cocoa Pods': 'Cocoa', 'Garlic': 'Garlic', 'Rice': 'Rice', 'Sunflower Seeds': 'Sunflower', 'Sugar Beets': 'Sugar Beet', 'Potatoes': 'Potato', 'Onions': 'Onion', 'Tomatoes': 'Tomato', 'Lettuce': 'Lettuce', 'Cucumbers': 'Cucumber'}
            for resource_name, crop_name in crop_sell_unlocks.items():
                button = self.sell_resource_buttons.get(resource_name)
                if button is None:
                    continue
                if self.harvested_crops.get(crop_name, 0) > 0:
                    if not button.winfo_manager():
                        button.pack(
                            fill="x",
                            padx=12,
                            pady=5
                        )
                else:
                    if button.winfo_manager():
                        button.pack_forget()

        total_sell_value = 0

        researched_products = {
            data["product"]
            for name, data in self.job_definitions.items()
            if name in self.researched_jobs
        }

        for resource, button in self.sell_resource_buttons.items():
            if (
                resource in MILK_RESOURCES
                and not self.is_milk_resource_unlocked(resource)
            ):
                continue
            crafted_products = {
                data["product"]
                for data in self.job_definitions.values()
            }
            if (
                resource in crafted_products
                and resource not in researched_products
            ):
                continue
            if resource in (
                "Cheese",
                "Goat Cheese",
                "Sheep Cheese",
                "Draconic Cheese",
                "Demonic Cheese",
                "Human Milk Cheese",
                "Alien Cheese",
                "Fowl Cheese",
                "Canine Cheese",
                "Drone Nutritional Block"
            ) and not self.is_cheese_unlocked(resource):
                continue

            reserve = int(self.resource_stores.get(resource, 0))
            whole_amount = max(
                0,
                int(self.resources[resource]) - reserve
            )
            price = self.resource_prices[resource]
            value = whole_amount * price
            total_sell_value += value

            button.config(
                text=(
                    f"Sell All {resource}\n"
                    f"{whole_amount} available\n"
                    f"{price} Credits each | Value {value}"
                )
            )

        self.sell_all_value_label.config(
            text=(
                f"Total sell value: {total_sell_value} Credits"
            )
        )
        self.pin_sell_all_to_top()
        self.refresh_farm_plot_research_ui()
        self.refresh_farm_plot_unlock_ui()
        self.refresh_harvesting_job_ui()

    def format_number(
        self,
        number
    ):
        number = float(
            number
        )

        suffixes = [
            "",
            "K",
            "M",
            "B",
            "T",
            "Qa",
            "Qi"
        ]

        index = 0

        while (
            abs(number) >= 1000
            and
            index < len(suffixes) - 1
        ):

            number /= 1000

            index += 1

        if index == 0:

            if number.is_integer():

                return str(
                    int(number)
                )

            return (
                f"{number:.1f}"
            )

        return (
            f"{number:.2f}"
            f"{suffixes[index]}"
        )

import advertising_studio
advertising_studio.install(TransFarmGame)
import advertising_journal
advertising_journal.install(TransFarmGame)


# ============================================================
# START
# ============================================================

from fabricator import install as install_fabricator
install_fabricator(TransFarmGame)

# Tori Tutorial v6
def lessons(g):
    steps=[
      ('Time and pause',g.pause_button.master,'First up, the farm clock! Press Space to pause or resume. This tour pauses the clock for you. Use Options to save, load or replay the tour.',None),
      ('Farm resources',g.resource_header_canvas,'Here’s your stash of TF Serum and credits! Product totals show what you have stored. The rate beneath each product shows how quickly it accumulates.',None),
      ('Your character',g.player_area,'Use the player slot to set up your character. Once you have a character, check their production and happiness here. Click their portrait to harvest.',None),
      ('Willing volunteers',g.volunteer_canvas,'Let’s meet the volunteers! Click a portrait to see their story and preferences. If the list is empty, wait for the next day or use your weekly reshuffle.',None),
      ('Desired gender and form',g.volunteer_detail_canvas,'Choosing a desired gender that differs from the original grants +50 Happiness. Matching the Desired Form adds another +50. Both bonuses can apply together.',None),
      ('Weekly reshuffle',g.volunteer_reshuffle_button,'Replace the available volunteers once per week. Recruit anyone you want to keep before reshuffling.',None),
      ('Housing',g.apartment_summary_frame,'Room for one more? Check for a free apartment slot before recruiting. Expand housing in Upgrades. Hives house Honey Bees and Drone Warehouses house Latex Drones first.',None),
      ('Transformation Barn',g.player_transform_button.master,'Select a volunteer, choose a form and a resulting gender, then review the bonus. Leave both gender boxes clear to keep the original when allowed. Confirming a hire costs one TF Serum.',None),
      ('Farmhand residents',g.member_canvas,'Meet your crew! New Farmhands appear here. Click a portrait to harvest, or use the card to chat and give gifts. Scroll through the roster to find other residents.',None)]
    for name,description in [
      ('Supply','Running low on TF Serum? Stock up here! Check the next price before spending credits, then return to the Barn to recruit.'),
      ('Upgrades','Research new systems and expand your farm. Look here for more housing when the apartment indicator is full.'),
      ('Jobs','Assign eligible Farmhands to available work. Research can unlock more jobs, including Fabricator Operator.'),
      ('Managers','Review manager costs and abilities. Hire a manager to help automate work for their species.'),
      ('Items','Review available items and their effects. Use a resident’s Give button to choose a gift for that Farmhand.'),
      ('Sell','Turn stored products into credits. Keep enough materials for the recipes and research you plan to use.')]:
        steps.append((name,(g.tabs[name],g.right_content),description,name))
    if g.is_bimbosian_hiring_unlocked():
        steps.append(('Hire',g.bimbosian_hire_tab_button,'Open Hire to review the available Bimbosian offers from the Mothership.',None))
    if g.farm_plot_unlocked:
        steps.append(('Farm Plots',g.center_crops_page,'Choose seeds, plant them in available plots and harvest mature crops for sale or crafting.','Farm Plots'))
    if g.fabricator['unlocked']:
        text=('Charge builds over time and each recipe spends its listed cost. Five lights represent 240 charge. You can store more.' if g.fabricator['upgraded'] else 'Each craft uses one of five daily uses. Both meters refill at the start of the next day.')
        steps.append(('Fabricator',g.fab_page,'Select a recipe, load ingredients and collect the finished item from the chamber. '+text,'Fabricator'))
    steps.append(('Farm journal',g.journal_button,'One last tip! Your journal keeps track of discoveries, products and research. Replay this tour anytime from Options → Tori Tutorial Game Start.',None))
    return steps

WELCOME = [
    "Hey! I am 2-Torial, you can call me Tori! Welcome to the Trans Farm Demo! A slightly kinky transformation themed farming idle game!",
    "Currently made entirely from AI from the ideas of my Creator! Now it wont be like this forever, the full release will be made entirely by human hands!",
    "Aside from some coding work, but all art and music will be made by people!",
    "This game is for adults only for subject matter inferred! Enjoy responsibly!\nNow lets get on with the Tutorial!"
]
REFRESHER = "Need a refresher or just looking to see a cute bot again? Here we go!"
FAREWELL = "Well thats all for now! Now lets get on to farming!"

MANAGEMENT_POSES={'Supply':'point','Upgrades':'up','Jobs':'present',
                  'Managers':'point','Items':'up','Sell':'present'}

def tori_pose(W,H,rect,w,h,sw,sh,page=None):
    if page in MANAGEMENT_POSES:
        x,y,r,b=rect
        pose=MANAGEMENT_POSES[page]
        side=1 if x>=W-r else -1
        left=x-w-12 if side==1 else r+12
        left=max(0,min(W-w,left))
        # Aim toward the upper portion of the active panel, clear of its border.
        offset={'point':.165,'up':.08,'present':.25}[pose]
        aim=y+min((b-y)*.36,190)
        tip=(h-sh)/2+sh*offset
        top=round(aim-tip+(55 if pose=='up' else 0))
        return left,max(0,min(H-h,top)),pose,side

    # Position the card so a ray from the illustrated fingertip hits the target.
    x,y,r,b=rect
    choices=[]
    for side in (-1,1):
        for pose,fx,fy,slope in [('point',.99,.165,-.04),('up',.99,.08,-.72),('down',.99,.50,1.15)]:
            tipx=w-12-sw*(1-fx) if side==1 else 12+sw*(1-fx)
            tipy=(h-sh)/2+sh*fy
            for left in [x-w-12,r+12,(x+r-w)/2,(x+r)/2-w-70,(x+r)/2+70,8,W-w-8]:
                left=max(0,min(W-w,round(left)))
                for tx in [x+min(12,(r-x)/2),(x+r)/2,r-min(12,(r-x)/2)]:
                    dist=(tx-left-tipx)*side
                    for ty in [(y+b)/2,y+8,b-8]:
                        top=max(0,min(H-h,round(ty-tipy-slope*dist)))
                        overlap=max(0,min(r+5,left+w)-max(x-5,left))*max(0,min(b+5,top+h)-max(y-5,top))
                        hit=top+tipy+slope*dist
                        error=max(0,y-hit,hit-b)+max(0,10-dist)
                        cost=overlap*3+error*100+abs(dist)*.25+abs(hit-(y+b)/2)*.15
                        choices.append((cost,left,top,pose,side))
    return min(choices)[1:]

def tori_art():
    from PIL import Image
    names = {'peace':'peace.png', 'point':'point_right.png', 'up':'point_up.png',
             'present':'present.png', 'down':'point_down.png'}
    images = {}
    for key, filename in names.items():
        path = os.path.join(ASSET_DIR, 'Tori', filename)
        try:
            with Image.open(path) as im:
                images[key] = im.convert('RGBA')
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            print('Tori artwork unavailable:', path, error)
    fallback = images.get('peace') or images.get('present') or next(iter(images.values()), None)
    if fallback is None:
        fallback = Image.new('RGBA', (64, 96), (0, 0, 0, 0))
    return {key: images.get(key, fallback) for key in names}

def tori_script():
    path = os.path.join(DATA_DIR,'Tutorial','Tori.txt')
    blocks = {}
    try:
        with open(path,encoding='utf-8-sig') as stream:
            section=None
            for line in stream:
                line=line.rstrip()
                if line.startswith('[') and line.endswith(']'):
                    section=line[1:-1].strip()
                    blocks[section]=[]
                elif section and not line.startswith('#'):
                    blocks[section].append(line)
    except (OSError,UnicodeError) as exc:
        print('Using built-in Tori dialogue:',exc)
        return {}
    result={}
    for key,lines in blocks.items():
        title,_,body='\n'.join(lines).strip().partition('\n')
        if title.strip() and body.strip():
            result[key]=(title.strip(),body.strip())
    return result

def tori_pages(g,replay):
    script=tori_script()
    key='Replay' if replay else 'Welcome'
    title,body=script.get(key,('Hello again!',REFRESHER) if replay else ('Welcome to Trans Farm!','\n---\n'.join(WELCOME)))
    intro=[s.strip() for s in body.split('\n---\n') if s.strip()] or ([REFRESHER] if replay else WELCOME)
    pages=[(title,None,t,None) for t in intro]
    for name,target,text,page in lessons(g):
        key=name
        if name=='Fabricator':
            key='Fabricator upgraded' if g.fabricator['upgraded'] else 'Fabricator basic'
        heading,dialogue=script.get(key,(name,text))
        pages.append((heading,target,dialogue,page))
    title,body=script.get('Farewell',('You’re ready!',FAREWELL))
    pages.append((title,None,body,None))
    return intro,pages

import upgrade_tours

import tori_overlay

class ToriTour:
    def __init__(self,g,replay,feature=None,index=0):
        self.feature, self.deferred, self.started = feature, False, False
        self.g=g
        self.root=r=g.root
        self.art=tori_art()
        self.photos={}
        self.intro,self.steps=upgrade_tours.pages(g,feature) if feature else tori_pages(g,replay)
        self.old=(g.current_center_page,g.left_recruitment_tab,next((n for n in g.tabs if getattr(g,n.lower()+'_tab').winfo_manager()),'Supply'),g.game_paused,r.focus_get())
        self.i=index
        self.job=None
        self.edges=[]
        self.last=None
        bg='#29203e'
        tori_overlay.setup(self,r)
        box,panel=self.box,self.dialog
        self.counter=tk.Label(panel,bg=bg,fg='#76f5ff',font=('Arial',10,'bold'))
        self.counter.pack(anchor='w')
        self.title=tk.Label(panel,bg=bg,fg='#ffb6e0',font=('Arial',15,'bold'))
        self.title.pack(anchor='w',pady=(5,4))
        self.body=tk.Label(panel,bg=bg,fg='#fff9f2',font=('Arial',11),justify='left',wraplength=330)
        self.body.pack(anchor='w',pady=(0,12))
        row=tk.Frame(panel,bg=bg);row.pack(fill='x',side='bottom')
        def button(text,cmd,side,color):
            w=tk.Button(row,text=text,command=cmd,font=('Arial',10,'bold'),relief='flat',bg=color,fg='white',padx=10,pady=5,cursor='hand2')
            w.pack(side=side,padx=3)
            return w
        button('Skip',self.close,'left','#57466c')
        if feature:button('Later',lambda:upgrade_tours.later(self),'left','#554d8a')
        self.next=button('Next  ›',lambda:self.move(1),'right','#a03783')
        self.back=button('‹  Back',lambda:self.move(-1),'right','#554d8a')
        for widget in (self.bot,self.title,self.body):
            widget.config(cursor='hand2')
            widget.bind('<Button-1>',lambda event:self.move(1))
        for key,func in [('Escape',self.close),('Left',lambda:self.move(-1)),('Right',lambda:self.move(1)),('Return',lambda:self.move(1))]:
            for widget in [box,*row.winfo_children()]:
                widget.bind('<'+key+'>',lambda event,fn=func:(fn(),'break')[1])
        self.edges=[tk.Frame(r,bg='#50efff') for _ in range(4)]
        try:
            if not g.game_paused:g.toggle_game_pause()
            if not feature:
                g.show_left_recruitment_tab('Volunteers')
                g.show_center_page('Farmhands')
            self.move(0)
            box.grab_set()
            self.started=True
        except Exception:
            self.close()
            raise

    def move(self,d):
        self.i=max(0,self.i+d)
        if self.i>=len(self.steps):return self.close()
        name,target,text,page=self.steps[self.i]
        g=self.g
        center=upgrade_tours.feature_page(self.feature) if self.feature else (page if page in ('Fabricator','Farm Plots') else 'Farmhands')
        if g.current_center_page!=center:g.show_center_page(center)
        if page in g.tabs:g.show_tab(page)
        self.page=page
        self.targets=() if target is None else (target if isinstance(target,tuple) else (target,))
        self.title.config(text=name)
        self.counter.config(text='♥  2-Torial   /   Tori     •     '+(f'{self.i+1-len(self.intro)} of {len(self.steps)-len(self.intro)-1}' if target is not None else ('Ready!' if self.i==len(self.steps)-1 else f'Hello  {self.i+1}/{len(self.intro)}')))
        if self.feature:
            self.counter.config(text=f"Tori · {self.feature} · {self.i+1}/{len(self.steps)}")
        self.body.config(text=text)
        self.back.config(state='normal' if self.i else 'disabled')
        self.next.config(text=('Done' if self.feature else 'Farm! ♥') if self.i==len(self.steps)-1 else 'Next  ›')
        if self.job is not None:self.root.after_cancel(self.job)
        self.root.update_idletasks()
        self.layout()
        self.root.update_idletasks()
        self.box.focus_set()

    def layout(self):
        tori_overlay.layout(self,tori_pose)

    def close(self):
        if not self.box.winfo_exists():return
        if self.job is not None:self.root.after_cancel(self.job)
        upgrade_tours.remember(self)
        if not self.feature:
            _mark_intro_seen()
        self.box.grab_release()
        for item in self.edges+[self.box]:item.destroy()
        center,left,tab,paused,focus=self.old
        g=self.g
        g._guided_tour=None
        try:
            g.show_tab(tab)
            if left!=g.left_recruitment_tab:g.show_left_recruitment_tab(left)
            if center!=g.current_center_page:g.show_center_page(center)
        finally:
            if g.game_paused!=paused:g.toggle_game_pause()
            if focus and focus.winfo_exists():focus.focus_set()

def start_farm_tutorial(game,replay=True):
    if getattr(game,'_guided_tour',None) is None:
        game._guided_tour=ToriTour(game,replay)
def _intro_flag():
    return os.path.join(DATA_DIR,'tori_intro_seen.flag')

def _mark_intro_seen():
    try:
        with open(_intro_flag(),'w',encoding='utf-8') as out:
            out.write('Tutorial completed or skipped')
    except OSError as exc:
        print('Tutorial flag:',exc)

def _start_tori(game,reset=False):
    if getattr(game,'_guided_tour',None) is not None:
        return
    if game.root.grab_current() is not None:
        tf_panels.notice(game,'Tori','Close the current dialog and try again.')
        return
    if reset:
        try:
            os.remove(_intro_flag())
        except FileNotFoundError:
            pass
        except OSError as exc:
            tf_panels.notice(game,'Tori',f'Could not reset Tori. {exc}')
            return
        upgrade_tours.progress(game).clear()
    start_farm_tutorial(game,replay=False)

def _first_tour(game):
    if os.path.isfile(_intro_flag()) or getattr(game,'_guided_tour',None) is not None:
        return
    if not game.root.winfo_viewable() or game.root.grab_current() is not None:
        game.root.after(300,lambda:_first_tour(game))
        return
    _start_tori(game)


# Trans-Farm Visitor Center 1.1
import sys, visitor_center
# BEGIN TRANS-FARM GIFT SHOP EXPANSION
from gift_shop import live_shop as _gift_shop_live, inventory_repair as _gift_shop_repair
_gift_shop_live.install(visitor_center)
visitor_center.connect(sys.modules[__name__])
_gift_shop_repair.install(TransFarmGame)
# END TRANS-FARM GIFT SHOP EXPANSION
import magazine_balance as magazine_balance  # Approved magazine balance
magazine_balance.install(TransFarmGame)
import manager_specializations as manager_specs  # Manager redesign test
manager_specs.install(TransFarmGame)
import manager_paging  # Manager UI pagination test
manager_paging.install(TransFarmGame, MANAGERS, QUEEN_HIRE_MAN_MILK)

import rain_manager  # Rain manager test
rain_manager.install(TransFarmGame, MANAGERS)


# BEGIN TRANS-FARM SECURITY UPDATE
import sys as _tf_security_sys
from pathlib import Path as _TF_SECURITY_PATH
_tf_security_dir = str(_TF_SECURITY_PATH(__file__).resolve().parent / "SecurityUpdate")
if _tf_security_dir not in _tf_security_sys.path:
    _tf_security_sys.path.insert(0, _tf_security_dir)
import security_integration
import security_tutorial
security_integration.install(_tf_security_sys.modules[__name__])
security_tutorial.install(_tf_security_sys.modules[__name__])
# BEGIN TRANS-FARM SECURITY ARTWORK
import security_artwork
security_artwork.install(_tf_security_sys.modules[__name__])
# END TRANS-FARM SECURITY ARTWORK
# END TRANS-FARM SECURITY UPDATE

if __name__ == "__main__":
    upgrade_tours.install(TransFarmGame)
    import farm_commission_rack
    tf_live_grid.install_rack(farm_commission_rack)
    tf_panels.install(TransFarmGame,security_artwork,advertising_journal)
    tf_panels.upgrade_notices(advertising_studio,visitor_center,security_integration)
    import tf_visits
    tf_visits.install(security_integration)
    import cover_recruits
    cover_recruits.install(TransFarmGame, FarmMember, security_integration)

    _exo.install(TransFarmGame,security_integration,upgrade_tours)
    root = tk.Tk()

    try:

        TransFarmGame(
            root
        )

        root.mainloop()

    except Exception as error:

        messagebox.showerror(
            "Trans-Farm Startup Error",
            str(error)
        )

        raise

# TRANS_FARM_CROP_EXPANSION_11_V1
