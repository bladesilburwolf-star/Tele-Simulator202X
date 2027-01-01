"""Console cabinet styles (C cycles)."""
GREY, DARK, RED = (.62, .62, .63, 1), (.17, .17, .19, 1), (.65, .06, .06, 1)
CREAM, PURPLE, WOOD = (.9, .86, .74, 1), (.4, .3, .65, 1), (.5, .25, .1, 1)
# label, body, trim, buttons, body texture
LOOKS = [("8-BIT SYSTEM", GREY, DARK, RED, "plastic"),
         ("FAMILY COMPUTER", CREAM, RED, RED, "plastic"),
         ("16-BIT SYSTEM", (.5, .5, .55, 1), DARK, PURPLE, "plastic"),
         ("VIDEO COMPUTER SYSTEM", DARK, WOOD, (.75, .75, .75, 1), "wood")]

def build_look(app, index):
    label, body, trim, keys, tex = LOOKS[index]
    app.stage = root = app.render.attachNewNode("console")
    app.box((7, -.6, -3.55), (5.6, 2.4, 1.0), body, tex="plastic")
    app.box((7, -1.83, -3.75), (5.6, .08, .55), trim, tex=tex)
    if index in (1, 2):     # top loader
        app.box((7, -.6, -3.0), (3.4, 1.5, .18), trim, tex="plastic")
        app.box((7, -.9, -2.85), (2.6, .25, .2), DARK, act=app.eject_game)
    else:
        app.box((6, -1.86, -3.3), (2.8, .1, .3), DARK, act=app.eject_game)
    app.text(label, (8.4, -1.92, -3.35), .2, DARK if index == 1 else (.9, .3, .25, 1))
    for name, x, fn in (("POWER", 5.2, app.eject_game), ("RESET", 6.6, app.reset_game)):
        app.box((x, -1.95, -3.75), (1.1, .15, .3), keys, act=fn)
        app.text(name, (x, -2.05, -3.82), .22, DARK if index == 3 else (1, 1, 1, 1))
    app.stage = app.render
    return root
