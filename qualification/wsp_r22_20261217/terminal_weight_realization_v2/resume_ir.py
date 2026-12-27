"""Restore only stdout-COMPLETE-bound v1 IR; do not reread original302 roles."""
from collections import defaultdict
from fractions import Fraction as F
import hashlib
import math
from pathlib import Path
import re
import struct

def need(ok, message):
    if not ok:
        raise ValueError(message)

def rational(text, core, caps):
    need(type(text) is str and 0 < len(text) <= 8192
         and re.fullmatch(r"-?[0-9]+(?:/[1-9][0-9]*)?", text) is not None,
         "canonical bounded rational text")
    value = F(text)
    need(str(value) == text, "reduced canonical Fraction")
    return core.frac(value, caps)

def stored_rational(text, core, caps):
    value = rational(text, core, caps)
    as_float = float(value)
    need(math.isfinite(as_float) and F(as_float) == value,
         "original stored scalar must remain exact finite F64")
    return value

def atom_table(rows, core, caps, empty=False):
    need(type(rows) is list and len(rows) <= caps["root_atoms"] and (empty or rows),
         "bounded exported atom table")
    table, previous = {}, None
    for pair in rows:
        need(type(pair) is list and len(pair) == 2, "exported payoff/mass pair")
        y, p = (rational(x, core, caps) for x in pair)
        need(p > 0 and y not in table and (previous is None or y > previous),
             "positive, unique, increasing exported atoms")
        table[y] = p; previous = y
    return table

def decode_hidden(document, core, caps):
    need(document["source"] == "Original pinned projected hidden48 bytes; no forward",
         "unchanged hidden provenance label")
    rows = document["active_classes"]
    need(type(rows) is list and len(rows) <= caps["active_classes"], "active hidden extent")
    by_id, member = {}, {}
    last = -1
    for item in rows:
        cid = item["class_id"]
        need(type(cid) is int and cid > last, "increasing original active class ordinals")
        last = cid
        for name in ("CB_key_sha256", "projected_input_sha256"):
            need(type(item[name]) is str and re.fullmatch("[0-9a-f]{64}", item[name]),
                 "bound class/input identity")
        words = item["hidden48"]
        need(words["format"] == "48 little-endian IEEE F64 words"
             and len(words["words_le_hex"]) == 48
             and all(type(w) is str and re.fullmatch("[0-9a-f]{16}",w)
                     for w in words["words_le_hex"]), "whole48 F64 words")
        raw = b"".join(bytes.fromhex(w) for w in words["words_le_hex"])
        need(words["bytes"] == 384 and hashlib.sha256(raw).hexdigest() == words["sha256"]
             and all(math.isfinite(x) for x in struct.unpack("<48d",raw)),
             "finite hidden48 exact extent/SHA")
        pz = item["original_projected_p_z_words_le_hex"]
        need(type(pz) is str and re.fullmatch("[0-9a-f]{32}",pz), "complete cached p/z words")
        p,z = struct.unpack("<2d",bytes.fromhex(pz))
        need(math.isfinite(p) and math.isfinite(z) and 0 <= p <= 1, "finite cached p/z")
        need(type(item["members"]) is list and item["members"], "whole active class membership")
        for pair in item["members"]:
            need(type(pair) is list and len(pair) == 2 and pair[0] in core.WORLDS
                 and type(pair[1]) is int and 0 <= pair[1] < caps["states_per_world"],
                 "bounded original world/row member")
            key = tuple(pair)
            need(key not in member, "active class members cannot duplicate")
            member[key] = cid
        by_id[cid] = item
    return by_id, member

