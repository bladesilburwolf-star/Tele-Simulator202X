"""Procedural 512px surface textures and a cylinder mesh."""
import math
import numpy as np
from panda3d.core import *

def _tex(a):
    t = Texture()
    t.setup2dTexture(512, 512, Texture.TUnsignedByte, Texture.FLuminance)
    t.setRamImage(np.clip(a * 255, 0, 255).astype(np.uint8).tobytes())
    t.setMinfilter(SamplerState.FTLinearMipmapLinear)
    t.setAnisotropicDegree(8)
    return t

def make_textures():
    rng = np.random.default_rng(7)
    y, x = np.mgrid[0:512, 0:512] / 512.0
    n = rng.random((512, 512))
    warp = .025 * np.sin(x * 6.283 * 2 + np.sin(y * 19)) + .01 * np.sin(x * 31 + y * 7)
    grain = np.abs(np.sin((y + warp) * math.pi * 23)) ** .4
    return {"wood": _tex(.55 + .45 * grain + .12 * (n - .5) + .12 * np.sin((y + warp) * 57)),
            "metal": _tex(.88 + .2 * (rng.random((512, 1)) - .5) + .06 * (n - .5)),
            "plastic": _tex(.94 + .12 * (n - .5)),
            "cloth": _tex(.75 + .25 * np.sin(x * 400) * np.sin(y * 400) + .2 * (n - .5))}

def cylinder(sides=24):
    """Unit cylinder facing the viewer (axis along Y)."""
    data = GeomVertexData("cyl", GeomVertexFormat.getV3n3t2(), Geom.UHStatic)
    v, n, uv = (GeomVertexWriter(data, k) for k in ("vertex", "normal", "texcoord"))
    tris = GeomTriangles(Geom.UHStatic)
    def add(p, nm):
        v.addData3(*p); n.addData3(*nm); uv.addData2(p[0] + .5, p[2] + .5)
        return v.getWriteRow() - 1
    for i in range(sides):
        a, b = (2 * math.pi * k / sides for k in (i, i + 1))
        pa, pb = (math.cos(a) * .5, math.sin(a) * .5), (math.cos(b) * .5, math.sin(b) * .5)
        tris.addVertices(add((0, -.5, 0), (0, -1, 0)), add((pa[0], -.5, pa[1]), (0, -1, 0)),
                         add((pb[0], -.5, pb[1]), (0, -1, 0)))
        q = [add((p[0], d, p[1]), (p[0] * 2, 0, p[1] * 2)) for p, d in
             ((pa, -.5), (pa, .5), (pb, .5), (pb, -.5))]
        tris.addVertices(q[0], q[1], q[2]); tris.addVertices(q[0], q[2], q[3])
    geom = Geom(data); geom.addPrimitive(tris)
    node = GeomNode("cyl"); node.addGeom(geom)
    return NodePath(node)
