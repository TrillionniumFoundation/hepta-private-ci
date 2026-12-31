"""Mutate valid local observations to test the effect checker. No new database writes."""
import hashlib,sys,json,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import kcycle_score as q
import kcycle_cases as c
def main(truth,data,record):
    y,x,r=[c.load(a) for a in (truth,data,record)]
    orig=q.score(y,x,r)
    index=next(j for j,row in enumerate(r['rows']) if row[0][1])
    probes=[]
    for t in ('stock','address','proposal','suppress','receipt','restored','clock','repeat'):
        v,z=copy.deepcopy(r),copy.deepcopy(x)
        a=v['rows'][index][0]
        if t=='stock':a[2]+=1
        elif t=='address':a[1]=next(i for i,*_ in z['routes'] if i!=a[1])
        elif t=='proposal':a[0]=(a[0]+1)%10
        elif t=='suppress':a[1:]=[0,0]
        elif t=='receipt':v['rows'].pop()
        elif t=='restored':v['restored']-=1
        elif t=='clock':
            z['clock'][2][1]=1
            v['readout']=c.digest(z)
        elif t=='repeat':v['probes'].pop()
        try:
            q.score(y,z,v)
        except (ValueError,AssertionError) as e:
            probes.append([t,str(e)[:70]])
        else:
            raise ValueError(t+' was not detected')
    c.need(orig==q.score(y,x,r))
    print(json.dumps(dict(probes=probes,receipt=orig['receipt'],readout=orig['readout'],
        raw_sha256=hashlib.sha256(Path(data).read_bytes()).hexdigest(),
        stripped_sha256=hashlib.sha256(Path(data).read_bytes().rstrip(b'\n')).hexdigest())))
if __name__=='__main__':
    main(*sys.argv[1:])