def restore_ir(records, hidden_document, core, ops, caps, check=lambda:None):
    expected = [(w,law) for w in core.WORLDS for law in core.LAWS]
    need(type(records) is list and len(records) == len(expected), "all64 exported roots")
    by_id, membership = decode_hidden(hidden_document,core,caps)
    roots, active, occurrences_total = [], set(), 0
    for record,(world,law) in zip(records,expected,strict=True):
        check()
        need(record["world"] == world and record["law"] == law
             and record["id"] == world+"/"+law, "original64 root order/identity")
        group = ("iid" if world.startswith("iid_") else "ood")+"/"+law
        need(record["group"] == group and record["group_denominator"] == 16,
             "unchanged original group/denominator")
        prefix = atom_table(record["fixed_prefix_atoms"],core,caps,empty=True)
        baseline = atom_table(record["baseline_atoms"],core,caps)
        baseline_risk = {name:rational(record["baseline_risk"][name],core,caps)
                         for name in ("cvar","negative_probability")}
        need(set(record["baseline_risk"]) == set(baseline_risk)
             and core.risk(baseline,caps) == baseline_risk,
             "exported baseline risk reconstructed from whole atom measure")
        old_primary = rational(record["old_T6_primary"],core,caps)
        parts, previous = {}, -1
        for item in record["classes"]:
            cid = item["class_id"]
            need(type(cid) is int and cid > previous and cid in by_id,
                 "unique ordered active root classes")
            previous = cid
            mass = rational(item["mass"],core,caps)
            need(0 < mass <= 1, "positive class incoming mass")
            need([x["action"] for x in item["actions"]] == list(core.ACTIONS)
                 and all(type(x["action"]) is int for x in item["actions"]),
                 "all three terminal action coefficients")
            actions = {}
            for action in item["actions"]:
                a = action["action"]
                table = atom_table(action["weighted_atoms"],core,caps)
                primary = rational(action["stored_primary"],core,caps)
                loss = rational(action["negative_probability"],core,caps)
                need(sum(table.values(),F(0)) == mass and
                     sum((p for y,p in table.items() if y<0),F(0)) == loss,
                     "class action mass and negative probability identity")
                actions[a] = {"atoms":table,"primary":primary,"negative_probability":loss}
            parts[cid] = {"mass":mass,"actions":actions}
            active.add(cid)
        need(sum(prefix.values(),F(0))+sum((p["mass"] for p in parts.values()),F(0))==1,
             "fixed prefix plus whole T6 mass")
        support = set(prefix)
        for part in parts.values():
            for item in part["actions"].values():
                support.update(item["atoms"])
        need([rational(x,core,caps) for x in record["possible_support"]] == sorted(support),
             "whole possible support union")
        core.bounded(len(support),"possible_root_atom_union",caps["root_atoms"])
        rebuilt, rebuilt_old, seen_rows, decoded_occurrences = {}, dict(prefix), set(), []
        reconstructed_old_primary = F(0)
        need(type(record["positive_occurrences"]) is list, "exported occurrence list")
        for occurrence in record["positive_occurrences"]:
            check()
            row, cid, old_action = (occurrence[x] for x in ("row","class_id","old_action"))
            need(type(row) is int and 0 <= row < caps["states_per_world"]
                 and row not in seen_rows and cid in parts
                 and membership.get((world,row)) == cid, "positive occurrence original class membership")
            seen_rows.add(row)
            need(type(old_action) is int and old_action in core.ACTIONS,
                 "occurrence-specific original terminal action")
            d = rational(occurrence["incoming_probability"],core,caps)
            q = stored_rational(occurrence["posterior"],core,caps)
            charge = stored_rational(occurrence["charge"],core,caps)
            need(0 < d <= 1 and 0 <= q <= 1 and charge >= 0,
                 "positive exact occupancy, stored posterior/charge")
            need(set(occurrence["stored_rewards"]) == {"0","4","5"},
                 "all stored terminal rewards, no posterior substitution")
            rewards = {a:stored_rational(occurrence["stored_rewards"][str(a)],core,caps)
                       for a in core.ACTIONS}
            part = rebuilt.setdefault(cid,{"mass":F(0),"actions":{
                a:{"atoms":{},"primary":F(0),"negative_probability":F(0)} for a in core.ACTIONS}})
            part["mass"] += d
            for a in core.ACTIONS:
                core.add(part["actions"][a]["atoms"],ops.atoms(a,q,charge),d)
                part["actions"][a]["primary"] += d*rewards[a]
            core.add(rebuilt_old,ops.atoms(old_action,q,charge),d)
            reconstructed_old_primary += d*rewards[old_action]
            decoded_occurrences.append({"row":row,"class_id":cid,"incoming_probability":d,
                                        "posterior":q,"charge":charge,"old_action":old_action,
                                        "stored_rewards":rewards})
            occurrences_total += 1
            core.bounded(occurrences_total,"positive_occurrences",caps["positive_occurrences"])
        for part in rebuilt.values():
            for item in part["actions"].values():
                item["negative_probability"] = sum((p for y,p in item["atoms"].items() if y<0),F(0))
        need(rebuilt == parts and rebuilt_old == baseline
             and reconstructed_old_primary == old_primary,
             "all exported class atoms/stored-primary/old law rebuilt from occurrences")
        root = {"id":record["id"],"world":world,"law":law,"group":core.GROUPS.index(group),
                "prefix":prefix,"baseline_table":baseline,"baseline_risk":baseline_risk,
                "old_T6_primary":old_primary,"classes":parts,"support":sorted(support),
                "positive_occurrences":decoded_occurrences}
        need(core.export_root(root) == record, "lossless complete exported-root roundtrip")
        roots.append(root)
    need(active == set(by_id), "all and only globally positive classes have hidden exports")
    core.bounded(len(active),"active_classes",caps["active_classes"])
    return {"roots":roots,"active_classes":sorted(active),"terminal_classes":None,
            "positive_occurrence_count":occurrences_total,
            "inactive_class_extension_requires_original_reader":True}

