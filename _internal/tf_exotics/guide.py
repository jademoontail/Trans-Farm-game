from . import TITLE,owned,show,crops
LESSONS=[
 ('Welcome to Exotics!', 'grove_tab', 'Hi, farmer! Tori here. Switch between Farm Plots and Exotics right here. Your crops keep growing while you tend your trees.'),
 ('Putting down roots', 'grove_ui.plant', 'Choose a volunteer or a detainee here or from their own tab. Your new tree works here in Exotics and stays out of the barn. Check the name before confirming. This change is permanent!'),
 ('A little serum', 'grove_ui.tools', 'Each tree takes one TF Serum. Detainees also need the Reconditioning Facility and a Reconditioning Serum. Out of Reconditioning Serum? Check the price and confirm to buy one and use it right away.'),
 ('A tree at heart', 'grove_ui.list', 'A heart marks someone who wanted to be an Erotiarbor. Their harvests take 20 seconds instead of 30! Choose a tree by name or use the arrows. You can keep planting even though you see one tree at a time.'),
 ('A sweet little trick', 'grove_ui.buy_btn', 'Select a Sugar Maple. Buy a tap for 25 credits and click a plus sign on the trunk. Each maple holds three taps. When a tap drips, click it to collect a bucket of Raw Maple Syrup.'),
 ('Ripe for picking', 'grove_ui.canvas', 'Apple, Orange, Lust Pear and Coconut Palm each grow six fruits. Click a gold-edged fruit to pick it. Only the spot you picked starts growing again.'),
 ('Your harvest', 'grove_ui.info', 'Track harvests in the top bar. Assign a Farmhand to Harvesting to collect ripe fruit and syrup from installed taps across all your trees. Research Jarring, then combine one Empty Jar and one bucket of Raw Maple Syrup in the Fabricator. Stock the Gift Shop with fruit and Bottled Maple Syrup!')
]
def register(tours):
    tours.LESSONS[TITLE]=LESSONS
    old_owned,old_page,old_start=tours.owned,tours.feature_page,tours.start
    tours.owned=lambda g,n:owned(g) if n==TITLE else old_owned(g,n)
    tours.feature_page=lambda n:'Farm Plots' if n==TITLE else old_page(n)
    def start(g,name,replay=False):
        if name==TITLE:
            if not owned(g) or getattr(g,'_guided_tour',None) or g.root.grab_current():return
            if replay:show(g,False)
        elif name=='Farm Plots' and getattr(g,'grove_ui',None):
            crops(g)
        return old_start(g,name,replay)
    tours.start=start
