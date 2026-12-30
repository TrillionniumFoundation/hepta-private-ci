"""Verify immutable parameters and independent scalar/quantized replay without Cargo."""
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import build as B
import qvi as R

FILES=('build.py','driver.rs','adapter.rs','qvi.py','SOURCE.json','replay.py','check.py','Cargo.lock')


def seal(name,write=False,**data):
    p=ROOT/(name+'.json')
    raw=(json.dumps(data,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()
    if write and not p.exists():
        with p.open('xb') as output:
            output.write(raw)
    B.need(p.read_bytes()==raw)
    h=B.digest(raw)
    print(name,len(raw),h,flush=True)
    return h


def lock(write):
    h=seal('WEIGHTS',write,format='base64',authority='DENY_ALL',values=R.payload(),
           stem={'q24_output_rows':32,'inputs':8,'mean':-75497472,'terminal':33554432,'bias':0,'repeat':8})
    return seal('LOCK',write,commit=B.PIN,authority='DENY_ALL',weights=h,
                files={n:B.digest((ROOT/n).read_bytes()) for n in FILES})


def verify(result,write=False):
    key=lock(write)
    B.need(result['authority']=='DENY_ALL' and result['external_actions']==0)
    rt=result['runtime']
    B.need(result['terminal']==B.digest(R.qvi_bytes(0.)))
    B.need(result['qvi']==B.digest(R.qvi_bytes(2.25)))
    B.need(rt['weights']==B.digest(R.memory_bytes()))
    B.need(rt['recovered_at']==128 and rt['authority_grants']==0)
    for name in ('ticks','arbitrary_tick_rejected','stale_generation_rejected','forced_abstention','sparse_matches_drive'):
        B.need(rt[name]==256)
    B.need(rt['drift_rejected'] and rt['mismatched_encoder_rejected'])
    B.need(result['qvi_bad_header_rejected'] and result['projector_drift_rejected'] and result['stale_source_rejected'])
    B.need(result['qvi_finite_mutation_decodes'])
    B.need(len(result['panels'])==7)
    for i,row in enumerate(result['panels']):
        R.replay(row)
        B.need(row['max_mass_error']<1e-12 and row['min_probability']>=-2e-14)
        if i==0:
            B.need(row['min_signed_feature']>.02 and row['memory_correct']==160 and row['memory_rejected_invalid']==96)
    return seal('RESULTS',write,lock=key,run=result,independent_q12_readouts=7*256)


if __name__=='__main__':
    verify(json.loads((ROOT/'RESULTS.json').read_bytes())['run'])
