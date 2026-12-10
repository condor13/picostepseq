# Blender (bpy) scene of the picostepseq control board. usage: python scene.py board.brd texprefix screen.png out.png view res samples
import bpy, bmesh, json, math, sys, re, xml.etree.ElementTree as ET
from mathutils import Matrix, Vector
brd, texp, screenp, outp, view = sys.argv[1:6]; RES=int(sys.argv[6]); SPP=int(sys.argv[7])
R=ET.parse(brd).getroot(); meta=json.load(open(texp+'_meta.json'))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
T=1.6
# ---------- materials
def mat(name,color,rough=0.5,metal=0.0,emit=None,estr=0.0,coat=0.0,trans=0.0,alpha=1.0):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*color,1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    if coat: b.inputs['Coat Weight'].default_value=coat
    if trans: b.inputs['Transmission Weight'].default_value=trans
    if emit: b.inputs['Emission Color'].default_value=(*emit,1); b.inputs['Emission Strength'].default_value=estr
    return m
def srgb(h):
    h=h.lstrip('#'); c=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(((x+0.055)/1.055)**2.4 if x>0.04045 else x/12.92 for x in c)
M={
 'keycap':mat('keycap',srgb('#e7e2d6'),0.55),
 'keycap2':mat('keycap2',srgb('#4b4f57'),0.55),
 'black':mat('black',srgb('#121214'),0.6),
 'knob':mat('knob',srgb('#1a1b1e'),0.45,coat=0.3),
 'knobo':mat('knobo',srgb('#ff6a2b'),0.4,coat=0.4),
 'white':mat('whiteline',srgb('#f2f2f2'),0.4),
 'metal':mat('metal',srgb('#b9bcc2'),0.28,1.0),
 'alu':mat('alu',srgb('#c9ccd2'),0.22,1.0),
 'tin':mat('tin',srgb('#d6d8da'),0.25,1.0),
 'gold':mat('gold',srgb('#d4a64a'),0.25,1.0),
 'cap0603':mat('cap0603',srgb('#b08f62'),0.5),
 'res0603':mat('res0603',srgb('#151515'),0.5),
 'ledwhite':mat('ledwhite',srgb('#f4f1ea'),0.4),
 'housing':mat('housing',srgb('#26272b'),0.3),
 'stem':mat('stem',srgb('#a02020'),0.4),
 'picopcb':mat('picopcb',srgb('#1b6b34'),0.45),
 'chip':mat('chip',srgb('#1c1c1e'),0.55),
 'glass':mat('glass',srgb('#050506'),0.08,coat=1.0),
 'grey':mat('grey',srgb('#8a8d93'),0.5),
 'floor':mat('floor',srgb('#2b2d31'),0.7),
 'edge':mat('edge',srgb('#3b3a2e'),0.6),
}
def led_mat(name,c,strength):
    return mat(name,tuple(x*0.5 for x in c),0.3,emit=c,estr=strength)
# ---------- primitives (local coords, mm)
def obj_from_bm(bm,name,m):
    me=bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o=bpy.data.objects.new(name,me); bpy.context.collection.objects.link(o)
    o.data.materials.append(m); return o
def bx(sx,sy,sz,x=0,y=0,z=0,m=None,bev=0.0,top=1.0,name='box'):
    bm=bmesh.new(); bmesh.ops.create_cube(bm,size=1)
    for v in bm.verts:
        s=top if v.co.z>0 else 1.0
        v.co.x=v.co.x*sx*s+x; v.co.y=v.co.y*sy*s+y; v.co.z=(v.co.z+0.5)*sz+z
    o=obj_from_bm(bm,name,m)
    if bev>0:
        md=o.modifiers.new('bev','BEVEL'); md.width=bev; md.segments=3; md.limit_method='ANGLE'
    for p in o.data.polygons: p.use_smooth=bev>0
    return o
def cy(r,h,x=0,y=0,z=0,m=None,n=48,bev=0.0,r2=None,name='cyl'):
    bm=bmesh.new(); bmesh.ops.create_cone(bm,cap_ends=True,segments=n,radius1=r,radius2=r2 if r2 is not None else r,depth=h)
    for v in bm.verts: v.co.x+=x; v.co.y+=y; v.co.z+=z+h/2
    o=obj_from_bm(bm,name,m)
    if bev>0:
        md=o.modifiers.new('bev','BEVEL'); md.width=bev; md.segments=3; md.limit_method='ANGLE'
    md=o.modifiers.new('ws','WEIGHTED_NORMAL') if False else None
    for p in o.data.polygons: p.use_smooth=True
    o.data.shade_auto_smooth() if hasattr(o.data,'shade_auto_smooth') else None
    return o
