"""Independent packed-byte vote replay, counts, and indistinguishable suffix counterexamples."""
import json,hashlib,sys,base64,math
from pathlib import Path
D=Path(__file__).resolve().parent
def check(ok):
    if not ok:raise ValueError('collision')
def digest(b):return hashlib.sha256(b).hexdigest()
def main(folder):
    import numpy as np
    doc=(D/'FIELDS.json').read_bytes()
    check(digest(doc)=='66f8b37520dc1653c1b748d74b2259fa23f0e576621ba72e20b7390ab4c0dd26')
    raw=base64.b64decode(json.loads(doc)['templates']['b64'],validate=True)
    words=np.unpackbits(np.frombuffer(raw,'u1').reshape(4,8),axis=1,bitorder='little')
    signs=2*words.astype('i2')-1
    directions=np.vstack([signs,-signs])
    off=(64-directions@directions.T)//2
    minsep=int(off[~np.eye(8,dtype=bool)].min())
    out={'minimum_distance':minsep,'pairs':[],'by_radius':{},'count':0}
    labels=np.repeat([1,-1],4)
    for i,s in enumerate(directions):
        ab=np.column_stack([np.array([[1]*64,[-1]*64]),np.tile(s,(2,1))])
        margin=ab.sum(axis=1)
        check(margin[0]>0 and margin[1]<0 and np.array_equal(ab[0,-64:],ab[1,-64:]))
        lr=[(13/7)**int(n) for n in margin]
        check(lr[0]>1 and lr[1]<1)
        check(np.array_equal(np.argmax(ab[:,-64:]@directions.T,axis=1),[i,i]))
        out['pairs'].append(dict(template=i,margin=margin.tolist(),static_odds=lr,vote=int(labels[i])))
    panel=json.loads((D/'RESULTS.json').read_bytes())
    for j,z in enumerate(panel['rows']):
        with np.load(folder/(str(j)+'.npz'),allow_pickle=False) as q:
            x=q['x'];y=q['y']
            check(digest(x.tobytes())==z['symbols'] and digest(y.tobytes())==z['labels'])
            distance=(64-x[:,-64:].astype('i2')@directions.T)//2
            a=distance[:,:4].min(axis=1);b=distance[:,4:].min(axis=1)
            before=np.where(q['hcsn_pst2']>0,1,-1)
            out['count']+=len(x)
            for r in (0,6,12,18,24):
                hit=(a!=b)&(np.minimum(a,b)<=r)
                vote=np.where(a<b,1,-1)
                after=np.where(hit,vote,before)
                arm='hcsn_r'+str(r)
                row=z['arms'][arm]
                target=row['versus_pst2']
                check(np.array_equal(after,np.where(q[arm]>0,1,-1)))
                check(np.array_equal(q[arm][~hit],q['hcsn_pst2'][~hit]))
                loss=int(((before==y)&(after!=y)).sum())
                gain=int(((before!=y)&(after==y)).sum())
                check(row['activated']==int(hit.sum()) and (loss,gain,loss+gain)==(target['lost'],target['repaired'],target['changes']))
                key='primary' if j<6 else 'stress'
                rec=out['by_radius'].setdefault(r,{}).setdefault(key,dict(hit=0,wrong_on_hit=0,loss=0,gain=0))
                rec['hit']+=int(hit.sum())
                rec['wrong_on_hit']+=int((hit&(after!=y)).sum())
                rec['loss']+=loss;rec['gain']+=gain
    out['primary_zero_event_95']=-math.expm1(math.log(.05)/49152)
    check(out['count']==131072)
    return out
if __name__=='__main__':print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,indent=1))
