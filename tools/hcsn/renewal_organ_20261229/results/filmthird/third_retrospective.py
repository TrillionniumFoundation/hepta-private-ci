"""Retrospective application of fourth-panel block diagnostics to the
already published third panel. Neither a new test nor a preregistered gate.
"""
from pathlib import Path
import os,sys,json
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
for key in ('METAPILOT_HOME','META_THIRD_HOME'):
    if os.environ.get(key):sys.path.insert(0,os.environ[key])
import observer_audit as old
import fourth_blocks as shared
from observer_audit import need,pin,sha
SEAL='224f8fb25544609e961c15c403aebf41286d6d5a3ddbc192206f0dcceca12707'
PRIMARY='12c6667652b7c57460ac40d487d42518247e892d01080df475665d1d451ac1f1'
def run(source,pins,meta,prev,train,public,owner,manual,folder,original):
    program=pin(Path(shared.__file__),'dff3686d0c0402bd1d66a795d09cb194a270183804fbeb3bcb935ecf7a670ccb')
    anchor=json.loads(pin(original,PRIMARY))
    arms=old.unseal(folder,SEAL)
    order=old.reproduce(meta,prev,owner,public)[0][-1]
    db,names,truth,groups=old.references(source,pins,meta,prev,train,public,owner,manual)
    index=json.loads(pin(meta,old.CATS))
    pos={}
    previous=old.audio.section
    def deny(*a):raise ValueError('cached directory required')
    old.audio.section=deny
    try:
        for h,n in enumerate(old.audio.TEST,1):
            offsets=old.audio.central(index[f'{h}-hop/audio/qa_test.npz'],'test',n,[])
            rank=sorted(offsets,key=lambda k:offsets[k][0])
            for b in range(8):
                for r in rank[n*b//8:n*(b+1)//8]:pos[h,r]=(h-1)*8+b
    finally:old.audio.section=previous
    blocks=[pos[k]for k in order]
    need(Counter(blocks)==Counter({i:16 for i in range(24)}))
    scores={name:old.compare_sets(records,names,db,truth)for name,records in arms.items()}
    pairs={}
    for key in ('guard4_vs_parent','open4_vs_parent','guard4_vs_raw4','open4_vs_rawopen','fullpath_vs_open4','guard4_vs_open4'):
        a,b=key.split('_vs_');z={}
        for name in ('all','old','additional',*old.HOPS):
            rows=groups[name];v={}
            for metric in shared.KEYS:
                # Use the 24 first signs of the fixed protocol masks.
                d=[0]*48
                for i in rows:
                    if metric=='f1':val=scores[a][1][i]-scores[b][1][i]
                    else:val=int(i in scores[a][0][metric])-int(i in scores[b][0][metric])
                    d[blocks[i]]+=val
                v[metric]=shared.tail(d,len(rows),metric=='f1')
                pair=anchor['comparisons'].get(key)
                if pair:
                    ref=pair[name][metric]
                    expected=ref[2]if metric=='f1'else (ref[1]-ref[0])/len(rows)
                    need(abs(v[metric]['delta']-expected)<1e-14)
            z[name]=v
        pairs[key]=z
    return dict(type='post-hoc diagnostics only',primary=PRIMARY,blocks=24,rows=384,tests=pairs,
                code=sha(Path(__file__).read_bytes()),method=sha(program))
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==11)
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
