import bpy, math, os
from mathutils import Vector

# Premium stylized Capybara character generator for Blender background mode.
# Facing direction: -Y. Feet rest on Z=0. Output: GLB + preview renders.
OUT = 'app/src/main/assets/Models'
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------- materials ----------
def fur_material(name, dark_hex, light_hex, roughness=0.88):
    m = bpy.data.materials.new(name)
    m.diffuse_color = tuple(((dark_hex >> s) & 255) / 255 for s in (16, 8, 0)) + (1,)
    m.use_nodes = True
    n = m.node_tree.nodes; l = m.node_tree.links
    p = n.get('Principled BSDF')
    p.inputs['Roughness'].default_value = roughness
    noise = n.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 34
    noise.inputs['Detail'].default_value = 3.2; noise.inputs['Roughness'].default_value = .72
    ramp = n.new('ShaderNodeValToRGB')
    def rgba(h): return tuple(((h >> s) & 255) / 255 for s in (16, 8, 0)) + (1,)
    ramp.color_ramp.elements[0].position = .22; ramp.color_ramp.elements[0].color = rgba(dark_hex)
    ramp.color_ramp.elements[1].position = .78; ramp.color_ramp.elements[1].color = rgba(light_hex)
    bump = n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = .16
    bump.inputs['Distance'].default_value = .035
    l.new(noise.outputs['Fac'], ramp.inputs['Fac'])
    l.new(ramp.outputs['Color'], p.inputs['Base Color'])
    l.new(noise.outputs['Fac'], bump.inputs['Height'])
    l.new(bump.outputs['Normal'], p.inputs['Normal'])
    return m

def simple_mat(name, color, rough=.45, metallic=0.0):
    m = bpy.data.materials.new(name); m.diffuse_color = (*color, 1); m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metallic
    return m

FUR = fur_material('Capybara | warm chestnut fur', 0x75452B, 0xC58B58)
MUZZLE = fur_material('Capybara | soft muzzle', 0xA66D43, 0xD4A06A)
EAR_IN = simple_mat('Ear | warm inner skin', (.48, .19, .14), .72)
NOSE = simple_mat('Nose | dark cocoa', (.105, .055, .035), .3)
EYE = simple_mat('Eyes | deep glossy brown', (.025, .012, .008), .16)
HILITE = simple_mat('Eye glints', (1.0, .88, .70), .12)
PAW = simple_mat('Paws | warm dark brown', (.30, .16, .095), .72)
MOUTH = simple_mat('Mouth details', (.20, .075, .045), .75)

# ---------- mesh construction ----------
def loft(name, rings, material, sides=32, axis='Y', smooth=True):
    """Create a smooth organic loft. Each ring=(axis_position, radius_x, radius_z, center_x, center_z)."""
    verts=[]; faces=[]
    for pos, rx, rz, cx, cz in rings:
        for j in range(sides):
            a=2*math.pi*j/sides
            if axis == 'Y': verts.append((cx + rx*math.cos(a), pos, cz + rz*math.sin(a)))
            else: verts.append((cx + rx*math.cos(a), cz + rz*math.sin(a), pos))
    for i in range(len(rings)-1):
        for j in range(sides):
            a=i*sides+j; b=i*sides+(j+1)%sides
            faces.append((a,b,b+sides,a+sides))
    faces.append(tuple(range(sides-1,-1,-1)))
    start=(len(rings)-1)*sides; faces.append(tuple(start+j for j in range(sides)))
    me=bpy.data.meshes.new(name+'Mesh'); me.from_pydata(verts, [], faces); me.materials.append(material); me.update()
    ob=bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    for poly in me.polygons: poly.use_smooth=True
    sub=ob.modifiers.new('Silhouette polish','SUBSURF'); sub.levels=2; sub.render_levels=2
    return ob

def ellipsoid(name, loc, scale, material, segments=32, rings=20):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(material)
    for p in o.data.polygons: p.use_smooth=True
    sub=o.modifiers.new('Soft surface','SUBSURF'); sub.levels=1; sub.render_levels=1
    return o

