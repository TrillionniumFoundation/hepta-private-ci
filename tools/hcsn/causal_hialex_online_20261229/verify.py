"""Independent one-writer versus shifted-array replay."""
from pathlib import Path
import argparse,json
import numpy as np
from corpus import streams
from local import model,need
from compact import RoleEditor
from editor import Editor,METHODS,score


def check(dev,cache,temp):
    static,_=model()
    compact_gap=0.
    highest=0.
    peak=0.
    both=0
    steps=0
    identifiers=[]
    selected={0,5,18,19,50}
    for i,(_,blob,blocks) in enumerate(streams(dev,cache)):
        if i not in selected:continue
        identifiers.append(blob)
        with np.load(temp/f'{i:02}.npz',allow_pickle=False) as data:
            roles=data['roles']
            target=data['p']
        loss,receipt=score(roles,target)
        mid=receipt['pilot_windows']
        machine=Editor(static)
        small=RoleEditor(static)
        size=machine.selector_bytes
        for j,block in enumerate(blocks):
            machine.start(block[:64],block[64])
            small.start(block[:64],block[64])
            for t in range(320):
                probs=machine.distribution()
                slim=small.distribution()
                row,expert,_,_=machine.pending
                need(roles[j,t]==row,'causal role')
                unchanged=np.arange(len(machine.role))!=row
                old_role,old_decay=machine.role[unchanged].copy(),machine.fade[unchanged].copy()
                y=block[65+t]
                need(np.array_equal(expert[:,y],target[j,t,0]),'causal expert')
                actual=machine.reveal(y)
                small_loss=small.reveal(y)
                need(np.array_equal(machine.fade,small.coefficients),"matched role matrix")
                need(np.array_equal(old_role,machine.role[unchanged]) and
                     np.array_equal(old_decay,machine.fade[unchanged]),'off-row edit')
                steps+=1
                peak=max(peak,abs(float(probs.sum())-1),abs(float(slim.sum())-1))
                if j>=mid:
                    both+=1
                    compact_gap=max(compact_gap,abs(small_loss-loss[j-mid,t,METHODS.index("role_decay")]))
                    highest=max(highest,abs(actual-loss[j-mid,t,METHODS.index('online')]))
    need(steps>both>0 and max(highest,compact_gap)<1e-8 and peak<1e-12,'stream difference')
    return dict(identities=identifiers,expert_and_locality_checks=steps,second_part_checks=both,
                compact_gap=compact_gap,compact_selector_bytes=small.selector_bytes,max_step_loss_difference=highest,max_mass_error=peak,selector_array_bytes=size)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ('dev','cache','temporary'):ap.add_argument(key,type=Path)
    args=ap.parse_args()
    print(json.dumps(check(args.dev,args.cache,args.temporary),sort_keys=True,indent=2))
