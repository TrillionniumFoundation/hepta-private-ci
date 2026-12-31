"""Recover the commitment after the final nominal-cardinality guard rejected an incomplete source.
Only metadata counts, masks and checksums. Never derive targets or grade observations here.
"""
from pathlib import Path
import collections,json,sys,zipfile
import numpy as np
from grid_catalog import Catalog,speaker
from grid_model import sha,NAMES
from grid_seal import fingerprint,WEIGHTS,OUTPUTS,ARCHIVES,verified,pinned

ORIGINAL='0f903abb0bef4887babd7ababa193a4488cf1fa2943c56a16dbb37eee6394f3b'
def assemble(src,private,commitment,dest,*,fresh=False):
    old=json.loads(pinned(commitment,ORIGINAL))['first_prediction_files']
    receipt=dict(schema=2,weights=WEIGHTS,emission=OUTPUTS,archives=ARCHIVES,columns=list(NAMES),
                 interrupted_after_both_predictions=True,initial=ORIGINAL,partitions={})
    for n in ('json','audio','alignment'):verified(src,n)
    for part in ('hold0','hold1'):
        p=private/(part+'.npz')
        check=old[part]
        if not fresh and sha(p.read_bytes())!=check['packed']:raise ValueError('packed bytes')
        with np.load(p,allow_pickle=False)as data:bundle=dict(data)
        if fingerprint(bundle)!=check['predictions']:raise ValueError('canonical arrays')
        tab=Catalog(src,part,False)
        try:
            order=np.array([(k,int(r['COND']=='l'))for k,r in tab.rows],dtype='<i4')
            hist=collections.Counter(map(tuple,order.tolist()))
            people=sorted({k for k,c in hist})
            assets={n:collections.Counter(speaker(a)for a in tab.index[n])for n in ('audio','alignment')}
            profile=collections.Counter((hist[k,0],hist[k,1],assets['audio'][k],assets['alignment'][k])for k in people)
            quality=dict(rows=len(order),subjects=len(people),counts_p_l_audio_alignment={
                '/'.join(map(str,r)):z for r,z in sorted(profile.items())},
                audio_valid=int(bundle['valid'][:,0].sum()),paired_valid=int(bundle['valid'][:,1].sum()))
        finally:tab.close()
        assert len(order)==check['rows']==len(bundle['pred'])and len(people)==(11 if part=='hold0'else 10)
        assert all(k%5==int(part[-1])for k in people)
        record=dict(order=sha(order.tobytes()),predictions=check['predictions'],quality=quality)
        receipt['partitions'][part]=record
    s=json.dumps(receipt,indent=1,sort_keys=True)+'\n'
    dest.open('xb').write(s.encode())
    print(dest.name,sha(s.encode()))
if __name__=='__main__':
    assemble(*map(Path,sys.argv[1:5]),fresh='--fresh'in sys.argv[5:])
