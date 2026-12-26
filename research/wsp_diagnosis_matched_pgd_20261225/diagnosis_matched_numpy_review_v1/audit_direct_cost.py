"""Read-only exact residual audit of the one same-environment direct rerun."""
from pathlib import Path
import json
import sys
import time
import hashlib
import numpy as np
from independent_audit import f,q,portable,norm2,statistics,raw_loss,lower_bound


def main():
    start=time.process_time();wall=time.perf_counter()
    program,inputs,pgd,results,output=map(Path,sys.argv[1:])
    assert not output.exists()
    protocol=json.loads((program/'PROTOCOL.json').read_text())
    result=json.loads((results/'RESULT.json').read_text())
    assert result['actual_direct_solves']==6 and result['new_model_calls']==0
    records=[]
    for pin in protocol['cases']:
        case=pin['case']
        with np.load(inputs/case/'COMMON_REPAIR_INPUTS.npz',allow_pickle=False) as data:
            H,T,W=data['H'],data['T'],data['source_weight']
        G,N=statistics(H,T);R=f(pin['radius']['radius']);cap2=norm2(W)/40000
        for domain,rows in [('full',tuple(range(10))),('row',(pin['diagnosed_row'],))]:
            name=domain+'_direct_recompute'
            meta=json.loads((results/case/(name+'.json')).read_text())
            with np.load(results/case/(name+'.npz'),allow_pickle=False) as data:
                D,edited=data['continuous_delta'],data['classifier_weight']
            objective=raw_loss(H,T,D,rows)
            lower=lower_bound(H,T,G,N,D,rows,meta['fit']['mu'],R**2)
            physical=lower_bound(H,T,G,N,D,rows,meta['fit']['mu'],cap2)
            effective=[[f(edited[r,j])-f(W[r,j]) for j in range(W.shape[1])] for r in rows]
            stored=raw_loss(H,T,effective,rows)
            assert objective==q(meta['continuous_J_exact'])
            assert lower==q(meta['continuous_LB_exact']) and objective>=lower
            assert physical==q(meta['physical_cap_LB_exact']) and stored>=physical
            assert norm2(effective)<=cap2
            same=True
            with np.load(results/case/(name+'_full_state.npz'),allow_pickle=False) as a:
                with np.load(pgd/case/(domain+'_NumPy_PGD_full_state.npz'),allow_pickle=False) as b:
                    assert set(a.files)==set(b.files)
                    for key in a.files:
                        same=bool(same and a[key].dtype==b[key].dtype and a[key].shape==b[key].shape and a[key].tobytes()==b[key].tobytes())
            assert same==meta['same_all_four_tensor_bytes_as_new_PGD']
            records.append({'case':case,'domain':domain,'exact_loss':objective,'exact_lower':lower,
                            'exact_gap':objective-lower,'same_all_four_tensor_bytes_as_PGD':same,
                            'physical_cap':True})
    out={'passed':True,'records':records,'new_direct_solves':0,'new_model_calls':0,
         'new_optimizer_updates':0,'new_test_reads':0,'CPU_seconds':time.process_time()-start,
         'wall_seconds':time.perf_counter()-wall}
    output.write_text(json.dumps(portable(out),indent=2)+'\n')
    print(json.dumps({'passed':True,'records':len(records),'all_bytes_equal':all(x['same_all_four_tensor_bytes_as_PGD'] for x in records),
                      'CPU_seconds':out['CPU_seconds'],'SHA256':hashlib.sha256(output.read_bytes()).hexdigest()}))


if __name__=='__main__':main()
