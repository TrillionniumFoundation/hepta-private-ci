"""Single-threaded physical-archive replay. Answers and score files are withheld until comparison."""
import os
for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[name]="1"
import sys
import ctypes as C
import json
from pathlib import Path
import tempfile
import numpy as np
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from archive import ROOT,TIER,MATH,SIZES,sources,archive,bank,pack,digest
from engine import Machine,KINDS,wire,FRAME,WIDTH,SHAPE,DEN
import roles


def queries(reader,input_bytes):
    # Insert the v9 scalar interpolator in the already frozen lexical role constructor.
    # The substitution only covers this single-threaded initialization.
    original=roles._native_lerp
    try:
        roles._native_lerp=lambda:reader.machine.clock
        classifier=roles.Roles()
    finally:
        roles._native_lerp=original
    pairs=[];instructions=[];addresses=set();outcomes=Counter()
    counts=Counter();seen=0
    for body,question in json.loads(input_bytes):
        cue=classifier.choose(body,question,False,True)
        if not cue.pair:
            pairs.append(([],None));outcomes['unbound']+=1
            continue
        args=(cue.row,cue.col,*cue.pair)
        instructions.append(args)
        addresses.add(args[:2])
        command,answer,reason=reader.forward(*args)
        for i,k in enumerate(("add","sub","mul")):
            counts[k]+=int.from_bytes(bytes(reader.dst[100+8*i:108+8*i]),'little')
        seen |= int.from_bytes(bytes(reader.dst[124:]),'little')
        if not command:outcomes['stop']+=1
        elif reason:outcomes[('unused','fraction','zero')[reason]]+=1
        else:outcomes[command[0]]+=1
        pairs.append((command,answer))
    return pairs,instructions,dict(
        n=len(pairs),addresses=len(addresses),role_calls=len(instructions),
        time_calls=classifier.calls,clock=classifier.clock,commands=sum(bool(a) for a,b in pairs),
        digit_calls=dict(counts),distinct_digits=seen.bit_count(),
        answers=sum(b is not None for a,b in pairs),pairs=digest(pack(pairs)),outcomes=dict(outcomes))


def matrix_check(reader,params):
    hi,lo=params
    B=np.full((11,11),lo,dtype=np.int64)
    np.fill_diagonal(B,hi)
    G=np.where(bank.HAM==0,128,bank.HAM==1).astype(np.int64)
    W=np.frombuffer(reader.payload,dtype='<u4').reshape(SHAPE).astype(np.int64)-2**31
    measured=reader.project()
    assert np.array_equal(B@W@G.T,measured)
    return (measured/DEN).transpose(1,2,0)


def dense_compare(z,base,tag):
    receipt=json.loads((TIER/f'READ_{tag}.json').read_text())
    raw=(base/f'S{tag}.f32').read_bytes()
    assert digest(raw)==receipt['scores'] and receipt['live']['pass'] and receipt['cut_exact']
    dense=np.frombuffer(raw,dtype='<f4').reshape(11,128,23)
    mask=np.zeros_like(z,dtype=bool)
    mask[:,:,:5]=True
    mask[:10,:20,5:15]=True
    mask[:10,:100,15:]=True
    # Unused cells include all row-10 digit scores. No digit request can address this row.
    activity=np.abs(z)>=.9
    decision=np.where(activity,np.sign(z),0)
    old=np.where(np.abs(dense)>=.9,np.sign(dense),0)
    assert np.array_equal(decision[mask],old[mask])
    assert np.all((decision[:,:,:5]>0).sum(axis=2)==1)
    changes=np.count_nonzero(decision!=old)
    assert changes==0
    return dict(reference=receipt['scores'],n=int(z.size),semantics=7040,active_digit_bits=10000,
          minimum_role=float(np.abs(z[:,:,:5]).min()),minimum_digit=float(np.abs(z[:,:,5:][mask[:,:,5:]]).min()),
          discarded_maximum=float(np.abs(z[~mask]).max()),decision_changes=int(changes),
          upper_observed_delta=float(np.abs(z-dense).max()),physical_integer_mismatches=0)


