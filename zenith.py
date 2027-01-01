"""Zenith Space Command: cabinet, controls, tuner and CRT picture."""
import math, random, struct, wave
from pathlib import Path
from panda3d.core import Shader, Texture, AudioSound, Filename

WOOD, BLACK = (.34, .13, .06, 1), (.05, .05, .06, 1)
SILVER, PANEL = (.6, .6, .58, 1), (.2, .16, .14, 1)
GREEN = (.2, 1, .3, 1)
KNOBS = ("COLOR", "TINT", "BRIGHT", "CONTR", "SHARP")
BANDS = ("BCAST", "CATV", "HRC", "ICC")

VERT = """#version 130
uniform mat4 p3d_ModelViewProjectionMatrix;
in vec4 p3d_Vertex; in vec2 p3d_MultiTexCoord0; out vec2 uv;
void main(){ gl_Position = p3d_ModelViewProjectionMatrix*p3d_Vertex; uv = p3d_MultiTexCoord0; }"""

FRAG = """#version 130
uniform sampler2D p3d_Texture0; uniform vec2 uvscale, fit;
uniform float curve, scan, maskk, roll, lcd, src, time, mono, color, tint, bright, contr, sharp, beam, jitter;
in vec2 uv; out vec4 o;
float rnd(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233)))*43758.5453); }
vec3 pic(vec2 p){
  if(any(lessThan(p,vec2(0))) || any(greaterThan(p,vec2(1)))) return vec3(0);
  return texture(p3d_Texture0, p*uvscale).rgb; }
void main(){
  vec2 c = uv*2.0-1.0;
  c *= 1.0 + curve*dot(c,c);
  if(abs(c.x)>1.0 || abs(c.y)>1.0){ o = vec4(.02,.02,.02,1); return; }
  vec2 q = c*0.5+0.5; q.y = fract(q.y + roll);
  float n = rnd(floor(q*vec2(320,240)) + fract(time*7.31)*91.0);
  vec3 col;
  if(src < 0.5) col = vec3(n);
  else if(src < 1.5) col = vec3(.04,.06,.45);
  else {
    vec2 p = (q-0.5)/fit + 0.5;
    float band = step(0.97, fract(p.y*1.3 + time*0.9));
    p.x += jitter*(band*0.05*(n-0.5) + 0.004*sin(p.y*90.0+time*40.0));
    vec2 d = vec2(1.0/500.0, 0);
    col = pic(p);
    col += (col - 0.5*(pic(p+d)+pic(p-d))) * (sharp-0.5)*2.5;
    col += jitter*band*n*0.5;
  }
  float y = dot(col, vec3(.299,.587,.114));
  float i = dot(col, vec3(.596,-.274,-.322)), k = dot(col, vec3(.211,-.523,.312));
  float a = (tint-0.5)*1.6;
  vec2 ik = mat2(cos(a), sin(a), -sin(a), cos(a))*vec2(i,k)*color*2.0*(1.0-mono);
  col = vec3(y + .956*ik.x + .621*ik.y, y - .272*ik.x - .647*ik.y, y - 1.106*ik.x + 1.703*ik.y);
  col = (col-0.5)*(0.4+contr*1.2) + 0.5 + (bright-0.5)*0.8;
  col += (n-0.5)*0.3*scan;
  col *= 1.0 - scan + scan*sin(q.y*240.0*6.2832);
  float m = mod(gl_FragCoord.x, 3.0);
  vec3 mask = m<1.0 ? vec3(1.1,.9,.9) : m<2.0 ? vec3(.9,1.1,.9) : vec3(.9,.9,1.1);
  col *= mix(vec3(1), mask, maskk*(1.0-mono));
  col *= 1.0 - 6.0*curve*dot(c*c, c*c);
  // beam: 1 = fully on, falling to 0 collapses to a line, then a dot
  if(lcd > 0.5){ o = vec4(clamp(col,0.0,1.0)*beam,1); return; }
  float h = smoothstep(0.3,1.0,beam), w = smoothstep(0.0,0.3,beam);
  float lit = step(abs(c.y), max(h,0.008))*step(abs(c.x), max(w,0.012));
  col = mix(vec3(1.0)*step(0.001,beam), col, h)*lit;
  o = vec4(clamp(col,0.0,1.0),1);
}"""


