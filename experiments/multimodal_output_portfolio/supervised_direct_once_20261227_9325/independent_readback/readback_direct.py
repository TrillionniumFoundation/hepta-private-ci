"""Read-only validation of one frozen independent Direct training archive.
No model/native/codec execution and no live class restoration.
"""
from pathlib import Path
from collections import OrderedDict
from fractions import Fraction
import argparse
import hashlib
import io
import json
import math
import os
import resource
import sys
import time
import zipfile
import zlib
ACTIVE=("T_weight","T_bias","I_weight","I_bias","A_weight","A_bias","V_weight","V_bias")
NAMES=ACTIVE+("modal_drive","critic_weight","critic_bias")
def pin_stream(path):
    h=hashlib.sha256();n=0
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(1<<20),b""):n+=len(b);h.update(b)
    return {"bytes":n,"sha256":h.hexdigest()}
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
def digest(v):return hashlib.sha256(canonical(v)).hexdigest()
def equal_plain(a,b):return canonical(a)==canonical(b)
def distance(a,b):
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        nxt=[i]
        for j,y in enumerate(b,1):nxt.append(min(nxt[-1]+1,row[j]+1,row[j-1]+(x!=y)))
        row=nxt
    return row[-1]
def quality(m,value,target):
    assert value[0] is True and target[0] is True
    a,b=value[1],target[1]
    if m==0:return 1-Fraction(distance(a,b),max(1,len(a),len(b)))
    assert len(a)==len(b)==(0,3072,16000,12288)[m]
    span=65535 if m==2 else 255
    return 1-Fraction(sum((x-y)**2 for x,y in zip(a,b,strict=True)),len(a)*span*span)
def context_ce(values):
    t=[-math.log(len(values))-4*v for v in values];p=max(t)
    return -(p+math.log(math.fsum(math.exp(x-p) for x in t)))/4

