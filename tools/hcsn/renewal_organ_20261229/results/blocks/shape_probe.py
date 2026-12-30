"""Locked Random TRAIN verification. Keys and source split are closed. No example text in output.
python3 -I -B blank_probe.py WORLD_TRAIN_DIR BLOCKS_DIR HCSN_DIR
"""
from pathlib import Path
from collections import Counter
import os,sys,hashlib,math,json
os.environ['OPENBLAS_NUM_THREADS']='1'
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def synthetic(single):
    obs=[[-3,.5,0],[0,.5,0],[0,1.5,0],[2,.5,2],[3,.5,-2]]
    fixtures=[
      ('Move the leftmost block two spaces up.', [0,-3,.5,2]),
      ('Take the top of the tower and place it on the bottom right block.',[2,3,1.5,-2]),
      ('Move the leftmost block to the right of the tower.',[0,1,.5,0]),
      ('Move the upper right block between the leftmost block and the bottom right block.',[3,0,.5,-1]),
      ('Move the bottom right block to the top left corner.',[4,-5,.5,5]),
      ('Move the leftmost block one space up then two more spaces up.',[0,-3,.5,3]),
      ('Move the leftmost block three spaces right.',[0,0,.5,0])]
    out={}
    for k,(t,a)in enumerate(fixtures):
        row=dict(board=[[v*.1524 for v in p]for p in obs],side=.1524,text=t,decoration='blank')
        p=single(row)
        hit=p[0]==a[0]and math.dist([x/.1524 for x in p[1:]],a[1:])<.1
        coll=any(i!=p[0]and max(abs(x-y)for x,y in zip(q,p[1:]))<.9*.1524 for i,q in enumerate(row['board']))
        out[k]=dict(hit=hit,collision=coll,edge_units=[p[0]]+[round(x/.1524,4)for x in p[1:]])
    return out
def run(train,blocks,hcsn):
    sys.path[:0]=[str(HERE),str(blocks),str(hcsn)]
    from blank_shape import blank_plan,raw_plan,single
    from blank_field import blank_plan as old_plan
    import world_coords as wc, world_parser as wp, world_metric as wm
    import numpy as np
    blob=(train/'Random.json.gz').read_bytes()
    assert hashlib.sha1(b'blob %d\0'%len(blob)+blob).hexdigest()=='ebd1498c8fc068957039c6e9d17f17f0c76d7048'
    roles=wp.read(blocks/'role_direct.json')
    seq=list(wm.group_rows(train,'Random','train'))
    names=['q7','float','base','raw','old']
    out={k:[]for k in names}
    independent_words=[]; opcodes=Counter();maxerr=0.
    for scene in seq:
        for arm in names:
            xx=scene['initial'];rows=[];chain=[]
            def predict(r):
                if arm=='base':return wp.direct(wp.plan(r,roles,'field'))
                if arm=='float':return single(r)
                if arm=='raw':return wp.direct(raw_plan(r,roles))
                if arm=='old':return wp.direct(old_plan(r,roles))
                return wp.direct(blank_plan(r,roles))
            for step in scene['steps']:
                for r in step['rows']:
                    p=predict(r);rows.append(p)
                    if arm=='q7':
                        i,op,w=blank_plan(r,roles)
                        assert all(-512<=x<=511 for row in w for x in row)
                        f=single(r)
                        assert p[0]==f[0]==i
                        independent_words.extend(w)
                        opcodes[op]+=1
                        maxerr=max(maxerr,math.dist(p[1:],f[1:]))
                if scene['complete']:
                    p=predict(dict(step['rows'][0],board=xx))
                    chain.append(p);xx=wm.nextboard(xx,p)
            out[arm].append(dict(independent=rows,chain=chain))
    compare=wm.score(seq,out,['q7/base','q7/raw','q7/old','raw/old'])
    u=np.array(independent_words,dtype=np.int64)
    # Signed numerical words reinterpreted as ten-bit unsigned fields at the HCSN pulse input.
    inputs=u%1024
    truth=wc.truth(inputs)
    receipt={}
    for scale in wc.SPECS:
        w=wc.recover(blocks/'world_coords.json',scale)
        pred=np.vstack([wc.native_scan(inp,scale,w)for inp in np.array_split(inputs,32)])
        receipt[scale]=dict(errors=int(np.count_nonzero(np.rint(pred)!=truth)),maxerr=float(np.abs(pred-truth).max()),
            n=int(pred.size),digest=hashlib.sha256(np.rint(pred).astype('<i2').tobytes()).hexdigest())
    return dict(scores=compare,max_l2_after_repair_meters=maxerr,operations=opcodes,readout=receipt,synthetic=synthetic(single),repaired=synthetic(lambda row:wp.direct(blank_plan(row,roles))),
      train=True,worlds=len(seq),hashes={p.name:sha(p) for p in [Path(__file__),HERE/'blank_shape.py',HERE/'blank_field.py']+[blocks/k for k in
      ['world_parser.py','world_coords.py','world_roles.py','world_metric.py','world_data.py','role_direct.json','world_coords.json']]})
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
