import sys, math, warnings; warnings.filterwarnings('ignore')
from gerbonara import LayerStack
from gerbonara.graphic_primitives import Circle, Line, Rectangle, ArcPoly, Arc
from PIL import Image, ImageDraw
d=sys.argv[1]; out=sys.argv[2]; PX=float(sys.argv[3]) if len(sys.argv)>3 else 15
st=LayerStack.open(d)
(x0,y0),(x1,y1)=st.outline.bounding_box(unit='mm') if st.outline else st.bounding_box(unit='mm')
x0-=1;y0-=1;x1+=1;y1+=1
W,H=int((x1-x0)*PX),int((y1-y0)*PX)
T=lambda x,y:((x-x0)*PX,(y1-y)*PX)
def raster(layer, mirror=False):
    im=Image.new('L',(W,H),0); dr=ImageDraw.Draw(im)
    for obj in layer.objects:
        for p in obj.to_primitives(unit='mm'):
            c=255 if p.polarity_dark else 0
            if isinstance(p,Circle):
                (a,b)=T(p.x,p.y); r=p.r*PX; dr.ellipse([a-r,b-r,a+r,b+r],fill=c)
            elif isinstance(p,Line):
                A=T(p.x1,p.y1);B=T(p.x2,p.y2);w=p.width*PX
                dr.line([A,B],fill=c,width=max(1,round(w)))
                r=w/2
                for q in (A,B): dr.ellipse([q[0]-r,q[1]-r,q[0]+r,q[1]+r],fill=c)
            elif isinstance(p,Arc):
                n=24; pts=[]
                a0=math.atan2(p.y1-p.cy-p.y1+p.y1, 0) # unused
                for prim in [p]:
                    cx,cy=p.x1+p.cx,p.y1+p.cy; r=math.hypot(p.cx,p.cy)
                    s=math.atan2(p.y1-cy,p.x1-cx); e=math.atan2(p.y2-cy,p.x2-cx)
                    if p.clockwise:
                        while e>=s: e-=2*math.pi
                    else:
                        while e<=s: e+=2*math.pi
                    if abs(e-s)<1e-9: e=s+(-2*math.pi if p.clockwise else 2*math.pi)
                    pts=[T(cx+r*math.cos(s+(e-s)*i/n),cy+r*math.sin(s+(e-s)*i/n)) for i in range(n+1)]
                dr.line(pts,fill=c,width=max(1,round(p.width*PX)))
            elif isinstance(p,Rectangle):
                hw,hh=p.w/2,p.h/2; ca,sa=math.cos(p.rotation),math.sin(p.rotation)
                pts=[T(p.x+ca*u-sa*v,p.y+sa*u+ca*v) for u,v in((-hw,-hh),(hw,-hh),(hw,hh),(-hw,hh))]
                dr.polygon(pts,fill=c)
            elif isinstance(p,ArcPoly):
                pts=[T(*q) for q in p.outline]
                if len(pts)>2: dr.polygon(pts,fill=c)
            else: print('skip',type(p))
    if mirror: im=im.transpose(Image.FLIP_LEFT_RIGHT)
    return im
L={k:raster(v) for k,v in st.graphic_layers.items()}
drill=Image.new('L',(W,H),0); dd=ImageDraw.Draw(drill)
for dl in st.drill_layers:
    for obj in dl.objects:
        for p in obj.to_primitives(unit='mm'):
            if isinstance(p,Circle): a,b=T(p.x,p.y);r=p.r*PX;dd.ellipse([a-r,b-r,a+r,b+r],fill=255)
            elif isinstance(p,Line): dd.line([T(p.x1,p.y1),T(p.x2,p.y2)],fill=255,width=round(p.width*PX))
outl=raster(st.outline) if st.outline else None
import pickle; pickle.dump(dict(L=L,drill=drill,outl=outl,box=(x0,y0,x1,y1),PX=PX),open(out+'.pkl','wb'))
from PIL import ImageChops
def compose(side):
    cu=L[(side,'copper')]; mask=L[(side,'mask')]; silk=L[(side,'silk')]
    img=Image.new('RGB',(W,H),(10,30,15))
    board=Image.new('RGB',(W,H),(20,70,35)); 
    img=Image.composite(Image.new('RGB',(W,H),(40,120,55)),board,cu)       # copper under mask
    img=Image.composite(Image.new('RGB',(W,H),(205,170,90)),img,ImageChops.multiply(cu,mask))  # exposed copper
    img=Image.composite(Image.new('RGB',(W,H),(150,140,110)),img,ImageChops.subtract(mask,cu))  # exposed bare fr4
    img=Image.composite(Image.new('RGB',(W,H),(245,245,245)),img,silk)
    img=Image.composite(Image.new('RGB',(W,H),(0,0,0)),img,drill)
    if outl: img=Image.composite(Image.new('RGB',(W,H),(255,60,60)),img,outl)
    if side=='bottom': img=img.transpose(Image.FLIP_LEFT_RIGHT)
    return img
for s in('top','bottom'): compose(s).save(f'{out}_{s}.png')
for k,v in L.items(): v.save(f'{out}_{k[0]}_{k[1]}.png')
drill.save(out+'_drill.png'); print(W,H,(x0,y0,x1,y1))
