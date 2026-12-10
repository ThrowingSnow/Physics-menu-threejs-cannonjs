"""
blender_setup.py  -  Haus-Arbeitsmodell in Blender schoen einrichten

Importiert house.glb und richtet alles ein, was man sonst von Hand klickt:
  - Sammlungen pro Stockwerk (Dach, OG3 ... UG, Umgebung) zum Ein-/Ausblenden
  - Materialien: echtes Glas, Holzmaserung (Theken, Balken, Tueren), Metall-Handlauf,
    Beton-Decken, weisse Modellwaende, Raumfarben matt
  - Modellsockel unter dem Haus, Sonne + Himmel
  - Kameras: "Axo" (Axonometrie, orthografisch), "Perspektive", "Grundriss" (von oben)
  - Kantenlinien beim Rendern (Freestyle) wie im Web-Viewer
  - Viewport: Solid-Ansicht mit Kavitaet + Umrissen

Verwendung
  A) In Blender: Datei > Neu > Allgemein, dann Arbeitsbereich "Scripting",
     blender_setup.py oeffnen und auf "Skript ausfuehren" (Play) klicken.
     house.glb muss im selben Ordner liegen (sonst GLB_PATH unten anpassen).
  B) Kommandozeile:
       blender --python blender_setup.py
       blender -b --python blender_setup.py -- --render haus.png            (Eevee)
       blender -b --python blender_setup.py -- --render haus.png --engine cycles --samples 64
       blender -b --python blender_setup.py -- --save haus.blend
       weitere Optionen: --camera Axo|Perspektive|Grundriss   --res 1200x800
                         --hide Dach,OG3,OG2   (Stockwerke ausblenden, z.B. fuer einen Schnitt)

Getestet mit Blender 5.0; Blender 4.2+ sollte ebenfalls laufen.
"""

import bpy, math, os, sys
from mathutils import Vector

# ----------------------------------------------------------------------------
# Einstellungen
# ----------------------------------------------------------------------------
GLB_PATH = None            # None = house.glb neben diesem Skript
CLEAR_SCENE = True         # Standard-Wuerfel/Licht/Kamera und alte Importe entfernen
ENGINE = "EEVEE"           # "EEVEE" (schnell) oder "CYCLES" (schoener, langsamer)
LINES = True               # Kantenlinien (Freestyle) beim Rendern
RES = (2400, 1600)

LEVEL_ORDER = ["Dach", "OG3", "OG2", "OG1", "EG", "UG", "Umgebung"]


# ----------------------------------------------------------------------------
# Argumente (nach "--") und Pfade
# ----------------------------------------------------------------------------
def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opts = {"render": None, "save": None, "engine": None, "samples": None, "glb": None, "camera": "Axo", "res": None, "hide": None}
    i = 0
    while i < len(argv):
        k = argv[i].lstrip("-")
        if k in opts and i + 1 < len(argv):
            opts[k] = argv[i + 1]; i += 2
        else:
            i += 1
    return opts


def script_dir():
    try:
        sd = bpy.context.space_data
        if sd and getattr(sd, "text", None) and sd.text.filepath:
            return os.path.dirname(bpy.path.abspath(sd.text.filepath))
    except Exception:
        pass
    f = globals().get("__file__")
    if f and os.path.exists(f):
        return os.path.dirname(os.path.abspath(f))
    return os.getcwd()


# ----------------------------------------------------------------------------
# Szene vorbereiten + Import
# ----------------------------------------------------------------------------
def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    for blocks in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for b in list(blocks):
            if b.users == 0:
                blocks.remove(b)


def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


def organize_collections(objs):
    """Eine Sammlung pro Stockwerk unter 'Haus' (oben -> unten)."""
    scene = bpy.context.scene
    haus = bpy.data.collections.new("Haus"); scene.collection.children.link(haus)
    tops = [o for o in objs if o.parent is None]
    names = sorted({o.name.split(".")[0] for o in tops},
                   key=lambda n: LEVEL_ORDER.index(n) if n in LEVEL_ORDER else 99)
    cols = {}
    for n in names:
        c = bpy.data.collections.new(n); haus.children.link(c); cols[n] = c

    def move(o, col):
        for uc in list(o.users_collection):
            uc.objects.unlink(o)
        col.objects.link(o)
        for ch in o.children:
            move(ch, col)

    for o in tops:
        move(o, cols.get(o.name.split(".")[0], haus))
    return haus, cols


