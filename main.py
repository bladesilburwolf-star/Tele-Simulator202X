"""Simulated TV + VCR with a VHS shelf. Python / Panda3D."""
import json
import random
from pathlib import Path

from direct.showbase.ShowBase import ShowBase
from direct.interval.IntervalGlobal import LerpPosInterval, Sequence, Func
from panda3d.core import *
from tvsets import TVSets
from textures import make_textures
from console import Console

loadPrcFileData("", "window-title TV & VCR\nwin-size 1280 720\n"
                    "textures-power-2 none\nframebuffer-multisample 1\nmultisamples 4")

ROOT = Path(__file__).resolve().parent
VIDEOS = ROOT / "videos"
LIBRARY = ROOT / "library.json"
PER_PAGE = 7
WOOD, BLACK = (.34, .13, .06, 1), (.05, .05, .06, 1)
GREY, SILVER = (.32, .33, .34, 1), (.6, .6, .58, 1)
WHITE, GOLD = (.95, .95, .95, 1), (.9, .75, .35, 1)


def cube_mesh():
    data = GeomVertexData("cube", GeomVertexFormat.getV3n3t2(), Geom.UHStatic)
    v, n = GeomVertexWriter(data, "vertex"), GeomVertexWriter(data, "normal")
    uv = GeomVertexWriter(data, "texcoord")
    tris = GeomTriangles(Geom.UHStatic)
    for axis in range(3):
        for s in (-1, 1):
            start = v.getWriteRow()
            a, b = (axis + 1) % 3, (axis + 2) % 3
            for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                p, nm = [0, 0, 0], [0, 0, 0]
                p[axis], p[a], p[b], nm[axis] = s * .5, i * .5, j * .5, s
                v.addData3(*p)
                n.addData3(*nm)
                uv.addData2(p[0] + .5 if axis != 0 else p[1] + .5, p[2] + .5 if axis != 2 else p[1] + .5)
            order = (0, 1, 2, 0, 2, 3) if s > 0 else (0, 2, 1, 0, 3, 2)
            tris.addVertices(*[start + k for k in order[:3]])
            tris.addVertices(*[start + k for k in order[3:]])
    geom = Geom(data)
    geom.addPrimitive(tris)
    node = GeomNode("cube")
    node.addGeom(geom)
    return NodePath(node)


