"""blender -b -P studio/still.py -- <day|night> <width> <height> <samples> <out.png>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import scene as S

theme, w, h, spp, out = sys.argv[sys.argv.index("--") + 1:][:5]
m, esc = S.build()
esc.location = (-1, 0, S.KEY_Z + S.KEY_H - .045)
esc.rotation_euler = (0, 0, .12)
S.light(theme, m)
S.camera()
S.cycles(int(w), int(h), int(spp))
bpy.context.scene.render.filepath = out
bpy.ops.render.render(write_still=True)
