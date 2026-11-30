"""Independently reload the four full forward-sensitivity snapshots, including the OAS head ablation."""
import io
import json
import sys
from pathlib import Path
from zipfile import ZipFile
from time import perf_counter
import numpy as np
from tangent import get_panel,features
from tangent_followup import score_methods

root=Path(sys.argv[1]);bank=Path(sys.argv[2]);out={};pred={}
for arm in ('prices','moments'):
    x,held,y,t,sp,B,K,O,mix=get_panel(root,bank,arm)
    name='tangent_'+arm+'_direct';reference=np.load(root/(name+'_pred.npz'))
    with ZipFile(root/(name+'_weights.zip')) as z:
        for iteration in (0,1,2,4):
            key='direct_'+str(iteration)
            with np.load(io.BytesIO(z.read(key+'.npz'))) as data:
                start=perf_counter()
                f=features(x,data['mix'],K,O);ft=features(held,data['mix'],K,O)
                rec,r,oo=score_methods(f,ft,data['mu'],data['sd'],data['w'],data['b'],y,t,sp)
                rec['verification_seconds']=perf_counter()-start
            rec['stored_ridge_disagreements']=int(np.count_nonzero(r!=reference[key]));assert rec['stored_ridge_disagreements']==0
            out[arm+'_'+key]=rec;pred[arm+'_'+key]=oo.astype('u1')
(root/'tplus_full_reload.json').write_text(json.dumps(out,indent=2)+'\n')
np.savez_compressed(root/'tplus_full_oas_pred.npz',**pred)