def main(args):
    start=time.monotonic()
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_CPU,(900,960))
    old=Path(args.parent_source)
    raw=(old/"SOURCE_MANIFEST.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest()=="128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0"
    for name,p in json.loads(raw)["files"].items():assert pin_stream(old/name)==p
    for name in ("vendor","core","research","runner"):sys.path.insert(0,str(old/name))
    import numpy as np
    from mm4_typed import GraphView
    def same_value(a,b):
        if isinstance(a,np.ndarray) or isinstance(b,np.ndarray):
            return isinstance(a,np.ndarray) and isinstance(b,np.ndarray) and a.dtype==b.dtype and a.shape==b.shape and a.tobytes()==b.tobytes()
        if isinstance(a,dict) and isinstance(b,dict):return set(a)==set(b) and all(same_value(a[k],b[k]) for k in a)
        if isinstance(a,(tuple,list)) and isinstance(b,(tuple,list)):return len(a)==len(b) and all(same_value(x,y) for x,y in zip(a,b,strict=True))
        return a==b
    archive_pin=pin_stream(args.archive)
    report=json.loads(Path(args.archive_report).read_bytes())
    assert archive_pin=={"bytes":args.archive_bytes,"sha256":args.archive_sha256}
    assert archive_pin=={k:report["archive"][k] for k in ("bytes","sha256")}
    cache=OrderedDict();cached_bytes=0;typed=[];hard=[];scalars={}
    export_raw={};export_values={};cache_returns=[];cache_requests=[]
    admission=None;cache_final=None;pair=None;pullback=None;direction=None;fd_direction=None
    fd_owners={};fd_points={};fd_checks=[];proposals=[];terminal_returns={}
    hard_count=0;input_ledger=None
    with zipfile.ZipFile(args.archive) as z:
        members=z.infolist();names=[x.filename for x in members]
        assert len(names)==len(set(names))==len(report["members"])
        assert set(names)=={x["name"] for x in report["members"]}
        for p in report["members"]:
            b=z.read(p["name"]);assert len(b)==p["bytes"] and hashlib.sha256(b).hexdigest()==p["sha256"]
        result=json.loads(z.read("RESULT.json"));status=json.loads(z.read("STATUS.json"))
        protocol=json.loads(z.read("PROTOCOL.json"));definition=json.loads(z.read("TERMINAL_DEFINITION.json"))
        dependencies=json.loads(z.read("frozen_source/DEPENDENCIES.json"))
        checkpoints=json.loads(z.read("CHECKPOINTS.json"))
        fd_result=json.loads(z.read("DIRECT_FD_RESULT.json"))
        hard_json=[json.loads(z.read("HARD_BEFORE.json")),json.loads(z.read("HARD_AFTER.json"))]
        payload_json=json.loads(z.read("ALL_HARD_PAYLOAD_COMPARISONS.json"))
        index=json.loads(z.read("evidence/INDEX.json"))
        manifest_raw=z.read("frozen_source/SOURCE_MANIFEST.json")
        assert hashlib.sha256(manifest_raw).hexdigest()==args.source_manifest==result["new_source_manifest_sha256"]=="ff67d70f003666e92e0908be2a337e084b6cc687549b6a595ca4b51ab97db155"
        manifest=json.loads(manifest_raw)
        assert len(manifest["files"])==12
        for name,p in manifest["files"].items():
            b=z.read("frozen_source/"+name)
            assert {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}==p
        assert json.loads(z.read("frozen_source/PROTOCOL.json"))==protocol

        def blob(p):
            nonlocal cached_bytes
            h=p["sha256"]
            if h in cache:cache.move_to_end(h);return cache[h]
            b=z.read("evidence/blobs/"+h+".zlib")
            assert {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}==p["compressed"]
            raw=zlib.decompress(b)
            assert len(raw)==p["bytes"] and hashlib.sha256(raw).hexdigest()==h
            cache[h]=raw;cached_bytes+=len(raw)
            while cached_bytes>64<<20 and len(cache)>1:
                _,oldb=cache.popitem(last=False);cached_bytes-=len(oldb)
            return raw
        def part(p):
            d=json.loads(blob(p))
            return {"schema":d["schema"],"logical_id":d["logical_id"],"part":d["part"],
                "nodes_jsonl":blob(d["nodes_jsonl"]),
                "arrays":tuple(np.frombuffer(blob(a["raw"]),dtype=a["dtype"]).reshape(a["shape"]) for a in d["arrays"]),
                "byte_values":tuple(blob(a) for a in d["byte_values"])}
        def field(view,cell,name):
            node=view.node(cell["ref"]);assert node["kind"] in ("dict","class")
            pairs=node["items"] if node["kind"]=="dict" else node["fields"]
            matches=[v for k,v in pairs if k==name];assert len(matches)==1
            return matches[0]
        def select(view,cell,*names):
            for name in names:cell=field(view,cell,name)
            return view.materialize(cell)
        for p in index["blobs"].values():blob(p)
        labels={"Direct.export.raw_return","Direct.export.parsed_return",
            "Direct.admitted_fixed_supervision","Direct.cache.complete_return",
            "Direct.cache.reuse_request","Direct.complete_final_cache_record",
            "Direct.complete_static15_pullback","Direct.complete_eight_block_normalized_direction",
            "Direct.fixed_FD_direction","Direct.FD_check","Direct.actual_fixed_proposal",
            "Direct.complete_endpoint_pair","mm4.direct.complete_endpoint_return_before_checks","native_original",
            "once.complete_original_input_load"}
        for pin in index["entries"]:
            b=z.read("evidence/entries/"+pin["name"])
            assert len(b)==pin["bytes"] and hashlib.sha256(b).hexdigest()==pin["sha256"]
            entry=json.loads(b);label=entry["label"];assert label==pin["label"]
            if label=="native_original":raise AssertionError("No Direct native operation")
            if label not in labels and not (label.startswith("Direct_") and
                    (label.endswith(".complete_direct_static_forward") or label.endswith(".actual_owner")
                     or label.endswith(".complete_point") or label.endswith(".terminal.return"))):continue
            graph=entry["graph"];graph["parts"]=tuple(graph["parts"]);view=GraphView(graph,part)
            try:
                v=view.validate();typed.append({"sequence":entry["sequence"],"label":label,
                    "nodes":v["nodes"],"arrays":v["arrays"]})
                root=graph["root"]
                if label=="once.complete_original_input_load":
                    assert input_ledger is None;input_ledger=select(view,root,"ledger")
                elif label=="Direct.export.raw_return":
                    d=view.materialize();assert d["name"] not in export_raw;export_raw[d["name"]]=d
                elif label=="Direct.export.parsed_return":
                    d=view.materialize();assert d["name"] not in export_values;export_values[d["name"]]=d["value"]
                elif label=="Direct.admitted_fixed_supervision":
                    assert admission is None;admission=view.materialize()
                elif label=="Direct.cache.complete_return":cache_returns.append(view.materialize())
                elif label=="Direct.cache.reuse_request":cache_requests.append(view.materialize())
                elif label=="Direct.complete_final_cache_record":cache_final=view.materialize()
                elif label=="Direct.complete_static15_pullback":
                    assert pullback is None;pullback=view.materialize()
                elif label=="Direct.complete_eight_block_normalized_direction":
                    assert direction is None;direction=view.materialize()
                elif label=="Direct.fixed_FD_direction":fd_direction=view.materialize()
                elif label=="Direct.FD_check":fd_checks.append(view.materialize())
                elif label=="Direct.actual_fixed_proposal":proposals.append(view.materialize())
                elif label.endswith(".complete_direct_static_forward"):
                    d=view.materialize();assert d["label"] not in scalars;scalars[d["label"]]=d
                elif label.endswith(".actual_owner"):
                    d=view.materialize();fd_owners[label.rsplit(".",1)[0]]=d
                elif label.endswith(".complete_point"):
                    d=view.materialize();fd_points[d["point"]["label"]]=d
                elif label.endswith(".terminal.return"):
                    terminal_returns[label[:-len(".terminal.return")]]=view.materialize()
                elif label=="Direct.complete_endpoint_pair":
                    pair={k:select(view,root,k) for k in
                        ("before_smooth_return","after_smooth_return","terminal_definition_identity",
                         "checkpoint_files","old23_kernel_drive_critic_words_frozen",
                         "before_owner","after_owner","before_control","after_control")}

                elif label=="mm4.direct.complete_endpoint_return_before_checks":
                    scores=select(view,root,"scores");statics=select(view,root,"static_comparators")
                    fees=select(view,root,"fee_contracts");target=select(view,root,"target_cache_return")
                    metadata=[];payloads={};outputs=[];packets=[]
                    rowcells=view.node(field(view,root,"rows")["ref"])["items"];assert len(rowcells)==2
                    for i,rcell in enumerate(rowcells):
                        packet=select(view,rcell,"packet");packets.append(packet)
                        meta=select(view,rcell,"metadata");metadata.append(meta)
                        assert meta["payload_count"]==64 and meta["bundles"]==16 and meta["target_reads"]==0
                        assert packet["identity"]==target["observation_identities"][i]
                        memories=packet["memories"]
                        text=bytes(target["targets"][i][0][1]).decode("utf-8")
                        damaged="".join(c if c.isspace() or k%2==0 else "_" for k,c in enumerate(text))
                        assert damaged.encode()==memories[0]["raw"]
                        for m in (1,2,3):
                            damaged=list(target["targets"][i][m][1])
                            for j in memories[m]["missing"]:damaged[j]=0 if m==2 else 128
                            assert tuple(damaged)==memories[m]["values"]
                        pins={(p["key"],p["mode"]):p for p in meta["payloads"]}
                        emitted=view.node(field(view,rcell,"emitted")["ref"])["items"];assert len(emitted)==16
                        for keycell,ecell in emitted:
                            key=view.materialize(keycell);e=select(view,ecell,"emitted");qs=[]
                            for m,(payload,decoded) in enumerate(zip(e["payloads"],e["decoded"],strict=True)):
                                p=pins[key,m]
                                assert len(payload)==p["bytes"] and hashlib.sha256(payload).hexdigest()==p["sha256"]
                                if m==0:assert payload==bytes(decoded[1])
                                assert len(decoded[1])==len(memories[m]["values"])
                                hidden=set(memories[m]["missing"])
                                assert all(decoded[1][j]==w for j,w in enumerate(memories[m]["values"]) if j not in hidden)
                                qs.append(quality(m,decoded,target["targets"][i][m]));hard_count+=1
                                payloads[i,key,m]=payload
                            saved=scores[i]["scores"][key]
                            assert tuple(qs)==saved["per_modality"]
                            assert sum(qs,Fraction(0))/8+min(qs)/2==saved["joint"]
                        framepairs=view.node(field(view,rcell,"frames")["ref"])["items"]
                        f15=[f for k,f in framepairs if view.materialize(k)==("static",15)];assert len(f15)==1
                        outputs.append(select(view,f15[0],"output"))
                    hard.append({"scores":scores,"statics":statics,"fees":fees,"target":target,
                        "metadata":metadata,"payloads":payloads,"outputs":outputs,"packets":packets,
                        "resource_ledger":select(view,root,"resource_ledger"),
                        "generation_close":select(view,root,"generation_close")})
            finally:view.close()

        assert result["passed"] is True and status["passed"] is True and status["error"] is None
        assert len(hard)==2 and len(scalars)==6 and len(terminal_returns)==12
        assert len(cache_returns)==len(cache_requests)==2
        assert cache_final["cache_reuses"]==2 and cache_final["failed"] is False
        assert equal_plain(cache_final,result["target_cache"])
        assert set(export_raw)==set(export_values)==set(dependencies)
        for name in dependencies:
            p=dependencies[name];b=export_raw[name]["bytes"]
            assert export_raw[name]["pin"]==p and len(b)==p["bytes"] and hashlib.sha256(b).hexdigest()==p["sha256"]
            assert equal_plain(json.loads(b),export_values[name])
        target_export=export_values["joint_target_export"]
        terminal_export=export_values["joint_terminal_export"]
        joint_readback=export_values["joint_readback_result"]
        assert joint_readback["passed"] is True
        for name,file in (("joint_target_export","EXPOSED_TARGET_RETURN.json"),
                          ("joint_terminal_export","FIXED_TERMINAL_DEFINITION.json")):
            assert {k:dependencies[name][k] for k in ("bytes","sha256")}==joint_readback["exports"][file]
        assert target_export["archive"]==terminal_export["archive"]==joint_readback["archive"]
        assert joint_readback["archive"]=={"bytes":287466778,"sha256":"694eef8f238212e8aebf9f01ffce19d0bcf838c51f36e9a6d1d83db3691cf75a"}
        assert all(equal_plain(x,target_export["value"]) for x in cache_returns)
        assert all(equal_plain(x["target"],target_export["value"]) for x in hard)
        assert digest(cache_returns[0])==cache_final["target_return_digest"]==target_export["target_return_digest"]
        assert digest(target_export["binding"])==cache_final["binding_identity"]==target_export["binding_identity"]
        assert equal_plain(definition,terminal_export["definition"])
        assert equal_plain(definition["bindings"],admission["binding_values"])
        tid=digest(definition)
        assert tid==result["terminal_definition_identity"]==protocol["terminal_identity"]==admission["expected_terminal_identity"]
        assert tid==terminal_export["terminal_definition_identity"]
        assert result["target_binding_identities"]==terminal_export["binding_identities"]
        assert all(v["terminal_definition_identity"]==tid for v in scalars.values())
        assert all(v["terminal_definition_identity"]==tid for v in terminal_returns.values())
        assert equal_plain(pair["checkpoint_files"],checkpoints) and pair["terminal_definition_identity"]==tid
        assert pair["old23_kernel_drive_critic_words_frozen"] is True

        def owner_arrays(owner,control=None):
            value=dict(zip(ACTIVE,(owner["text_owner"]["weight"],owner["text_owner"]["bias"],
                owner["weights"][0],owner["biases"][0],owner["weights"][1],owner["biases"][1],
                owner["weights"][2],owner["biases"][2])))
            value["modal_drive"]=owner["drive_raw"]
            if control is not None:value.update(critic_weight=control["weight"],critic_bias=control["bias"])
            return value
        before={};after={}
        for phase,arrays in (("before",before),("after",after)):
            info=checkpoints[phase];b=z.read(info["file"])
            assert {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}=={k:info[k] for k in ("bytes","sha256")}
            with np.load(io.BytesIO(b),allow_pickle=False) as saved:
                assert set(saved.files)==set(NAMES)
                for name in NAMES:
                    a=saved[name].copy();arrays[name]=a;p=info["blocks"][name]
                    assert a.dtype.str==p["dtype"]=="<f8" and list(a.shape)==p["shape"]
                    assert a.nbytes==p["bytes"] and hashlib.sha256(a.tobytes()).hexdigest()==p["sha256"]
            actual=owner_arrays(pair[phase+"_owner"],pair[phase+"_control"])
            for name in NAMES:assert actual[name].tobytes()==arrays[name].tobytes()
            assert pair[phase+"_owner"]["identity"]==info["actuator_identity"]
            assert pair[phase+"_control"]["identity"]==info["critic_identity"]
        for name in NAMES[8:]:
            assert before[name].tobytes()==after[name].tobytes()
            assert not np.any((before[name]==0)&np.signbit(before[name]))
        p=pullback["parameters"]
        gradients=dict(zip(ACTIVE,(p["text_weight"],p["text_bias"],p["numeric_weights"][0],p["numeric_biases"][0],
            p["numeric_weights"][1],p["numeric_biases"][1],p["numeric_weights"][2],p["numeric_biases"][2])))
        assert tuple(pullback["selected_eight_output_blocks"])==ACTIVE and pullback["joint_dynamic_bars_used"] is False
        assert pullback["native_calls"]==0 and pullback["actuator_reverse_calls"]==8
        assert all(np.count_nonzero(p[k])==0 for k in ("drive_raw","critic_weight","critic_bias"))
        assert sum(g.size for g in gradients.values())==16120
        assert set(direction["gradients"])==set(gradients)==set(fd_direction["gradients"])==set(ACTIVE)
        for name in ACTIVE:
            assert gradients[name].tobytes()==direction["gradients"][name].tobytes()==fd_direction["gradients"][name].tobytes()
        assert len(fd_owners)==len(fd_points)==4 and len(fd_checks)==2
        assert equal_plain(fd_checks,fd_result["checks"])
        assert fd_result["passed"] is True
        assert all(s["h"] in (2.0**-12,2.0**-13) for s in fd_checks)
        analytic_terms=[];sequential_analytic=0.0
        for i,name in enumerate(ACTIVE):
            a=1.0+0.5*np.sin(np.arange(before[name].size,dtype="<f8")+i+1).reshape(before[name].shape)
            d=a/np.linalg.norm(a)
            assert d.tobytes()==fd_direction["direction"][name].tobytes()
            contribution=float(np.sum(gradients[name]*d))
            analytic_terms.append(contribution);sequential_analytic+=contribution
        analytic=sum(analytic_terms)
        assert analytic==fd_direction["analytic"] and abs(analytic)>1e-11
        for label,item in fd_owners.items():
            o=owner_arrays(item["owner"]);old_o=owner_arrays(item["old_owner"])
            point=fd_points[label]["point"];scalar=scalars[label]
            assert item["h"]==point["h"] and item["sign"]==point["sign"]
            assert point["owner_identity"]==item["owner"]["identity"]
            assert point["value"]==scalar["value"]
            assert point["row_identities"]==list(scalar["row_identities"])
            assert point["terminal_definition_identity"]==tid
            assert json.loads(z.read(label+".json"))==point
            for name in ACTIVE:
                assert old_o[name].tobytes()==before[name].tobytes()
                d=fd_direction["direction"][name]
                assert item["direction"][name].tobytes()==d.tobytes()
                expected=before[name]+(item["sign"]*item["h"])*d
                assert expected.tobytes()==o[name].tobytes()
            assert o["modal_drive"].tobytes()==before["modal_drive"].tobytes()
            ledger=fd_points[label]["ledger"]
            assert point["named_calls"]==28 and point["new_native_hard_payloads"]==0
            assert point["actual_work"]==ledger["returned_work"]==ledger["reserved"]
            assert all(point["actual_work"][k]==0 for k in ("serialize","decode","visible_check","compose"))
            assert len(ledger["rows"])==28 and all(x["return_retained"] for x in ledger["rows"])
        for i,check in enumerate(fd_checks):
            h=check["h"];vp=scalars["Direct_FD_h%d_plus"%i]["value"];vm=scalars["Direct_FD_h%d_minus"%i]["value"]
            fd=(vp-vm)/(2*h);error=abs(fd-analytic);tolerance=5e-9+2e-4*max(abs(fd),abs(analytic))
            assert check["plus"]==vp and check["minus"]==vm and check["analytic"]==analytic
            assert check["finite_difference"]==fd and check["absolute_error"]==error and check["tolerance"]==tolerance
            assert error<=tolerance and check["passed"] is True
        assert result["actual_parameter_qualification"]["max_absolute_error"]==max(x["absolute_error"] for x in fd_checks)

        raw_proposals={x["name"]:x for x in proposals if x["phase"]=="raw_joint_block_proposal"}
        projected={x["name"]:x for x in proposals if x["phase"]=="projected_joint_block_return"}
        assert len(proposals)==23 and set(raw_proposals)==set(projected)==set(NAMES)
        assert set(direction["directions"])==set(NAMES) and direction["step"]==1.0/16.0
        changed={};clipped={};summary={x["name"]:x for x in direction["summary"]}
        assert equal_plain(direction["summary"],result["gradient_summary"])
        for name in NAMES:
            g=gradients[name] if name in ACTIVE else np.zeros_like(before[name])
            maximum=float(np.max(np.abs(g)));d=g/maximum if maximum else np.zeros_like(g)
            assert d.tobytes()==direction["directions"][name].tobytes()
            item=raw_proposals[name];bound=16.0 if name=="modal_drive" else 4.0
            assert item["step"]==1.0/16.0 and item["bound"]==bound
            assert item["old"].tobytes()==before[name].tobytes() and item["direction"].tobytes()==d.tobytes()
            raw=before[name]+(1.0/16.0)*d;candidate=np.clip(raw,-bound,bound)
            assert raw.tobytes()==item["raw_return"].tobytes()
            assert candidate.tobytes()==projected[name]["projected"].tobytes()==after[name].tobytes()
            changed[name]=int(np.count_nonzero(before[name].view(np.uint64)!=after[name].view(np.uint64)))
            clipped[name]=int(np.count_nonzero(raw.view(np.uint64)!=candidate.view(np.uint64)))
            assert summary[name]["functionally_active"]==(name in ACTIVE)
            assert summary[name]["words"]==g.size and summary[name]["gradient_linf"]==maximum
            assert summary[name]["unprojected_directional_derivative"]==float(np.sum(g*d))
        for c in result["proposal_changes"]:
            assert c["changed_words"]==changed[c["name"]] and c["clipped_words"]==clipped[c["name"]]
        assert all(changed[n]==0 for n in NAMES[8:])
        assert result["work"]["new_blocks_with_changed_words"]==sum(v>0 for v in changed.values())
        assert result["work"]["new_trainable_output_words"]==16120
        assert result["work"]["new_functionally_active_blocks"]==8
        assert same_value(pair["before_smooth_return"],scalars["Direct_before"])
        assert same_value(pair["after_smooth_return"],scalars["Direct_after"])
        assert scalars["Direct_before"]["value"]==result["before_smooth_static15_CE"]
        assert scalars["Direct_after"]["value"]==result["after_smooth_static15_CE"]
        assert scalars["Direct_after"]["value"]-scalars["Direct_before"]["value"]==result["smooth_static15_CE_gain"]
        assert pullback["context_posterior"].tobytes()==scalars["Direct_before"]["context_posterior"].tobytes()
        assert hard[0]["fees"]==hard[1]["fees"]
        for label,s in scalars.items():
            values=[]
            for i in range(2):
                returned=terminal_returns[label+".row%d"%i]
                assert returned["output_identity"]==s["output_identities"][i]
                assert returned["target_binding_identity"]==result["target_binding_identities"][i]
                values.append(float(returned["value"]-hard[0]["fees"][i]["static_total"][15]))
            assert np.asarray(values,dtype="<f8").tobytes()==s["net_values"].tobytes()
            assert abs(context_ce(values)-s["value"])<=2e-14
            terms=np.asarray([-4*v for v in values]);weights=np.exp(terms-np.max(terms));weights/=weights.sum()
            assert np.max(np.abs(weights-s["context_posterior"]))<=2e-15
        for phase,(endpoint,plain) in enumerate(zip(hard,hard_json,strict=True)):
            cp=checkpoints["before" if phase==0 else "after"]
            for i,meta in enumerate(endpoint["metadata"]):
                assert meta["actuator_identity"]==cp["actuator_identity"]
                assert meta["base_identity"]==checkpoints["frozen_base_identity"]
                assert endpoint["scores"][i]["row_identity"]==plain["rows"][i]["row_identity"]
                if phase==0:
                    assert endpoint["outputs"][i]["identity"]==definition["bindings"][i]["baseline_output_identity"]
            assert equal_plain(endpoint["target"],cache_returns[phase])
            assert endpoint["generation_close"]["identity"]==cache_requests[phase]["request"]["generation_identity"]
            assert endpoint["generation_close"]["identity"]==plain["generation_identity"]
            assert endpoint["generation_close"]["identity"] not in target_export["two_closed_joint_generation_seals"]
            assert cache_requests[phase]["ordinal"]==phase+1
            for mask in range(16):
                net=tuple(endpoint["scores"][i]["scores"]["static",mask]["joint"]-
                    endpoint["fees"][i]["static_total"][mask] for i in range(2))
                stored=endpoint["statics"][mask]
                assert stored["actual_net_fractions"]==net and stored["mask"]==mask
                assert abs(context_ce([float(x) for x in net])-stored["value"])<=2e-14
                assert stored["value"]==plain["constant_static_values"][mask]
            best=max(range(16),key=lambda k:(endpoint["statics"][k]["value"],-k))
            assert best==plain["best_static_development_diagnostic"]
            assert endpoint["statics"][best]["value"]==plain["best_static_value"]
            assert endpoint["statics"][15]["value"]==plain["fixed_static15_value"]
            for i,row in enumerate(plain["rows"]):
                for bundle in row["bundles"]:
                    key=tuple(bundle["key"]);v=endpoint["scores"][i]["scores"][key]
                    assert str(v["joint"])==bundle["joint_exact"] and float(v["joint"])==bundle["joint"]
                    assert [str(x) for x in v["per_modality"]]==bundle["per_modality_exact"]
                    assert [float(x) for x in v["per_modality"]]==bundle["per_modality"]
            ledger=endpoint["resource_ledger"]
            assert ledger["reserved"]==ledger["returned_work"]==result["work"]["full_static_endpoint_work_each"]
            assert len(ledger["rows"])==749 and all(x["return_retained"] for x in ledger["rows"])
            assert ledger["failed"] is False and ledger["returned_work"]["decode"]==256

        assert hard_count==256 and len(payload_json["pairs"])==128
        payload_pairs={}
        for item in payload_json["pairs"]:
            key=(item["row"],tuple(item["key"]),item["mode"]);assert key not in payload_pairs
            x,y=hard[0]["payloads"][key],hard[1]["payloads"][key]
            assert len(x)==item["before_bytes"] and len(y)==item["after_bytes"]
            assert hashlib.sha256(x).hexdigest()==item["before_sha256"]
            assert hashlib.sha256(y).hexdigest()==item["after_sha256"]
            assert (x!=y)==item["changed"]
            if key[1]==("static",0):assert x==y
            payload_pairs[key]=item
        assert set(payload_pairs)==set(hard[0]["payloads"])==set(hard[1]["payloads"])
        assert sum(x["changed"] for x in payload_pairs.values())==payload_json["changed_payloads"]==result["payloads_changed"]
        assert hard_json[0]["fixed_static15_value"]==result["before_hard_static15_CE"]
        assert hard_json[1]["fixed_static15_value"]==result["after_hard_static15_CE"]
        assert result["after_hard_static15_CE"]-result["before_hard_static15_CE"]==result["hard_static15_CE_gain"]
        assert result["before_hard_best_static"]==hard_json[0]["best_static_value"]
        assert result["after_hard_best_static"]==hard_json[1]["best_static_value"]
        for i,row in enumerate(pullback["rows"]):
            assert row["row"]==i and row["seed"]==scalars["Direct_before"]["context_posterior"][i]
            assert row["actuator_reverse_calls"]==4
        assert input_ledger["returned_work"]["decode"]==8 and input_ledger["failed"] is False
        assert result["work"]["original_codec_decodes"]==8+sum(x["resource_ledger"]["returned_work"]["decode"] for x in hard)==520
        assert result["work"]["native_calls"]==0
        assert result["work"]["new_continuous_static_FD_graphs"]==4
        assert result["work"]["terminal_evaluate_calls"]==len(terminal_returns)==12
        assert result["work"]["actuator_reverse_calls"]==8
        assert result["work"]["optimizer_steps"]==1 and result["work"]["step_searches"]==0
        assert result["scope"]["N7_targets_accessed"] is False and result["scope"]["automatic_adoption"] is False
        assert result["work"]["new_original_target_source_reads"]==0
        assert result["work"]["released_target_artifact_reads"]==result["work"]["fixed_terminal_artifact_reads"]==result["work"]["joint_independent_readback_artifact_reads"]==1
        assert protocol["active_blocks"]==list(ACTIVE) and protocol["update"]["block_step"]=="1/16"
        assert protocol["objective"]=="CE_uniform2 at inverse temperature 4 of G_tau(actual static15)-original static15 fee"
        assert protocol["FD"]["points"]==4 and protocol["FD"]["group_directions"]==1
        assert protocol["scope"]["negative_results_kept"] is True
        exports={}
        destination=Path(args.output).parent
        for filename,arrays in (("GRADIENTS_NEW8.npz",gradients),
                                ("DIRECTIONS_NEW8.npz",{n:direction["directions"][n] for n in ACTIVE})):
            with (destination/filename).open("xb") as stream:
                np.savez(stream,**arrays);stream.flush();os.fsync(stream.fileno())
            exports[filename]=pin_stream(destination/filename)
        output={"schema":"ndu.mm4.independent-Direct-once.archive-readback.v2","passed":True,
            "archive":archive_pin,"source_manifest_sha256":args.source_manifest,
            "all_members_length_sha_crc_verified":True,"archive_members":len(members),
            "content_addressed_blobs_verified":len(index["blobs"]),
            "logical_records_byte_verified":len(index["entries"]),"selected_full_typed_graphs":len(typed),
            "fixed_joint_target_exports_verified":3,"same_joint_terminal_definition_identity":tid,
            "same_joint_baseline_output_identities_verified":2,
            "independent_active_gradient_blocks_verified":8,"active_parameter_words":16120,
            "gradient_normalization_projection_checkpoint_chain_verified":True,
            "inactive_drive_critic_raw_words_unchanged":True,"changed_words":changed,"clipped_words":clipped,
            "complete_FD_parameter_points_verified":4,"group_directional_FD_checks_recomputed":2,
            "maximum_parameter_FD_error":max(x["absolute_error"] for x in fd_checks),
            "AD_block_contributions":analytic_terms,"AD_source_Python_sum":analytic,
            "AD_sequential_addition":sequential_analytic,
            "previous_reader_v1_failure_preserved":"1a2b8cf779c-49c7-9f4",
            "reader_v2_fix":"Use the original Python 3.14 sum reduction; no tolerance or scientific result changed",
            "exact_hard_modal_quality_comparisons":hard_count,"same_owner_static_CE_recomputed":32,
            "same_fixed_smooth_context_CE_recomputed":6,"hard_payload_pairs_verified":128,
            "before_smooth_static15_CE":result["before_smooth_static15_CE"],
            "after_smooth_static15_CE":result["after_smooth_static15_CE"],
            "smooth_gain":result["smooth_static15_CE_gain"],
            "before_hard_static15_CE":result["before_hard_static15_CE"],
            "after_hard_static15_CE":result["after_hard_static15_CE"],
            "hard_static15_gain":result["hard_static15_CE_gain"],
            "after_hard_best_static_diagnostic":result["after_hard_best_static"],
            "science_original_codec_decodes_verified":520,"science_native_operations_verified":0,
            "old23_kernel_raw_freeze_guard_is_source_enforced":True,
            "all_post_old23_raw_words_independently_reconstructed":False,
            "new_model_native_original_codec_calls":0,"new_original_private_target_source_reads":0,
            "live_classes_restored":0,"automatic_retry":False,"exports":exports,
            "elapsed_seconds":time.monotonic()-start}
        with Path(args.output).open("xb") as stream:
            stream.write(json.dumps(output,sort_keys=True,indent=2,allow_nan=False).encode()+b"\n")
            stream.flush();os.fsync(stream.fileno())
        print(json.dumps({"passed":True,"output":str(args.output),"result":pin_stream(args.output),
                          "elapsed_seconds":output["elapsed_seconds"]},sort_keys=True))
    return 0
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--parent-source",required=True)
    parser.add_argument("--archive",required=True)
    parser.add_argument("--archive-report",required=True)
    parser.add_argument("--archive-bytes",required=True,type=int)
    parser.add_argument("--archive-sha256",required=True)
    parser.add_argument("--source-manifest",required=True)
    parser.add_argument("--output",required=True)
    raise SystemExit(main(parser.parse_args()))
