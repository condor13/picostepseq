# usage: texture.py board.brd items.pkl outprefix  -> outprefix_top.png, outprefix_bot.png, outprefix_meta.json
import sys, pickle, json, math, xml.etree.ElementTree as ET
sys.path.insert(0, sys.argv[0].rsplit('/',1)[0])
from eag import *
from PIL import Image, ImageDraw, ImageFont
import matplotlib, os
from shapely.ops import polygonize, unary_union
B=Board(sys.argv[1]); R=B.root; items=pickle.load(open(sys.argv[2],'rb')); out=sys.argv[3]
S=24.0  # px per mm
segs=[arc_line(float(w.get('x1')),float(w.get('y1')),float(w.get('x2')),float(w.get('y2')),float(w.get('curve') or 0)) for w in R.find('.//plain').iter('wire') if w.get('layer')=='20']
_u=unary_union(segs).buffer(0.05)
board=Polygon(max(_u.interiors,key=lambda r:Polygon(r).area)).buffer(0.05) if _u.geom_type=='Polygon' and len(_u.interiors) else max(polygonize(unary_union(segs)),key=lambda p:p.area)
minx,miny,maxx,maxy=board.bounds; W=int((maxx-minx)*S)+1; H=int((maxy-miny)*S)+1
def P(x,y): return ((x-minx)*S, (maxy-y)*S)
def draw_geom(d,g,fill):
    for p in getattr(g,'geoms',[g]):
        if p.geom_type!='Polygon' or p.is_empty: continue
        d.polygon([P(*c) for c in p.exterior.coords],fill=fill)
        for i in p.interiors: d.polygon([P(*c) for c in i.coords],fill=None)
def draw_holes(d,g,fill):
    for p in getattr(g,'geoms',[g]):
        if p.geom_type=='Polygon':
            for i in p.interiors: d.polygon([P(*c) for c in i.coords],fill=fill)
font_path=os.path.join(os.path.dirname(matplotlib.__file__),'mpl-data/fonts/ttf/DejaVuSans-Bold.ttf')
MASK=(22,22,24); COPPER=(62,62,68); FILLC=(36,36,40); PAD=(196,198,200); SILK=(238,238,232); HOLE=(6,6,6)
holes=[]
for en,e in B.elements.items():
    p=B.pkg(e)
    for pd in p.iter('pad'):
        x,y=tf_pt(float(pd.get('x')),float(pd.get('y')),e); holes.append((x,y,float(pd.get('drill'))))
    for h in p.iter('hole'):
        x,y=tf_pt(float(h.get('x')),float(h.get('y')),e); holes.append((x,y,float(h.get('drill'))))
for h in R.find('.//plain').iter('hole'): holes.append((float(h.get('x')),float(h.get('y')),float(h.get('drill'))))
for sg in R.find('.//signals'):
    for v in sg.iter('via'): holes.append((float(v.get('x')),float(v.get('y')),float(v.get('drill'))))
meta={'minx':minx,'miny':miny,'maxx':maxx,'maxy':maxy,'outline':list(board.exterior.coords),
      'holes':[(x,y,d) for (x,y,d) in holes if d>=2.0]}
for L,suffix,silkL in ((1,'top',21),(16,'bot',22)):
    img=Image.new('RGB',(W,H),(0,0,0)); d=ImageDraw.Draw(img)
    draw_geom(d,board,MASK)
    for (s,LL,g,k,dsc) in items:
        if LL==L and k=='fill': draw_geom(d,g,FILLC)
    for (s,LL,g,k,dsc) in items:
        if LL==L and k in ('wire','via','pkgwire','pkgpoly'): draw_geom(d,g,COPPER)
    for (s,LL,g,k,dsc) in items:
        if LL==L and k in ('pad','smd'): draw_geom(d,g.buffer(0.05),PAD)
    # silkscreen from packages and plain
    def silk_wire(w,e=None):
        g,wd=wire_geom(w); g=tf_geom(g,e) if e is not None else g; draw_geom(d,g,SILK)
    for en,e in B.elements.items():
        p=B.pkg(e)
        for w in p.iter('wire'):
            if flip_layer(int(w.get('layer')),e)==silkL: silk_wire(w,e)
        for c in p.iter('circle'):
            if flip_layer(int(c.get('layer')),e)==silkL:
                x,y=tf_pt(float(c.get('x')),float(c.get('y')),e); r=float(c.get('radius')); wd=float(c.get('width'))
                g=Point(x,y).buffer(r+wd/2,48) if wd==0 else Point(x,y).buffer(r+wd/2,48).difference(Point(x,y).buffer(max(r-wd/2,0),48))
                draw_geom(d,g,SILK)
        for rc in p.iter('rectangle'):
            if flip_layer(int(rc.get('layer')),e)==silkL:
                g=box(float(rc.get('x1')),float(rc.get('y1')),float(rc.get('x2')),float(rc.get('y2')))
                m,a=rotinfo(rc.get('rot')); g=affinity.rotate(g,a)
                draw_geom(d,tf_geom(g,e),SILK)
    for w in R.find('.//plain').iter('wire'):
        if w.get('layer')==str(silkL): silk_wire(w)
    for rc in R.find('.//plain').iter('rectangle'):
        if rc.get('layer')==str(silkL): draw_geom(d,box(float(rc.get('x1')),float(rc.get('y1')),float(rc.get('x2')),float(rc.get('y2'))),SILK)
    # re-expose pads over silk (fab clips silk on pads)
    for (s,LL,g,k,dsc) in items:
        if LL==L and k in ('pad','smd'): draw_geom(d,g.buffer(0.05),PAD)
    for t in R.find('.//plain').iter('text'):
        if t.get('layer')!=str(silkL): continue
        size=float(t.get('size')); f=ImageFont.truetype(font_path,int(size*S*1.25))
        m,a=rotinfo(t.get('rot'))
        tw,th=f.getbbox(t.text)[2],int(size*S)
        timg=Image.new('L',(tw+4,int(size*S*1.6)),0); ImageDraw.Draw(timg).text((0,0),t.text,font=f,fill=255)
        timg=timg.crop(timg.getbbox())
        if m: timg=timg.transpose(Image.FLIP_LEFT_RIGHT)
        if a: timg=timg.rotate(a,expand=True)
        x,y=P(float(t.get('x')),float(t.get('y')))
        if a==90: pos=(int(x-timg.width),int(y-timg.height))
        else: pos=(int(x),int(y-timg.height))
        img.paste(SILK,pos,timg)
    for (x,y,dr) in holes:
        cx,cy=P(x,y); r=dr/2*S; d.ellipse([cx-r,cy-r,cx+r,cy+r],fill=HOLE)
    img.save(out+'_'+suffix+'.png')
json.dump(meta,open(out+'_meta.json','w'))
print(W,H)
