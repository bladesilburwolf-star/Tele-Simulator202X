"""Five TVs, one per decade, plus screen behaviour for each."""
from panda3d.core import CardMaker, Texture, PointLight
from zenith import Zenith, VERT, FRAG, GREEN
from textures import cylinder
from panda3d.core import Shader

WOOD, BLACK = (.5, .24, .11, 1), (.06, .06, .07, 1)
SILVER, CHAR = (.72, .73, .74, 1), (.2, .2, .22, 1)
# name, curve, scanline, mask, warmup seconds, monochrome by default
SETS = [("1975 Zenith Chromacolor II", .065, .2, .5, 4.0, False),
        ("1980s Zenith Space Command", .045, .18, 1, .9, True),
        ("1990s Sony Trinitron", .025, .16, 1.6, .9, False),
        ("2000s Sony FD Trinitron WEGA", .0, .14, 1.2, .6, False),
        ("2010s Samsung LED", .0, .0, .0, .05, False)]
MENU = ("CONTR", "BRIGHT", "COLOR", "TINT", "SHARP")
MODES = {"VIVID": (.8, .55, .65, .7), "STANDARD": (.5, .5, .5, .5), "MOVIE": (.4, .45, .45, .3)}


class TVSets(Zenith):
    def show_set(self, index):
        if hasattr(self, "tvroot"):
            self.tvroot.removeNode()
        self.model = index % len(SETS)
        name, *_, self.mono = SETS[self.model]
        self.dials, self.menu, self.door_open, self.mode = {}, None, False, 1
        self.knobs.update(dict.fromkeys(MENU + ("V-HOLD",), .5))
        self.tvroot = self.stage = self.render.attachNewNode("tv")
        self.channel = self.text("", (0, 0, 0), .01)
        wide = self.model == 4
        self.screen_size = (9.0, 5.06) if wide else (6.2, 4.7)
        pos = (-3, -1.35, 2.35) if wide else (-4.25, -1.35, 2)
        (self.cab70, self.cab80, self.cab90, self.cab00, self.cab10)[self.model]()
        cm = CardMaker("screen")
        w, h = self.screen_size
        cm.setFrame(-w / 2, w / 2, -h / 2, h / 2)
        cm.setUvRange((0, 0), (1, 1))
        self.glass = self.stage.attachNewNode(cm.generate())
        self.glass.setPos(*pos)
        self.glass.setShader(Shader.make(Shader.SLGLSL, VERT, FRAG), 10)
        self.message = self.text("", (pos[0], -1.4, pos[2]), .5)
        self.osd = self.text("", (pos[0], -1.45, pos[2] - 1.4), .38, GREEN)
        glow = PointLight("glow")
        glow.setAttenuation((1, 0, .12))
        self.glow = self.stage.attachNewNode(glow)
        self.glow.setPos(pos[0], -3.2, pos[2])
        self.render.setLight(self.glow)
        self.stage = self.render
        self.beam = 0.0
        self.title.node().setText(name + "   (T: next TV, C: console)")

    def next_set(self):
        self.render.clearLight(self.glow)
        self.show_set(self.model + 1)

    # ---------- parts ----------
    def knob(self, name, x, z, size, label=True):
        k = cylinder()
        k.reparentTo(self.stage)
        k.setPos(x, -1.55, z)
        k.setScale(size, .4, size)
        self.finish(k, SILVER, "metal")
        self.box((0, -.55, .27), (.1, .1, .4), BLACK, k)
        self.box((0, 0, 0), (1, 1.1, 1), (0, 0, 0, 0), k, act=lambda: self.turn(name, .1)).hide()
        k.setPythonTag("knob", name)
        self.dials[name] = k
        if label:
            self.text(name, (x, -1.62, z - size / 2 - .2), .17)

    def key(self, label, x, z, fn, w=.65, color=BLACK):
        self.box((x, -1.45, z), (w, .2, .25), color, act=fn)
        self.text(label, (x, -1.58, z - .35), .16)

    def grille(self, x, z, w, rows, color):
        for i in range(rows):
            self.box((x, -1.3, z + i * .14), (w, .1, .08), color, tex="cloth")

    def cab70(self):
        self.box((-3, .3, 2), (10.2, 3, 6.5), WOOD, tex="wood")
        self.box((-4.25, -1.25, 2), (7, .15, 5.5), (.75, .62, .32, 1), tex="metal")
        self.box((.6, -1.28, 2), (2.4, .1, 5.5), CHAR, tex="metal")
        self.text("ZENITH\nCHROMACOLOR II", (.6, -1.4, 4.55), .2)
        self.knob("VHF", .15, 3.6, .85)
        self.knob("UHF", 1.15, 3.6, .65)
        self.channel = self.text("3", (.6, -1.4, 2.75), .38)
        for i, name in enumerate(("VOLUME", "BRIGHT", "CONTR", "COLOR", "TINT", "V-HOLD")):
            self.knob(name, .15 + (i % 2) * .9, 2.2 - (i // 2) * .9, .45)
        self.key("PULL ON/OFF", .6, -.25, self.toggle_power)

    def cab80(self):
        self.box((-3, .3, 2), (10, 3, 6.4), WOOD, tex="wood")
        self.box((-3, -1.25, 5.05), (9.8, .12, .1), SILVER, tex="metal")
        self.box((-4.25, -1.25, 2), (7, .15, 5.6), (.4, .41, .42, 1), tex="plastic")
        self.zenith_panel()

    def modern_keys(self, z, color):
        labels = (("MENU", self.toggle_menu), ("VOL-", lambda: self.turn_volume(-.1)),
                  ("VOL+", lambda: self.turn_volume(.1)), ("CH-", lambda: self.step_channel(-1)),
                  ("CH+", lambda: self.step_channel(1)), ("POWER", self.toggle_power))
        for i, (label, fn) in enumerate(labels):
            self.key(label, -6.6 + i * 1.3, z, fn, color=color)

    def cab90(self):
        self.box((-3, .3, 2), (10, 3, 6.5), CHAR, tex="plastic")
        self.box((-4.25, -1.25, 2.1), (6.8, .15, 5.2), BLACK, tex="plastic")
        for x in (-.2, 1.1):
            self.grille(x, -.2, 1.0, 34, BLACK)
        self.text("SONY", (-4.25, -1.4, 4.85), .36)
        self.text("Trinitron", (.45, -1.4, 4.75), .35)
        self.modern_keys(-.65, BLACK)

    def cab00(self):
        self.box((-3, .3, 2), (10, 3, 6.5), SILVER, tex="metal")
        self.box((-4.25, -1.25, 2), (6.5, .15, 5.0), BLACK, tex="plastic")
        for x in (-.15, 1.15):
            self.grille(x, -.3, .9, 36, CHAR)
        self.text("SONY   FD Trinitron  WEGA", (-4.25, -1.4, 4.75), .28, BLACK)
        self.modern_keys(-.65, CHAR)
        self.key("PICTURE", 1.2, -.65, self.next_mode, color=CHAR)

    def cab10(self):
        self.box((-3, -1.15, 2.35), (9.3, .35, 5.35), BLACK, tex="plastic")
        self.box((-3, -.6, -.65), (1.0, .4, .8), CHAR, tex="metal")
        self.box((-3, -.8, -1.13), (5, 1.8, .16), SILVER, tex="metal")
        self.text("SAMSUNG", (-3, -1.5, -.43), .22)
        joy = self.box((-3, -1.4, -.75), (.35, .35, .3), SILVER, act=self.toggle_power, tex="metal")
        joy.setPythonTag("knob", "VOLUME")
        self.key("SOURCE", -1.6, -.6, self.next_source, color=CHAR)
        self.key("MENU", -4.4, -.6, self.toggle_menu, color=CHAR)

    # ---------- behaviour ----------
    def turn(self, name, step):
        up = 1 if step > 0 else -1
        if name in ("VHF", "UHF"):
            if not self.power:
                return
            if name == "VHF":       # 2..13 then the U position
                spots = list(range(2, 14)) + [14]
                i = spots.index(min(self.chan, 14))
                self.chan = spots[(i + up) % len(spots)]
            elif self.chan >= 14:
                self.chan = 14 + (self.chan - 14 + up) % 70
            self.dials[name].setR(self.dials[name].getR() + 27 * up)
            return
        if name == "VOLUME":
            self.turn_volume(step)
            value = self.volume
        else:
            value = self.knobs[name] = min(1, max(0, self.knobs[name] + step))
            if self.model:
                self.bar(name, value)
        if name in self.dials:
            self.dials[name].setR((value - .5) * 270)

    def toggle_menu(self):
        if self.model < 2:           # the 1970s and 80s sets have no menu
            return
        if self.power:
            self.menu = None if self.menu is not None else 0

    def step_channel(self, step, every=False):
        if self.menu is not None:
            self.menu = (self.menu - step) % len(MENU)
        else:
            super().step_channel(step, every)

    def turn_volume(self, step):
        if self.menu is not None:
            self.turn(MENU[self.menu], .1 if step > 0 else -.1)
        else:
            super().turn_volume(step)
            if self.model == 0:
                self.note_until = 0     # a 1970s set has no on-screen display

    def next_mode(self):
        self.mode = (self.mode + 1) % 3
        name = list(MODES)[self.mode]
        self.knobs.update(zip(("CONTR", "BRIGHT", "COLOR", "SHARP"), MODES[name]))
        self.note("PICTURE: " + name)

    def next_source(self):
        if self.power:
            self.chan = 4 if self.chan == 3 else 3
            self.note("HDMI 1" if self.chan == 3 else "TV")

    def update_screen(self):
        _, curve, scan, mask, warm, _ = SETS[self.model]
        dt = self.clock.getDt()
        before = self.beam
        super().update_screen()
        self.beam = min(1, max(0, before + dt / (warm if self.power else -min(.45, warm))))
        lcd = self.model == 4
        hold = self.knobs["V-HOLD"] - .5
        roll = (self.clock.getFrameTime() * hold * 2) % 1 if abs(hold) > .15 else 0
        g = self.glass
        for name, value in (("beam", self.beam), ("curve", curve), ("scan", scan),
                            ("maskk", mask), ("roll", roll), ("lcd", lcd)):
            g.setShaderInput(name, float(value))
        if lcd and self.movie and self.chan == 3 and not self.game:
            a = self.movie.getVideoWidth() / self.movie.getVideoHeight() / (16 / 9)
            g.setShaderInput("fit", min(1, a), min(1, 1 / a))
        elif lcd:
            g.setShaderInput("fit", .75, 1.0)
        if self.menu is not None and self.power:
            self.message.node().setText("\n".join(
                f"{'>' if i == self.menu else ' '} {n}  {round(self.knobs[n] * 10)}" for i, n in enumerate(MENU)))
            self.osd.node().setText("CH: select   VOL: adjust")
        elif lcd and self.power and self.chan != 3:
            self.message.node().setText("No Signal")
        if lcd:
            self.hiss.stop()
        lit = .45 * self.beam
        self.glow.node().setColor((lit * .7, lit * .8, lit, 1))