def curve_obj(name, points, bevel, material):
    c=bpy.data.curves.new(name+'Curve','CURVE'); c.dimensions='3D'; c.resolution_u=16
    c.bevel_depth=bevel; c.bevel_resolution=4
    spl=c.splines.new('BEZIER'); spl.bezier_points.add(len(points)-1)
    for bp, co in zip(spl.bezier_points, points):
        bp.co=co; bp.handle_left_type='AUTO'; bp.handle_right_type='AUTO'
    o=bpy.data.objects.new(name,c); bpy.context.collection.objects.link(o); o.data.materials.append(material)
    return o

# ---------- body: custom lofts, not assembled primitive balls ----------
body = loft('Body | pear-shaped torso', [
    (-.48,.06,.10,0,1.02),(-.38,.34,.37,0,1.02),(-.18,.48,.49,0,1.03),
    (.12,.52,.52,0,1.02),(.40,.43,.43,0,1.00),(.62,.24,.28,0,.98),(.70,.04,.08,0,.98)
], FUR, 48)
# Neck blends head into torso with a sloping chest profile.
neck = loft('Neck | sloping chest', [
    (-.91,.10,.12,0,1.22),(-.78,.28,.31,0,1.30),(-.57,.35,.37,0,1.34),(-.34,.32,.32,0,1.28)
], FUR, 40)
# Head has a broad cranium and gently tapered bridge toward the muzzle.
head = loft('Head | sculpted capybara profile', [
    (-1.30,.16,.17,0,1.48),(-1.22,.27,.25,0,1.53),(-1.06,.36,.34,0,1.58),
    (-.86,.39,.39,0,1.61),(-.65,.34,.35,0,1.61),(-.48,.22,.25,0,1.58)
], FUR, 48)
# Broad, forward muzzle and lower jaw create the characteristic capybara snout.
muzzle = loft('Muzzle | broad rounded snout', [
    (-1.66,.08,.08,0,1.38),(-1.61,.20,.14,0,1.39),(-1.48,.29,.19,0,1.40),
    (-1.31,.30,.18,0,1.42),(-1.19,.23,.15,0,1.43)
], MUZZLE, 40)
jaw = loft('Lower jaw', [(-1.52,.07,.045,0,1.27),(-1.43,.18,.075,0,1.28),(-1.25,.23,.08,0,1.29),(-1.17,.12,.05,0,1.30)], MUZZLE, 32)
# Nose pad sits at the very front of the snout.
nose = ellipsoid('Nose | soft broad nose', (0,-1.665,1.445), (.145,.075,.105), NOSE)
# nostrils, tiny but visible from the gameplay camera
for s in (-1,1):
    ellipsoid('Nostril '+str(s), (s*.072,-1.724,1.475), (.022,.012,.018), MOUTH, 20, 12)
# Eyes are set wide on the sides/front for readable expression.
for s, side in ((-1,'L'),(1,'R')):
    ellipsoid('Eye socket '+side, (s*.315,-1.015,1.685), (.083,.045,.095), MUZZLE)
    ellipsoid('Eye '+side, (s*.337,-1.052,1.69), (.048,.032,.060), EYE, 24, 16)
    ellipsoid('Eye glint '+side, (s*.349,-1.079,1.716), (.014,.009,.018), HILITE, 16, 10)
# Small rounded ears with inset inner surfaces.
for s, side in ((-1,'L'),(1,'R')):
    ear=ellipsoid('Ear '+side, (s*.285,-.79,1.965), (.125,.105,.17), FUR)
    ear.rotation_euler[1]=s*.18
    inner=ellipsoid('Inner ear '+side, (s*.285,-.884,1.97), (.071,.022,.105), EAR_IN)
    inner.rotation_euler[1]=s*.18
