"""
ASTERAS — Blender (bpy) cinematic title scene
Dark + yellow (#FFD329) visual identity.
Run inside Blender: blender --background --python asteras_title_scene.py

This builds a 9:16 vertical cinematic title shot:
- dark environment
- emissive yellow ring / accent
- camera push-in
- volumetric-style lighting feel (eevee bloom/glare)
"""
import bpy
import math

# --- clean scene ---
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'BLENDER_EEVEE'
scene.render.resolution_x = 1080
scene.render.resolution_y = 1920
scene.render.fps = 30
scene.frame_start = 1
scene.frame_end = 120

# world
world = bpy.data.worlds.new("AsterasWorld")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (0.02, 0.022, 0.03, 1)  # near-black
bg.inputs[1].default_value = 0.5

# camera
cam_data = bpy.data.cameras.new("Camera")
cam_data.lens = 50
cam_obj = bpy.data.objects.new("Camera", cam_data)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj
cam_obj.location = (0, -6, 1.2)
cam_obj.rotation_euler = (math.radians(82), 0, 0)

# camera push-in
cam_obj.keyframe_insert(data_path="location", frame=1)
cam_obj.location = (0, -4.8, 1.0)
cam_obj.keyframe_insert(data_path="location", frame=120)
for fcurve in cam_obj.animation_data.action.fcurves:
    for kp in fcurve.keyframe_points:
        kp.interpolation = 'BEZIER'

# yellow emissive ring
bpy.ops.mesh.primitive_torus_add(major_radius=1.4, minor_radius=0.025, location=(0,0,1.0))
ring = bpy.context.active_object
ring.name = "YellowRing"
mat = bpy.data.materials.new(name="YellowEmissive")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()
out = nodes.new(type='ShaderNodeOutputMaterial')
em = nodes.new(type='ShaderNodeEmission')
em.inputs[0].default_value = (1.0, 0.83, 0.16, 1)  # #FFD329
em.inputs[1].default_value = 15.0
links.new(em.outputs[0], out.inputs[0])
ring.data.materials.append(mat)

# subtle floor plane
bpy.ops.mesh.primitive_plane_add(size=20, location=(0,2,-0.5))
plane = bpy.context.active_object
plane_mat = bpy.data.materials.new(name="DarkPlane")
plane_mat.use_nodes = True
pbsdf = plane_mat.node_tree.nodes.get("Principled BSDF")
pbsdf.inputs["Base Color"].default_value = (0.04, 0.043, 0.05, 1)
pbsdf.inputs["Roughness"].default_value = 0.35
pbsdf.inputs["Metallic"].default_value = 0.6
plane.data.materials.append(plane_mat)

# area light
light_data = bpy.data.lights.new(name="KeyLight", type='AREA')
light_data.energy = 120
light_data.color = (1.0, 0.88, 0.55)
light_obj = bpy.data.objects.new(name="KeyLight", object_data=light_data)
scene.collection.objects.link(light_obj)
light_obj.location = (2, -2, 4)
light_obj.rotation_euler = (math.radians(45), 0, math.radians(25))

# yellow rim light
rim_data = bpy.data.lights.new(name="RimLight", type='SPOT')
rim_data.energy = 300
rim_data.color = (1.0, 0.83, 0.16)
rim_obj = bpy.data.objects.new(name="RimLight", object_data=rim_data)
scene.collection.objects.link(rim_obj)
rim_obj.location = (-3, 3, 3)
rim_obj.rotation_euler = (math.radians(60), 0, math.radians(-45))

# render settings for cinematic look
scene.eevee.taa_render_samples = 64
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = "//asteras_title_frame_"

# output a .blend
bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath("//asteras_title_scene.blend"))
print("ASTERAS Blender title scene created.")