def place(objs,e_x,e_y,rot,z0=T):
    m_='M' in (rot or ''); a=float(re.sub('[^0-9.]','',rot or '') or 0)
    if not m_: W=Matrix.Translation((e_x,e_y,z0))@Matrix.Rotation(math.radians(a),4,'Z')
    else: W=Matrix.Translation((e_x,e_y,0))@Matrix.Rotation(math.radians(-a),4,'Z')@Matrix.Rotation(math.pi,4,'Y')
    for o in objs: o.matrix_world=W@o.matrix_world
# ---------- board
out=[tuple(p) for p in meta['outline']][:-1]
bm=bmesh.new(); vs=[bm.verts.new((x,y,0)) for x,y in out]; f=bm.faces.new(vs)
if f.normal.z<0: f.normal_flip()
r=bmesh.ops.extrude_face_region(bm,geom=[f]); top=[g for g in r['geom'] if isinstance(g,bmesh.types.BMVert)]
for v in top: v.co.z=T
bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:]); bm.normal_update()
uv=bm.loops.layers.uv.new()
W_,H_=meta['maxx']-meta['minx'],meta['maxy']-meta['miny']
for fc in bm.faces:
    for l in fc.loops: l[uv].uv=((l.vert.co.x-meta['minx'])/W_,(l.vert.co.y-meta['miny'])/H_)
    zc=sum(v.co.z for v in fc.verts)/len(fc.verts); horiz=abs(fc.normal.z)>0.5
    fc.material_index=(0 if zc>T/2 else 1) if horiz else 2
me=bpy.data.meshes.new('board'); bm.to_mesh(me); bm.free(); board=bpy.data.objects.new('board',me); bpy.context.collection.objects.link(board)
def texmat(name,path):
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree; b=nt.nodes['Principled BSDF']
    t=nt.nodes.new('ShaderNodeTexImage'); t.image=bpy.data.images.load(path); t.interpolation='Cubic'
    nt.links.new(t.outputs['Color'],b.inputs['Base Color'])
    # bright pixels (pads/silk) -> metal-ish where pads; roughness from brightness
    sep=nt.nodes.new('ShaderNodeRGBToBW'); nt.links.new(t.outputs['Color'],sep.inputs[0])
    mr=nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value=0.0; mr.inputs['From Max'].default_value=0.6
    mr.inputs['To Min'].default_value=0.42; mr.inputs['To Max'].default_value=0.5
    nt.links.new(sep.outputs[0],mr.inputs['Value']); nt.links.new(mr.outputs[0],b.inputs['Roughness'])
    b.inputs['Coat Weight'].default_value=0.05
    return m
board.data.materials.append(texmat('top',texp+'_top.png')); board.data.materials.append(texmat('bot',texp+'_bot.png')); board.data.materials.append(M['edge'])
# ---------- components
els=[(e.get('name'),e.get('package'),float(e.get('x')),float(e.get('y')),e.get('rot') or '') for e in R.find('.//elements')]
pk={}
for L in R.find('.//libraries'):
    for p in L.iter('package'): pk[(L.get('library') or L.get('name'),p.get('name'))]=p
pkgs={(e.get('name')):[p for (ln,pn),p in pk.items() if ln==e.get('library') and pn==e.get('package')][0] for e in R.find('.//elements')}
lit={i:c for i,c in enumerate([None]*21)}
playing=5; active={1,3,5,6,9,11,13,14,16}
def step_led(i):
    if i==playing: return led_mat('led%d'%i,(1.0,0.95,0.85),9)
    if i in active: return led_mat('led%d'%i,srgb('#19e0c0'),4)
    if i>16: return led_mat('led%d'%i,srgb('#ff7a2b'),3)
    return led_mat('led%d'%i,srgb('#1a2a3a'),0.6)