# ----------------------------------------------------------------------------
# Materialien
# ----------------------------------------------------------------------------
def bsdf_of(mat):
    if hasattr(mat, "use_nodes") and not mat.use_nodes:
        mat.use_nodes = True
    for n in mat.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return n
    return None


def set_in(bsdf, name, value):
    if bsdf and name in bsdf.inputs:
        bsdf.inputs[name].default_value = value


def see_through(mat, alpha):
    """Durchsichtig in Eevee (Blended) und Cycles."""
    set_in(bsdf_of(mat), "Alpha", alpha)
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    elif hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    if hasattr(mat, "use_backface_culling"):
        mat.use_backface_culling = False


def add_wood(mat, light=(0.78, 0.58, 0.36, 1), dark=(0.45, 0.30, 0.17, 1), scale=6.0):
    nt = mat.node_tree; b = bsdf_of(mat)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave"); wave.wave_type = "BANDS"
    wave.inputs["Scale"].default_value = scale; wave.inputs["Distortion"].default_value = 6.0
    wave.inputs["Detail"].default_value = 3.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = dark; ramp.color_ramp.elements[1].color = light
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    set_in(b, "Roughness", 0.45)


def add_concrete(mat, base=(0.78, 0.78, 0.76, 1)):
    nt = mat.node_tree; b = bsdf_of(mat)
    noise = nt.nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 18.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = tuple(c * 0.9 for c in base[:3]) + (1,)
    ramp.color_ramp.elements[1].color = base
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.08
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    set_in(b, "Roughness", 0.85)


def style_materials():
    for mat in bpy.data.materials:
        key = mat.name.split(".")[0]; b = bsdf_of(mat)
        if not b:
            continue
        set_in(b, "Specular IOR Level", 0.4)
        if key == "glass":
            set_in(b, "Base Color", (0.85, 0.93, 1.0, 1)); set_in(b, "Roughness", 0.03)
            set_in(b, "IOR", 1.45); set_in(b, "Transmission Weight", 1.0); see_through(mat, 0.35)
        elif key == "shell":
            set_in(b, "Base Color", (0.92, 0.93, 0.95, 1)); set_in(b, "Roughness", 0.4); see_through(mat, 0.07)
        elif key == "slab":
            add_concrete(mat, (0.80, 0.80, 0.80, 1)); see_through(mat, 0.35)
        elif key == "roof":
            set_in(b, "Base Color", (0.55, 0.36, 0.30, 1)); set_in(b, "Roughness", 0.7); see_through(mat, 0.30)
        elif key == "trott":
            add_concrete(mat, (0.62, 0.62, 0.63, 1))
            if hasattr(mat, "surface_render_method"): mat.surface_render_method = "DITHERED"
            set_in(b, "Alpha", 1.0)
        elif key == "part":
            set_in(b, "Base Color", (0.95, 0.94, 0.91, 1)); set_in(b, "Roughness", 0.75)
        elif key in ("ctop", "beam"):
            add_wood(mat, scale=5.0 if key == "ctop" else 3.0)
        elif key == "door":
            add_wood(mat, light=(0.55, 0.40, 0.27, 1), dark=(0.32, 0.22, 0.14, 1), scale=4.0)
        elif key in ("rail", "frame"):
            set_in(b, "Base Color", (0.10, 0.10, 0.11, 1)); set_in(b, "Metallic", 1.0); set_in(b, "Roughness", 0.35)
        elif key == "cbase":
            set_in(b, "Base Color", (0.16, 0.16, 0.18, 1)); set_in(b, "Roughness", 0.55)
        elif key in ("column", "stair"):
            add_concrete(mat, (0.70, 0.70, 0.70, 1) if key == "column" else (0.62, 0.62, 0.64, 1))
        elif key == "appli":
            set_in(b, "Base Color", (0.95, 0.95, 0.96, 1)); set_in(b, "Roughness", 0.25)
        elif key == "sill":
            set_in(b, "Base Color", (0.92, 0.92, 0.92, 1)); set_in(b, "Roughness", 0.3)
        elif key.startswith("room"):
            set_in(b, "Roughness", 0.9)


# ----------------------------------------------------------------------------
# Sockel, Licht, Himmel
# ----------------------------------------------------------------------------
def scene_bounds(objs):
    lo = Vector((1e9, 1e9, 1e9)); hi = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        if o.type != "MESH":
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, w)); hi = Vector(map(max, hi, w))
    return lo, hi


