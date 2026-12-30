"""Author sequences to independent restricted observations. The policy does not import this module."""
from pathlib import Path
import sys,gzip,json,hashlib,math
from collections import Counter
HERE=Path(__file__).resolve().parent
TYPES=('MNIST','Random','Version2')
def check(ok,what):
    if not ok:raise ValueError(what)
def encode(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf8')+b'\n'
def key(x):return hashlib.sha256(encode(x)).hexdigest()
def original(directory,group,split):
    check(group in TYPES and split in ('train','dev','test'),'source')
    name=f'BlockWorld/{group}/{split}set.json.gz'
    pin=json.loads((HERE/'world_sources.json').read_bytes())['files'][name]
    path=directory/name
    if not path.is_file():path=directory/(group+'.json.gz')
    b=path.read_bytes()
    check(len(b)==pin['n'] and hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()==pin['oid'],'source bytes')
    return [json.loads(x)for x in gzip.decompress(b).splitlines()if x.strip()]
def board(raw,n):
    check(len(raw)==n and n>=2,'board')
    check(all(len(row)==3 and all(type(x) in (int,float)and math.isfinite(x)for x in row)for row in raw),'xyz')
    return [[float(x)for x in pt]for pt in raw]
def visible(start,ins,mode,side):
    check(mode in ('logo','blank','digit')and type(ins)is str,'observation')
    check(type(side)in (float,int)and 0<side<2,'units')
    return dict(board=board(start,len(start)),text=ins,decoration=mode,side=side)
def group_rows(src,group,split):
    for seq in original(src,group,split):
        blocks=seq['states'];style=seq['decoration'];width=seq['side_length']
        n=len(blocks[0])
        steps=[]
        for act in seq['notes']:
            if act['type']!='A0':continue
            s,t=act['start'],act['finish']
            check(0<=s<t<len(blocks)and t==s+1,'step')
            old=board(blocks[s],n);new=board(blocks[t],n)
            text=act['notes']
            check(text and all(type(x)is str for x in text),'annotations')
            moves=[math.dist(a,b)/width for a,b in zip(old,new)]
            best=max(moves)
            slot=moves.index(best)
            unique=best>0 and moves.count(best)==1
            truth=dict(slot=slot,point=new[slot],valid=unique,secondary=sum(d>.05 for d in moves)>1)
            steps.append(dict(start=s,rows=[visible(old,z,style,width)for z in text],gold=truth,after=new))
        complete=sorted(s['start']for s in steps)==list(range(len(blocks)-1))
        yield dict(group=group,style=style,steps=sorted(steps,key=lambda x:x['start']),complete=complete,
                   initial=board(blocks[0],n))
def summarize(root,split):
    recap={}
    for g in TYPES:
        tally=Counter()
        identifiers=set()
        blocks=set()
        for seq in group_rows(root,g,split):
            tally.update(worlds=1,complete=int(seq['complete']))
            for s in seq['steps']:
                tally.update(actions=1,examples=len(s['rows']),ties_or_zero=int(not s['gold']['valid']),
                       secondary=int(s['gold']['secondary']))
                for r in s['rows']:
                    identifiers.add(key(r));blocks.add(key(r['board']))
                    tally[r['decoration']]+=1
        recap[g]=dict(**tally,unique=len(identifiers),boards=len(blocks))
    return recap
if __name__=='__main__':print(json.dumps(summarize(Path(sys.argv[1]),sys.argv[2]),sort_keys=True,indent=1))
