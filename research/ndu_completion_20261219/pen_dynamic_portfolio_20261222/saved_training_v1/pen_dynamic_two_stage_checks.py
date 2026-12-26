"""Eight fixed protocol/numerical checks; no fitting, generator, Owner or file I/O.
All affine parameters below are SYNTHETIC fixtures, never deployment weights.
Not executed during source preparation.
"""
import struct
import numpy as np
import pen_dynamic_two_stage as d

def _stage(stage,weights=None):
    means=np.zeros(224,dtype="<f8");scales=np.ones(224,dtype="<f8")
    if weights is None:
        weights=np.zeros((6,225),dtype="<f8")
        weights[0,224]=0.5;weights[3,224]=0.5
    return d._header(b"PNPDS001")+struct.pack("<Q",stage)+d._payload(means,scales,weights)

def _reject(call,word):
    try:
        call()
    except ValueError as error:
        assert word in str(error)
        return
    raise AssertionError("expected rejection: "+word)

def run_checks():
    passed=[]
    # c01: every two-stage word has an adjacent legal path and exactly 12 points.
    assert [d.route(a,b) for a,b in ((0,0),(0,1),(1,0),(1,1))]==[0,1,1,2]
    for a,b in ((0,0),(0,1),(1,0),(1,1)):
        steps,stage=d.macro(44,a);steps2,end=d.macro(stage,b)
        assert len(steps)+len(steps2)==4
        assert end==int("".join(map(str,d.MENU[d.route(a,b)])))
        counts=[4,4]
        for _,side in steps+steps2:counts[side]+=1
        assert tuple(counts)==d.MENU[d.route(a,b)] and sum(counts)==12
    passed.append("c01_four_adjacent_routes")
    # c02: no early Emit, unreachable 64->48, terminal continuation or third side API.
    assert {d.macro(64,a)[1] for a in (0,1)}=={84,66}
    assert {d.macro(46,a)[1] for a in (0,1)}=={66,48}
    _reject(lambda:d.macro(66,0),"adjacent_dynamic_stage")
    _reject(lambda:d.macro(44,2),"adjacent_dynamic_stage")
    _reject(lambda:d.route(True,0),"two_binary")
    passed.append("c02_illegal_stage_rejected")
    # c03: raw coordinates precede all words; exact widening retains negative zero.
    work=d.fresh_work();words=[0]*192;words[0]=0x80000000;words[191]=0x3f800000
    x=d.feature(list(range(32)),words,work)
    assert x[:32]==[float(i) for i in range(32)] and len(x)==224
    assert struct.pack("<d",x[32]).hex()=="0000000000000080" and x[-1]==1.0
    assert work["raw_u8_to_F64"]==32 and work["state_F32_to_F64"]==192
    _reject(lambda:d.feature([101]+[0]*31,[0]*192,d.fresh_work()),"observed_32")
    _reject(lambda:d.feature([0]*32,[0x7f800000]+[0]*191,d.fresh_work()),"observed_192")
    passed.append("c03_feature_identity_and_nonfinite")
    # c04: strict gain only, both risk tests, and right tie are predeclared.
    cases=[([0.2,0.1,0.1,0.3,0.1,0.1],0),
           ([0.2,0.2,0.1,0.3,0.1,0.1],1),
           ([0.3,0.1,0.1,0.3,0.1,0.1],1),
           ([-2.0,-1.0,-1.0,2.0,2.0,2.0],0)]
    for scores,expected in cases:
        work=d.fresh_work();side,clip=d.choose(scores,work)
        assert side==expected and len(clip)==6 and work["clip_slots"]==12
        assert work["risk_comparisons"]==2 and work["moment_comparisons"]==1
    passed.append("c04_selector_risks_tie_and_clip")
    # c05: strict wire stage, digest, finite and scale checks.
    raw=_stage(64);d.Stage(raw,64)
    _reject(lambda:d.Stage(raw,46),"stage_wire_identity")
    broken=bytearray(raw);broken[40]^=1
    _reject(lambda:d.Stage(bytes(broken),64),"stage_wire_identity")
    broken=bytearray(raw);broken[168:176]=struct.pack("<d",float("inf"))
    _reject(lambda:d.Stage(bytes(broken),64),"stage_parameters")
    broken=bytearray(raw);broken[168+224*8:168+225*8]=struct.pack("<d",0.0)
    _reject(lambda:d.Stage(bytes(broken),64),"stage_parameters")
    _reject(lambda:d.Stage(b"PNPSR001"+raw[8:],64),"stage_wire_identity")
    passed.append("c05_wire_and_parameter_rejections")
    # c06: the reached suffix consumes updated state, not only the root choice.
    w=np.zeros((6,225),dtype="<f8");w[0,224]=w[3,224]=0.5;w[0,32]=1.0
    stage=d.Stage(_stage(64,w),64)
    x=[0.0]*224;x[32]=-0.25
    first=stage.predict(x,d.fresh_work())
    x[32]=0.25;second=stage.predict(x,d.fresh_work())
    assert first["side"]==0 and second["side"]==1
    assert d.route(0,first["side"])==0 and d.route(0,second["side"])==1
    passed.append("c06_updated_suffix_changes_route")
    # c07: root targets index the frozen suffix selections, not a fresh min/oracle.
    terminal=np.empty((256,3,3),dtype="<f8")
    for i in range(256):
        for a in range(3):terminal[i,a]=[float(a+1),float(i),float(a)]
    left=[i%2 for i in range(256)];right=[(i+1)%2 for i in range(256)]
    target=d.root_targets(terminal,left,right)
    assert target.shape==(256,6)
    for i in range(256):
        assert target[i,:3].tolist()==terminal[i,left[i]].tolist()
        assert target[i,3:].tolist()==terminal[i,1+right[i]].tolist()
    _reject(lambda:d.root_targets(terminal,[2]*256,right),"suffix_choice_vectors")
    passed.append("c07_frozen_suffix_target_join")
    # c08: full bundle blocks agree; failing row preserves its raw word and charge.
    stages={s:_stage(s) for s in d.STAGES}
    bundle=d._header(b"PNPDY001")+b"".join(stages[s][168:] for s in d.STAGES)
    loaded=d.Dynamic(bundle)
    assert len(bundle)==43312 and all(loaded.stages[s].raw==stages[s] for s in d.STAGES)
    w=np.zeros((6,225),dtype="<f8");w[0,0]=float.fromhex("0x1.fffffffffffffp+1023")
    overflow=d.Stage(_stage(44,w),44);work=d.fresh_work();x=[0.0]*224;x[0]=2.0
    _reject(lambda:overflow.predict(x,work),"finite_dynamic_affine_row")
    assert work["predictions"]==1 and work["prediction_returns"]==0
    assert work["multiplies"]==work["additions"]==224
    assert work["prediction_prefix"]["raw_words"]==["000000000000f07f"]
    assert work["prediction_prefix"]["complete"] is False
    passed.append("c08_bundle_join_and_failed_prefix")
    assert len(passed)==8
    return {"schema":"hepta.pen-dynamic-two-stage.checks.v1","passed":passed,
            "case_count":8,"new_model_calls":0,"fit_calls":0,"Owner_calls":0,
            "trained_artifacts":False}
