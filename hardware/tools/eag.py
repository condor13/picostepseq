import math, re, xml.etree.ElementTree as ET
from shapely.geometry import Point, Polygon, LineString, box, MultiPolygon
from shapely.ops import unary_union
from shapely import affinity
def u(v):
    v=v.strip()
    if v.endswith('mil'): return float(v[:-3])*0.0254
    if v.endswith('mm'): return float(v[:-2])
    if v.endswith('in'): return float(v[:-2])*25.4
    return float(v)
class Board:
    def __init__(s,path):
        s.root=ET.parse(path).getroot()
        s.dr={p.get('name'):p.get('value') for p in s.root.iter('param')}
        s.pk={}
        for L in s.root.find('.//libraries'):
            for p in L.iter('package'): s.pk[(L.get('name'),p.get('library_urn') or L.get('urn'),p.get('name'))]=p
        s.pk2={}
        for L in s.root.find('.//libraries'):
            for p in L.iter('package'): s.pk2[(L.get('name'),p.get('name'))]=p
        s.elements={e.get('name'):e for e in s.root.find('.//elements')}
    def pkg(s,e): return s.pk2[(e.get('library'),e.get('package'))]
    def restring(s,drill,kind='Pad',layer='Top'):
        k={'Pad':('rvPad'+layer,'rlMinPad'+layer,'rlMaxPad'+layer),'Via':('rvViaOuter','rlMinViaOuter','rlMaxViaOuter')}[kind]
        r=float(s.dr[k[0]])*drill; return min(max(r,u(s.dr[k[1]])),u(s.dr[k[2]]))
def rotinfo(rot):
    rot=rot or 'R0'; m='M' in rot; a=float(re.sub('[^0-9.]','',rot) or 0); return m,a
def tf_pt(x,y,e):
    m,a=rotinfo(e.get('rot')); r=math.radians(a)
    X=x*math.cos(r)-y*math.sin(r); Y=x*math.sin(r)+y*math.cos(r)
    if m: X=-X
    return float(e.get('x'))+X, float(e.get('y'))+Y
def tf_geom(g,e):
    m,a=rotinfo(e.get('rot'))
    g=affinity.rotate(g,a,origin=(0,0))
    if m: g=affinity.scale(g,-1,1,origin=(0,0))
    return affinity.translate(g,float(e.get('x')),float(e.get('y')))
def flip_layer(l,e):
    m,_=rotinfo(e.get('rot'))
    if not m: return l
    pairs={1:16,16:1,21:22,22:21,25:26,26:25,27:28,28:27,29:30,30:29,31:32,32:31,35:36,36:35,39:40,40:39,41:42,42:41,51:52,52:51}
    return pairs.get(l,l)
def arc_line(x1,y1,x2,y2,curve,n=24):
    if not curve or abs(curve)<1e-6: return LineString([(x1,y1),(x2,y2)])
    c=math.radians(curve); dx,dy=x2-x1,y2-y1; d=math.hypot(dx,dy)
    R=d/(2*math.sin(abs(c)/2)); mx,my=(x1+x2)/2,(y1+y2)/2
    h=math.sqrt(max(R*R-(d/2)**2,0)); nx,ny=-dy/d,dx/d
    sgn=1 if c>0 else -1
    cx,cy=mx+sgn*nx*h*(1 if abs(c)<math.pi else -1), my+sgn*ny*h*(1 if abs(c)<math.pi else -1)
    a1=math.atan2(y1-cy,x1-cx); pts=[(cx+R*math.cos(a1+c*i/n),cy+R*math.sin(a1+c*i/n)) for i in range(n+1)]
    return LineString(pts)
def wire_geom(w):
    g=arc_line(float(w.get('x1')),float(w.get('y1')),float(w.get('x2')),float(w.get('y2')),float(w.get('curve') or 0))
    wd=float(w.get('width') or 0)
    return g.buffer(max(wd,0.001)/2, cap_style=1), wd
def pad_geom(B,p,layer='Top'):
    drill=float(p.get('drill')); d=float(p.get('diameter') or 0)
    d=max(d, drill+2*B.restring(drill,'Pad',layer))
    shape=p.get('shape') or 'round'; x,y=float(p.get('x')),float(p.get('y'))
    if shape=='square': g=box(-d/2,-d/2,d/2,d/2)
    elif shape=='octagon':
        r=d/2/math.cos(math.pi/8); g=Polygon([(r*math.cos(math.pi/8+i*math.pi/4),r*math.sin(math.pi/8+i*math.pi/4)) for i in range(8)])
    elif shape=='long': g=LineString([(-d/2,0),(d/2,0)]).buffer(d/2)
    elif shape=='offset': g=LineString([(0,0),(d,0)]).buffer(d/2)
    else: g=Point(0,0).buffer(d/2,32)
    m,a=rotinfo(p.get('rot')); g=affinity.rotate(g,a,origin=(0,0))
    return affinity.translate(g,x,y), drill
def smd_geom(p):
    dx,dy=float(p.get('dx')),float(p.get('dy')); g=box(-dx/2,-dy/2,dx/2,dy/2)
    m,a=rotinfo(p.get('rot')); g=affinity.rotate(g,a,origin=(0,0))
    return affinity.translate(g,float(p.get('x')),float(p.get('y')))