def validate_amendment(protocol, previous, continuation):
    """Only a disclosed resource/canonical-output revision, never science-gate retuning."""
    import copy
    allowed = copy.deepcopy(previous)
    allowed["schema"] = "hepta.wsp.r22.t6-common-cb-policy.protocol.v2-resource-amendment"
    allowed["status"] = "FROZEN_AFTER_V1_TOPOLOGY_BEFORE_ANY_REAL_POLICY_ENUMERATION"
    allowed["output_directory"] = "/home/qian-qi/wsp-r22-t6-cb-policy-ef7f2d66edc9-v2/evidence"
    allowed["caps"]["classes_per_component"] = 10
    allowed["continuation"] = continuation
    need(protocol == allowed and previous["caps"]["classes_per_component"] == 8,
         "only admitted8to10 resource/output/provenance amendment")
    need(continuation["posthoc_development_resource_revision"] is True
         and continuation["strategy_results_seen_before_revision"] is False
         and all(continuation[k] is False for k in
                 ("scientific_gates_changed","candidate_family_changed",
                  "total_tuple_cap_changed","root_check_cap_changed")),
         "explicit post-topology resource revision, no changed science gate")

def read_prior(protocol, io, core, ops, cost, check, raw_emit):
    prior = protocol["continuation"]
    root = Path(prior["prior_evidence_directory"])
    def pinned(name,pin):
        rel=Path(name)
        need(not rel.is_absolute() and ".." not in rel.parts,"bounded prior member")
        check()
        raw=io.read_bound(root/rel,pin,protocol["caps"]["input_role_bytes"])
        cost["prior_v1_files_read"]+=1;cost["prior_v1_bytes_read"]+=len(raw)
        raw_emit("imported_v1/"+name,raw)
        return io.parse(raw)
    complete=pinned("COMPLETE.json",prior["prior_complete"])
    need(complete["manifest"]==prior["prior_manifest"]
         and complete["results"]==prior["prior_result"]
         and complete["status"]=="TOPOLOGY_CAP","stdout-COMPLETE pins both manifest and result")
    manifest=pinned("MANIFEST.json",prior["prior_manifest"])
    pins=manifest["files"]
    need(pins["RESULTS.json"]==prior["prior_result"]
         and manifest["stored_bytes"]==sum(p["bytes"] for p in pins.values()),
         "prior complete evidence index")
    result=pinned("RESULTS.json",prior["prior_result"])
    need(result["source_lock"]==prior["prior_source_lock"]
         and result["protocol"]==prior["prior_protocol"]
         and result["original_source_lock"]==protocol["original_source"]["source_lock"]
         and result["status"]=="TOPOLOGY_CAP" and result["full_IR_admission"] is True
         and result["old_root_laws_verified"]==64
         and result["counts"]==complete["counts"],"same completed v1 qualified source/IR result")
    need(result["new_model_calls"]==result["new_DP_calls"]==result["new_occupancy_calls"]==0
         and all(result["counts"].get(k,0)==0 for k in
                 ("local_tuples_examined","local_root_policy_checks","master_combinations_examined"))
         and result["policy_analysis"]["local_search_complete"] is False,
         "v1 made no policy search or new model call")
    admission=pinned("COMPLETE_IR_ADMISSION.json",pins["COMPLETE_IR_ADMISSION.json"])
    need(admission["rows"]==protocol["dataset"]["world_state_rows"]
         and admission["all_CB_classes"]==protocol["dataset"]["all_CB_classes"]
         and admission["membership_sha256"]==protocol["dataset"]["membership_sha256"]
         and admission["original_input_roles"]==protocol["original_source"]["original_roles"]
         and admission["original_input_bytes"]==protocol["original_source"]["original_bytes"]
         and admission["independent_old_root_replays"]==64,
         "whole original302/CB/old64 admission inherited from sealed v1")
    topology=pinned("TOPOLOGY.json",pins["TOPOLOGY.json"])
    need(topology==result["topology"] and topology["status"]=="TOPOLOGY_CAP"
         and topology["policy_evaluations_started"]==0,"prior exact topology before enumeration")
    records=[pinned(f"private/roots/{i:02d}.json",pins[f"private/roots/{i:02d}.json"])
             for i in range(64)]
    hidden=pinned("private/ACTIVE_CLASS_HIDDEN48.json",pins["private/ACTIVE_CLASS_HIDDEN48.json"])
    old_stats=pinned("RATIONAL_STATISTICS.json",pins["RATIONAL_STATISTICS.json"])
    ir=restore_ir(records,hidden,core,ops,protocol["caps"],check)
    need(len(ir["active_classes"])==result["active_classes"]==64
         and ir["positive_occurrence_count"]==result["positive_occurrences"]==128
         and result["T6_classes"]==protocol["dataset"]["T6_classes_expected"],
         "same sealed active/fixed-class counts")
    new_topology=core.components(ir,protocol["caps"])
    for name in ("components","fixed_roots","total_local_tuples","maximum_root_policy_checks"):
        need(new_topology[name]==topology[name],"same graph under the sole8to10 budget amendment")
    observed=prior["observed_topology"]
    need(len(new_topology["components"])==observed["components"]
         and len(new_topology["fixed_roots"])==observed["fixed_roots"]
         and new_topology["total_local_tuples"]==observed["total_local_tuples"]
         and new_topology["maximum_root_policy_checks"]==observed["maximum_root_policy_checks"],
         "predeclared observed topology identity")
    need(new_topology["status"]=="TOPOLOGY_ADMITTED","only admitted v2 bounded topology")
    stats=core.rational_statistics(ir,protocol["caps"],check)
    need(stats==old_stats,"lossless IR reconstruction preserves all exact numeric statistics")
    return ir,records,hidden,new_topology,stats,{"manifest":manifest,"result":result,
        "complete":complete,"source_directory":str(root),"input_pins":pins}

