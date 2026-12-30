"""Replay existing HIA logical edits into physical binary32 heads without a Python coefficient write."""
from runtime import Native,Store,Bank,BASE,OLD,WORDS16,digest
from proof import physical
from native import Kernel
import base64,zlib,json,sys
def raw(b):
    data=zlib.decompress(base64.b64decode(b['zlib_f32'],validate=True))
    assert digest(data)==b['sha256'] and len(data)==8192
    return data
def records():
    return json.loads((OLD/'RECORD.json').read_bytes())
def payload(raw):
    return dict(sha256=digest(raw),zlib_f32=base64.b64encode(zlib.compress(raw,9)).decode())
def chain(physical_editor,logical_editor):
    k=physical_editor
    source=records()
    initial=raw(source['initial'])
    state=Store(k,initial,initial)
    issued=[]
    results={}
    def commit(lane,key):
        before=state.snapshot(lane)
        parent=k.read(before)
        frozen=source['reports'][key]
        assert list(parent)==frozen['restore']
        # Input from HIA choose and rewrite. The target floating snapshot is only opened for comparison below.
        native=logical_editor.rewrite(parent,parent,frozen['meta']['tokens'],frozen['meta']['fee'])
        masks=tuple(x^y for x,y in zip(parent,native['weights']))
        other=state.snapshot(1-lane)
        output=state.edit(lane,before,masks,native['fee'])
        live=state.snapshot(lane)
        assert k.read(live)==tuple(native['weights'])==output.words
        assert output.current==live and output.previous==before and state.snapshot(1-lane)==other
        assert output.price==native['fee'] and output.columns==native['changed']
        assert live.raw==raw(frozen['bank'])
        margin=physical(live,output.words,True)
        results[key]=dict(serial=live.serial,price=output.price,changed=output.columns,
            raw_bits_changed=sum((a^b).bit_count() for a,b in zip(before.raw,live.raw)),
            min_abs=round(margin,6),lane=lane,sha256=digest(live.raw))
        return output
    direct=commit(0,'direct')
    assert state.undo(0,direct.current,direct).current.raw==initial
    for i in range(1,6):
        issued.append(commit(0,'s%d'%i))
        if i==2:dual=commit(1,'dual')
    left,right=state.snapshot(0),state.snapshot(1)
    assert left.raw==direct.current.raw
    assert left.serial!=direct.current.serial
    heads=dict(legacy=payload(left.raw),threshold=payload(right.raw))
    # Test immutable in-flight views, then reverse independently in each context.
    for i in reversed(range(5)):
        cur=state.snapshot(0)
        undo=state.undo(0,cur,issued[i])
        assert undo.current.raw==issued[i].previous.raw and undo.current.serial==cur.serial+1
        if i==3:assert state.undo(1,state.snapshot(1),dual).current.raw==initial
    assert state.snapshot(0)==Bank(0,12,initial) and state.snapshot(1)==Bank(1,2,initial)
    assert k.read(left)==direct.words and k.read(right)==dual.words
    return dict(events=results,final_after_revert=[12,2],left_equals_direct=True,heads=heads),left,right
def context(k,left,right):
    # A trusted external bit identifies the service contract. No caller supplies class or error location.
    sys.path.insert(0,str(OLD))
    from verify import retained
    from audit import one,literal
    old=records()['initial']
    seed=Bank(0,0,raw(old))
    words=[k.read(v) for v in (seed,left,right)]
    rows=[one(w) for w in words]
    def summary(before,after):
        n=0
        gain=loss=slower=saved=0
        for (y,m),(z,s) in zip(before,after,strict=True):
            n+=1
            if y!=None and z!=None:assert y==z
            gain+=int(y==None and z!=None)
            loss+=int(y!=None and z==None)
            slower+=int(s>m)
            saved+=m-s
        return dict(n=n,certified=sum(z!=None for z,s in after),calls=sum(s for z,s in after),
                    gain=gain,loss=loss,slower=slower,saved=saved)
    parent,legacy,feature=rows
    routed=legacy[:112]+feature[112:]
    wrong=feature[:112]+legacy[112:]
    # Legacy position requests retain S5, threshold requests retain the original parent's service.
    contract=legacy[:112]+parent[112:]
    good=summary(contract,routed)
    bad=summary(contract,wrong)
    assert good['loss']==good['slower']==0
    original_summary=summary(parent,routed)
    both=summary(legacy+parent,legacy+feature)
    assert both['loss']==both['slower']==0
    witness=[literal(w,4,0,0)[0] for w in words]
    assert witness==[4,None,4]
    guard={x:retained(x=='relaxed') for x in ('hard','relaxed')}
    assert guard['hard']['maximum']==guard['relaxed']['maximum']==44
    # The independent upper bound excludes all single-tree policies with just one active context.
    return dict(no_context_upper=guard,all_slot_and_special=sum(y!=None for y,n in routed[:112])+1,
        witness=witness,correct_lane=good,compared_to_seed=original_summary,flipped_lane=bad,
        both_contracts_all_worlds=both,always_legacy=summary(contract,legacy),
        always_new=summary(contract,feature),unknown_lane_policy='reject')
