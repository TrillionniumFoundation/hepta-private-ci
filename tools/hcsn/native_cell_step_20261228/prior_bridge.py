"""Fresh-process baseline using the unchanged previous bridge and native artifacts."""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import time
import traceback

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'native_phi_20261228'))
from bridge import coefficients,RENEWAL,RENEWAL_DIR
from runtime import NativeCalls,pin,save
from core import INPUT_Q,EXP


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--inputs',required=True);ap.add_argument('--native',required=True);ap.add_argument('--out',required=True)
    args=ap.parse_args();out=Path(args.out);out.mkdir(parents=True,exist_ok=False)
    data=json.loads(Path(args.inputs).read_bytes());started=time.perf_counter()
    digest='94c4e1eacb98f6313dc9f16b5f0792dfec1ed5fb038c13078c62cbb053d25488'
    sources={str(p):pin(p) for p in (HERE/'prior_bridge.py',Path(EXP.__file__),
        HERE.parent/'native_phi_20261228/core.py',HERE.parent/'native_phi_20261228/bridge.py',
        HERE.parent/'native_phi_20261228/runtime.py',RENEWAL_DIR/'native_renewal.py',RENEWAL_DIR/'profile.json',RENEWAL_DIR/'renewal.so.base64')}
    save(out/'FREEZE.json',dict(sources=sources,inputs=pin(args.inputs),native=pin(args.native)))
    native=NativeCalls(args.native,digest,out)
    (out/'renewal').mkdir();retention=RENEWAL.NativeReturnPrefix(out/'renewal')
    renewal=RENEWAL.NativeRenewal(RENEWAL_DIR,retention)
    rows=[];report=dict(status='running')
    try:
        for trajectory in data['trajectories']:
            state=tuple(trajectory['initial_state']);bound=F(0)
            for index,control in enumerate(trajectory['controls']):
                words,intervals,epsilon=coefficients(*(F(x,INPUT_Q) for x in control),native)
                before=state;state=renewal.step(state,words,location=dict(name=trajectory['name'],step=index))
                bound=F(122,125)*bound+epsilon
                rows.append(dict(name=trajectory['name'],step=index,control=control,before=before,after=state,
                    coefficients=words,intervals=[[str(x) for x in pair] for pair in intervals],bound=str(bound)))
        report['status']='passed'
    except BaseException as error:
        report.update(status='failed',error=repr(error),traceback=traceback.format_exc())
    finally:
        native.close(report['status']);retention.finish('scientific_checks_completed' if report['status']=='passed' else 'failed')
        renewal.temporary.cleanup();save(out/'TRAJECTORIES.json',rows)
        report.update(primitive_returns=native.counts,renewal_returns=renewal.calls,wall_seconds=time.perf_counter()-started,
            sources_unchanged=all(pin(p)==v for p,v in sources.items()))
        if not report['sources_unchanged']:report['status']='failed'
        save(out/'RESULT.json',report)
    print(json.dumps(report));return 0 if report['status']=='passed' else 1


if __name__=='__main__':raise SystemExit(main())