def native_aggregate_fixture(ir, provenance, core, caps):
    """Small public exact aggregate fixtures; no hidden vectors or per-occurrence data."""
    def scalar(value):
        core.frac(value,caps)
        return {"numerator":str(value.numerator),"denominator":str(value.denominator),
                "numerator_bits":abs(value.numerator).bit_length(),
                "denominator_bits":value.denominator.bit_length(),
                "fits_128x31_integer_domain":
                    max(abs(value.numerator).bit_length(),value.denominator.bit_length())<=3968}
    def origin(ri):
        name=f"private/roots/{ri:02d}.json"
        return {"relative_path":name,"absolute_path":str(Path(provenance["source_directory"])/name),
                **provenance["input_pins"][name]}
    targets=[]
    specs=[("equal_weight64_objective",list(range(64)),64)]
    specs += [(g,[i for i,r in enumerate(ir["roots"]) if core.GROUPS[r["group"]]==g],16)
              for g in core.GROUPS if g.startswith("iid/")]
    for target,indices,divisor in specs:
        constant=-sum((ir["roots"][i]["old_T6_primary"] for i in indices),F(0))/divisor
        terms=[{"target":target,"term":"constant","class_id":None,"action":None,
                "value":constant,"source_roots":indices,
                "formula":f"-sum(old_T6_primary)/{divisor}"}]
        combined=defaultdict(F);support=defaultdict(list)
        for i in indices:
            for cid,part in ir["roots"][i]["classes"].items():
                for action,item in part["actions"].items():
                    combined[(cid,action)]+=item["primary"]/divisor
                    support[(cid,action)].append(i)
        for (cid,action),value in sorted(combined.items()):
            terms.append({"target":target,"term":"class_action","class_id":cid,"action":action,
                          "value":value,"source_roots":support[(cid,action)],
                          "formula":f"sum(class.actions[action].stored_primary)/{divisor}"})
        targets.extend(terms)
    def rank(item):
        value=item["value"]
        return (-max(abs(value.numerator).bit_length(),value.denominator.bit_length()),
                item["target"],0 if item["term"]=="constant" else 1,
                -1 if item["class_id"] is None else item["class_id"],
                -1 if item["action"] is None else item["action"])
    def export(item):
        return {k:v for k,v in item.items() if k not in ("value","source_roots")} | {
            "rational":scalar(item["value"]),
            "original_IR_sources":[origin(i) for i in item["source_roots"]],
        }
    global_item=min([x for x in targets if x["target"]=="equal_weight64_objective"],key=rank)
    iid_item=min([x for x in targets if x["target"].startswith("iid/")],key=rank)
    baselines=[{"root":r["id"],"Pnegative":scalar(r["baseline_risk"]["negative_probability"]),
                "lower_CVaR_1_20":scalar(r["baseline_risk"]["cvar"]),"original_IR_source":origin(i)}
               for i,r in enumerate(ir["roots"])]
    return {"schema":"hepta.wsp.r22.public-aggregate-rational-fixture.v1",
            "selection":"Maximum max(abs(numerator).bit_length,denominator.bit_length), then fixed target/constant/class/action ordering; never selected by policy quality",
            "max_global_coefficient_including_constant":export(global_item),
            "max_IID_coefficient_including_constant":export(iid_item),
            "original64_baseline_pairs":baselines,
            "no_features_or_weights_included":True,"model_calls":0,
            "native_execution_performed":False,"weight_realization_claimed":False,
            "scope":"Exact aggregate development-input fixtures; not all-network native NDU or solver qualification"}

