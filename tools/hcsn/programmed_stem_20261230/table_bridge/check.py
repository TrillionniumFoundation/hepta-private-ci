"""Independent synthetic checks. Scores or expected answers are never sent to the proposer."""
import json,base64,struct
from copy import deepcopy
from hashlib import sha256
from collections import Counter
from wire import Invalid,MODEL,NONE,NO_FILTER,build,parse,require,solve,Session
from pack import HERE,ARMS,prepare

PIN=bytes.fromhex('07f76b51c2044b7f267fbaa3d43df1625aa408d8b6b9d9668b981294fd784273')


def independent(rows):
    # The eleven questions with a unique in-profile answer. No proposal fields used.
    high=max(rows,key=lambda r:r[2])
    low=min(rows,key=lambda r:r[2])
    red=max((r for r in rows if r[1]==11),key=lambda r:r[2])
    second=[r for r in rows if r[2]==sorted(set(z[2] for z in rows))[-2]]
    require(len(second)==1)
    order=[r[0] for r in rows]
    score={r[0]:r[2] for r in rows}
    return {0:high[0],1:low[0],2:red[0],3:second[0][0],5:order[0],6:order[-1],
            7:order[order.index(102)+1],8:order[order.index(106)-1],
            9:abs(score[101]-score[106]),10:min(rows,key=lambda r:r[3])[0],11:high[1]}


def expect_invalid(f,*args):
    try:f(*args)
    except Invalid:return
    raise AssertionError('accepted invalid input')


def altered(raw,offset,v):
    body=bytearray(raw[:-32])
    struct.pack_into('<i',body,offset,v)
    return bytes(body)+sha256(body).digest()


def bad_frames(raw):
    # Recompute the trailing digest to exercise independent structural validation.
    cases=[(0,0),(8,0),(40,7),(44,5),(48,0),(52,100),(56,10),(60,-1),(64,3000),
           (68,104),(180,0),(256,8321),(184,7),(188,4),(192,1),(196,0),(200,3),
           (204,4),(208,6),(212,101),(216,102),(220,-1),(224,-1),
           (184+2*76+16,3),(184+2*76+20,14),(184+7*76+28,0),
           (184+9*76+32,101),(184+9*76+4,0),(184+14*76+32,0)]
    for offset,value in cases:expect_invalid(parse,altered(raw,offset,value))
    corrupt=(raw[:-1],raw+b'\x00',raw[:-1]+bytes([raw[-1]^1]))
    for bad in corrupt:expect_invalid(parse,bad)
    replacement=altered(raw,60,72)
    require(parse(replacement)!=parse(raw))
    expect_invalid(parse,replacement,PIN)
    return dict(invalid_structure=len(cases),framing_or_integrity=len(corrupt),
                legal_substitution_refused_only_by_fixture_pin=1)


def cross(rows,traces,tasks):
    ref=independent(rows)
    labels=[*ARMS,'unguarded_clock','clock_direct','clock_static','clock_inverted','both_inverted']
    results={}
    for pair in labels:
        def read(i):
            arms,unguarded=traces[i]
            if pair in ARMS:a=b=arms[pair][0]
            elif pair=='unguarded_clock':a=b=unguarded[0]
            elif pair=='both_inverted':a=b=arms['inverted'][0]
            else:
                left,right=pair.split('_')
                a,b=arms[left][0],arms[right][0]
            return solve(rows,a,b)
        outputs=[read(i) for i in range(len(traces))]
        matched=sum(outputs[i]==(0,x) for i,x in ref.items())
        rejected=sum(outputs[i][0]!=0 for i in ref)
        unsafe=sum(status==0 and i not in ref for i,(status,v) in enumerate(outputs))
        results[pair]=dict(correct=matched,rejected_supported=rejected,
                           wrong_supported=len(ref)-matched-rejected,
                           accepted_outside_single_answer=unsafe,
                           statuses=Counter(s for s,v in outputs))
    require(results['clock_direct']['correct']==len(ref) and
            results['clock_direct']['accepted_outside_single_answer']==0)
    require(results['both_inverted']['wrong_supported']>0)
    guard=traces[12]
    require(guard[0]['clock'][0]==NONE and guard[0]['direct'][0]==NONE and
            solve(rows,guard[1][0],guard[1][0])==(0,101))
    require(tasks[15][1]!=tasks[15][2])
    return results


