"""Composition, horizon ambiguity, transactional rejection and native call cuts."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys
import numpy as np
if __package__ in (None,''):
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from hia_loop_batch.engine import (Batch,DispatchError,HERE,MAX_HITS,MAX_ROWS,MAX_TICKS,
                                   prepare,state0,require)


def rejected(f,code=None,spent=None):
    try:
        f()
    except DispatchError as ex:
        require(code==ex.code and sum(ex.calls)==spent,'wrong native failure')
    except ValueError:
        require(code is None,'wrong validation layer')
    else:
        raise AssertionError('expected rejection')


def freeze_test(kernel):
    from loop_field import Interval as I
    h = [I(0,1,12),I(0,2,11),I(1,2,13)]
    c = kernel.clock(2,h)
    plan = prepare(2,h)
    c.push(0,2)
    before = c.snapshot()
    seen = 0
    invalid = [lambda:c.push(0,2),lambda:c.push(3,4),lambda:c.push(2,2),
               lambda:c.push(2,1),lambda:c.push(2,c.total+1),lambda:c.push(True,3),
               lambda:c.push(2,3,events=plan[1:2]),lambda:c.push(2,4,events=plan[3:5]),
               lambda:c.push(2,3,events=plan[2:3].astype(float)),lambda:c.push(2,3,budget=-1),
               lambda:c.push(2,3,collect=1),c.ids]
    for f in invalid:
        rejected(f)
        require(c.snapshot()==before,'rejected request changed clock')
        seen += 1
    # Abort immediately before every scalar call across a forward/reverse segment.
    need = (c.total-2)*(20*3+13)
    for limit in range(need):
        rejected(lambda:c.push(2,c.total,budget=limit),7,limit)
        require(c.snapshot()==before,'partial state publication')
    ok = c.push(2,c.total,budget=need,events=plan[2:],collect=True)
    done = c.snapshot()
    ok.final.fill(0)
    ok.pulses.fill(0)
    ok.trace.fill(0)
    rejected(lambda:c.push(2,c.total))
    require(c.snapshot()==done and c.ids()==(0,2),'alias or retry')
    # Empty episode is already complete.
    empty = kernel.clock(0,[])
    require(empty.ids()==(),'empty output')
    rejected(lambda:empty.push(0,0))
    return dict(rejected_user_segments=seen+2,all_budget_cuts=need,
                native_calls_in_aborted_segments=need*(need-1)//2,original_restored=True,
                private_state_detached=True)


def controls(kernel):
    from loop_field import Interval as I
    valid = prepare(2,[I(0,1,16)])
    ok = (2,1,0,0,valid,state0(2))
    attempts = 0
    # A valid first row followed by malformed input must cause no scalar calls.
    for i,j,x in [(0,0,1),(0,1,2),(0,2,4),(0,4,1),(0,5,1),(1,1,2),
                  (1,2,17),(1,2,9),(1,3,2),(1,4,2),(1,4,0),(3,5,0),(3,2,1)]:
        bad = valid.copy()
        bad[i,j] = x
        trial = (2,1,0,0,bad,state0(2))
        rejected(lambda:kernel._dispatch([ok,trial]),5,0)
        attempts += 1
    for idx,value in ((0,0),(1,1),(4,1),(7,1),(9,0),(10,1)):
        state = state0(2)
        state[idx] = value
        trial = (2,1,0,0,valid,state)
        rejected(lambda:kernel._dispatch([ok,trial]),4,0)
        attempts += 1
    rejected(lambda:kernel._dispatch([(2,1,0,1,valid,state0(2))]),3,0)
    rejected(lambda:kernel._dispatch([(2,1,4,2,valid,state0(2))]),3,0)
    invalid = [[(-1,[])],[(1025,[])],[(2,[I(-1,1,10)])],[(2,[I(0,2,9)])],
               [(2,[I(2,2,10)])],[(2,[I(0,1,17)])],[(2,[I(True,2,10)])],
               [(2,[I(0,1,11.0)])],[(0,[])]*(MAX_ROWS+1),[]]
    for rows in invalid:
        rejected(lambda:kernel.run(rows))
    return dict(native_preflight_rejections=attempts+2,
                host_rejections=len(invalid),preflight_native_calls=0)


def guard(kernel):
    q,s=1<<24,1<<48
    good=bad=0
    vals=(0,1,1024,1025,1049600,8395777,8396801,q-1,q)
    # Identical numerical domain as the original inference path.
    for x in vals+(s-1,s):
        for y in vals+(s-1,s):
            status,actual,count = kernel._probe(0,x,y)
            require((status,count)==(0,1) and actual==kernel._owner.gate(x,y),'gate ABI')
            good += 1
    for x in vals:
        for y in vals:
            for a in (0,1,s-x*y):
                if a+x*y>s:
                    continue
                status,actual,count = kernel._probe(1,x,y,a)
                require((status,count)==(0,1) and actual==kernel._owner.mass(x,y,1,a),'mass ABI')
                good += 1
    for args in [(0,s+1,0,0),(0,0,s+1,0),(1,q+1,0,0),(1,0,q+1,0),
                 (1,0,0,s+1),(1,(1<<64)-1,0,0)]:
        require(kernel._probe(*args)==(6,0,0),'bad argument reached callback')
        bad += 1
    # Legal scalar inputs with an inadmissible continuation are rejected after the call.
    require(kernel._probe(1,q,q,1)[::2]==(8,1),'unbounded accumulator')
    return dict(checked_numeric_inputs=good,rejected_before_abi=bad,
                rejected_output_outside_closed_domain=1)


def all_partitions(kernel):
    from loop_field import Interval as I
    cases = [
        (2,[I(0,1,11),I(0,2,10)]),
        (2,[I(0,1,10),I(1,2,10),I(0,2,11)]),
        (3,[I(1,3,13),I(0,3,16),I(0,1,16),I(0,2,10)]),
        (3,[I(1,3,16),I(1,3,16)]),
        (4,[])]
    paths=segments=0
    for n,h in cases:
        y,=kernel.run([(n,h)],collect=True)
        length=len(y.pulses)
        for code in range(1<<(length-1)):
            c=kernel.clock(n,h)
            lo=0
            for hi in range(1,length+1):
                if hi==length or (code>>(hi-1))&1:
                    block=c.push(lo,hi,collect=True)
                    require(np.array_equal(block.trace,y.trace[lo:hi]) and
                            np.array_equal(block.pulses,y.pulses[lo:hi]),'split state')
                    lo=hi
                    segments+=1
            require(c.snapshot()[0]==length and c.ids()==y.ids(),'split replay')
            paths+=1
    return dict(inputs=len(cases),partitions=paths,segments=segments)


def ambiguity(kernel):
    from loop_field import Interval as I
    n=1024
    clock = kernel.clock(n,[I(0,n,16)])
    result=clock.push(0,clock.total,collect=True)
    # After the second reverse tick every frame is the very same bit pattern.
    tail=result.trace[n+2:]
    require(len(tail)==n-1 and np.all(tail==tail[0]),'countdown ambiguity')
    h=[I(0,1,16) for _ in range(128)]
    d,=kernel.run([(1,h)],collect=True)
    duplicate=d.trace[1:1+len(h)]
    require(np.all(duplicate==duplicate[0]),'duplicate ambiguity')
    return dict(repeated_reverse_states=len(tail),observed_duplicate_states=len(duplicate),
                reverse_only_lower_bits=(n-2).bit_length(),
                bound_full_input_duplicate_histories=MAX_HITS,
                general_lower_bits=(MAX_HITS-1).bit_length(),
                counter_suffices_bits=MAX_TICKS.bit_length())


def cross_episodes(kernel):
    from hia_loop_batch.verify import source,ORIGINAL
    raw=(HERE.parent/'hia_loop/DEVELOPMENT.json').read_bytes()
    require(sha256(raw).hexdigest()==ORIGINAL,'original receipt')
    prior=json.loads(raw)
    rows=source(Path(sys.argv[1]) if len(sys.argv)>1 else Path('/tmp'),prior)
    sig={l:sha256() for l in ('en','zh')}
    totals=Counter()
    for lang,n,h in rows:
        whole,=kernel.run([(n,h)],collect=True)
        c=kernel.clock(n,h)
        mid=n+len(h)
        plan=prepare(n,h)
        cuts={0,1,mid//2,mid-1,mid,mid+1,c.total-1,c.total}
        # Include one cut inside each group of competing candidates.
        for k in range(1,mid):
            if plan[k,3] and plan[k,1]==plan[k-1,1]:
                cuts.add(k)
        order=sorted(k for k in cuts if 0<=k<=c.total)
        sig[lang].update(np.asarray([n,len(h)],dtype='<i8').tobytes())
        for begin,end in zip(order,order[1:]):
            z=c.push(begin,end,events=plan[begin:end],collect=True)
            require(np.array_equal(z.trace,whole.trace[begin:end]),'observed split')
            sig[lang].update(z.trace.astype('<i8',copy=False).tobytes())
        require(c.ids()==whole.ids(),'final selected ids')
        totals.update(episodes=1,ticks=c.total,segments=len(order)-1,words=whole.trace.size)
    require({l:v.hexdigest() for l,v in sig.items()}==prior['trace_sha256'],'prior replay')
    return totals


if __name__=='__main__':
    kernel=Batch()
    result=dict(profile=guard(kernel), bad_controls=controls(kernel), cut_replay=freeze_test(kernel),
                exhaustive=all_partitions(kernel),clock_lower_bound=ambiguity(kernel),
                real_segments=cross_episodes(kernel))
    print(json.dumps(result,sort_keys=True,indent=1))
