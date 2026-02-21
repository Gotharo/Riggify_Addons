bl_info = {
    "name": "Rigify Anchor Pro Tools",
    "author": "Senior Blender Dev & You",
    "version": (1, 9),
    "blender": (4, 5, 0),
    "location": "View3D > N-Panel > Rigify Utils",
    "description": "Snap & Link con auto-indexado inteligente (.001, .002)",
    "category": "Rigging",
}

import bpy

# --- OPERADOR 1: ANCHORS BÁSICOS ---
class RIGIFY_OT_AddAnchors(bpy.types.Operator):
    bl_idname = "armature.add_rigify_anchors"
    bl_label = "Inject Hand Anchors"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        obj = context.active_object
        if not obj or obj.type != 'ARMATURE': return {'CANCELLED'}
        bpy.ops.object.mode_set(mode='EDIT')
        armature = obj.data
        for side in ['L', 'R']:
            anchor_name = f"Anchor_{side}"
            parent_name = f"ORG-forearm.{side}"
            if parent_name in armature.edit_bones:
                bone = armature.edit_bones.get(anchor_name) or armature.edit_bones.new(anchor_name)
                parent = armature.edit_bones[parent_name]
                bone.head = parent.tail
                bone.tail = parent.tail + (parent.tail - parent.head).normalized() * 0.1
                bone.parent = parent
                bone.use_deform = False
        bpy.ops.object.mode_set(mode='POSE')
        return {'FINISHED'}

# --- OPERADOR 2: SNAP & LINK (AUTO-INDEX) ---
class RIGIFY_OT_StepByStepLink(bpy.types.Operator):
    bl_idname = "armature.step_by_step_link"
    bl_label = "Snap & Link"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        if len(context.selected_pose_bones) < 2:
            self.report({'ERROR'}, "Selecciona 1: Hueso Esclavo, 2: Hueso Master")
            return {'CANCELLED'}

        bone_slave = context.selected_pose_bones[0] 
        bone_master = context.selected_pose_bones[1] 
        
        name_slave = bone_slave.name
        name_master = bone_master.name
        rig_slave = bone_slave.id_data
        rig_master = bone_master.id_data

        # --- EL SCANNER DE ÍNDICES ---
        # Buscamos el sufijo más alto en los constraints del hueso esclavo
        highest_idx = 0
        for c in bone_slave.constraints:
            if c.name.startswith("Link_Loc."):
                parts = c.name.split('.')
                if len(parts) > 1 and parts[-1].isdigit():
                    highest_idx = max(highest_idx, int(parts[-1]))
                    
        # Calculamos el siguiente número y lo formateamos a 3 dígitos (ej. 001, 002)
        next_idx = highest_idx + 1
        suffix = f"{next_idx:03d}"
        
        side = "L" if "L" in name_slave.upper() else "R"
        # Ahora el hueso Anchor también será único en cada ejecución!
        anchor_name = f"Anchor_{side}_Link.{suffix}"

        # 2. Crear Anchor ÚNICO en Master
        bpy.ops.object.mode_set(mode='OBJECT')
        context.view_layer.objects.active = rig_master
        bpy.ops.object.mode_set(mode='EDIT')
        
        ebs_master = rig_master.data.edit_bones
        new_eb = ebs_master.new(anchor_name) # Ya no necesitamos borrar el viejo
        parent_eb = ebs_master.get(name_master)
        
        new_eb.parent = parent_eb
        new_eb.use_deform = False
        new_eb.head = parent_eb.head
        new_eb.tail = parent_eb.tail

        # 3. Snap Temporal
        bpy.ops.object.mode_set(mode='POSE')
        context.view_layer.update()
        
        p_anchor = rig_master.pose.bones.get(anchor_name)
        
        c_loc = p_anchor.constraints.new('COPY_LOCATION')
        c_loc.name = "Temp_Loc" # Al ser un hueso nuevo, no importa el nombre temporal
        c_loc.target = rig_slave
        c_loc.subtarget = name_slave
        
        c_rot = p_anchor.constraints.new('COPY_ROTATION')
        c_rot.name = "Temp_Rot"
        c_rot.target = rig_slave
        c_rot.subtarget = name_slave

        rig_master.data.bones.active = rig_master.data.bones[anchor_name]
        
        # Con esto aseguramos que aplicamos el nombre exacto que Blender le haya dado
        bpy.ops.constraint.apply(constraint=c_loc.name, owner='BONE')
        bpy.ops.constraint.apply(constraint=c_rot.name, owner='BONE')

        # 4. Vincular Esclavo al Anchor ÚNICO
        context.view_layer.objects.active = rig_slave
        bpy.ops.object.mode_set(mode='POSE')
        
        p_slave = rig_slave.pose.bones.get(name_slave)
        
        # Asignamos los nombres indexados perfectos
        cf_loc = p_slave.constraints.new('COPY_LOCATION')
        cf_loc.name = f"Link_Loc.{suffix}"
        cf_loc.target = rig_master
        cf_loc.subtarget = anchor_name
        
        cf_rot = p_slave.constraints.new('COPY_ROTATION')
        cf_rot.name = f"Link_Rot.{suffix}"
        cf_rot.target = rig_master
        cf_rot.subtarget = anchor_name

        rig_slave.data.bones.active = rig_slave.data.bones[name_slave]

        self.report({'INFO'}, f"Creado: {cf_loc.name} y {cf_rot.name} apuntando a {anchor_name}")
        return {'FINISHED'}

# --- INTERFAZ (N-PANEL) ---
class RIGIFY_PT_AnchorPanel(bpy.types.Panel):
    bl_label = "Rigify Anchor Pro"
    bl_idname = "RIGIFY_PT_AnchorPanel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Rigify Utils'

    def draw(self, context):
        layout = self.layout
        
        box = layout.box()
        box.label(text="Básico", icon='ARMATURE_DATA')
        box.operator("armature.add_rigify_anchors", text="Inject Hand Anchors")
        
        box = layout.box()
        box.label(text="Vínculo de Personajes", icon='LINKED')
        box.operator("armature.step_by_step_link", text="Snap & Link")
        box.label(text="Second Child of First Selected", icon='INFO')

# --- REGISTRO DE CLASES ---
classes = (
    RIGIFY_OT_AddAnchors,
    RIGIFY_OT_StepByStepLink,
    RIGIFY_PT_AnchorPanel,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)

def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)

if __name__ == "__main__":
    register()