"""New R1 comparison protocol; original R0 qualification is never replayed."""
import hashlib
import json
import sys
import traceback
import types

def bootstrap(root,plan):
    name="qualification_tools_r1.py"
    body=(root/name).read_bytes()
    expected=next(i for i in plan["inputs"] if i["path"]==name)
    if len(body)!=expected["bytes"] or hashlib.sha256(body).hexdigest()!=expected["sha256"]:
        raise ValueError("frozen tools source")
    module=types.ModuleType("_a053_index_tools")
    module.__file__=str(root/name)
    sys.modules[module.__name__]=module
    exec(compile(body,module.__file__,"exec"),module.__dict__)
    return module

def setup(h,u,publisher):
    fixtures=[]
    for m in (16,1024,16384):
        raw,declared=u.author_fixture(m)
        h.counts["publisher_attempts"]+=1
        manifest,blocks=publisher.build_npz_chunks(raw,expected_npz_sha256=u.sha(raw),max_chunk_bytes=8)
        h.counts["publisher_returns"]+=1
        checked=h.oracle.verify_bundle(raw,m,manifest,blocks)
        h.check("independent author data "+str(m),checked["arrays"]==3)
        folder=h.out/("fixture-"+str(m))
        u.save(folder/"AUTHOR_INPUT.npz",raw)
        u.save(folder/"manifest.json",manifest)
        u.save(folder/"BUNDLE_VERIFICATION.json",u.encode(checked))
        fixtures.append(dict(m=m,raw=raw,manifest=manifest,blocks=blocks))
        h.event("fixture_ready",m=m,original_bytes=len(raw),original_sha256=u.sha(raw),
                manifest_bytes=len(manifest),manifest_sha256=u.sha(manifest),
                note="Block bodies are exactly reconstructible from this retained NPZ and verified manifest.")
    return fixtures

def functional(h,u,fixtures):
    for fixture in fixtures:
        m=fixture["m"]
        metadata_count=h.oracle.layout("metadata",m)[1]
        queries=[("weights64",0,1),("weights64",7,3),("weights64",m-5,3),
                 ("weights64",m-1,1),("weights64",m,0),("weights32",1,3),
                 ("weights32",2*m-3,3),("metadata",0,metadata_count),("weights64",0,m)]
        outcomes={}
        for kind in ("R0","R1"):
            pack=h.make(kind,"functional-"+str(m)+"-"+kind,fixture)
            initial=h.stats(pack)
            h.check("constructor zero fetch",initial["provider_calls"]==0)
            values=[h.read(pack,*query) for query in queries]
            failures=[]
            if m==16:
                for start,count in ((True,1),(0,True),(-1,1),(m,1),(m+1,0)):
                    failures.append(h.reject(pack,"weights64",start,count,h.modules["format"].TypedChunkError))
            after=h.stats(pack)
            h.check("empty and other valid requests counted",after["accepted_requests"]==9 and
                    after["successful_requests"]==9 and after["failed_requests"]==0)
            outcomes[kind]=dict(initial=initial,values=values,failures=failures,after=after,
                                provider=list(pack["provider_events"]))
            h.close(pack)
            del pack
        h.check("functional R0/R1 full public equality "+str(m),outcomes["R0"]==outcomes["R1"])
        u.save(h.out/("FUNCTIONAL_"+str(m)+".json"),u.encode(outcomes))

