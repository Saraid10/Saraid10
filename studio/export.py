"""blender -b -P studio/export.py -- <site-assets-dir> <desk-samples>

Writes desk.glb (board, Esc, DEL) and the two lit desktops the site lays
underneath them; 0 samples skips the desktops. The desktops are photographed from straight above with the
board hidden from the lens but still casting its shadow.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import scene as S

out = Path(sys.argv[sys.argv.index("--") + 1])
spp = int(sys.argv[sys.argv.index("--") + 2])
out.mkdir(parents=True, exist_ok=True)

m, esc = S.build()
S.build_del(m)
bpy.data.objects.remove(bpy.data.objects["desk"])
for ob in list(bpy.data.objects):
    for mod in list(ob.modifiers):
        ob.modifiers.remove(mod)
# Blender's surface graphs don't travel, so send the plain paint; site/src/weld.js adds the wear.
for mat in bpy.data.materials:
    for sock in mat.node_tree.nodes["Principled BSDF"].inputs:
        for link in list(sock.links):
            mat.node_tree.links.remove(link)
bpy.ops.export_scene.gltf(filepath=str(out / "desk.glb"), export_format="GLB", export_apply=False,
                          export_yup=True, export_animations=False, export_texcoords=False,
                          export_tangents=False, export_morph=False, export_skins=False)

for theme in ("day", "night") if spp else ():
    m, esc = S.build(with_esc=False)
    S.light(theme, m)
    for ob in bpy.data.objects:
        if ob.type == "MESH" and ob.name != "desk":
            ob.visible_camera = False
    cam = S.camera(loc=(0, 0, 40), target=(0, 0, 0))
    cam.rotation_euler = (0, 0, 0)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 30
    cam.data.dof.use_dof = False
    S.cycles(2048, 1364, spp)
    r = bpy.context.scene.render
    r.image_settings.file_format = "JPEG"
    r.image_settings.quality = 88
    r.filepath = str(out / f"desk-{theme}.jpg")
    bpy.ops.render.render(write_still=True)
