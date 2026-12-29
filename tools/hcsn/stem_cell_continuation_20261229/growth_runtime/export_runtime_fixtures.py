"""Bind all 594 actual cold-owner transitions to exact frozen HIA input/output bytes."""
import hashlib
import json
from pathlib import Path
import sys


def main(root):
    bindings=json.loads((root/'BINDINGS.json').read_text())
    sys.path.insert(0,bindings['frozen_repository'])
    import numpy as np
    from tools.hcsn.stem_cell_20261229 import dynamics
    from tools.hcsn.stem_cell_20261229.model import Event
    from tools.hcsn.stem_cell_20261229.native import quantize,COEFFICIENT_NAMES,Q24
    from native_loader import sha
    from provider import digest
    rows=[]
    for phase in (0,1):
        for receipt in json.loads((root/f'PHASE_{phase}.json').read_text())['receipts']:
            job,response=receipt['job'],receipt['response']
            worker=response['worker']
            event=Event(**worker['frame']['event'])
            signals=event.values()[:4]
            before,after=worker['before_state']['base'],worker['state']['base']
            previous=quantize(np.r_[before['b'],before['ready'],np.asarray(before['memory']).ravel()])
            final=quantize(np.r_[after['b'],after['ready'],np.asarray(after['memory']).ravel()])
            coeff=dynamics.coefficients(signals,event.dt)
            renewal=np.floor(np.stack([coeff[key] for key in COEFFICIENT_NAMES],axis=1)*Q24).astype('<i8')
            decay=quantize(np.broadcast_to(np.exp(-event.dt/np.asarray(dynamics.TAUS)),(4,3))).ravel()
            source=quantize(signals)
            path=root/'store/work'/digest(job)/'hia/native_calls.json'
            calls=json.loads(path.read_text())['calls']
            packed_before=np.stack((previous[:4],previous[4:8]),axis=1).astype('<i8').tobytes()
            packed_after=np.stack((final[:4],final[4:8]),axis=1).astype('<i8').tobytes()
            assert calls[0]['kernel']=='renewal_step'
            assert hashlib.sha256(packed_before+renewal.tobytes()).hexdigest()==calls[0]['input_sha256']
            assert hashlib.sha256(packed_after).hexdigest()==calls[0]['output_sha256']
            for i in range(12):
                raw=np.asarray([previous[8+i],decay[i],source[i//3]],dtype='<i8').tobytes()
                assert hashlib.sha256(raw).hexdigest()==calls[1+i]['input_sha256']
                assert hashlib.sha256(np.asarray(final[8+i:9+i],dtype='<i8').tobytes()).hexdigest()==calls[1+i]['output_sha256']
            calculated=[]
            calculated.extend((int(c[0])*int(previous[i])+int(c[1])*int(previous[4+i])+int(c[2])*Q24)//Q24 for i,c in enumerate(renewal))
            calculated.extend((int(c[3])*int(previous[4+i])+int(c[4])*Q24)//Q24 for i,c in enumerate(renewal))
            calculated.extend((int(decay[i])*int(previous[8+i])+(Q24-int(decay[i]))*int(source[i//3]))//Q24 for i in range(12))
            assert calculated==final.tolist()
            rows.append(dict(stage=job['stage'],partition=job['partition'],phase=phase,
                event=vars(event),metadata=worker['frame']['metadata'],interval_micros=round(event.dt*1_000_000),
                before_q24=previous.tolist(),renewal_q24=renewal.tolist(),decay_q24=decay.tolist(),
                source_q24=source.tolist(),after_q24=final.tolist(),
                native_log_sha256=sha(path),renewal_input_sha256=calls[0]['input_sha256'],
                renewal_output_sha256=calls[0]['output_sha256'],
                full_feature_q24=worker['features_q24'],full_heads_q24=worker['heads_q24'],
                actual_checkpoint_digest=response['anchor']['checkpoint_digest']))
    target=root/'ALL_594_HIA_KERNEL_FIXTURES.json'
    report=dict(schema='hepta.hcsn.growth-runtime.kernel-fixtures.v2',fixtures=rows,
        native_identity=bindings['native_sha256'],original_phase_sha256={str(i):sha(root/f'PHASE_{i}.json') for i in (0,1)},
        actual_events=len(rows),every_native_transition_input_output_digest_verified=True,
        renewal_quantization='floor nonnegative coefficient times Q24',state_quantization='nearest-even Q24',
        coefficient_scope='host analytic frozen source; bound to original real HIA log input digest',
        additional_native_calls=0,source_provenance='original 594 Event+Metadata owner run; no copied expected features as input')
    target.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(path=str(target),sha256=sha(target),events=len(rows),native_digest_checks=len(rows)*26)))


if __name__=='__main__':main(Path(sys.argv[1]).resolve())
