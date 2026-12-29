"""Execute and retain complete native integer-domain and feedback qualification."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import random
import time
import traceback
from reference import encode, oracle, LIMIT
from runtime import NativeMemory


def pin(path):
    raw=Path(path).read_bytes()
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--native',required=True)
    ap.add_argument('--out',required=True)
    args=ap.parse_args()
    out=Path(args.out);out.mkdir(parents=True,exist_ok=False)
    sources={p.name:pin(p) for p in Path(__file__).parent.iterdir() if p.suffix in ('.py','.json','.md')}
    (out/'FREEZE.json').write_text(json.dumps(dict(sources=sources,native=pin(args.native)),indent=2)+'\n')
    started=time.perf_counter()
    native=NativeMemory(args.native,out/'native')
    phases=[];phase={};context={}
    def begin(name):
        nonlocal phase
        phase=dict(name=name,first_record=native.attempted,accepted=0,rejected=0)
        phases.append(phase)
    def checked(state,op,address,payload):
        nonlocal context
        context=dict(record=native.attempted,state=state,op=op,address=address,payload_q12=payload)
        expected=oracle(state,op,address,payload)
        observed=native(state,op,address,payload)
        if observed != expected:
            raise AssertionError(dict(context,expected=expected,observed=observed))
        phase['rejected' if observed==LIMIT else 'accepted']+=1
        phase['record_count']=native.attempted-phase['first_record']
        return observed
    try:
        begin('exhaustive_existing_16bit_code_and_validity')
        for slot,valid in itertools.product(range(2),range(2)):
            for code in range(1<<16):
                state=(code << (16*slot)) | (valid << (32+slot))
                checked(state,0,0,0)
        old_states=[0,encode([1,-1],[True,True]),encode([-4096,4096],[True,True]),
                    encode([-4096,0],[True,False])]
        begin('every_Q12_payload_both_addresses_four_states')
        for state,address,payload in itertools.product(old_states,range(2),range(-4096,4097)):
            checked(state,1,address,payload)
        begin('invalid_and_boundary_ABI_cartesian')
        states=old_states+[1,4097|(1<<32),61439|(1<<32),LIMIT]
        states += [old_states[1] | (1<<bit) for bit in range(34,64)]
        for inputs in itertools.product(states,[0,1,2,3,LIMIT],[0,1,2,LIMIT],
                [-(1<<63),-4097,-4096,-1,0,1,4096,4097,(1<<63)-1]):
            checked(*inputs)
        begin('seeded_actual_native_feedback')
        rng=random.Random(2026122893);state=0
        for _ in range(10000):
            choice=rng.randrange(1000)
            if choice<960:
                state=checked(state,0,0,0)
            elif choice<998:
                state=checked(state,1,rng.randrange(2),rng.randint(-4096,4096))
            else:
                state=checked(state,2,0,0)
        begin('both_boundary_payloads_then_8193_actual_holds_and_reset')
        state=checked(state,1,0,-4096);state=checked(state,1,1,4096)
        before=state
        for _ in range(8193):
            state=checked(state,0,0,0)
            if state != before:
                raise AssertionError('native hold changed a stored word')
        state=checked(state,2,0,0)
        if state != 0:
            raise AssertionError('explicit reset did not clear payloads and validity')
        host_bad=[(True,0,0,0),(-1,0,0,0),(1<<64,0,0,0),(0,False,0,0),
                  (0,0,-1,0),(0,0,0,True),(0,0,0,1.0),(0,0,0,-(1<<63)-1),(0,0,0,1<<63)]
        before_host=native.attempted
        for inputs in host_bad:
            try:
                native(*inputs)
            except ValueError:
                continue
            raise AssertionError('host accepted non-ABI input')
        if native.attempted != before_host:
            raise AssertionError('host type rejection entered native code')
        counts=native.close()
        unchanged=all(pin(Path(__file__).parent/name)==identity for name,identity in sources.items())
        if not unchanged:
            raise AssertionError('qualification source changed')
        report=dict(schema='hepta.native-memory-hold.qualification.v1',status='passed',
            phases=phases,counts=counts,host_type_rejections=len(host_bad),
            mismatch_count=0,native=pin(args.native),
            artifacts={p.name:pin(p) for p in (out/'native').iterdir()},
            wall_seconds=time.perf_counter()-started,sources_unchanged=unchanged,
            independent_machine_refinement_proved=False,learned_gate_calls=0,
            training_steps=0,production_slot_changed=False)
        (out/'QUALIFICATION.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps(report))
    except BaseException:
        (out/'FAILURE.json').write_text(json.dumps(dict(context=context,phases=phases,
            counts=native.close(),traceback=traceback.format_exc()),indent=2)+'\n')
        raise
    finally:
        native.close()


if __name__=='__main__':
    main()
