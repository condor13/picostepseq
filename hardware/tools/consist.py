import sys, xml.etree.ElementTree as ET, collections
S=ET.parse(sys.argv[1]).getroot(); Bd=ET.parse(sys.argv[2]).getroot()
sch=S.find('.//schematic')
libs={(L.get('name'),L.get('urn')):L for L in sch.find('libraries')}
def dev(p):
    L=libs.get((p.get('library'),p.get('library_urn')))
    for d in L.iter('deviceset'):
        if d.get('name')==p.get('deviceset'):
            for x in d.iter('device'):
                if x.get('name')==(p.get('device') or ''): return d,x
parts={p.get('name'):p for p in sch.find('parts')}
pinpad={}
for n,p in parts.items():
    d,x=dev(p)
    if not x.get('package'): continue
    for c in x.iter('connect'):
        pinpad[(n,c.get('gate'),c.get('pin'))]=c.get('pad').split()
probs=[]
els={e.get('name'):e for e in Bd.find('.//elements')}
for n,p in parts.items():
    d,x=dev(p)
    if not x.get('package'): continue
    e=els.get(n)
    if e is None: probs.append(('missing on board',n)); continue
    if e.get('package')!=x.get('package'): probs.append(('package',n,x.get('package'),e.get('package')))
    v=p.get('value') or ((d.get('name').replace('*',''))+'')
for n in els:
    if n not in parts: probs.append(('extra on board',n))
snets=collections.defaultdict(set)
for sh in sch.find('sheets'):
    for net in sh.find('nets'):
        for pr in net.iter('pinref'):
            for pad in pinpad.get((pr.get('part'),pr.get('gate'),pr.get('pin')),[]): snets[net.get('name')].add((pr.get('part'),pad))
bnets={sg.get('name'):{(c.get('element'),c.get('pad')) for c in sg.iter('contactref')} for sg in Bd.find('.//signals')}
for k in sorted(set(snets)|set(bnets)):
    a,b=snets.get(k,set()),bnets.get(k,set())
    if a!=b: probs.append(('net differs',k,'only sch',sorted(a-b),'only brd',sorted(b-a)))
print('parts',len(parts),'nets',len(snets),'problems',len(probs))
for p in probs: print(' ',p)
