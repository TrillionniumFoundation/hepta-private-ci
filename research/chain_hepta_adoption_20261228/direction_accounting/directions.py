"""Reconstruct all 24 fixed disagreement rules from direction totals, without the raw signals."""
import sys,itertools,base64,json,struct,zlib
from pathlib import Path
def check(v):
    if not v:raise ValueError('direction identity')
def unbits(b):
    return [t.bit_count() for t in struct.unpack('<19Q',base64.b64decode(b,validate=True))]
def replay(data):
    check(data['protocol']=='P335-v1' and data['stage']=='complete')
    arms='FRX'
    out=[]
    for a,case in zip(data['outer'],data['locked'],strict=True):
        for r in a['rows']:
            base={k:unbits(r['masks'][j])for k,j in zip(arms,[0,1,case['select']])}
            delta=[[0]*19 for _ in range(3)]
            for idx,count,win,loss in r['risk']['directions']:
                mode,rem=divmod(idx,19*19)
                donor,target=divmod(rem,19)
                check(0<=mode<3 and donor!=target and 0<=win and 0<=loss and win+loss<=count)
                delta[mode][target]+=win
                delta[mode][donor]-=loss
            out.append((base,delta))
    check(len(out)==8)
    def tables(mask,tie):
        # With tie arm F, no unequal pair is switched. R uses modes 0 and 1. X uses 0 and 2.
        default=dict(F=0,R=3,X=5)[tie]
        rows=[[v+sum(d[j][i]*(((mask>>j)&1)-((default>>j)&1))for j in range(3))for i,v in enumerate(b[tie])]for b,d in out]
        check(all(0<=x<=60 for r in rows for x in r))
        return [sum(r)for r in rows],[sum(c) for c in zip(*rows)]
    ref={t:tables(i,t)for i,t in zip((0,3,5),arms)}
    def compare(a,b):
        p=[x-y for x,y in zip(a[0],b[0])]
        c=[x-y for x,y in zip(a[1],b[1])]
        ok=sum(p)>0 and min(p)>=-57 and min(c)>=-24 and sum(p)>max(p) and all(min(x)>=min(y) for x,y in zip(a,b))
        return dict(gain=sum(p),person=min(p),category=min(c),drop_one=sum(p)-max(p),quality=ok)
    rows=[]
    for tie,mask in itertools.product(arms,range(8)):
        tab=tables(mask,tie)
        test={k:compare(tab,ref[k])for k in 'FR'}
        rows.append(dict(tie=tie,mask=mask,hits=sum(tab[0]),joint_min=min(y['category']for y in test.values()),
                         both=all(y['quality']for y in test.values()),vs=test))
    return dict(rows=rows,both=sum(q['both']for q in rows),majority=[q for q in rows if q['mask']==1],
                all_different=sum(r['risk']['distinct']for a in data['outer'] for r in a['rows']))
if __name__=='__main__':
    print(json.dumps(replay(json.loads(zlib.decompress(base64.b64decode(Path(sys.argv[1]).read_bytes())))),sort_keys=True,indent=2))