# Four tapered legs, slightly angled and broadening into paws.
legs=[]
for x, side in ((-.34,'L'),(.34,'R')):
    for y, part in ((-.27,'Front'),(.39,'Back')):
        # custom Z-axis loft with rings describing the taper and paw flare
        leg=loft(f'{part} leg {side}', [
            (.10,.105,.105,x,y),(.20,.095,.105,x,y),(.37,.105,.12,x,y+.015),
            (.53,.13,.14,x*.94,y+.025),(.66,.16,.15,x*.90,y+.035)
        ], FUR, 28, axis='Z')
        paw=ellipsoid(f'{part} paw {side}', (x,y-.045,.105), (.145,.205,.105), PAW)
        legs.extend([leg,paw])
# Tail: a tiny understated capybara tail.
ellipsoid('Tiny tail', (0,.675,.96), (.075,.10,.075), FUR, 24, 16)
# Mouth line and subtle cheek curves.
curve_obj('Mouth line', [(-.09,-1.625,1.30),(0,-1.646,1.285),(.09,-1.625,1.30)], .012, MOUTH)
# A few sculpted fur tufts on crown/back add silhouette detail without looking spiky.
for i,(x,y,z,sz) in enumerate([(-.12,-.78,1.985,.045),(0,-.72,2.005,.05),(.12,-.78,1.985,.045)]):
    tuft=ellipsoid('Crown fur tuft '+str(i), (x,y,z), (sz,.075,.065), FUR, 20, 12)

# ---------- stage and render setup ----------
# Keep all character pieces selected for export.
character=[o for o in bpy.context.scene.objects if o.type in {'MESH','CURVE'}]
bpy.ops.object.select_all(action='DESELECT')
for o in character: o.select_set(True)
bpy.context.view_layer.objects.active=head
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT,'capybara.glb'), export_format='GLB', use_selection=True, export_apply=True)

# Render previews with a soft studio setup.
sc=bpy.context.scene
sc.render.engine='BLENDER_EEVEE_NEXT'
sc.eevee.taa_render_samples=64
sc.render.resolution_x=900; sc.render.resolution_y=900; sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG'; sc.render.film_transparent=False
sc.view_settings.view_transform='AgX'
world=bpy.data.worlds.new('Studio World'); world.use_nodes=True
world.node_tree.nodes['Background'].inputs['Color'].default_value=(.48,.58,.72,1)
world.node_tree.nodes['Background'].inputs['Strength'].default_value=.7
sc.world=world
# Ground plane
bpy.ops.mesh.primitive_plane_add(size=200, location=(0,0,-.025)); ground=bpy.context.object; ground.name='Studio floor'
ground_mat=simple_mat('Studio floor material',(.72,.80,.88),.9); ground.data.materials.append(ground_mat)
# Lights
for name, loc, power, size in [('Key',(-4,-5,6),850,4),('Fill',(4,-2,3.5),500,3),('Rim',(1,4,5),1000,3)]:
    data=bpy.data.lights.new(name,'AREA'); data.energy=power; data.shape='DISK'; data.size=size
    ob=bpy.data.objects.new(name,data); bpy.context.collection.objects.link(ob); ob.location=loc
    ob.rotation_euler=(Vector((0,-.3,1.0))-ob.location).to_track_quat('-Z','Y').to_euler()
# Camera front three-quarter
camdata=bpy.data.cameras.new('Preview Camera'); cam=bpy.data.objects.new('Preview Camera',camdata); bpy.context.collection.objects.link(cam)
cam.location=(3.0,-5.7,2.65); target=Vector((0,-.35,1.0)); cam.rotation_euler=(target- cam.location).to_track_quat('-Z','Y').to_euler(); camdata.lens=55; sc.camera=cam
sc.render.filepath=os.path.abspath('capybara_preview.png'); bpy.ops.render.render(write_still=True)
# Turntable contact sheet: render four orthographic views into separate PNGs.
for name, loc in [('front',(0,-6,1.2)),('side',(6,0,1.2)),('back',(0,6,1.2)),('three_quarter',(4,-5,2.2))]:
    cam.location=loc; cam.rotation_euler=(Vector((0,0,1.0))-cam.location).to_track_quat('-Z','Y').to_euler()
    camdata.type='ORTHO'; camdata.ortho_scale=3.35
    sc.render.filepath=os.path.abspath(f'capybara_{name}.png'); bpy.ops.render.render(write_still=True)
