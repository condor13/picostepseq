import sys, pickle, xml.etree.ElementTree as ET
sys.path.insert(0, sys.argv[0].rsplit('/',1)[0])
from eag import *
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path
items=pickle.load(open(sys.argv[2],'rb')); B=Board(sys.argv[1]); R=B.root
def patch(ax,g,**kw):
    gs=getattr(g,'geoms',[g])
    for p in gs:
        if p.geom_type!='Polygon' or p.is_empty: continue
        verts=[];codes=[]
        for ring in [p.exterior]+list(p.interiors):
            c=list(ring.coords); verts+=c; codes+=[Path.MOVETO]+[Path.LINETO]*(len(c)-2)+[Path.CLOSEPOLY]
        ax.add_patch(PathPatch(Path(verts,codes),**kw))
power={'+5V':'#ff3b30','VCC':'#d633ff','5V_REG':'#ff9500','3V3D':'#00c7be','+3V3':'#0a84ff'}
audio={'VOL-L-SEND','VOL-R-SEND','VOL-L-RETURN','VOL-R-RETURN','BCK','LRCK','DATA'}
for L,name in ((1,'TOP (seen from above)'),(16,'BOTTOM (seen from above, x-ray)')):
    fig,ax=plt.subplots(figsize=(17,11)); ax.set_facecolor('#0e2a17')
    for (s,LL,g,k,d) in items:
        if LL!=L: continue
        if k=='fill': patch(ax,g,fc='#1f5a33' if s=='GND' else power.get(s,'#888'),ec='none',alpha=.55 if s=='GND' else .45,zorder=1)
    for (s,LL,g,k,d) in items:
        if LL!=L or k=='fill': continue
        c=power.get(s, '#ffd60a' if s in audio else ('#7f8c8d' if s=='GND' else '#e8e3d3'))
        if k in ('pad','smd'): c='#c9a227' if not s.startswith('~') else '#777'
        if k=='via': c='#ffffff'
        patch(ax,g,fc=c,ec='none',zorder=3 if k!='wire' else 2)
    for w in R.find('.//plain').iter('wire'):
        if w.get('layer')=='20':
            gl=arc_line(float(w.get('x1')),float(w.get('y1')),float(w.get('x2')),float(w.get('y2')),float(w.get('curve') or 0)); xs,ys=gl.xy; ax.plot(xs,ys,color='w',lw=1.5)
    for h in R.find('.//plain').iter('hole'):
        ax.add_patch(plt.Circle((float(h.get('x')),float(h.get('y'))),float(h.get('drill'))/2,fc='k',ec='w',lw=.5,zorder=5))
    for en,e in B.elements.items():
        if not en.startswith(('C','R','GND','P+','+3V','D','Q','TP')) or en in ('REV','DEL'):
            ax.text(float(e.get('x')),float(e.get('y')),en,fontsize=5.5,color='#9ad',ha='center',zorder=6)
    ax.set_aspect('equal'); ax.autoscale(); ax.set_title(name+' - red +5V, orange 5V_REG, purple 9V, teal 3V3D, blue +3V3, yellow audio/I2S, white vias',fontsize=10)
    plt.savefig(sys.argv[3]+('_top.png' if L==1 else '_bottom.png'),dpi=int(sys.argv[4]) if len(sys.argv)>4 else 130,bbox_inches='tight',facecolor='w')