class Zenith:
    def build_tv(self):
        self.knobs = dict.fromkeys(KNOBS, .5)
        self.mono, self.mute, self.volume = True, False, .7
        self.chan, self.band, self.skipped, self.afc = 3, 0, set(), False
        self.typed, self.typed_at, self.note_until, self.beam = "", 0, 0, 0.0
        self.door_open = False

        self.title = self.text("", (-3, -1.6, 5.65), .38)
        self.hiss = self.make_hiss()
        for d in range(10):
            self.accept(str(d), self.type_digit, [str(d)])
        for key, fn in (("m", self.toggle_mono), ("u", self.toggle_mute),
                        ("arrow_up", lambda: self.turn_volume(.1)),
                        ("arrow_down", lambda: self.turn_volume(-.1)),
                        ("page_up", lambda: self.step_channel(1)),
                        ("page_down", lambda: self.step_channel(-1)),
                        ("mouse3", lambda: self.scroll(-1, False))):
            self.accept(key, fn)
        self.blank = Texture()
        self.blank.setup2dTexture(1, 1, Texture.TUnsignedByte, Texture.FRgb)
        self.blank.setRamImage(bytes(3))
        self.accept("t", self.next_set)
        self.accept("n", self.toggle_menu)
        self.show_set(1)

    def zenith_panel(self):
        # picture controls behind the flip-up door
        self.box((.6, -1.25, 4.4), (2.4, .1, .9), BLACK)
        for n, name in enumerate(KNOBS):
            x = -.32 + n * .46
            knob = self.box((x, -1.4, 4.48), (.3, .2, .3), SILVER, act=lambda k=name: self.turn(k, .1))
            knob.setPythonTag("knob", name)
            self.box((0, -.55, .25), (.12, .1, .5), BLACK, knob)
            self.dials[name] = knob
            self.text(name, (x, -1.45, 4.08), .12)
        self.door = self.stage.attachNewNode("door")
        self.door.setPos(.6, -1.6, 4.85)
        self.box((0, 0, -.45), (2.4, .1, .9), (.3, .11, .05, 1), self.door, act=self.flip_door)
        self.text("ZENITH", (0, -.08, -.45), .45, parent=self.door)
        self.text("SPACE COMMAND", (0, -.08, -.75), .18, parent=self.door)
        self.box((.6, -1.6, 4.9), (2.4, .15, .12), SILVER, act=self.flip_door)

        self.box((.6, -1.25, 2.85), (2.4, .12, 2.2), SILVER)
        self.box((.6, -1.33, 2.85), (2.2, .1, 2.0), PANEL)
        self.channel = self.text("3", (0, -1.45, 3.35), .5, GREEN)
        def button(label, x, z, fn):
            self.box((x, -1.42, z), (.36, .12, .18), BLACK, act=fn)
            self.text(label, (x, -1.5, z - .25), .13)
        button("VOL+", .55, 3.65, lambda: self.turn_volume(.1))
        button("VOL-", .55, 3.15, lambda: self.turn_volume(-.1))
        button("CH+", 1.0, 3.65, lambda: self.step_channel(1))
        button("CH-", 1.0, 3.15, lambda: self.step_channel(-1))
        button("ON/OFF", 1.45, 3.4, self.toggle_power)
        button("BAND", -.15, 2.6, self.next_band)
        button("ADD", .35, 2.6, lambda: self.mark(False))
        button("SKIP", .85, 2.6, lambda: self.mark(True))
        button("AFC", -.15, 2.15, self.toggle_afc)
        button("ALL+", .85, 2.15, lambda: self.step_channel(1, True))
        button("ALL-", 1.35, 2.15, lambda: self.step_channel(-1, True))
        for i in range(17):
            self.box((.6, -1.25, -.95 + i * .15), (2.4, .1, .07), (.16, .07, .04, 1))

    def make_hiss(self):
        path = Path(__file__).resolve().parent / "hiss.wav"
        if not path.exists():
            with wave.open(str(path), "wb") as f:
                f.setparams((1, 2, 22050, 0, "NONE", ""))
                f.writeframes(struct.pack("<22050h", *[random.randint(-5000, 5000) for _ in range(22050)]))
        sound = self.loader.loadSfx(Filename.fromOsSpecific(str(path)))
        sound.setLoop(True)
        return sound

    def note(self, msg):
        self.osd.node().setText(msg)
        self.note_until = self.clock.getFrameTime() + 2

    def bar(self, name, value):
        n = round(value * 10)
        self.note(f"{name}  [{'|' * n}{'.' * (10 - n)}]")

    def turn(self, name, step):
        self.knobs[name] = min(1, max(0, self.knobs[name] + step))
        self.knobs[name + "_np"].setR((self.knobs[name] - .5) * 270)
        self.bar(name, self.knobs[name])

    def scroll(self, direction, page=True):
        hit = self.pick()
        name = hit.getNetPythonTag("knob") if hit else None
        if name:
            self.turn(name, .1 * direction)
        elif page:
            self.turn_page(-direction)

    def flip_door(self):
        self.door_open = not self.door_open
        self.door.hprInterval(.35, (0, -165 if self.door_open else 0, 0)).start()

    def turn_volume(self, step):
        if self.power:
            self.mute, self.volume = False, min(1, max(0, self.volume + step))
            self.bar("VOLUME", self.volume)

    def toggle_mute(self):
        self.mute = not self.mute
        self.note("MUTE" if self.mute else "SOUND")

    def toggle_mono(self):
        self.mono = not self.mono
        self.note("MONOCHROME" if self.mono else "COLOR")

    def toggle_power(self):
        if self.power and self.playing:
            self.toggle_play()
        self.power = not self.power

    def limits(self):
        return (2, 69) if self.band == 0 else (1, 125)

    def step_channel(self, step, every=False):
        if not self.power:
            return
        lo, hi = self.limits()
        for _ in range(hi):
            self.chan = lo + (self.chan - lo + step) % (hi - lo + 1)
            if every or self.chan not in self.skipped:
                break

    def type_digit(self, d):
        self.typed, self.typed_at = (self.typed + d)[-3:], self.clock.getFrameTime()

    def next_band(self):
        self.band = (self.band + 1) % 4
        self.chan = max(self.limits()[0], min(self.chan, self.limits()[1]))
        self.note("BAND: " + BANDS[self.band])

    def mark(self, skip):
        (self.skipped.add if skip else self.skipped.discard)(self.chan)
        self.note(f"CH {self.chan} {'SKIPPED' if skip else 'ADDED'}")

    def toggle_afc(self):
        self.afc = not self.afc
        self.note("AFC: SEARCH" if self.afc else "AFC: FIXED")

    def update_screen(self):
        now, dt = self.clock.getFrameTime(), self.clock.getDt()
        if self.typed and now - self.typed_at > 1.2:
            lo, hi = self.limits()
            if self.power and lo <= int(self.typed) <= hi:
                self.chan = int(self.typed)
            self.typed = ""
        rate = dt / (.9 if self.power else -.45)
        self.beam = min(1, max(0, self.beam + rate))
        game = self.chan == 3 and self.game is not None
        tape = self.chan == 3 and self.game is None and self.movie is not None and (self.playing or self.position > 0)
        src = 2 if tape or game else 1 if self.chan == 3 else 0
        uvscale, fit = (1, 1), (1, 1)
        if tape:
            uvscale = self.movie.getTexScale()
            a = self.movie.getVideoWidth() / self.movie.getVideoHeight() / (6.2 / 4.7)
            fit = (min(1, a), min(1, 1 / a))
        g = self.glass
        g.setTexture(self.game.tex if game else self.movie if tape else self.blank, 1)   # must be a real texture so frames update
        g.setShaderInput("uvscale", uvscale[0], uvscale[1])
        g.setShaderInput("fit", *fit)
        for key, value in (("src", src), ("time", now % 100), ("mono", self.mono),
                           ("color", self.knobs["COLOR"]), ("tint", self.knobs["TINT"]),
                           ("bright", self.knobs["BRIGHT"]), ("contr", self.knobs["CONTR"]),
                           ("sharp", self.knobs["SHARP"]), ("beam", self.beam),
                           ("jitter", 0 if self.playing or game else 1)):
            g.setShaderInput(key, float(value))
        level = self.volume if self.power and not self.mute else 0
        if self.sound:
            self.sound.setVolume(level if self.chan == 3 else 0)
        self.hiss.setVolume(level * .4)
        snow = self.power and src == 0
        if snow and self.hiss.status() != AudioSound.PLAYING:
            self.hiss.play()
        elif not snow:
            self.hiss.stop()
        self.channel.node().setText((self.typed or str(self.chan)) if self.power else "")
        msg = ""
        if self.power and src == 1:
            msg = "PRESS PLAY" if self.movie else "INSERT TAPE"
        self.message.node().setText(msg)
        if now > self.note_until or not self.power:
            self.osd.node().setText("")
