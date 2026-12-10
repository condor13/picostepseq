import sys, math, collections, pickle
sys.path.insert(0, sys.argv[0].rsplit('/',1)[0])
from eag import *
from shapely.strtree import STRtree
B=Board(sys.argv[1]); R=B.root
CL=u(B.dr['mdWireWire'])
# pad -> signal map
padsig={}
for sg in R.find('.//signals'):
    for c in sg.iter('contactref'): padsig[(c.get('element'),c.get('pad'))]=sg.get('name')
items=[]  # (signal, layers(set), geom, kind, desc)
holes=[]  # (geom, desc)
for en,e in B.elements.items():
    p=B.pkg(e)
    for pd in p.iter('pad'):
        sig=padsig.get((en,pd.get('name')),'~'+en+'.'+pd.get('name'))
        for L,ln in ((1,'Top'),(16,'Bottom')):
            g,drill=pad_geom(B,pd,ln); items.append((sig,L,tf_geom(g,e),'pad',en+'.'+pd.get('name')))
        x,y=tf_pt(float(pd.get('x')),float(pd.get('y')),e); holes.append((Point(x,y).buffer(drill/2),'drill '+en+'.'+pd.get('name'),True,sig))
    for sm in p.iter('smd'):
        sig=padsig.get((en,sm.get('name')),'~'+en+'.'+sm.get('name'))
        L=flip_layer(int(sm.get('layer')),e)
        items.append((sig,L,tf_geom(smd_geom(sm),e),'smd',en+'.'+sm.get('name')))
    for h in p.iter('hole'):
        x,y=tf_pt(float(h.get('x')),float(h.get('y')),e); holes.append((Point(x,y).buffer(float(h.get('drill'))/2),'hole '+en,False,None))
    for w in p.iter('wire'):
        L=flip_layer(int(w.get('layer')),e)
        if L in (1,16): g,_=wire_geom(w); items.append(('~pkgcopper'+en,L,tf_geom(g,e),'pkgwire',en))
    for pg in p.iter('polygon'):
        L=flip_layer(int(pg.get('layer')),e)
        if L in (1,16):
            pts=[(float(v.get('x')),float(v.get('y'))) for v in pg.iter('vertex')]
            items.append(('~pkgcopper'+en,L,tf_geom(Polygon(pts).buffer(float(pg.get('width') or 0)/2),e),'pkgpoly',en))
for h in R.find('.//plain').iter('hole'):
    holes.append((Point(float(h.get('x')),float(h.get('y'))).buffer(float(h.get('drill'))/2),'hole plain %s,%s'%(h.get('x'),h.get('y')),False,None))
# outline
outl=[w for w in R.find('.//plain').iter('wire') if w.get('layer')=='20']
segs=[arc_line(float(w.get('x1')),float(w.get('y1')),float(w.get('x2')),float(w.get('y2')),float(w.get('curve') or 0)) for w in outl]
from shapely.ops import polygonize, linemerge
from shapely.ops import unary_union as UU
_u=UU(segs).buffer(0.05)
polys=[Polygon(r).buffer(0.05) for r in _u.interiors] if _u.geom_type=='Polygon' else list(polygonize(UU(segs)))
board=max(polys,key=lambda p:p.area) if polys else None
edge=board.exterior if board else UU(segs)
widths=collections.defaultdict(list); vias=[]
polys_sig=[]
for sg in R.find('.//signals'):
    n=sg.get('name')
    for w in sg.iter('wire'):
        L=int(w.get('layer'))
        if L in (1,16):
            g,wd=wire_geom(w); items.append((n,L,g,'wire','%s w=%.3f (%.2f,%.2f)-(%.2f,%.2f)'%(n,wd,float(w.get('x1')),float(w.get('y1')),float(w.get('x2')),float(w.get('y2')))))
            widths[n].append(wd)
    for v in sg.iter('via'):
        drill=float(v.get('drill')); d=float(v.get('diameter') or 0); d=max(d,drill+2*B.restring(drill,'Via'))
        g=Point(float(v.get('x')),float(v.get('y'))).buffer(d/2,32)
        vias.append((n,drill,d,v.get('x'),v.get('y')))
        for L in (1,16): items.append((n,L,g,'via','via %s (%s,%s)'%(n,v.get('x'),v.get('y'))))
        holes.append((Point(float(v.get('x')),float(v.get('y'))).buffer(drill/2),'via drill %s (%s,%s)'%(n,v.get('x'),v.get('y')),True,n))
    for pg in sg.iter('polygon'):
        pts=[(float(v.get('x')),float(v.get('y'))) for v in pg.iter('vertex')]
        polys_sig.append((n,int(pg.get('layer')),Polygon(pts),float(pg.get('isolate') or 0),int(pg.get('rank') or 1),pg.get('orphans')=='yes',float(pg.get('width'))))
