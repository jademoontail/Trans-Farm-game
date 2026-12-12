TRANS-FARM   /   ADVERTISING STUDIO   •   1.0

INSTALL ON WINDOWS
Close Trans-Farm, extract the full ZIP, and double-click Install.bat.
Choose the folder containing trans_farm.py and assets. Launch your game
normally, not through a Preview_Advertising script. Requires Python 3.9+
with Tk. Pillow is optional. This updates the Python game, not a compiled EXE.
The installer backs up the main script under Trans-Farm Update Backups.
To undo, restore the original trans_farm.py from the first installation backup.
Keep edited artwork and data. Reinstalling preserves them and restores missing
stock files. The installer never edits saves. Back up a save before testing.

PLAY
Upgrades > Farmhands > Advertising Studio. Confirm the one-time purchase.
The Advertising tab appears beside the other center tabs. Existing farms
start locked. The test preview used separate saves and demo balances.
Film an ad once, then launch it. All charges now use farm credits.
Weekly campaigns last through day 7, 14, 21, etc. Job Fair adds people today.
Permanent campaigns need no renewals. Details explains the selected campaign.
Live lists active campaigns. Locked campaigns stay hidden.

EDIT
data/Advertising/studio.json holds the upgrade name and cost.
assets/Advertising/upgrade.png is the TV. office.png is the room.
All poster PNGs are in assets/Advertising/campaigns.
Each ad is one UTF-8 JSON file under data/Advertising/campaigns.
Close and restart the game to reload changes.

ADD AN AD WITHOUT PYTHON
1. Copy a .template from data/Advertising into its campaigns folder.
   Use cow for a form, trans_cow for a changed-gender form, got_man_milk
   for sales, job_fair for extra volunteers or boobees for a combination.
2. Rename the copy to a unique filename such as egg_sale.json. Turn on
   file extensions in Explorer so it does not end in .txt or .template.
3. Set a unique id. Never reuse or rename an existing id, since it links to
   saved purchases. Set title and order (lower numbers show first).
4. Add a square PNG, ideally 480 x 480, to assets/Advertising/campaigns.
   Set image to its filename. An optional alternate uses the same folder.
5. Set costs, requirements and effects, then restart and search for the title.

Example for an existing game product
{
  "id": "egg_sale",
  "order": 250,
  "title": "Farm Fresh Eggs",
  "image": "egg_sale.png",
  "film_cost": 500,
  "run_cost": 100,
  "duration": "weekly",
  "requires": [],
  "effects": {"product": "Eggs", "price_bonus": 1}
}

Use weekly or permanent. All requires entries must be true. Use [] for none.
Examples include honey_production_unlocked, man_milk_unlocked,
bimbosian_contact_unlocked, farm_drone_unlocked, sheep_dogs_unlocked
and manager:Bimbosian. Copy the requirements of the relevant form.
Use exact existing game names including Honey Bee and Latex Drone.
price_bonus adds whole credits per unit. form_points adds percentage points
for eligible new volunteers using the no-preference pool. At over 50 points
combined the bonuses share that pool proportionally. changed_gender_only
limits that effect to people requesting a gender change. gender_change_points
raises the baseline 50% gender change chance. extra_volunteers adds daily
slots. Keep counts small enough for the game's unique name pool.
New kinds of effects and products require game code. Malformed campaign
files can be skipped with a warning. Check spelling of game keys manually.