def metadata_counts(h,u,fixtures):
    records=[]
    for fixture in fixtures:
        m=fixture["m"]
        queries=[("head",0,1,2),("middle",m//2,3,4),("tail",m-1,1,1),("empty",m,0,0)]
        paired={}
        for kind in ("R0","R1"):
            pack=h.make(kind,"trace-"+str(m)+"-"+kind,fixture,cache_bytes=0)
            values=[]
            for label,start,count,r1_visits in queries:
                answer,observed=h.read(pack,"weights64",start,count,trace=True)
                expected=m if kind=="R0" else r1_visits
                h.check(kind+" actual entry visits "+label,observed["entry_visits"]==expected,
                        m=m,query=label,observed=observed)
                h.check(kind+" bisect invocation "+label,
                        observed["bisect_calls"]==(1 if kind=="R1" and count else 0))
                records.append(dict(kind=kind,m=m,query=label,**observed))
                values.append(answer)
            state=h.stats(pack)
            h.check("empty trace accepted successfully",state["accepted_requests"]==4 and
                    state["successful_requests"]==4 and state["failed_requests"]==0 and
                    state["cached_bytes"]==0)
            paired[kind]=dict(values=values,statistics=state,provider=list(pack["provider_events"]))
            h.close(pack)
            del pack
        h.check("traced R0/R1 data/cost equality "+str(m),paired["R0"]==paired["R1"])
    u.save(h.out/"ACTUAL_METADATA_ENTRY_COUNTS.json",u.encode(records))
def failure_prefixes(h,u,fixture):
    manifest=json.loads(fixture["manifest"])
    array=next(a for a in manifest["arrays"] if a["name"]=="weights64")
    start=fixture["m"]-5
    selected=array["chunks"][start:start+3]
    records={}
    for missing_index in (0,1):
        paired={}
        for kind in ("R0","R1"):
            available=dict(fixture["blocks"])
            del available[selected[missing_index]["sha256"]]
            pack=h.make(kind,"failure-"+str(missing_index)+"-"+kind,fixture,available)
            error=h.reject(pack,"weights64",start,3,FileNotFoundError)
            failed=h.stats(pack)
            prefix=[dict(e) for e in pack["provider_events"]]
            h.check("first failure provider prefix",len(prefix)==missing_index+1 and
                    [e["sha256"] for e in prefix]==[e["sha256"] for e in selected[:missing_index+1]])
            h.check("failed accepted request retains only prior valid block",
                    failed["accepted_requests"]==1 and failed["failed_requests"]==1 and
                    failed["successful_requests"]==0 and failed["cached_bytes"]==8*missing_index and
                    failed["newly_verified_bytes"]==8*missing_index)
            row=dict(error=error,failed=failed,provider_prefix=prefix)
            if missing_index==1:
                available.update(fixture["blocks"])
                row["fixed_repair_return"]=h.read(pack,"weights64",start,3)
                row["after_fixed_repair"]=h.stats(pack)
                row["all_provider_events"]=[dict(e) for e in pack["provider_events"]]
                state=row["after_fixed_repair"]
                h.check("repair cache prefix and costs",state["provider_calls"]==4 and
                        state["cached_bytes"]==24 and state["newly_verified_bytes"]==24 and
                        state["cache_hit_bytes"]==8 and state["failed_requests"]==1 and
                        state["successful_requests"]==1)
            paired[kind]=row
            h.close(pack)
            del pack
        h.check("R0/R1 exact first-failure state "+str(missing_index),paired["R0"]==paired["R1"])
        records[str(missing_index)]=paired
    u.save(h.out/"FIRST_FAILURE_AND_CACHE_PREFIX.json",u.encode(records))

def lru(h,u,fixture):
    paired={}
    for kind in ("R0","R1"):
        pack=h.make(kind,"lru-"+kind,fixture,cache_bytes=8)
        answers=[h.read(pack,"weights64",i,1) for i in (0,1,2,0)]
        state=h.stats(pack)
        h.check("actual LRU body cap and repeated miss",
                state["cached_bytes"]==8 and state["provider_calls"]==4 and
                state["cache_hit_bytes"]==0 and state["newly_verified_bytes"]==32)
        paired[kind]=dict(answers=answers,state=state,provider=list(pack["provider_events"]))
        h.close(pack)
        del pack
    h.check("R0/R1 LRU exact equality",paired["R0"]==paired["R1"])
    u.save(h.out/"LRU_BYTE_CAP.json",u.encode(paired))

def benchmark(h,u,fixtures):
    pairs=[]
    for number,fixture in enumerate(fixtures):
        for repeat in range(3):
            order=("R0","R1") if (number+repeat)%2==0 else ("R1","R0")
            pair=dict(m=fixture["m"],repeat=repeat,order=list(order),measurements={})
            comparables={}
            for kind in order:
                label="timing-%d-%d-%s"%(fixture["m"],repeat,kind)
                pack=h.make(kind,label,fixture)
                warm=h.read(pack,"weights64",fixture["m"]-1,1)
                before=h.stats(pack)
                elapsed,answers=h.timed_reads(pack,64)
                after=h.stats(pack)
                h.check("steady cached batch did not call provider",
                        before["provider_calls"]==after["provider_calls"]==1 and
                        after["accepted_requests"]==after["successful_requests"]==65 and
                        after["failed_requests"]==0 and
                        after["cache_hit_bytes"]-before["cache_hit_bytes"]==512)
                pair["measurements"][kind]=dict(constructor_ns=pack["constructor_ns"],
                    steady_batch_ns=elapsed,steady_read_count=64,warm_read_count=1)
                comparables[kind]=dict(warm=warm,before=before,answers=answers,after=after,
                                       provider=list(pack["provider_events"]))
                h.close(pack)
                del pack
            h.check("timed R0/R1 exact data/cost equality",comparables["R0"]==comparables["R1"])
            pair["data_and_costs_equal"]=True
            pairs.append(pair)
    u.save(h.out/"RAW_PAIRED_TIMINGS.json",u.encode(dict(
        pairs=pairs,paired_blocks=9,order_fixed_before_observation=True,
        constructor_overhead_separate=True,software_dictionary_provider=True,
        network_throughput_claimed=False,performance_pass_threshold=None)))
def run(root,out,plan):
    out.mkdir(exist_ok=False)
    u=bootstrap(root,plan)
    u.configure_output_root(out.parent)
    package="_a053_indexed_reader_v3"
    u.load_source(root,"candidate/__init__.py",package,plan["inputs"],package=True)
    fmt=u.load_source(root,"candidate/typed_format_v3.py",package+".typed_format_v3",plan["inputs"])
    publisher=u.load_source(root,"candidate/publisher_v3.py",package+".publisher_v3",plan["inputs"])
    r0=u.load_source(root,"retained-r0/reader_v3.py",package+".reader_r0",plan["inputs"])
    r1=u.load_source(root,"candidate/reader_v3.py",package+".reader_v3",plan["inputs"])
    oracle=u.load_source(root,"independent_payload_oracle_r1.py","_a053_index_oracle",plan["inputs"])
    h=u.Harness(out,{"R0":r0,"R1":r1,"format":fmt},oracle,plan["limits"])
    completed,failure,cleanup_errors=[],None,[]
    try:
        h.check("no NumPy or model imports",not any(
            n=="numpy" or n.startswith("numpy.") or "leased_stem" in n for n in sys.modules))
        fixtures=setup(h,u,publisher)
        completed.append("setup")
        for name,action in (
            ("functional",lambda:functional(h,u,fixtures)),
            ("metadata_counts",lambda:metadata_counts(h,u,fixtures)),
            ("first_failure_and_prefix",lambda:failure_prefixes(h,u,fixtures[0])),
            ("LRU",lambda:lru(h,u,fixtures[0])),
            ("separate_constructor_and_steady_timing",lambda:benchmark(h,u,fixtures))):
            h.event("group_started",name=name)
            action()
            completed.append(name)
            h.event("group_returned",name=name)
        for name,value in plan["planned_candidate_counts"].items():
            h.check("fixed new protocol count "+name,h.counts[name]==value,
                    actual=h.counts[name],expected=value)
        h.check("independent oracle call closure",oracle.COUNTS==
                {"expected_calls":1267,"selected_id_calls":1258,"bundle_verifications":3})
        h.check("reader/hook cleanup",not h.live and sys.gettrace() is None and sys.getprofile() is None)
    except BaseException as exc:
        failure=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
        cleanup_errors=h.cleanup()
        try:
            u.save(out/"FAILURE.json",u.encode(failure))
        except BaseException as save_exc:
            failure["failure_evidence_write_error"]=dict(type=type(save_exc).__name__,message=str(save_exc))
    summary=dict(schema="a053.typed-chunks.v3.indexed-r1.comparison.v1",
                 failure=failure,completed_groups=completed,groups_passed=len(completed),
                 oracle_counts=dict(oracle.COUNTS),cleanup_errors=cleanup_errors,
                 unchanged_R0_qualification_replayed=False,
                 baseline_calls_are_new_explicit_comparison=True,
                 model_calls=0,Stem_loads=0,Owner=0,network=0,new_subprocesses=0,new_threads=0,
                 no_performance_gain_gate=True,software_provider_only=True,
                 unmeasured="bisect internal offset probe count, total RSS delta, production/network TPS")
    return h.finish(summary)