# polygon fills (approx)
iso_default=CL
done_fill={}
for (n,L,P,iso,rank,orph,wd) in sorted(polys_sig,key=lambda t:t[4]):
    iso=max(iso,CL)
    others=[g.buffer(iso) for (s,l,g,k,d) in items if l==L and s!=n and k!='fill']
    # higher-priority polygon fills of other signals
    for (n2,L2,r2),f in done_fill.items():
        if L2==L and n2!=n and r2<rank: others.append(f.buffer(iso))
    hs=[h.buffer(iso) for (h,d,pl,sg) in holes if not (pl and sg==n)]
    fill=P
    if board: fill=fill.intersection(board.buffer(-u(B.dr['mdCopperDimension'])))
    fill=fill.difference(unary_union(others+hs))
    fill=fill.buffer(-wd/2).buffer(wd/2)  # min width
    pieces=list(fill.geoms) if fill.geom_type=='MultiPolygon' else ([fill] if not fill.is_empty else [])
    own=[g for (s,l,g,k,d) in items if s==n and l==L and k!='fill']
    ot=STRtree(own) if own else None
    kept=[]
    for pc in pieces:
        if orph or (ot is not None and len(ot.query(pc,predicate='intersects'))): kept.append(pc)
    for pc in kept: items.append((n,L,pc,'fill','fill %s L%d'%(n,L)))
    done_fill[(n,L,rank)]=unary_union(kept) if kept else Polygon()
# connectivity
idx=list(range(len(items))); par=list(range(len(items)))
def f(i):
    while par[i]!=i: par[i]=par[par[i]]; i=par[i]
    return i
for L in (1,16):
    sub=[i for i in idx if items[i][1]==L]
    tree=STRtree([items[i][2] for i in sub])
    for a_i,i in enumerate(sub):
        for b in tree.query(items[i][2],predicate='intersects'):
            j=sub[b]
            if items[i][0]==items[j][0]: par[f(i)]=f(j)
# vias & THT pads: link layers by desc
bykey=collections.defaultdict(list)
for i,(s,L,g,k,d) in enumerate(items):
    if k in ('via','pad'): bykey[(k,d)].append(i)
for v in bykey.values():
    for i in v[1:]: par[f(i)]=f(v[0])
print('== UNROUTED (pads of one signal in separate copper islands):')
bad=0
for sg in R.find('.//signals'):
    n=sg.get('name'); comps=collections.defaultdict(set)
    for i,(s,L,g,k,d) in enumerate(items):
        if s==n and k in ('pad','smd'): comps[f(i)].add(d)
    if len(comps)>1:
        bad+=1; print('  ',n,'islands:',[sorted(c) for c in sorted(comps.values(),key=len)][:6])
print('   (%d signals)'%bad)
air=[(sg.get('name')) for sg in R.find('.//signals') for w in sg.iter('wire') if w.get('layer')=='19']
print('== airwires stored in file:',collections.Counter(air))
print('== CLEARANCE (<%.3f mm between different nets, same layer):'%CL)
viol=[]
for L in (1,16):
    sub=[i for i in idx if items[i][1]==L and items[i][3]!='fill']
    geoms=[items[i][2] for i in sub]; tree=STRtree(geoms)
    for a_i,i in enumerate(sub):
        for b in tree.query(items[i][2].buffer(CL-0.005)):
            j=sub[b]
            if j<=i or items[i][0]==items[j][0]: continue
            if items[i][3] in ('pad','smd','pkgwire','pkgpoly') and items[j][3] in ('pad','smd','pkgwire','pkgpoly') and items[i][4].split('.')[0]==items[j][4].split('.')[0]: continue  # same footprint
            dd=items[i][2].distance(items[j][2])
            if dd<CL-0.005: viol.append((dd,L,items[i][4],items[j][4]))
for v in sorted(viol)[:80]: print('   %.3f L%d  %s  <->  %s'%v)
print('   total',len(viol))
print('== copper to board edge < 0.3 mm:')
for (s,L,g,k,d) in items:
    if k in ('wire','via','pad','smd') and not s.startswith('~pkg'):
        dd=g.distance(edge)
        if dd<0.3 or (board and not board.contains(g)): print('   %.3f'%dd,d)
print('== copper to non-plated hole < 0.3 mm:')
for (h,hd,pl,hs) in holes:
    if pl: continue
    for (s,L,g,k,d) in items:
        if k=='fill': continue
        dd=g.distance(h)
        if dd<0.3: print('   %.3f'%dd,hd,'<->',d)
print('== drill to drill < 0.5mm:')
for i in range(len(holes)):
    for j in range(i+1,len(holes)):
        if holes[i][1].split(' ')[-1]==holes[j][1].split(' ')[-1] and 'drill' in holes[i][1]: pass
        dd=holes[i][0].distance(holes[j][0])
        if dd<0.5 and not (holes[i][3] and holes[i][3]==holes[j][3] and dd>0.2): print('   %.3f'%dd,holes[i][1],'<->',holes[j][1])
print('== vias:',collections.Counter((round(dr,3),round(d,3)) for (n,dr,d,x,y) in vias), ' per net:',collections.Counter(n for (n,*_) in vias).most_common(8))
print('== trace widths per net (min/max):')
for n,ws in sorted(widths.items()):
    if min(ws)<0.2 or n in ('+5V','VCC','5V_REG','3V3D','+3V3','GND','VSYS'): print('  ',n,min(ws),max(ws),collections.Counter(ws).most_common(4))
print('min width overall', min(min(w) for w in widths.values()))
print('polygons:',[(n,L,rank,iso) for (n,L,P,iso,rank,orph,wd) in polys_sig])
pickle.dump([(s,L,g,k,d) for (s,L,g,k,d) in items],open(sys.argv[2],'wb'))