def synthetic(reader):
    slots=[(0,0),(0,6),(2,4),(4,0),(9,0)]
    summaries={k:dict(tested=0,answered=0,no_answer=0,error=0) for k in KINDS}
    def one(i,j):
        x,y=str(i),str(j)
        high,low=max(i,j),min(i,j)
        goals=[None,i+j,high-low,i*j,(high//low if low and high%low==0 else None)]
        for (r,q),name,value in zip(slots,KINDS,goals):
            command,reply,reason=reader.forward(r,q,x,y)
            correct_cmd=[] if name=="stop" else [name,x,y]
            ref=str(value) if value is not None else None
            expected_reason=(2 if low==0 else 1) if name=="div" and ref is None else 0
            stats=summaries[name]
            stats["tested"]+=1
            stats["answered"]+=int(reply is not None)
            stats["no_answer"]+=int(reply is None)
            stats["error"]+=int(command!=correct_cmd or reply!=ref or reason!=expected_reason)
    for x in range(100):
        for y in range(100):one(x,y)
    for x,y in [(10**31-1,1),(1,10**31-1),(10**30,10),(10**30,3),
                (10**31-1,10**31-1),(10**31-1,10**30),(0,10**30)]:
        one(x,y)
    assert all(z["error"]==0 for z in summaries.values()),summaries
    return summaries


def controls(machine,stored,reader,instructions):
    normal=stored.copy()
    results={}
    for name in ('no_roles','no_digits','swap_add_mul'):
        variant=normal.copy()
        if name=='no_roles':variant[:5]=0
        elif name=='no_digits':variant[5:]=0
        else:variant[[1,3]]=variant[[3,1]]
        other=machine.build(variant)
        stats=Counter()
        for args in instructions:
            base=reader.forward(*args)
            try:alt=other.forward(*args)
            except ValueError:
                stats['native_refusal']+=1
                continue
            stats['command_change']+=int(base[0]!=alt[0])
            stats['answer_change']+=int(base[1]!=alt[1])
            stats['unchanged']+=int(base==alt)
        results[name]=dict(stats)
    assert results['no_roles']['native_refusal']==len(instructions)
    assert results['no_digits']['native_refusal']>0
    assert results['swap_add_mul']['command_change']>0
    invalid=0
    info=wire(0,6,"12","5")
    for i,v in [(0,0),(8,11),(9,0),(9,32),(10,32),(11,128),(12,10),(15,1),(44,10),(45,1)]:
        msg=bytearray(info)
        msg[i]=v
        C.memmove(reader.src,bytes(msg),76)
        rc=machine.lib.story(reader.src,FRAME,reader.dst,WIDTH)
        assert rc==1
        invalid+=1
    results['invalid_wire']=invalid
    assert reader.forward(0,6,"12","5")[1]=="17"
    return results


def run(repo,base,deps,inputs,sealed):
    assert sys.byteorder=="little"
    assert digest((MATH/"roles.py").read_bytes())=="20e5e1d8f3d71dc88698eb1268dba920c5c02011a68a9ea3ebe699f7af8920ff"
    texts=inputs.read_bytes()
    assert digest(texts)==json.loads((MATH/"INPUTS.json").read_bytes())['panels']['hold']['sha']
    report={};pending={}
    with tempfile.TemporaryDirectory(dir=ROOT) as t:
        tmp=Path(t)
        prog,store=sources(repo,tmp)
        for tag,size in SIZES.items():
            data_dir=tmp/tag
            data_dir.mkdir()
            info,physical=archive(prog,store,base,tag)
            machine=Machine(deps,data_dir,info["Q22"])
            reader=machine.build(physical)
            pairs,commands,summary=queries(reader,texts)
            scores=matrix_check(reader,info["Q22"])
            tests=synthetic(reader)
            negative=controls(machine,physical,reader,commands)
            pending[tag]=(pairs,scores)
            report[size]=dict(archive=info,program=machine.meta,quantized=digest(reader.payload),
                              task=summary,controls=negative,synthetic=tests)
    # No prior predictions, answers or dense score files are read during generation.
    saved=sealed.read_bytes()
    held=json.loads((MATH/"HELD.json").read_bytes())
    assert digest(saved)==held['sealed']
    reference=[(event['guard']['command'],event['guard']['answer']) for event in json.loads(saved)['events']]
    for tag,(pairs,scores) in pending.items():
        r=report[SIZES[tag]]
        assert len(reference)==len(pairs)==745 and r["task"]["clock"]==held['clock']
        r["dense"]=dense_compare(scores,base,tag)
        audit=json.loads((TIER/f'TASK_{tag}.json').read_text())
        assert r["task"]["digit_calls"]==audit["digits"]["counts"]
        assert r["task"]["distinct_digits"]==audit["digits"]["unique"]
        r["differences"]={k:sum(a[i]!=b[i] for a,b in zip(pairs,reference,strict=True))
                             for i,k in enumerate(("command","answer"))}
        assert pairs==reference,r["differences"]
    return dict(input=digest(texts),sealed=digest(saved),tiers=report)


if __name__=='__main__':
    if not __debug__:raise RuntimeError("checks required")
    print(json.dumps(run(*(Path(v).resolve() for v in sys.argv[1:])),indent=2,sort_keys=True))
