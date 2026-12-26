"""Pack the approved teacher-support constraints, without solving or fitting."""
import io
import os
import sys
import time
import zipfile
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
MATH = HERE.parent
sys.path.insert(0,str(MATH))
sys.path.insert(0,str(MATH/'risk159_v1'))
import io_tools as c
import policy


def main():
    start = time.process_time()
    import numpy as np
    assert np.__version__ == '2.3.5'
    risk = c.load(MATH/'risk159_v1'/'PROTOCOL.json')
    c.read(MATH/'risk159_v1'/'policy.py',risk['source_files']['policy.py'])
    audit_protocol = c.load(MATH/'policy_realizability_v1'/'PROTOCOL.json')
    audit_result = c.load(MATH/'policy_realizability_v1'/'RESULT.json')
    old = Path(audit_protocol['output'])
    audit = c.load(old/'RESULT.private.json',audit_result['private_result'])
    assert audit['completed'] and len(audit['evidence']) == 177
    output = Path('/tmp/wsp-policy159-qp-input-7b12-v1')
    output.mkdir(parents=True,exist_ok=False)
    intent = dict(source=c.pin(c.read(Path(__file__))),risk_protocol=c.pin(c.read(MATH/'risk159_v1'/'PROTOCOL.json')),
        audit_protocol=c.pin(c.read(MATH/'policy_realizability_v1'/'PROTOCOL.json')),
        audit_result=c.pin(c.read(MATH/'policy_realizability_v1'/'RESULT.json')),new_fits=0,new_worlds=0)
    c.save(output,'INTENT.json',intent)
    phis,bases,masks,actions,posteriors,origins = [],[],[],[],[],[]
    rows,winners,others,stricts = [],[],[],[]
    source_pins = []
    constants_checked = 0
    for world_number,entry in enumerate(audit['evidence']):
        world = c.load(Path(risk['dataset_root'])/entry['world']['file'],entry['world'])
        with np.load(io.BytesIO(c.read(old/entry['constraints']['file'],entry['constraints'])),allow_pickle=False) as z:
            selected = z['teacher_reachable_learned']|z['teacher_reachable_independent']
            indices = np.flatnonzero(selected)
            index = {}
            for n in indices:
                index[int(n)] = len(phis)
                phi,base,mask,action = z['phi'][n],z['base_scores'][n],z['masks'][n],int(z['teacher'][n])
                physical = int(z['physical'][n])
                posterior = F(world['raw_laws']['learned']['posterior'][physical])
                _,actual = policy.action(np,base[1:4],0.0,phi,posterior,
                                        [bool(v) for v in mask],'analytic_terminal_only')
                assert actual.tobytes() == base.tobytes()
                phis.append(phi.copy());bases.append(base.copy());masks.append(mask.copy());actions.append(action)
                posteriors.append(str(posterior));origins.append([world_number,int(n),physical])
            for n,a,b,strict in zip(z['row'],z['winner'],z['competitor'],z['strict']):
                if not selected[n]:
                    continue
                a,b,n = int(a),int(b),int(n)
                assert a == int(z['teacher'][n]) and bool(strict) == (b<a)
                if a not in (1,2,3) and b not in (1,2,3):
                    difference = F(float(z['base_scores'][n,a]))-F(float(z['base_scores'][n,b]))
                    assert difference > 0 if strict else difference >= 0
                    constants_checked += 1
                    continue
                rows.append(index[n]);winners.append(a);others.append(b);stricts.append(bool(strict))
        source_pins.append(dict(world=entry['world'],constraints=entry['constraints']))
    assert len(phis) == 1052 and len(rows) == 2765 and constants_checked == 870
    buffer = io.BytesIO()
    np.savez(buffer,phi=np.asarray(phis,dtype='<f8'),base=np.asarray(bases,dtype='<f8'),
        masks=np.asarray(masks,dtype=bool),teacher=np.asarray(actions,dtype='u1'),
        row=np.asarray(rows,dtype='<u4'),winner=np.asarray(winners,dtype='u1'),
        other=np.asarray(others,dtype='u1'),strict=np.asarray(stricts,dtype=bool))
    arrays = buffer.getvalue()
    meta = c.encoded(dict(schema='hepta-policy159-teacher-support-input-v1',
        posterior=posteriors,origins=origins,sources=source_pins,inheritance=intent,
        risk_protocol=risk,arrays=c.pin(arrays),worlds=177,states=1052,constraints=2765,
        fixed_comparisons_verified=constants_checked,strict_continuation_comparisons=sum(stricts)))
    package = io.BytesIO()
    with zipfile.ZipFile(package,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('ARRAYS.npz',arrays)
        archive.writestr('META.json',meta)
    raw = package.getvalue()
    pin = c.save(output,'QP_INPUT.private.zip',raw,binary=True)
    os.chmod(output/pin['file'],0o600)
    result = dict(schema='hepta-policy159-qp-input-build-v1',completed=True,package=pin,
        output=str(output),arrays=c.pin(arrays),metadata=c.pin(meta),source=intent['source'],
        inherited_risk_protocol=intent['risk_protocol'],inherited_audit=intent['audit_result'],
        fixed_decoder_rows_verified=1052,states=1052,constraints=2765,
        strict_continuation_comparisons=sum(stricts),fixed_comparisons_verified=constants_checked,
        new_worlds=0,new_Actor_calls=0,new_residual_forward_rows=0,new_fits=0,new_gradients=0,
        CPU_seconds=time.process_time()-start)
    c.save(HERE,'INPUT_BUILD_RECEIPT.json',result)
    c.save(output,'RESULT.json',result)
    print(c.encoded(result).decode())


if __name__ == '__main__':
    main()