def add_base(lo, hi, col):
    """Modellsockel unter dem Keller, wie bei einem Architekturmodell."""
    m = 1.2; th = 0.35
    bpy.ops.mesh.primitive_cube_add(size=1)
    base = bpy.context.active_object; base.name = "Modellsockel"
    base.scale = ((hi.x - lo.x) + 2*m, (hi.y - lo.y) + 2*m, th)
    base.location = ((lo.x + hi.x)/2, (lo.y + hi.y)/2, lo.z - th/2 - 0.02)
    mat = bpy.data.materials.new("sockel"); b = bsdf_of(mat)
    set_in(b, "Base Color", (0.88, 0.87, 0.84, 1)); set_in(b, "Roughness", 0.9)
    base.data.materials.append(mat)
    for uc in list(base.users_collection): uc.objects.unlink(base)
    col.objects.link(base)
    return base


def add_lights(lo, hi):
    sun_data = bpy.data.lights.new("Sonne", "SUN")
    sun_data.energy = 4.5; sun_data.angle = math.radians(3.0); sun_data.color = (1.0, 0.96, 0.9)
    sun = bpy.data.objects.new("Sonne", sun_data)
    sun.rotation_euler = (math.radians(50), math.radians(8), math.radians(35))
    bpy.context.scene.collection.objects.link(sun)

    world = bpy.context.scene.world or bpy.data.worlds.new("Welt")
    bpy.context.scene.world = world
    if hasattr(world, "use_nodes") and not world.use_nodes:
        world.use_nodes = True
    nt = world.node_tree; bg = nt.nodes.get("Background") or nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    types = [e.identifier for e in sky.bl_rna.properties["sky_type"].enum_items]
    for t in ("MULTIPLE_SCATTERING", "NISHITA", "HOSEK_WILKIE"):
        if t in types:
            sky.sky_type = t; break
    if hasattr(sky, "sun_elevation"): sky.sun_elevation = math.radians(38)
    if hasattr(sky, "sun_rotation"):  sky.sun_rotation = math.radians(215)
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.35
    # Kamera sieht einen hellen, ruhigen Hintergrund; beleuchtet wird weiter vom Himmel
    out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
    plain = nt.nodes.new("ShaderNodeBackground"); plain.inputs["Color"].default_value = (0.66, 0.69, 0.73, 1)
    plain.inputs["Strength"].default_value = 1.0
    lp = nt.nodes.new("ShaderNodeLightPath"); mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(bg.outputs["Background"], mix.inputs[1])
    nt.links.new(plain.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])


# ----------------------------------------------------------------------------
# Kameras
# ----------------------------------------------------------------------------
def add_cameras(lo, hi, fit_objs):
    """Drei Kameras, jeweils exakt auf das Modell eingepasst (camera_fit_coords)."""
    center = (lo + hi) / 2; size = hi - lo; R = max(size.x, size.y, size.z)
    coords = []
    for o in fit_objs:
        if o.type == "MESH":
            for c in o.bound_box:
                coords.extend(o.matrix_world @ Vector(c))
    cams = {}

    def cam(name, ortho, direction, lens=35, rot=None, margin=1.06):
        cd = bpy.data.cameras.new(name); cd.clip_end = R * 40
        if ortho: cd.type = "ORTHO"
        else:     cd.lens = lens
        co = bpy.data.objects.new(name, cd)
        bpy.context.scene.collection.objects.link(co)
        if rot is not None:
            co.rotation_euler = rot
        else:
            co.rotation_mode = "QUATERNION"
            co.rotation_quaternion = (-direction).to_track_quat("-Z", "Y")
        co.location = center + direction * R * 3
        bpy.context.view_layer.update()
        loc, scale = co.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), coords)
        co.location = loc
        if ortho:
            cd.ortho_scale = scale * margin
            co.location = loc + (co.matrix_world.to_quaternion() @ Vector((0, 0, 1))) * R * 2  # genug Abstand
        else:
            back = co.matrix_world.to_quaternion() @ Vector((0, 0, 1))
            co.location = loc + back * (loc - center).length * (margin - 1) * 2
        cams[name] = co

    # Blender-Achsen nach dem glTF-Import: X = Osten, +Y = Norden (Outdoor-Seite), Z = oben
    cam("Axo", True, Vector((1.0, 1.15, 0.95)).normalized())          # von Nordosten
    cam("Perspektive", False, Vector((-1.3, -1.7, 1.05)).normalized(), lens=32)  # von Suedwesten
    cam("Grundriss", True, Vector((0, 0, 1)), rot=(0, 0, 0))         # Norden oben im Bild
    bpy.context.scene.camera = cams["Axo"]
    return cams


