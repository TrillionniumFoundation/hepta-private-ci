"""Independent numeric interpreter and tests for full and split HIA listings."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import numpy as np
from make_hia import HERE, ROLES, SHIFT, canon, check, regenerate, source_files, verify
from reader import Reader, descriptors, seal
from session import Producer
from split import PARTS, contract, produce
from audit import generated, hash_array
from single import Decode

TOP = (1 << 32)-1


def core(program, words):
    fun, = program["functions"]
    block, = fun["blocks"]
    check(program["schema"]=="hepta.hia.program.v8" and fun["params"]==block["params"] and
          fun["returns"]==["u32"] and fun["entry"]==block["id"] and fun["effects"]==["trap"], "function")
    env = {item["name"]:np.asarray(x, dtype=np.int64) for item,x in zip(fun["params"],words.T)}
    check(len(env)==words.shape[1] and words.min()>=0 and words.max()<=TOP, "arguments")
    for item in block["ops"]:
        op = item["op"]
        out, = item["out"]
        x = [env[k] for k in item["args"]]
        if op=="const":
            value = item["attrs"]["value"]
        elif op=="bit.and":
            value = x[0] & x[1]
        elif op=="int.shr.checked":
            check(0 <= x[1] < 32, "shift")
            value = x[0] >> x[1]
        elif op=="int.mul.checked" or op=="int.mul.wrap":
            # One unsigned literal factor in these kernels. No product needs wrapping.
            check(type(x[1]) is int and x[1]<=4096, "multiplier")
            value = x[0]*x[1]
        elif op=="int.add.checked":
            value = x[0]+x[1]
        elif op=="int.sub.checked":
            value = x[0]-x[1]
        elif op=="compare.eq":
            value = x[0]==x[1]
        elif op=="compare.le":
            value = x[0]<=x[1]
        elif op=="compare.lt":
            value = x[0]<x[1]
        elif op=="bool.and":
            value = np.logical_and(*x)
        elif op=="select":
            value = np.where(*x)
        else:
            raise ValueError(op)
        check(out["name"] not in env, "assignment")
        if out["type"]=="bool":
            check(np.asarray(value).dtype==np.bool_, "predicate")
        else:
            check(0<=np.min(value) and np.max(value)<=TOP, "integer range")
        env[out["name"]] = value
    check(block["term"]["op"]=="ret","terminator")
    key, = block["term"]["values"]
    return env[key]


def verify_loads():
    part_data = produce()
    programs = {"":{m:json.loads((HERE/(m+".json")).read_bytes()) for m in ("base","shared","workload")}}
    programs.update({s:{m:json.loads(part_data[s+m]) for m in ("base","shared","workload")} for s in PARTS})
    checks = {}
    for s, bundle in programs.items():
        cases = bundle["workload"]["cases"]
        w = np.array([r["arguments"] for r in cases],dtype=np.int64)
        expected = np.array([r["expected"]["values"][0] for r in cases])
        report = {}
        for mode in ("base","shared"):
            out = core(bundle[mode],w)
            check(np.array_equal(expected,out), "workload "+s+mode)
            report[mode] = len(bundle[mode]["functions"][0]["blocks"][0]["ops"])
        report.update(n=len(cases),refusals=int(np.sum(expected==0)),
                      output_digest=sha256(canon(expected.tolist())).hexdigest())
        checks[s or "whole"] = report
    return programs,checks,{n:sha256(t.encode()).hexdigest() for n,t in part_data.items()}


def part_words(part, values):
    k, tag, indices, limbs, _ = contract(part)
    flags=values[:,indices] @ (1 << np.arange(len(indices),dtype=np.int64))
    cols = [np.full(len(values),k),np.full(len(values),tag),flags]
    cols.extend(np.zeros(len(values),dtype=np.int64) if j is None else values[:,j] for j in limbs)
    return np.stack(cols,axis=1)


def refusal(reader,producer):
    tally=Counter()
    def reject(name, fn):
        try:
            fn()
        except ValueError:
            tally[name]+=1
        else:
            raise AssertionError(name)
    for d in descriptors():
        k, r, v = d["index"], d["role"], d["limits"]
        valid=seal(r,d,[v])
        fast=producer.bind(r,d)
        reject("producer_bad_descriptor",lambda:producer.bind(r,dict(d,tag=d["tag"]^1)))
        for bad in (None,[],{},[None],[v[:-1]],[v+[0]]):
            reject("producer_shape",lambda:fast(bad))
        reject("producer_long",lambda:fast([[1<<100]+v[1:]]))
        for other in descriptors():
            if other["index"]==k:
                continue
            reject("wrong_descriptor",lambda:seal(r,other,[v]))
            reject("wrong_consumer",lambda:reader.read(other["role"],valid))
            reject("misrouted_word",lambda:reader.read(r,valid[:32]+bytes([other["index"]])+valid[33:]))
        for name in ("names","units","weights","limits","normalization_divisors"):
            tmp=d[name].copy()
            tmp[0]=tmp[0]+("?" if isinstance(tmp[0],str) else 1)
            reject(name,lambda:seal(r,dict(d,**{name:tmp}),[v]))
        reject("permutation",lambda:seal(r,dict(d,names=d["names"][::-1]),[v]))
        reject("empty",lambda:seal(r,d,[]))
        for j,cap in enumerate(v):
            for bad in (False,True,float(cap),None,-1,cap+1):
                trial=v.copy()
                trial[j]=bad
                reject("typed_and_bounded",lambda:seal(r,d,[v,trial]))
                reject("producer_typed",lambda:fast([v,trial]))
        for j in range(40):
            corrupted=bytearray(valid)
            corrupted[j]^=1
            reject("binding_bytes",lambda:reader.read(r,bytes(corrupted)))
        for bad in (valid[:-1],valid+b"\0",valid[:32],valid+b"\xff"*16):
            reject("malformed_or_partial",lambda:reader.read(r,bad))
    return dict(tally)


def check_all(src):
    digests = regenerate(src)
    rows, fields, _ = verify(source_files(src))
    specs = descriptors()
    programs, loads, part_digests = verify_loads()
    reader, decoder = Reader(), Decode()
    producer=Producer()
    failures = refusal(reader,producer)
    independent = json.loads((HERE.parent/"action_certificate"/"RESULTS.json").read_bytes())
    point_tests, count, valid, details = 0,0,0,{}
    for role,old,fresh,_,_ in generated(rows):
        k=ROLES.index(role)
        d=specs[k]
        for a,m in zip(d["weights"],d["limits"]):
            for f in range(m+1):
                check(reader.hia(0,abs(a)<<12,f<<12)==abs(a)*f,"scalar contribution")
                point_tests+=1
        info={}
        for name,values in (("old",old),("new",fresh)):
            panel=independent["panels"][role]
            check(hash_array(values)==panel[name+"_inputs_sha256"],"panel digest")
            n=len(values)
            expected=values @ rows[role]
            raw=values.tolist()
            frame=seal(role,d,raw)
            check(frame==producer.bind(role,d)(raw),"producer bytes")
            words=np.frombuffer(frame[32:],dtype="<u4").reshape(n,4)
            direct,nc=reader.read(role,frame,"direct")
            hia,calls=reader.read(role,frame,"hia")
            check(nc==0 and calls==n*sum(x!=0 for x in d["weights"]),"native calls")
            check(np.array_equal(direct,expected) and np.array_equal(hia,expected),"C readout")
            for field in fields.values():
                check(np.array_equal(decoder.predict(field,role,raw),expected),"certificate readout")
            for mode in ("base","shared"):
                full=core(programs[""][mode],words)
                check(np.array_equal(full,expected+SHIFT),"whole program")
                partial=np.zeros(n,dtype=np.int64)
                for part in (PARTS[k] if k<6 else "xy"):
                    z=core(programs[part][mode],part_words(part,values))
                    check((z>0).all(),"partial missing")
                    partial+=z-SHIFT
                check(np.array_equal(expected,partial),"split program")
            info[name]=dict(n=n,hia_calls=calls,digest=hash_array(direct))
            valid+=n
            count+=calls
        details[role]=info
    example=[1,1,0,1,0,0,1,0,1,0,0,0,1,1,0,15,0,0]
    collision={}
    for k in (0,1):
        name=ROLES[k]
        collision[name]=int(reader.read(name,seal(name,specs[k],[example]))[0][0])
    check(collision=={"point":35,"traverse":425},"mislabelled both ends")
    return dict(files=digests,split_files=part_digests,workloads=loads,rejected=failures,
                same_values_consistently_mislabelled=collision,scalar_contributions=point_tests,
                valid_events=valid,native_lerp_calls_excluding_scalar_tests=count,roles=details)


if __name__=="__main__":
    args=argparse.ArgumentParser()
    args.add_argument("source")
    print(json.dumps(check_all(args.parse_args().source),indent=2))
