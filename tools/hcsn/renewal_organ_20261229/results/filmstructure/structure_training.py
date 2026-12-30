"""Isolated, supervised structural diagnosis. Only train question prefixes,
official train question-type names and previously fixed manual routes.
No KB, answers, evaluation questions or question IDs in the output.
"""
from pathlib import Path
from collections import Counter,defaultdict
import sys,hashlib,json,os
ROOT=Path(__file__).resolve().parent
PINS='5b053e990b45237d8d708092cc37d501d1a558f784666a81ee658b25d15abebe'
SCHEDULE='4c0a870b2239aac6156fb657871d4b09ac1b27c4edc99dff5d9ee7604abfd0f2'
TRAIN=(96106,118980,114196)
ROLES={'actor':'A','director':'D','writer':'W','genre':'G','year':'Y',
       'language':'L','tag':'T','tags':'T','imdbrating':'R','imdbvotes':'V'}
def need(ok):
    if not ok:raise ValueError('role verification mismatch')
def sha(data):return hashlib.sha256(data).hexdigest()
def checked(p,pin):
    need(p.is_file()and not p.is_symlink())
    b=p.read_bytes();need(sha(b)==pin)
    return b
def verify(root,pins,name):
    n,d=pins[name]
    b=checked(root/name,d)
    need(len(b)==n)
    return b
def unpack(q):
    left,op,k=q.partition('[')
    entity,cl,right=k.partition(']')
    need(op and entity and cl and q.count('[')==q.count(']')==1)
    return entity,left+'[]'+right
def relation(kind,h):
    pieces=kind.split('_to_')
    need(len(pieces)==1+h)
    out=''
    for a,b in zip(pieces,pieces[1:]):
        if a=='movie'and b in ROLES:out+=ROLES[b]
        elif b=='movie'and a in ROLES:out+=ROLES[a].lower()
        else:raise ValueError('unknown role')
    return out
def program(schedule):
    paths=[]
    for line in checked(schedule,SCHEDULE).decode().splitlines():
        n,*row=line.split()
        need(int(n)==len(paths))
        paths.extend(row)
    need(len(paths)==521 and len(set(paths))==49)
    return paths
def train(root,schedule):
    pins=json.loads(checked(ROOT/'train_role_pins.json',PINS))
    need(len(pins)==6)
    all_by_template=defaultdict(Counter)
    for h,n in enumerate(TRAIN,1):
        prefix=f'{h}-hop/'
        qs=verify(root,pins,prefix+'vanilla/qa_train.txt')
        qtypes=verify(root,pins,prefix+'qa_train_qtype.txt')
        raw=qs.splitlines()
        codes=qtypes.decode().splitlines()
        need(len(raw)==len(codes)==n)
        for row,label in zip(raw,codes,strict=True):
            i=row.find(b'\t');need(i>0)
            # Ignore all bytes starting at the first TAB before decoding.
            _,key=unpack(row[:i].decode('utf8'))
            all_by_template[key][relation(label,h)]+=1
    forms=sorted(all_by_template)
    raw=('\n'.join(forms)+'\n').encode('utf8')
    need(sha(raw)=='41643e0114149558471051a779642554143ad2d6e2280b48e18e415c33b95642')
    manual=dict(zip(forms,program(schedule),strict=True))
    unique={t:next(iter(c)) for t,c in all_by_template.items()if len(c)==1}
    totals=defaultdict(Counter)
    confusion=defaultdict(Counter)
    for t,c in all_by_template.items():
        ref=manual[t]
        for code,count in c.items():
            for group in ('all',f'{len(code)}-hop'):
                z=totals[group]
                z['rows']+=count
                z['row_route_mismatch']+=count*(code!=ref)
                z['length_mismatch']+=count*(len(code)!=len(ref))
            if code!=ref:
                d=confusion[code+' -> '+ref]
                d['rows']+=count;d['templates']+=1
        for group in ('all',*[f'{h}-hop'for h in {len(x)for x in c}]):
            z=totals[group]
            z['templates']+=1
            z['ambiguous_templates']+=len(c)>1
            z['any_template_mismatch']+=any(x!=ref for x in c)
            z['no_support_for_manual_route']+=ref not in c
            z['unique_template_mismatch']+=len(c)==1 and ref not in c
            z['minimum_row_mistakes_per_constant_template']+=sum(c.values())-max(c.values())
    z=totals['all']
    need(z['rows']==sum(TRAIN)and z['templates']==521)
    details=dict(train_inputs=PINS,manual_schedule=SCHEDULE,code=sha(Path(__file__).read_bytes()),
        supervision='author training question-type labels, visible text and manual program only',
        counts={k:dict(v)for k,v in totals.items()},
        confusion_official_to_manual={k:dict(v)for k,v in confusion.items()})
    return manual,unique,details
if __name__=='__main__':
    os.umask(0o077)
    need(len(sys.argv)==3)
    print(json.dumps(train(*map(Path,sys.argv[1:]))[2],sort_keys=True,indent=2))