import os
BARE=os.environ.get('BARE')=='1'
for name,pkg,x,y,rot in (els if not BARE else []):
    o=[]
    if pkg=='CHERRY-MX':
        i=int(name[2:]); lm=step_led(i)
        o+= [bx(13.9,13.9,5.0,0,0,0,lm,bev=0.3,name=name+'_low'),
             bx(15.4,15.4,5.4,0,0,5.0,M['housing'],bev=0.6,top=0.78,name=name+'_up')]
        o+= [bx(7.0,1.2,3.0,0,0,9.0,M['stem']),bx(1.2,4.0,3.0,0,0,9.0,M['stem'])]
        kc=M['keycap'] if i<=16 else M['keycap2']
        o+= [bx(18.0,18.0,7.6,0,0,11.6,kc,bev=1.4,top=0.80,name=name+'_cap')]
    elif pkg=='PEC11+SWITCH':
        o+= [bx(12.0,13.4,6.6,0,0,0,M['metal'],bev=0.2),cy(3.6,6.0,0,0,6.6,M['alu']),cy(3.0,4.0,0,0,12.6,M['alu'])]
        o+= [cy(7.8,13.0,0,0,13.2,M['knob'],n=64,bev=0.6,r2=7.4),bx(0.9,4.5,0.25,0,4.2,26.2,M['white'])]
        for k in range(24):
            a=2*math.pi*k/24; o.append(bx(0.8,0.7,10.0,7.55*math.cos(a),7.55*math.sin(a),14.6,M['knob']))
            o[-1].rotation_euler=(0,0,a)
    elif pkg=='ALPS_POT_VERTICAL_PS':
        orange= name=='VOL_MAIN_ADC'
        o+= [bx(9.8,11.0,6.5,0,0,0,M['metal'],bev=0.2),cy(3.5,5.0,0,0,6.5,M['alu']),cy(3.0,3.0,0,0,11.5,M['alu'])]
        o+= [cy(6.2,11.5,0,0,12.5,M['knobo'] if orange else M['knob'],n=64,bev=0.5,r2=5.8),bx(0.8,3.6,0.25,0,3.2,24.0,M['white'])]
    elif pkg=='D6R':
        col=M['knobo'] if name=='PLAY' else M['grey']
        o+= [bx(9.0,9.0,6.0,0,0,0,M['black'],bev=0.4),cy(4.6,4.5,0,0,6.0,col,bev=0.6,r2=4.4)]
    elif pkg=='REX012864J':
        o+= [bx(75,52.7,1.6,0,1.0,3.2,M['black'],bev=0.3,name='disp_pcb')]
        o+= [bx(62.0,40.0,1.6,0,3.5,4.8,M['glass'],bev=0.2,name='disp_glass')]
        # screen
        bm=bmesh.new(); uvl=bm.loops.layers.uv.new()
        vv=[bm.verts.new((x_,y_+3.5,6.42)) for x_,y_ in ((-27.5,-13.75),(27.5,-13.75),(27.5,13.75),(-27.5,13.75))]
        fc=bm.faces.new(vv)
        for l,uvv in zip(fc.loops,((0,0),(1,0),(1,1),(0,1))): l[uvl].uv=uvv
        me_=bpy.data.meshes.new('screen'); bm.to_mesh(me_); bm.free(); s=bpy.data.objects.new('screen',me_); bpy.context.collection.objects.link(s)
        sm=bpy.data.materials.new('screen'); sm.use_nodes=True; nt=sm.node_tree; bsdf=nt.nodes['Principled BSDF']
        ti=nt.nodes.new('ShaderNodeTexImage'); ti.image=bpy.data.images.load(screenp); ti.interpolation='Closest'
        bsdf.inputs['Base Color'].default_value=(0.002,0.002,0.003,1); bsdf.inputs['Roughness'].default_value=0.05
        nt.links.new(ti.outputs['Color'],bsdf.inputs['Emission Color']); bsdf.inputs['Emission Strength'].default_value=2.2
        s.data.materials.append(sm); o.append(s)
        for hx in (-35,35):
            for hy in (-23.85,25.85): o.append(cy(2.4,3.2,hx,hy,0,M['metal'],n=6))
    elif pkg=='LED5050_W':
        o+= [bx(5,5,1.5,0,0,0,M['ledwhite'],bev=0.1)]
    elif pkg in ('C0603',):
        o+= [bx(1.6,0.8,0.8,0,0,0,M['cap0603'],bev=0.05),bx(0.3,0.82,0.82,-0.66,0,0,M['tin']),bx(0.3,0.82,0.82,0.66,0,0,M['tin'])]
    elif pkg in ('R0603',):
        o+= [bx(1.6,0.8,0.5,0,0,0,M['res0603'],bev=0.05),bx(0.3,0.82,0.52,-0.66,0,0,M['tin']),bx(0.3,0.82,0.52,0.66,0,0,M['tin'])]
    elif pkg=='PICO-PKG-SMD':
        o+= [bx(21,51,1.0,0,0,0,M['picopcb'],bev=0.1),bx(7,7,0.9,0,0,1.0,M['chip'],bev=0.1),bx(8,5.6,2.6,0,23.0,1.0,M['metal'],bev=0.3),bx(2.2,4.5,0.6,-3,-14,1,M['chip']),bx(3.4,3.4,1.6,4.5,10,1.0,M['grey'],bev=0.2)]
    elif pkg=='TO252':
        o+= [bx(6.6,6.1,2.3,0,-0.6,0,M['chip'],bev=0.1),bx(5.4,1.5,0.5,0,3.5,0,M['tin'])]
    elif pkg=='C':  # electrolytic
        o+= [cy(3.15,5.4,0,0,0,M['alu'],bev=0.3),bx(6.6,6.6,1.0,0,0,0,M['black'])]
    elif pkg in ('332-20',):
        o+= [bx(25.4,5.0,8.5,0,0,0,M['black'],bev=0.2)]
    elif pkg=='10X10MTA':
        o+= [bx(25.4,3.0,6.0,0,0,0,M['grey'],bev=0.1)]
    else:
        p=pkgs[name]; sm=list(p.iter('smd'))
        if sm and pkg not in ('B1,27',):
            xs=[float(s.get('x')) for s in sm]; ys=[float(s.get('y')) for s in sm]
            sx=max(max(xs)-min(xs),0.8)*0.75+0.4; sy=max(max(ys)-min(ys),0.8)*0.75+0.4
            o+= [bx(sx,sy,1.2,(max(xs)+min(xs))/2,(max(ys)+min(ys))/2,0,M['chip'],bev=0.08)]
    if o: place(o,x,y,rot)