# ----------------------------------------------------------------------------
# Render + Viewport
# ----------------------------------------------------------------------------
def setup_render(engine, samples):
    scene = bpy.context.scene; r = scene.render
    ids = [e.identifier for e in r.bl_rna.properties["engine"].enum_items]
    if engine.upper() == "CYCLES" and "CYCLES" not in ids:
        try:
            import addon_utils; addon_utils.enable("cycles", default_set=True)
            ids = [e.identifier for e in r.bl_rna.properties["engine"].enum_items]
        except Exception:
            pass
    if engine.upper() == "CYCLES" and "CYCLES" in ids:
        r.engine = "CYCLES"; scene.cycles.samples = int(samples or 128)
        scene.cycles.use_denoising = True
    else:
        r.engine = next((e for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE") if e in ids), ids[0])
        ev = scene.eevee
        if hasattr(ev, "taa_render_samples"): ev.taa_render_samples = int(samples or 64)
        if hasattr(ev, "use_raytracing"): ev.use_raytracing = True
    r.resolution_x, r.resolution_y = RES
    r.resolution_percentage = 100
    r.film_transparent = False
    try:
        vs = scene.view_settings
        names = [e.identifier for e in vs.bl_rna.properties["view_transform"].enum_items]
        for vt in ("AgX", "Filmic"):
            if vt in names:
                vs.view_transform = vt; break
        try: vs.look = "AgX - Medium High Contrast" if vs.view_transform == "AgX" else "Medium High Contrast"
        except Exception: pass
    except Exception:
        pass
    if LINES and hasattr(r, "use_freestyle"):
        r.use_freestyle = True; r.line_thickness_mode = "ABSOLUTE"; r.line_thickness = 1.0
        fs = bpy.context.view_layer.freestyle_settings
        fs.crease_angle = math.radians(140)
        ls = fs.linesets[0] if len(fs.linesets) else fs.linesets.new("Kanten")
        ls.select_by_visibility = True; ls.visibility = "VISIBLE"
        ls.select_silhouette = ls.select_border = ls.select_crease = True
        ls.linestyle.color = (0.05, 0.05, 0.07); ls.linestyle.thickness = 1.4
        ls.linestyle.alpha = 1.0


def setup_viewport():
    """Solid-Ansicht mit Materialfarben, Kavitaet und Umrissen (nur mit Benutzeroberflaeche)."""
    try:
        for win in bpy.context.window_manager.windows:
            for area in win.screen.areas:
                if area.type != "VIEW_3D":
                    continue
                for sp in area.spaces:
                    if sp.type != "VIEW_3D":
                        continue
                    sh = sp.shading
                    sh.type = "SOLID"; sh.color_type = "MATERIAL"; sh.light = "STUDIO"
                    sh.show_cavity = True; sh.cavity_type = "BOTH"
                    sh.show_object_outline = True; sh.show_shadows = True
                    sp.overlay.show_floor = False
    except Exception:
        pass


# ----------------------------------------------------------------------------
def main():
    opts = parse_args()
    path = opts["glb"] or GLB_PATH or os.path.join(script_dir(), "house.glb")
    if not os.path.exists(path):
        raise FileNotFoundError("house.glb nicht gefunden: %s  (GLB_PATH im Skript anpassen)" % path)
    if CLEAR_SCENE:
        clear_scene()
    objs = import_glb(path)
    haus, cols = organize_collections(objs)
    style_materials()
    if opts["res"]:
        global RES
        RES = tuple(int(v) for v in opts["res"].lower().split("x"))
    setup_render(opts["engine"] or ENGINE, opts["samples"])
    if opts["hide"]:                          # z.B. --hide Dach,OG3,OG2  -> Schnitt durchs Haus
        for n in opts["hide"].split(","):
            if n.strip() in cols:
                cols[n.strip()].hide_render = True; cols[n.strip()].hide_viewport = True
    visible = [o for o in objs if not any(c.hide_render for c in o.users_collection)]
    lo, hi = scene_bounds(visible)
    base = add_base(*scene_bounds(objs), haus)
    add_lights(lo, hi)
    cams = add_cameras(lo, hi, visible + [base])
    if opts["camera"] in cams:
        bpy.context.scene.camera = cams[opts["camera"]]
    setup_viewport()
    print("Haus eingerichtet: %d Objekte, Stockwerke: %s" % (len(objs), ", ".join(cols)))
    if opts["save"]:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(opts["save"]))
        print("gespeichert:", opts["save"])
    if opts["render"]:
        bpy.context.scene.render.filepath = os.path.abspath(opts["render"])
        bpy.ops.render.render(write_still=True)
        print("gerendert:", opts["render"])


main()