def witnesses(rows):
    high=(0,0,2,*NO_FILTER,1,0,0)
    blue=(0,0,2,1,0,12,1,0,0)
    require(solve(rows,high,high)==solve(rows,blue,blue)==(0,108))
    require(solve(rows,high,blue)==(2,0))
    require(solve(rows,NONE,blue)==(1,0))
    examples=[
        ((2,0,-1,2,1,80,1,0,0),(0,108)),
        ((3,0,-1,3,2,2013,1,0,0),(0,103)),
        ((2,0,-1,2,1,100,1,0,0),(3,0)),
        ((4,1,-1,1,0,11,1,102,0),(3,0)),
        ((0,0,2,1,0,13,5,0,0),(3,0)),
        ((1,0,2,1,0,12,1,0,0),(0,105)),
        ((6,-1,2,*NO_FILTER,1,102,101),(0,0)),
        ((6,-1,3,*NO_FILTER,1,102,101),(0,2)),
        ((5,0,-1,*NO_FILTER,1,104,0),(3,0)),
        ((0,0,2,*NO_FILTER,3,0,0),(4,0))]
    for p,expected in examples:require(solve(rows,p,p)==expected)
    return len(examples)+3


def test():
    fixture=(HERE/'FIXTURE.json').read_bytes()
    data=json.loads(fixture)
    tasks,trace,identity=prepare(data)
    packet=build(data['facts'],tasks)
    require(sha256(packet).digest()==PIN)
    expected_b64=base64.b64encode(packet)+b'\n'
    require((HERE/'PAYLOAD.base64').read_bytes()==expected_b64)
    rows,items=parse(packet,PIN)
    session=Session(PIN)
    first=session.apply(packet)
    expected=json.loads((HERE/'EXPECTED.json').read_bytes())
    require(first==expected)
    staged=list(session.pending)
    expect_invalid(session.apply,packet)
    require(session.pending==staged)
    require(session.rollback()==staged[::-1] and not session.pending)
    expect_invalid(session.rollback)
    expect_invalid(session.apply,altered(packet,60,72))
    require(not session.active and not session.pending)
    require(session.apply(packet)==first and session.rollback()==staged[::-1])
    require(not session.active and not session.pending)
    altered_ids=deepcopy(data)
    altered_ids['queries']=[[4400+i,q] for i,(old,q) in enumerate(reversed(data['queries']))]
    swapped,_,_=prepare(altered_ids)
    require([x[1:] for x in swapped]==[x[1:] for x in reversed(tasks)])
    changed=deepcopy(data)
    changed['facts'][1][2],changed['facts'][5][2]=changed['facts'][5][2],changed['facts'][1][2]
    revised,_,_=prepare(changed)
    require(revised==tasks)
    alternatives=independent(changed['facts'])
    for i,num in alternatives.items():require(solve(changed['facts'],*revised[i][1:])==(0,num))
    require(alternatives[0]!=first[0][-1])
    return dict(schema='HTRBR001',model=MODEL.hex(),size=len(packet),sha256=PIN.hex(),
            content_digest=packet[-32:].hex(),fixture=sha256(fixture).hexdigest(),identity=identity,
            statuses=Counter(s for _,s,_ in first),staged=len(staged),remaining=0,
            duplicate_refused=True,rollback_replay_equal=True,query_rekey_and_reverse=16,
            fact_swap_checked=len(alternatives),integer_witnesses=witnesses(rows),
            guard_rejected_lost_group=1,controls=cross(rows,trace,tasks),negative=bad_frames(packet),
            authority='DENY_ALL',external_actions=0)


if __name__=='__main__':
    print(json.dumps(test(),sort_keys=True,indent=1))
