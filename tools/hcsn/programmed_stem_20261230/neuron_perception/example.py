"""Regenerate one in-window tensor bundle from the pinned public source, never the label."""
import argparse,json
from pathlib import Path
import pipeline as P
import encoder as E
import ensemble_check as C
from calendar_form.contract import canonical,require,envelope


def tensor(home,slot,step):
    require(0<=slot<6 and step in (2048,2049))
    raw=(E.ROOT/'PREDICTIONS.json').read_bytes()
    receipt=json.loads((E.ROOT/'RESULTS.json').read_bytes())
    require(receipt['proof']==E.S.h(raw))
    stream=json.loads(raw)['streams'][slot]
    C.R.check_window(stream)
    x=E.S.features(E.S.OPT,home)
    ids=P.order(x)[slot]
    idx=ids[256]
    phase=step-2041
    entry=P.observation(x[idx],phase,False)
    op=stream['operators'][step-2046]
    event=stream['window'][step-2046]
    require(C.pixel_digest(entry)==op['pixels_q24_sha256'])
    history,pools=C.reference(entry[:64],True)
    require(op['network']['pooled']==pools[phase-1])
    require(event['current']==history[phase-1][3] and event['previous']==history[phase-2][3])
    q24=[v*(C.Q//16) for v in entry[:64]]+[phase*(C.Q//8),0]
    positions=E.S.order(E.S.OPT)[:phase]
    def expand(i):
        frames=[]
        for vector in history[i-2:i]:
            frames.extend([v/1000 for v in vector[3]]+[(-1.,1.)[j%2]] for j in range(12))
        return frames+[[0.]*5]
    return envelope(line=idx+1,external_actions=0,source=E.S.OPT,feature_vector_q24=q24,
        revealed=positions,operators=op['network'],prediction_inputs=expand(phase-1),
        current_inputs=expand(phase),terminal=event)


if __name__=='__main__':
    pr=argparse.ArgumentParser()
    pr.add_argument('--data',type=Path,required=True)
    pr.add_argument('--slot',type=int,choices=range(6),default=3)
    pr.add_argument('--step',type=int,choices=(2048,2049),default=2049)
    args=pr.parse_args()
    print(canonical(tensor(args.data,args.slot,args.step)).decode('ascii'))
