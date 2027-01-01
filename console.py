"""8-bit console model, ROM list, controls."""
from panda3d.core import KeyboardButton as K, InputDevice
from looks import LOOKS, build_look
from libretro import Game, find_cores, ROOT

GREY, DARK, RED = (.55, .55, .56, 1), (.16, .16, .17, 1), (.6, .05, .05, 1)


class Console:
    game, game_path, paused = None, None, False

    def accept(self, event, method, extraArgs=[]):
        if event.startswith("arrow_"):      # arrows belong to the game while one runs
            def guarded(*args, fn=method):
                if not self.game:
                    fn(*args)
            method = guarded
        return super().accept(event, method, extraArgs)

    def build_console(self):
        for folder in ("cores", "roms"):
            (ROOT / folder).mkdir(exist_ok=True)
        self.scan_roms()
        self.look = 0
        self.console_np = build_look(self, 0)
        self.accept("c", self.next_look)
        self.pads = list(self.devices.getDevices(InputDevice.DeviceClass.gamepad))
        for pad in self.pads:
            self.attachInputDevice(pad)
        self.accept("e", lambda: self.eject_game() if self.game else self.eject())
        self.accept("tab", self.switch_shelf)
        self.exitFunc = self.eject_game

    def next_look(self):
        self.console_np.removeNode()
        self.look = (self.look + 1) % len(LOOKS)
        self.console_np = build_look(self, self.look)

    def scan_roms(self):
        self.cores = find_cores()
        wanted = set(self.cores) or {".nes"}
        self.roms = sorted(str(p) for p in (ROOT / "roms").rglob("*") if p.suffix.lower() in wanted)

    def switch_shelf(self):
        self.games_shelf, self.page = not self.games_shelf, 0
        self.draw_shelf()

    def insert_game(self, path):
        rom = ROOT / "roms" / path
        core = self.cores.get(rom.suffix.lower())
        if not core:
            return self.note("PUT A CORE IN THE CORES FOLDER")
        self.eject_game()
        if self.playing:
            self.toggle_play()
        try:
            self.game = Game(core, rom, self.pad_state)
        except Exception as err:
            print("Could not start game:", err)
            return self.note("COULD NOT START GAME")
        self.game_path, self.chan, self.power, self.paused = path, 3, True, False
        self.zoom(True)
        self.draw_shelf()

    def eject_game(self):
        if self.game:
            self.game.close()
            self.game = self.game_path = None
            self.zoom(False)
            self.draw_shelf()

    def reset_game(self):
        if self.game:
            self.game.core.retro_reset()

    def pad_state(self, button):
        keys = {0: [K.asciiKey("z")], 2: [K.rshift(), K.backspace()], 3: [K.enter()],
                4: [K.up()], 5: [K.down()], 6: [K.left()], 7: [K.right()], 8: [K.asciiKey("x")]}
        names = {0: "face_a", 2: "back", 3: "start", 4: "dpad_up", 5: "dpad_down",
                 6: "dpad_left", 7: "dpad_right", 8: "face_b"}
        watch = self.mouseWatcherNode
        if any(watch.isButtonDown(k) for k in keys.get(button, ())):
            return True
        for pad in self.pads:
            if button in names and pad.findButton(names[button]).pressed:
                return True
            x, y = pad.findAxis(InputDevice.Axis.left_x).value, pad.findAxis(InputDevice.Axis.left_y).value
            if {4: y > .5, 5: y < -.5, 6: x < -.5, 7: x > .5}.get(button):
                return True
        return False

    def run_game(self):
        if self.game:
            heard = self.power and not self.mute and self.chan == 3
            self.game.volume = self.volume if heard else 0.0
            if not self.paused:
                self.game.run(self.clock.getDt())