class TVApp(Console, TVSets, ShowBase):
    def __init__(self):
        super().__init__()
        self.disableMouse()
        self.setBackgroundColor(.16, .03, .04)
        self.camera.setPos(1.5, -30, 5.5)
        self.camera.lookAt(1.5, 0, .5)
        self.camLens.setFov(40)
        self.zoomed, self.zoom_move = False, None
        self.home = (self.camera.getPos(), self.camera.getHpr())
        self.accept("v", lambda: self.zoom(not self.zoomed))
        amb = AmbientLight("a")
        amb.setColor((.5, .48, .46, 1))
        sun = DirectionalLight("d")
        sun.setColor((.75, .72, .68, 1))
        sun_np = self.render.attachNewNode(sun)
        sun_np.setHpr(-25, -35, 0)
        self.render.setLight(self.render.attachNewNode(amb))
        self.render.setLight(sun_np)

        VIDEOS.mkdir(exist_ok=True)
        self.cube = cube_mesh()
        self.textures, self.stage = make_textures(), self.render
        shine = Material()
        shine.setSpecular((.22, .22, .22, 1))
        shine.setShininess(35)
        self.render.setMaterial(shine)
        self.render.setShaderAuto()
        self.library, self.page = [], 0
        self.loaded = None          # path of the tape in the VCR
        self.movie = self.sound = None
        self.playing, self.power, self.busy = False, True, False
        self.position = 0.0
        self.tapes = self.render.attachNewNode("tapes")

        self.build_room()
        self.build_tv()
        self.build_vcr()
        self.games_shelf = False
        self.build_console()
        self.setup_picking()
        self.load_library()
        self.draw_shelf()

        for key, fn in (("mouse1", self.click), ("space", self.toggle_play),
                        ("s", self.stop), ("e", self.eject), ("p", self.toggle_power),
                        ("a", self.add_videos), ("r", self.rescan),
                        ("wheel_up", lambda: self.scroll(1)),
                        ("wheel_down", lambda: self.scroll(-1)),
                        ("arrow_left", lambda: self.seek(-10)),
                        ("arrow_right", lambda: self.seek(10)),
                        ("escape", self.userExit)):
            self.accept(key, fn)
        self.taskMgr.add(self.update, "update")

    # ---------- building blocks ----------
    def box(self, pos, size, color, parent=None, act=None, tex=None):
        np = self.cube.copyTo(parent or self.stage)
        np.setPos(*pos)
        np.setScale(*size)
        self.finish(np, color, tex)
        if act:
            solid = CollisionNode("hit")
            solid.addSolid(CollisionBox(Point3(0, 0, 0), .5, .5, .5))
            np.attachNewNode(solid)
            np.setPythonTag("act", act)
        return np

    def finish(self, np, color, tex):
        np.setColor(*color)
        if tex:
            np.setTexture(self.textures[tex])

    def text(self, msg, pos, size, color=WHITE, parent=None):
        tn = TextNode("t")
        tn.setText(msg)
        tn.setAlign(TextNode.ACenter)
        tn.setTextColor(*color)
        np = (parent or self.stage).attachNewNode(tn)
        np.setPos(*pos)
        np.setScale(size)
        np.setLightOff()
        return np

    def build_room(self):
        for i in range(40):  # curtain folds
            shade = .22 + .09 * (i % 2) + random.random() * .03
            self.box((-19.5 + i, 3.5 + (i % 2) * .3, 1), (1, .3, 22), (shade * 1.25, .04, .06, 1), tex="cloth")
        self.box((1, 0, -4.5), (28, 7, .5), (.38, .21, .13, 1), tex="wood")  # table

    def build_vcr(self):
        self.box((-3, -.2, -2.7), (10, 3.4, 2.6), BLACK, tex="plastic")
        self.box((-5, -1.95, -2.15), (4.6, .1, .75), (.01, .01, .01, 1), act=self.eject)
        self.text("Panasonic Omnivision  VHS", (-5, -2.05, -2.23), .26, GOLD)
        self.box((-.3, -1.95, -2.15), (3.4, .1, .75), (.02, .05, .05, 1))
        self.display = self.text("", (-.3, -2.05, -2.27), .38, (.3, 1, .9, 1))
        self.text("HQ   TECH 4   TV STEREO", (-5.3, -1.95, -2.9), .24)
        self.text("Panasonic", (.4, -1.95, -2.9), .42, GOLD)
        buttons = (("POWER", self.toggle_power), ("EJECT", self.eject),
                   ("STOP", self.stop), ("REW", lambda: self.seek(-10)),
                   ("PLAY", self.toggle_play), ("FF", lambda: self.seek(10)))
        for i, (label, fn) in enumerate(buttons):
            x = -7.1 + i * 1.65
            self.box((x, -1.95, -3.5), (1.5, .2, .55), (.13, .13, .14, 1), act=fn)
            self.text(label, (x, -2.1, -3.58), .26)

    # ---------- library and shelf ----------
    def load_library(self):
        try:
            saved = json.loads(LIBRARY.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = []
        found = saved + [str(p) for p in sorted(VIDEOS.iterdir())
                         if p.suffix.lower() == ".mp4"]
        self.library = [p for p in dict.fromkeys(found) if Path(p).is_file()]

    def save_library(self):
        try:
            LIBRARY.write_text(json.dumps(self.library, indent=1), encoding="utf-8")
        except OSError as err:
            print("Could not save library:", err)

    def rescan(self):
        self.load_library()
        self.save_library()
        self.scan_roms()
        self.draw_shelf()

    def add_videos(self):
        from tkinter import Tk, filedialog
        tk = Tk()
        tk.withdraw()
        tk.attributes("-topmost", True)
        picked = filedialog.askopenfilenames(filetypes=[("MP4 video", "*.mp4")])
        tk.destroy()
        self.library = list(dict.fromkeys(self.library + [str(Path(p)) for p in picked]))
        self.save_library()
        self.draw_shelf()

    def turn_page(self, step):
        pages = max(1, (len(self.shelf_items()) + PER_PAGE - 1) // PER_PAGE)
        self.page = (self.page + step) % pages
        self.draw_shelf()

    def shelf_items(self):
        return self.roms if self.games_shelf else self.library

    def draw_shelf(self):
        if self.busy:
            return
        self.tapes.getChildren().detach()
        self.box((7, .9, .6), (8, .3, 9.7), (.18, .08, .04, 1), self.tapes, tex="wood")
        for x in (3, 11):
            self.box((x, 0, .6), (.3, 2.2, 9.7), WOOD, self.tapes, tex="wood")
        items = self.shelf_items()
        pages = max(1, (len(items) + PER_PAGE - 1) // PER_PAGE)
        self.page = min(self.page, pages - 1)
        title = "GAMES" if self.games_shelf else "VHS LIBRARY"
        self.text(f"{title}  {self.page + 1}/{pages}", (7, -.9, 5.7), .45, parent=self.tapes)
        self.box((7, -.6, 5.85), (5, .2, .6), (.18, .08, .04, 1), self.tapes, act=self.switch_shelf)
        start = self.page * PER_PAGE
        for row, path in enumerate(items[start:start + PER_PAGE]):
            z = 4.6 - row
            self.box((7, .1, z - .46), (7.8, 2, .1), WOOD, self.tapes, tex="wood")
            if path != (self.game_path if self.games_shelf else self.loaded):
                self.make_tape(path, (7, -.2, z))
        if self.games_shelf and not items:
            self.text("Put ROMs in /roms\nand cores in /cores,\nthen press R", (7, -.9, 1.5), .5, parent=self.tapes)
        elif not items:
            self.text("Press A to add MP4s\nor drop them in /videos\nand press R",
                      (7, -.9, 1.5), .5, parent=self.tapes)

    def make_tape(self, path, pos):
        tape = self.tapes.attachNewNode("tape")
        tape.setPos(*pos)
        self.box((0, 0, 0), (7, 1.2, .8), BLACK, tape, act=lambda: (self.insert_game if self.games_shelf else self.insert)(path))
        hue = random.Random(Path(path).name)
        stripe = (hue.uniform(.2, .8), hue.uniform(.2, .6), hue.uniform(.2, .8), 1)
        self.box((-.2, -.63, 0), (5.8, .05, .62), (.92, .9, .82, 1), tape)
        self.box((-2.9, -.67, 0), (.3, .05, .62), stripe, tape)
        name = Path(path).stem
        name = name if len(name) <= 28 else name[:25] + "..."
        self.text(name, (-.05, -.72, -.1), .34, BLACK, tape)
        self.text("GAME" if self.games_shelf else "VHS", (3.0, -.67, -.1), .27, WHITE, tape)

    # ---------- tape transport ----------
    def insert(self, path):
        if self.busy:
            return
        self.eject_game()
        row = self.library.index(path) - self.page * PER_PAGE
        self.unload()
        self.loaded = path
        self.draw_shelf()   # leaves a gap where this tape was
        tape = self.render.attachNewNode("moving")
        self.box((0, 0, 0), (4.2, 1, .65), BLACK, tape)
        tape.setPos(7, -.2, 4.6 - row)
        self.busy = True
        Sequence(LerpPosInterval(tape, .6, Point3(-5, -4, -2.15), blendType="easeInOut"),
                 LerpPosInterval(tape, .35, Point3(-5, -1.2, -2.15)),
                 Func(self.finish_insert, path, tape)).start()

    def finish_insert(self, path, tape):
        tape.removeNode()
        self.busy = False
        filename = Filename.fromOsSpecific(path)
        movie = MovieTexture("tape")
        if not movie.read(filename):
            self.loaded = None
            self.draw_shelf()
            self.message.node().setText("BAD TAPE")
            return
        sound = self.loader.loadSfx(filename)
        if sound.length() > 0:
            movie.synchronizeTo(sound)
            self.sound = sound
        self.movie, self.position = movie, 0.0

        movie.stop()
        self.power = True
        self.toggle_play()

    def zoom(self, close):
        if close == self.zoomed:
            return
        self.zoomed = close
        pos, hpr = (Point3(-3, -18.5, 2), Vec3(0, 0, 0)) if close else self.home
        if self.zoom_move:
            self.zoom_move.pause()
        self.zoom_move = self.camera.posHprInterval(1.2, pos, hpr, blendType="easeInOut")
        self.zoom_move.start()

    def source(self):
        return self.sound or self.movie

    def toggle_play(self):
        if self.game:
            self.paused = not self.paused
            return
        if not self.movie or not self.power:
            return
        av = self.source()
        if self.playing:
            self.position = av.getTime()
            av.stop()
        else:
            av.setTime(self.position)
            av.play()
            if self.position == 0:
                self.zoom(True)
        self.playing = not self.playing

    def stop(self):
        if self.movie:
            self.source().stop()
        self.playing, self.position = False, 0.0
        self.zoom(False)

    def seek(self, step):
        if not self.movie or not self.power:
            return
        was_playing = self.playing
        if was_playing:
            self.toggle_play()
        end = max(0, self.movie.getVideoLength() - 1)
        self.position = min(end, max(0, self.position + step))
        self.source().setTime(self.position)
        if was_playing:
            self.toggle_play()

    def unload(self):
        self.stop()
        self.movie = self.sound = self.loaded = None

    def eject(self):
        if not self.busy and self.loaded:
            self.unload()
            self.draw_shelf()

    # ---------- input and frame update ----------
    def setup_picking(self):
        self.ray = CollisionRay()
        node = CollisionNode("mouse")
        node.addSolid(self.ray)
        node.setFromCollideMask(CollisionNode.getDefaultCollideMask())
        self.queue = CollisionHandlerQueue()
        self.picker = CollisionTraverser()
        self.picker.addCollider(self.camera.attachNewNode(node), self.queue)

    def click(self):
        hit = self.pick()
        act = hit.getNetPythonTag("act") if hit else None
        if act:
            act()

    def pick(self):
        if not self.mouseWatcherNode.hasMouse():
            return None
        self.ray.setFromLens(self.camNode, self.mouseWatcherNode.getMouse())
        self.picker.traverse(self.render)
        self.queue.sortEntries()
        if self.queue.getNumEntries():
            return self.queue.getEntry(0).getIntoNodePath()
        return None

    def update(self, task):
        self.run_game()
        if self.playing:
            av = self.source()
            now = av.getTime()
            ended = now >= self.movie.getVideoLength() - .2
            if self.sound and now > 1:
                ended = ended or self.sound.status() != AudioSound.PLAYING
            if ended:
                self.stop()
            else:
                self.position = now

        self.update_screen()
        state = "PLAY" if self.playing else ("PAUSE" if self.position else "STOP")
        m, s = divmod(int(self.position), 60)
        h, m = divmod(m, 60)
        self.display.node().setText(
            f"{state}  {h}:{m:02}:{s:02}" if self.movie else "-- NO TAPE --")
        return task.cont


if __name__ == "__main__":
    TVApp().run()
