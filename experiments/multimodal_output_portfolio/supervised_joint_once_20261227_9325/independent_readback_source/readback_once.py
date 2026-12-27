"""Read-only validation of one frozen actual SSE training archive.

No native worker, physical forward, encoder, codec execution, private target source read, or live class
restore. Revalidates every archive member and content-addressed blob, then
checks typed scientific boundary records and all native request/return pairs.
"""
from pathlib import Path
from collections import OrderedDict
import argparse
import io
import math
from fractions import Fraction
import hashlib
import json
import os
import resource
import sys
import time
import zipfile
import zlib


def pin_stream(path):
    digest, total = hashlib.sha256(), 0
    with Path(path).open("rb") as stream:
        for data in iter(lambda: stream.read(1 << 20), b""):
            total += len(data)
            digest.update(data)
    return {"bytes": total, "sha256": digest.hexdigest()}


def main(args):
    start = time.monotonic()
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (900, 960))
    source = Path(args.parent_source)
    original_manifest = (source / "SOURCE_MANIFEST.json").read_bytes()
    assert hashlib.sha256(original_manifest).hexdigest() == "128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0"
    for name, expected in json.loads(original_manifest)["files"].items():
        assert pin_stream(source / name) == expected
    for name in ("vendor", "core", "research", "runner"):
        sys.path.insert(0, str(source / name))
    import numpy as np
    from mm4_typed import GraphView
    archive = Path(args.archive)
    report = json.loads(Path(args.archive_report).read_bytes())
    observed = pin_stream(archive)
    assert observed == {"bytes": args.archive_bytes, "sha256": args.archive_sha256}
    assert observed == {key: report["archive"][key] for key in ("bytes", "sha256")}
    cache, cached_bytes = OrderedDict(), 0
    numeric_requests, numeric_returns, terminals = {}, {}, []
    scalars, pullbacks, typed_selected, commands = [], [], [], {}
    directions = None
    target_return = target_request = binding_return = endpoint_pair = None
    centres = {}; diagnostic_directions = {}; perturbed = []; fd_records = []
    proposals = []; hard_endpoints = []; decoded_targets = {}
    hard_quality_checks = 0
    with zipfile.ZipFile(archive) as z:
        members = z.infolist()
        names = [i.filename for i in members]
        assert len(names) == len(set(names)) == len(report["members"])
        assert set(names) == {i["name"] for i in report["members"]}
        for item in report["members"]:
            raw = z.read(item["name"])
            assert len(raw) == item["bytes"]
            assert hashlib.sha256(raw).hexdigest() == item["sha256"]
        index = json.loads(z.read("evidence/INDEX.json"))
        result = json.loads(z.read("RESULT.json"))
        status = json.loads(z.read("STATUS.json"))
        actual_fd = json.loads(z.read("ACTUAL_TERMINAL_FD.json"))
        definition = json.loads(z.read("TERMINAL_DEFINITION.json"))
        hard_json = [json.loads(z.read("HARD_BEFORE.json")),json.loads(z.read("HARD_AFTER.json"))]
        checkpoints = json.loads(z.read("CHECKPOINTS.json"))
        protocol = json.loads(z.read("PROTOCOL.json"))

        def blob(pin):
            nonlocal cached_bytes
            digest = pin["sha256"]
            if digest in cache:
                cache.move_to_end(digest)
                return cache[digest]
            compressed = z.read("evidence/blobs/" + digest + ".zlib")
            assert {"bytes": len(compressed), "sha256": hashlib.sha256(compressed).hexdigest()} == pin["compressed"]
            raw = zlib.decompress(compressed)
            assert len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == digest
            cache[digest] = raw
            cached_bytes += len(raw)
            while cached_bytes > 64 << 20 and len(cache) > 1:
                _, removed = cache.popitem(last=False)
                cached_bytes -= len(removed)
            return raw

        def part(pin):
            value = json.loads(blob(pin))
            return {"schema": value["schema"], "logical_id": value["logical_id"],
                "part": value["part"], "nodes_jsonl": blob(value["nodes_jsonl"]),
                "arrays": tuple(np.frombuffer(blob(a["raw"]), dtype=a["dtype"]).reshape(a["shape"])
                                for a in value["arrays"]),
                "byte_values": tuple(blob(a) for a in value["byte_values"])}

        def field(view, cell, name):
            node = view.node(cell["ref"])
            assert node["kind"] == "dict"
            matches = [v for k, v in node["items"] if k == name]
            assert len(matches) == 1
            return matches[0]

        for expected in index["blobs"].values():
            blob(expected)

        def canonical_plain(v):
            return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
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
        selected_labels={"native_original","complete_live_scalar_forward","complete_live_pullback_return",
            "supervised_once.complete_eleven_block_direction","once.actual_joint_block_proposal",
            "actual_terminal.perturbed_return","actual_terminal.FD_check",
            "actual_terminal.complete_qualification","supervised.targets.complete_actual_return",
            "supervised.targets.first_source_request","supervised.targets.candidate_cache_reuse",
            "supervised_alignment.complete_return","once.complete_endpoint_pair",
            "modal.complete_endpoint_return_before_checks","once.original_fixed_fee_policy"}
        for expected in index["entries"]:
            raw=z.read("evidence/entries/"+expected["name"])
            assert len(raw)==expected["bytes"] and hashlib.sha256(raw).hexdigest()==expected["sha256"]
            entry=json.loads(raw);label=entry["label"]
            assert label==expected["label"]
            if (label not in selected_labels and not label.startswith("actual_terminal.centre.")
                and not label.startswith("actual_terminal.direction.")
                and not label.startswith("supervised_alignment.decoded_target.")):continue
            graph=entry["graph"];graph["parts"]=tuple(graph["parts"]);view=GraphView(graph,part)
            try:
                validation=view.validate()
                typed_selected.append({"sequence":entry["sequence"],"label":label,
                    "nodes":validation["nodes"],"arrays":validation["arrays"]})
                if label=="complete_live_scalar_forward":scalars.append(view.materialize())
                elif label=="complete_live_pullback_return":
                    pullbacks.append(view.materialize(field(view,graph["root"],"parameters")))
                elif label=="supervised_once.complete_eleven_block_direction":directions=view.materialize()
                elif label=="once.actual_joint_block_proposal":proposals.append(view.materialize())
                elif label.startswith("actual_terminal.centre."):
                    value=view.materialize();centres[value["row"]]=value
                elif label.startswith("actual_terminal.direction."):
                    value=view.materialize();diagnostic_directions[value["row"],value["mode"]]=value
                elif label=="actual_terminal.perturbed_return":perturbed.append(view.materialize())
                elif label=="actual_terminal.FD_check":fd_records.append(view.materialize())
                elif label=="actual_terminal.complete_qualification":
                    assert canonical_plain(view.materialize())==canonical_plain(actual_fd)
                elif label=="supervised.targets.complete_actual_return":
                    assert target_return is None;target_return=view.materialize()
                elif label=="supervised.targets.first_source_request":
                    target_request=view.materialize()
                elif label=="supervised.targets.candidate_cache_reuse":
                    assert canonical_plain(view.materialize()["returned"])==canonical_plain(target_return)
                elif label=="supervised_alignment.complete_return":binding_return=view.materialize()
                elif label.startswith("supervised_alignment.decoded_target."):
                    decoded_targets[int(label.rsplit(".",1)[1])]=view.materialize()
                elif label=="once.complete_endpoint_pair":
                    endpoint_pair={k:view.materialize(field(view,graph["root"],k)) for k in
                        ("before_smooth_value","after_smooth_value","before_hard_global","after_hard_global",
                         "terminal_definition_identity","frozen_original_23_and_kernel")}
                elif entry["label"] == "native_original":
                    value = view.materialize()
                    if value.get("operation") == "native_worker_terminal":
                        terminals.append(value)
                    if value.get("operation") != "native_numeric":
                        continue
                    seq, command = value["sequence"], value["command"]
                    raw = bytes.fromhex(value["raw_hex"])
                    assert raw.endswith(b"\n") and b"\r" not in raw
                    if value["phase"] == "request":
                        assert seq not in numeric_requests
                        assert hashlib.sha256(raw[:-1]).hexdigest() == value["request_sha256"]
                        assert raw[:-1].decode().split("\t")[:2] == [command, str(seq)]
                        numeric_requests[seq] = value
                        commands[command] = commands.get(command, 0) + 1
                    else:
                        assert seq not in numeric_returns and seq in numeric_requests
                        assert hashlib.sha256(raw).hexdigest() == value["return_sha256"]
                        request = numeric_requests[seq]
                        row = raw[:-1].decode().split("\t")
                        assert command == request["command"]
                        assert row[:4] == ["OK", str(seq), command, request["request_sha256"]]
                        assert row[-1] == "DENY_ALL"
                        numeric_returns[seq] = value

                elif label=="modal.complete_endpoint_return_before_checks":
                    root=graph["root"];scores=view.materialize(field(view,root,"scores"))
                    glob=view.materialize(field(view,root,"global"))
                    objectives=view.materialize(field(view,root,"objectives"))
                    rows_cell=field(view,root,"rows");row_nodes=view.node(rows_cell["ref"])["items"]
                    assert len(row_nodes)==2
                    metadata=[]
                    for i,row_cell in enumerate(row_nodes):
                        packet=view.materialize(field(view,row_cell,"packet"))
                        meta=view.materialize(field(view,row_cell,"metadata"));metadata.append(meta)
                        assert packet["identity"]==target_return["observation_identities"][i]
                        target=target_return["targets"][i];memories=packet["memories"]
                        original=bytes(target[0][1]).decode("utf-8")
                        damaged="".join(c if c.isspace() or j%2==0 else "_" for j,c in enumerate(original))
                        assert damaged.encode()==memories[0]["raw"]
                        for m in (1,2,3):
                            damaged_codes=list(target[m][1])
                            for j in memories[m]["missing"]:damaged_codes[j]=0 if m==2 else 128
                            assert tuple(damaged_codes)==memories[m]["values"]
                        saved_pins={(p["key"],p["mode"]):p for p in meta["payloads"]}
                        emitted_cell=field(view,row_cell,"emitted")
                        emitted_nodes=view.node(emitted_cell["ref"])["items"];assert len(emitted_nodes)==24
                        for key_cell,emission_cell in emitted_nodes:
                            key=view.materialize(key_cell)
                            emitted=view.materialize(field(view,emission_cell,"emitted"))
                            qs=[]
                            for m,(payload,value) in enumerate(zip(emitted["payloads"],emitted["decoded"],strict=True)):
                                p=saved_pins[key,m]
                                assert len(payload)==p["bytes"] and hashlib.sha256(payload).hexdigest()==p["sha256"]
                                if m==0:assert payload==bytes(value[1])
                                assert len(value[1])==len(memories[m]["values"])
                                hidden=set(memories[m]["missing"])
                                assert all(value[1][j]==v for j,v in enumerate(memories[m]["values"]) if j not in hidden)
                                qs.append(quality(m,value,target[m]));hard_quality_checks+=1
                            score=scores[i]["scores"][key]
                            assert tuple(qs)==score["per_modality"]
                            assert sum(qs,Fraction(0))/8+min(qs)/2==score["joint"]
                        for mask in range(16):
                            v=float(scores[i]["scores"]["static",mask]["joint"]-objectives[i]["fees"]["static_total"][mask])
                            assert v==objectives[i]["static_values"][mask]
                    hard_endpoints.append({"global":glob,"objectives":objectives,"scores":scores,"metadata":metadata})
            finally:view.close()

        assert result["passed"] is True and status["passed"] is True and status["error"] is None
        assert len(scalars)==2 and len(pullbacks)==1 and len(hard_endpoints)==2
        assert commands=={"HELLO":1,"LINEARIZE":32,"VJP":8,"QUIT":1}
        assert set(numeric_requests)==set(numeric_returns)==set(range(1,43))
        assert len(terminals)==1 and terminals[0]["exit_code"]==0 and terminals[0]["failed"] is False
        assert terminals[0]["commands"]==42 and terminals[0]["contexts"]==32
        assert terminals[0]["stdout_tail_hex"]==terminals[0]["stderr_hex"]==""
        source_manifest=json.loads(z.read("frozen_source/SOURCE_MANIFEST.json"))
        assert hashlib.sha256(z.read("frozen_source/SOURCE_MANIFEST.json")).hexdigest()==result["new_source_manifest_sha256"]=="307410482f8a8c8e68383bef110cfd0fd4884e57f74b0d8a898afb0665180a7a"
        assert len(source_manifest["files"])==14
        for name,p in source_manifest["files"].items():
            raw=z.read("frozen_source/"+name)
            assert {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}==p
        assert json.loads(z.read("frozen_source/PROTOCOL.json"))==protocol
        tid=result["terminal_definition_identity"]
        assert hashlib.sha256(canonical_plain(definition)).hexdigest()==tid
        assert all(s["terminal_definition_identity"]==tid for s in scalars)
        assert scalars[0]["value"]==result["before_smooth_recursive_NDU"]==endpoint_pair["before_smooth_value"]
        assert scalars[1]["value"]==result["after_smooth_recursive_NDU"]==endpoint_pair["after_smooth_value"]
        assert scalars[1]["value"]-scalars[0]["value"]==result["smooth_recursive_NDU_gain"]
        assert len(centres)==2 and len(diagnostic_directions)==8 and len(perturbed)==32 and len(fd_records)==16
        assert canonical_plain(fd_records)==canonical_plain(actual_fd["checks"])
        def input_digest(arrays,packet):
            obj={"schema":"ndu.supervised-once.terminal-diagnostic-input.v1","packet":packet,
                "arrays":[{"dtype":a.dtype.str,"shape":list(a.shape),"sha256":hashlib.sha256(a.tobytes()).hexdigest()} for a in arrays]}
            return hashlib.sha256(canonical_plain(obj)+b"\n").hexdigest()

        by_point={};by_identity={}
        for item in perturbed:
            i,m,h,sign=item["row"],item["mode"],item["h"],item["sign"]
            assert (i,m,h,sign) not in by_point
            c=centres[i];arrays=c["output"]["rows"];direction=diagnostic_directions[i,m]["direction"]
            for k in range(4):
                expected_array=arrays[k]+(sign*h)*direction if k==m else arrays[k]
                assert expected_array.tobytes()==item["outputs"][k].tobytes()
            ident=input_digest(item["outputs"],c["output"]["packet_identity"])
            assert ident==item["diagnostic_input_identity"]==item["returned"]["output_identity"]
            assert item["returned"]["terminal_definition_identity"]==tid
            assert item["returned"]["target_binding_identity"]==result["target_binding_identities"][i]
            by_point[i,m,h,sign]=float(item["returned"]["value"])
            by_identity[i,m,h,sign]=ident
        for check in fd_records:
            i,m,h=check["row"],check["mode"],check["h"]
            assert h in (2.0**-12,2.0**-13)
            direction=diagnostic_directions[i,m]["direction"]
            ad=float(np.sum(centres[i]["returned"]["output_gradient"][m]*direction))
            assert ad==diagnostic_directions[i,m]["analytic"]==check["analytic"] and abs(ad)>1e-14
            assert check["input_identities"]==[by_identity[i,m,h,1],by_identity[i,m,h,-1]]
            vp,vm=by_point[i,m,h,1],by_point[i,m,h,-1]
            fd=(vp-vm)/(2*h);error=abs(fd-ad);tolerance=5e-9+2e-4*max(abs(fd),abs(ad))
            assert vp==check["plus"] and vm==check["minus"] and fd==check["finite_difference"]
            assert error==check["absolute_error"] and tolerance==check["tolerance"] and error<=tolerance and check["passed"] is True
        assert target_return is not None and target_request is not None
        assert hashlib.sha256(canonical_plain(target_return)).hexdigest()==result["target_cache"]["target_return_digest"]
        binding={k:v for k,v in target_request["request"].items() if k not in ("generation_seal","generation_receipt")}
        assert hashlib.sha256(canonical_plain(binding)).hexdigest()==result["target_cache"]["binding_identity"]
        assert binding["stage"]=="training" and binding["observation_identities"]==target_return["observation_identities"]
        assert canonical_plain(binding_return)==canonical_plain(json.loads(z.read("ACTUAL_BINDING_QUALIFICATION.json")))
        assert canonical_plain(binding_return["binding_values"])==canonical_plain(definition["bindings"])
        for i,b in enumerate(binding_return["binding_values"]):
            obj={"profile":"ndu.mm4.fixed-supervised-sse-terminal.v3.target-binding",**b}
            assert hashlib.sha256(canonical_plain(obj)).hexdigest()==result["target_binding_identities"][i]
            original=decoded_targets[i]
            assert hashlib.sha256(original["canonical_bytes"]).hexdigest()==original["sha256"]==b["target_artifact_sha256"]
            assert json.loads(original["canonical_bytes"])==json.loads(canonical_plain(original["value"]))
            assert original["value"]["targets"]==target_return["targets"][i]
            assert b["baseline_output_identity"]==centres[i]["output"]["identity"]
            assert b["packet_identity"]==centres[i]["output"]["packet_identity"]

        p=pullbacks[0]
        names=("T_weight","T_bias","I_weight","I_bias","A_weight","A_bias","V_weight","V_bias","modal_drive","critic_weight","critic_bias")
        gradients=dict(zip(names,(p["text_weight"],p["text_bias"],p["numeric_weights"][0],p["numeric_biases"][0],
            p["numeric_weights"][1],p["numeric_biases"][1],p["numeric_weights"][2],p["numeric_biases"][2],
            p["drive_raw"],p["critic_weight"],p["critic_bias"])))
        before,after={},{}
        for phase,arrays in (("before",before),("after",after)):
            info=checkpoints[phase];raw=z.read(info["file"])
            assert {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}=={k:info[k] for k in ("bytes","sha256")}
            with np.load(io.BytesIO(raw),allow_pickle=False) as saved:
                assert set(saved.files)==set(names)
                for name in names:
                    arrays[name]=saved[name].copy();meta=info["blocks"][name];a=arrays[name]
                    assert a.dtype.str==meta["dtype"] and list(a.shape)==meta["shape"]
                    assert a.nbytes==meta["bytes"] and hashlib.sha256(a.tobytes()).hexdigest()==meta["sha256"]
        raw_proposals={x["name"]:x for x in proposals if x["phase"]=="raw_joint_block_proposal"}
        projected={x["name"]:x for x in proposals if x["phase"]=="projected_joint_block_return"}
        assert len(proposals)==23 and set(raw_proposals)==set(projected)==set(names)
        changed_counts={};clipped_counts={};inner_products={}
        for name in names:
            g=gradients[name];maximum=float(np.max(np.abs(g)))
            d=g/maximum if maximum else np.zeros_like(g)
            assert g.shape==before[name].shape and g.dtype.str=="<f8" and np.isfinite(g).all()
            assert g.tobytes()==directions["gradients"][name].tobytes()
            assert d.tobytes()==directions["directions"][name].tobytes()
            item=raw_proposals[name];bound=16.0 if name=="modal_drive" else 4.0
            assert item["step"]==1.0/16.0 and item["bound"]==bound
            assert item["old"].tobytes()==before[name].tobytes() and item["direction"].tobytes()==d.tobytes()
            raw=before[name]+(1.0/16.0)*d
            assert raw.tobytes()==item["raw_return"].tobytes()
            candidate=np.clip(raw,-bound,bound)
            assert candidate.tobytes()==projected[name]["projected"].tobytes()==after[name].tobytes()
            changed_counts[name]=int(np.count_nonzero(before[name].view(np.uint64)!=after[name].view(np.uint64)))
            clipped_counts[name]=int(np.count_nonzero(raw.view(np.uint64)!=candidate.view(np.uint64)))
            inner_products[name]=float(np.sum(g*d))
        assert sum(g.size for g in gradients.values())==16255
        assert sum(inner_products.values())==directions["joint_unprojected_directional_derivative"]==result["direction_report"]["joint_unprojected_directional_derivative"]
        for c in result["proposal_changes"]:
            assert c["changed_words"]==changed_counts[c["name"]] and c["clipped_words"]==clipped_counts[c["name"]]
        assert result["work"]["new_parameter_blocks_selected"]==11
        assert result["work"]["new_parameter_blocks_with_changed_words"]==sum(v>0 for v in changed_counts.values())
        def context_ce(values):
            terms=[-math.log(2)-4*v for v in values];pivot=max(terms)
            return -(pivot+math.log(math.fsum(math.exp(t-pivot) for t in terms)))/4
        for phase,(endpoint,report_json) in enumerate(zip(hard_endpoints,hard_json,strict=True)):
            global_value=endpoint["global"];locals_=endpoint["objectives"]
            info=checkpoints["before" if phase==0 else "after"]
            for m in endpoint["metadata"]:
                assert m["actuator_identity"]==info["actuator_identity"] and m["critic_owner_identity"]==info["critic_identity"]
                assert m["base_identity"]==checkpoints["frozen_base_identity"] and m["kernel_identity"]==checkpoints["frozen_kernel_identity"]
            assert global_value["recursive_NDU"]==report_json["recursive_NDU"]
            assert global_value["external_CE"]==report_json["external_CE"]
            for key,local_key in (("recursive_NDU","recursive_ndu"),("external_CE","machine_raw_log_external_ce")):
                assert abs(context_ce([v[local_key] for v in locals_])-global_value[key])<=1e-14
            for mask in range(16):
                actual=global_value["static_comparators"][mask]["value"]
                assert actual==report_json["constant_static_values"][mask]
                assert abs(context_ce([v["static_values"][mask] for v in locals_])-actual)<=1e-14
            best=max(range(16),key=lambda mask:(global_value["static_comparators"][mask]["value"],-mask))
            assert best==report_json["best_static_development_diagnostic"]
            top=report_json["constant_static_values"][best]
            assert report_json["external_CE"]-top==report_json["CE_minus_best_static"]
            assert report_json["recursive_NDU"]-top==report_json["NDU_minus_best_static"]
            if phase:
                assert locals_[0]["fees"]==hard_endpoints[0]["objectives"][0]["fees"]
                assert locals_[1]["fees"]==hard_endpoints[0]["objectives"][1]["fees"]
        assert hard_quality_checks==384
        for phase,label in enumerate(("before","after")):
            g=hard_endpoints[phase]["global"]
            assert g["recursive_NDU"]==result[label+"_hard_recursive_NDU"]
            assert g["external_CE"]==result[label+"_hard_external_CE"]
            assert max(v["value"] for v in g["static_comparators"])==result[label+"_best_static"]
        assert hard_json[1]["recursive_NDU"]-hard_json[0]["recursive_NDU"]==result["hard_recursive_NDU_gain"]
        assert hard_json[1]["external_CE"]-hard_json[0]["external_CE"]==result["hard_external_CE_gain"]
        assert hard_json[1]["CE_minus_best_static"]==result["after_CE_minus_best_static"]

        export_root=Path(args.output).parent;exports={}
        def export_json(name,value):
            def extra(x):
                if isinstance(x,np.generic):return x.item()
                if isinstance(x,np.ndarray):return {"dtype":x.dtype.str,"shape":list(x.shape),"raw_hex":x.tobytes().hex()}
                if isinstance(x,bytes):return {"bytes_hex":x.hex()}
                if isinstance(x,Fraction):return {"numerator":x.numerator,"denominator":x.denominator}
                raise TypeError(type(x).__name__)
            data=(json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False,default=extra)+"\n").encode()
            path=export_root/name
            with path.open("xb") as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
            assert path.read_bytes()==data
            exports[name]={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
        for name,values in (("GRADIENTS_NEW11.npz",gradients),("DIRECTIONS_NEW11.npz",directions["directions"])):
            path=export_root/name
            with path.open("xb") as stream:
                np.savez(stream,**values);stream.flush();os.fsync(stream.fileno())
            with np.load(path,allow_pickle=False) as saved:
                assert set(saved.files)==set(names)
                for key in names:assert saved[key].tobytes()==values[key].tobytes()
            exports[name]=pin_stream(path)
        export_json("NATIVE_WIRE_RECORDS.json",{"schema":"ndu.once.original-native-wire-export.v1",
            "archive":observed,"requests":[numeric_requests[i] for i in range(1,43)],
            "returns":[numeric_returns[i] for i in range(1,43)],"terminal":terminals[0]})
        export_json("EXPOSED_TARGET_RETURN.json",{"schema":"ndu.once.validated-exposed-target-export.v1",
            "archive":observed,"source_manifest_sha256":result["new_source_manifest_sha256"],
            "value":target_return,"target_return_digest":result["target_cache"]["target_return_digest"],
            "binding":binding,"binding_identity":result["target_cache"]["binding_identity"],
            "source_pins":target_request["source_pins"],
            "source_pins_identity":result["target_cache"]["source_pins_identity"],
            "current_private_target_source_reads":0,"original_source_reads_retained_not_erased":True,
            "two_closed_joint_generation_seals":result["target_cache"]["generation_seals"]})
        export_json("FIXED_TERMINAL_DEFINITION.json",{"schema":"ndu.once.validated-terminal-export.v1",
            "archive":observed,"definition":definition,"terminal_definition_identity":tid,
            "binding_identities":result["target_binding_identities"],
            "alignment_return":binding_return,"candidate_realign":False})
        export_json("EXPORT_MANIFEST.json",{"schema":"ndu.once.readback-export-manifest.v1",
            "original_archive":observed,"files":dict(exports),"new_model_or_native_calls":0,
            "new_target_source_reads":0,"new_original_codec_calls":0})
    assert pin_stream(archive)==observed
    answer={"schema":"ndu.mm4.actual-SSE-once.independent-readback.v1","passed":True,
        "archive":observed,"archive_members":len(members),
        "all_members_length_sha_crc_verified":True,
        "content_addressed_blobs_verified":len(index["blobs"]),
        "logical_records_byte_verified":len(index["entries"]),
        "selected_full_typed_graphs":len(typed_selected),
        "native_requests":len(numeric_requests),"native_returns":len(numeric_returns),
        "native_commands":commands,"native_terminal_verified":True,
        "full_typed_gradient_blocks_verified":11,"updated_parameter_words":16255,
        "gradient_normalization_projection_checkpoint_chain_verified":True,
        "changed_words":changed_counts,"clipped_words":clipped_counts,
        "terminal_directional_FD_recomputed":16,"positive_negative_input_arrays_verified":32,
        "maximum_terminal_FD_error":max(c["absolute_error"] for c in fd_records),
        "exact_hard_modal_quality_comparisons":hard_quality_checks,
        "hard_outputs_codec_replayed":False,"hard_quantities_use_retained_decoded_words":True,
        "same_owner_static_context_CE_recomputed":32,
        "before_smooth_recursive_NDU":result["before_smooth_recursive_NDU"],
        "after_smooth_recursive_NDU":result["after_smooth_recursive_NDU"],
        "smooth_gain":result["smooth_recursive_NDU_gain"],
        "hard_NDU_gain":result["hard_recursive_NDU_gain"],
        "hard_CE_gain":result["hard_external_CE_gain"],
        "after_CE_minus_same_owner_best_static":result["after_CE_minus_best_static"],
        "base_kernel_identities_fixed_in_both_endpoints":True,
        "all_old23_raw_freeze_guard_is_source_enforced":True,
        "all_post_old23_words_independently_reconstructed":False,
        "unchanged_target_binding_and_return_digest_verified":True,
        "exports":exports,"elapsed_seconds":time.monotonic()-start,
        "new_scientific_forward_reverse_calls":0,"new_private_target_source_reads":0,
        "new_original_codec_calls":0,"live_classes_restored":0,"automatic_retry":False}
    data=(json.dumps(answer,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with Path(args.output).open("xb") as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    assert Path(args.output).read_bytes()==data
    print(json.dumps(answer,sort_keys=True),flush=True)
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--parent-source", required=True)
    parser.add_argument("--archive", required=True)
    parser.add_argument("--archive-report", required=True)
    parser.add_argument("--archive-bytes", required=True, type=int)
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--output", required=True)
    main(parser.parse_args())