# ---------- floor, lights, camera
bpy.ops.mesh.primitive_plane_add(size=4000,location=(75,40,-14 if not BARE else -0.01)); bpy.context.object.data.materials.append(M['floor'])
# standoffs under board corners so it floats over floor
for hx,hy,d in (meta['holes'] if not BARE else []):
    o=cy(2.75,14-0.0,hx,hy,-14,M['gold'],n=6)
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(0.012,0.013,0.016,1)
def area(name,loc,size,energy,color=(1,1,1),rot=None,target=(75,40,0)):
    l=bpy.data.lights.new(name,'AREA'); l.size=size; l.energy=energy; l.color=color; ob=bpy.data.objects.new(name,l); bpy.context.collection.objects.link(ob)
    ob.location=loc; d=Vector(target)-Vector(loc); ob.rotation_euler=d.to_track_quat('-Z','Y').to_euler(); return ob
area('key',(-120,-160,360),260,2.2e6,(1,0.97,0.93))
area('rim',(260,320,180),200,1.0e6,(0.8,0.88,1.0))
area('fill',(300,-200,120),160,3.5e5,(1,0.95,0.9))
cam=bpy.data.cameras.new('cam'); co=bpy.data.objects.new('cam',cam); bpy.context.collection.objects.link(co); sc.camera=co
if view=='hero':
    cam.lens=50; co.location=(-60,-170,190); tgt=Vector((74,36,4))
elif view=='top':
    cam.type='ORTHO'; cam.ortho_scale=190; co.location=(74,41,500); tgt=Vector((74,41,0))
elif view=='low':
    cam.lens=70; co.location=(250,-190,95); tgt=Vector((88,46,6))
elif view=='bottom':
    cam.lens=55; co.location=(-60,-150,-160); tgt=Vector((74,41,-3))
elif view=='botortho':
    cam.type='ORTHO'; cam.ortho_scale=190; co.location=(74,41,-500); tgt=Vector((74,41,0))
if view in ('bottom','botortho'):
    area('bkey',(-80,-120,-300),260,1.6e6,(1,0.97,0.93),target=(75,40,0)); area('bfill',(260,200,-200),200,6e5,(0.85,0.9,1),target=(75,40,0))
co.rotation_euler=(tgt-co.location).to_track_quat('-Z','Y').to_euler()
if view not in ('top','botortho'):
    cam.dof.use_dof=True; cam.dof.focus_distance=(tgt-co.location).length; cam.dof.aperture_fstop=5.6
if view in ('bottom','botortho'):
    bpy.data.objects['Plane'].hide_render=True
sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=SPP; sc.cycles.use_denoising=True
try: sc.cycles.denoiser='OPENIMAGEDENOISE'
except Exception: pass
sc.render.resolution_x=RES; sc.render.resolution_y=int(RES*(0.625 if view not in ('top','botortho') else 0.62)); sc.render.film_transparent=False
sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast' if 'AgX - Medium High Contrast' in [i.identifier for i in sc.view_settings.bl_rna.properties['look'].enum_items] else 'None'
sc.render.filepath=outp; sc.cycles.max_bounces=6
bpy.ops.render.render(write_still=True)
print('done',outp)
