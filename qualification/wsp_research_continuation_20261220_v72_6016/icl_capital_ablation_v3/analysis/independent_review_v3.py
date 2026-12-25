"""Offline review only: saved outputs, no model/tokenizer/optimizer/network calls."""
from __future__ import annotations
import argparse, ast, hashlib, io, json, math, re, struct, time, traceback, unicodedata, zipfile
from collections import defaultdict
from pathlib import Path
from typing import Sequence
ROOT = Path(__file__).resolve().parents[1]
ARMS = [f"subset_{i:03b}" for i in range(8)] + ["adam32_lr001"]
FORMATS = ["train", "qa", "arrow", "word_answer"]
NAMES = [f"model.layers.14.mlp.{x}_proj.weight" for x in ("gate", "up", "down")]
EPS, TINY = 2.0**-23, 2.0**-126

def sha(raw): return hashlib.sha256(raw).hexdigest()
def encoded(v): return (json.dumps(v, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")) + "\n").encode()
def read_json(p): return json.loads(p.read_bytes())
def jsonl(p):
    b = p.read_bytes()
    assert not b or b.endswith(b"\n"), ("incomplete_jsonl", p.name)
    return [json.loads(x) for x in b.splitlines()]
def floats(b):
    assert len(b) % 4 == 0
    x = struct.unpack("<" + str(len(b)//4) + "f", b)
    assert all(math.isfinite(v) for v in x)
    return x
def pin(p):
    b = p.read_bytes()
    return {"name": p.name, "bytes": len(b), "sha256": sha(b)}
def full_normalize(text):
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r'[\.\,\;\:\!\?\"“”‘’]+$', "", text.strip().lower()).strip()
    return text.strip("'\"")
def load_author(z, runtime):
    s = z.read("author/wsp/common.py").decode()
    assert sha(s.encode()) == "cec3da158c1e73fb9688c2aa313e82f991f992d9ec52e2bd25e33df2d984db88"
    tree = ast.parse(s)
    fs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in {"normalize", "is_correct"}]
    assert len(fs) == 2 and {n.name for n in fs} == {"normalize", "is_correct"}
    pins = {n.name: sha(ast.get_source_segment(s, n).encode()) for n in fs}
    assert all(runtime["author_functions"][k] == v for k,v in pins.items())
    env = {"re": re, "unicodedata": unicodedata, "Sequence": Sequence}
    exec(compile(ast.Module(body=fs, type_ignores=[]), "pinned-pure-scorer", "exec"), env)
    n = next(n for n in tree.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "TEMPLATES" for t in n.targets))
    templates = ast.literal_eval(n.value)
    assert list(templates) == FORMATS
    return env["normalize"], env["is_correct"], templates, pins

def generation_review(art, result, split, normalize, scorer, templates):
    rows, fragments = [], {}
    for i in range(4):
        name = f"GENERATIONS_{i:02d}.jsonl"
        part = jsonl(art/name); fragments[name] = len(part); rows.extend(part)
    expected = {(a,t,"test") for a in ARMS for t in FORMATS}
    expected |= {("restored_after_"+a,"train","test") for a in ARMS}
    groups, seen, audited = defaultdict(list), set(), []
    for r in rows:
        key = (r["condition"],r["template"],r["split"])
        identity = key+(r["row"],)
        assert key in expected and identity not in seen
        seen.add(identity)
        x, answers = split["test"][r["row"]]
        assert (r["input"],r["answers"]) == (x,answers)
        assert r["prompt"] == templates[key[1]][0].format(x=x)
        assert r["batch_start"] == 32*(r["row"]//32)
        assert 1 <= len(r["input_ids"]) == len(r["attention_mask"]) <= 64
        assert set(r["attention_mask"]) <= {0,1} and r["attention_mask"] == sorted(r["attention_mask"])
        assert 1 <= len(r["generated_suffix_ids"]) <= 8
        assert all(type(t) is int and 0 <= t < 151936 for t in r["input_ids"]+r["generated_suffix_ids"])
        primary, normalized = bool(scorer(r["decoded_raw"],answers)), normalize(r["decoded_raw"])
        assert type(r["correct"]) is bool and r["correct"] == primary and r["normalized"] == normalized
        first = normalized in [normalize(a) for a in answers]
        full = full_normalize(r["decoded_raw"]) in [full_normalize(a) for a in answers]
        assert not first or primary
        assert not full or first
        a = {"condition":key[0],"template":key[1],"split":key[2],"row":r["row"],"input":x,
             "primary":primary,"strict_first_line_alias":first,"strict_full_generation_alias":full,
             "normalized":normalized,"full_normalized":full_normalize(r["decoded_raw"])}
        audited.append(a); groups[key].append((r,a))
    assert len(rows) == len(seen) == 5130 and set(groups) == expected
    summaries = []
    for key in sorted(expected):
        pairs = groups[key]
        assert [r["row"] for r,_ in pairs] == list(range(114))
        correct = sum(a["primary"] for _,a in pairs)
        metric = result["metrics"]["/".join(key)]
        assert (metric["correct"],metric["rows"],metric["accuracy"]) == (correct,114,correct/114)
        first = sum(a["strict_first_line_alias"] for _,a in pairs)
        full = sum(a["strict_full_generation_alias"] for _,a in pairs)
        summaries.append({"condition":key[0],"template":key[1],"rows":114,"primary_correct":correct,
            "strict_first_line_correct":first,"strict_full_generation_correct":full,"primary_prefix_only_correct":correct-first,
            "padded_prompt_token_slots":sum(len(r["input_ids"]) for r,_ in pairs),
            "nonpadding_prompt_tokens":sum(sum(r["attention_mask"]) for r,_ in pairs),
            "generated_suffix_token_slots":sum(len(r["generated_suffix_ids"]) for r,_ in pairs)})
    paired, factorial = {}, {}
    factors = {i:{j for j in range(3) if f"{i:03b}"[j] == "1"} for i in range(8)}
    for template in FORMATS:
        by_arm = {a:[r for r,_ in groups[(a,template,"test")]] for a in ARMS}
        base = by_arm["subset_000"]; paired[template] = {}
        for arm in ARMS:
            actual = by_arm[arm]
            f = {"correct":sum(r["correct"] for r in actual),"rows":114,
                "gain_vs_base_rows":[i for i,(a,b) in enumerate(zip(base,actual)) if not a["correct"] and b["correct"]],
                "regression_vs_base_rows":[i for i,(a,b) in enumerate(zip(base,actual)) if a["correct"] and not b["correct"]],
                "normalized_output_agreement_with_base":sum(a["normalized"] == b["normalized"] for a,b in zip(base,actual))}
            assert f == result["metrics"]["paired_formats"][template][arm]
            paired[template][arm] = f
        terms = {}
        for mask in range(1,8):
            selected = [i for i in range(8) if factors[i].issubset(factors[mask])]
            values = [sum((-1)**(len(factors[mask])-len(factors[i]))*int(by_arm[f"subset_{i:03b}"][row]["correct"]) for i in selected) for row in range(114)]
            rec = {"per_row_integer_difference":values,"count_numerator":sum(values),"accuracy_denominator":114}
            assert rec == result["metrics"]["eight_subset_finite_differences"][template]["differences"][f"{mask:03b}"]
            terms[f"{mask:03b}"] = rec
        for mask in range(8):
            for row in range(114):
                v = int(base[row]["correct"]) + sum(terms[f"{s:03b}"]["per_row_integer_difference"][row] for s in range(1,8) if factors[s].issubset(factors[mask]))
                assert v == int(by_arm[f"subset_{mask:03b}"][row]["correct"])
        factorial[template] = terms
    fields = ("input","answers","prompt","input_ids","attention_mask","generated_suffix_ids","decoded_raw","normalized","correct")
    base = [r for r,_ in groups[("subset_000","train","test")]]
    for arm in ARMS:
        restored = [r for r,_ in groups[("restored_after_"+arm,"train","test")]]
        assert all(all(a[k] == b[k] for k in fields) for a,b in zip(base,restored))
    return rows,audited,{"rows":len(rows),"groups":len(groups),"fragments":fragments,"metrics":summaries,
        "paired":paired,"eight_subset_differences":factorial,"nine_restored_114_sequences_and_token_ids_exact":True}

def model_review(art,result,z):
    raw_initial = (art/"MODEL_BEFORE.json").read_bytes()
    assert raw_initial == (art/"MODEL_FINAL.json").read_bytes()
    initial = json.loads(raw_initial)
    assert initial["canonical_parameter_manifest_sha256"] == "391f1d1d5d2e6930719cf3bd8f7c24799837b15403a725b3560179a500475ca1"
    def check(v):
        rs = v["parameters"]
        assert len(rs) == len({r["name"] for r in rs}) == 290
        assert sum(r["numel"] for r in rs) == v["unique_numel"] == 494032768
        assert sum(r["bytes"] for r in rs) == v["unique_raw_bytes"] == 1976131072
        assert all(r["dtype"] == "torch.float32" and r["bytes"] == 4*r["numel"] and math.prod(r["shape"]) == r["numel"] for r in rs)
        assert sha(encoded(rs)) == v["canonical_parameter_manifest_sha256"]
        assert v["aliases"] == initial["aliases"] and v["buffers"] == initial["buffers"]
    check(initial)
    before = {r["name"]:r for r in initial["parameters"]}
    states = jsonl(art/"MODEL_STATES.jsonl"); assert len(states) == 18
    manifests = []
    for i,arm in enumerate(ARMS):
        active,restored = states[2*i:2*i+2]
        assert active["event"] == restored["event"] == "FULL_PARAMETER_MANIFEST"
        assert active["arm"] == restored["arm"] == arm
        assert active["stage"] == "active_before_quality_measurements" and restored["stage"] == "restored_before_generation_recheck"
        check(active["identity"]); assert restored["identity"] == initial
        allowed = set(NAMES) if arm == "adam32_lr001" else {n for n,b in zip(NAMES,arm[-3:]) if b == "1"}
        changed = []
        for r in active["identity"]["parameters"]:
            name = r["name"]
            if name in allowed:
                assert r["non_edit_bytes_sha256"] == before[name]["sha256"]
                assert all(r[k] == before[name][k] for k in ("name","shape","dtype","numel","bytes"))
                if r["sha256"] != before[name]["sha256"]: changed.append(name)
            else: assert r == before[name]
        manifests.append({"arm":arm,"allowed":sorted(allowed),"changed_hashes":changed,"support_exterior_hashes_match":True,"restored_full_manifest_exact":True})
    edits = jsonl(art/"EDIT.jsonl"); final = edits[-1]
    assert final["event"] == "FINAL_MANIFEST" and final["delta_words"] == 2688
    assert final["new_parameters"] == 0 and final["architecture_changed"] is False
    stages = [r for r in edits if r["event"] == "SLICE_STAGE"]
    assert [r["stage"] for r in stages] == ["before","delta"]+[a+s for a in ARMS for s in ("/active","/restored")]
    assert final["stages"] == [{k:v for k,v in r.items() if k != "event"} for r in stages]
    raw = (art/"EDIT_SLICES.bin").read_bytes(); assert len(raw) == 215040
    buffers = {}
    for i,r in enumerate(stages):
        assert r["offset"] == i*10752 and r["bytes"] == 10752
        assert [v["name"] for v in r["slices"]] == NAMES
        for j,v in enumerate(r["slices"]):
            assert v["offset"] == i*10752+j*3584 and v["bytes"] == 3584
            b = raw[v["offset"]:v["offset"]+3584]
            assert sha(b) == v["sha256"] and len(floats(b)) == 896
            buffers[r["stage"],v["name"]] = b
    with zipfile.ZipFile(io.BytesIO(z.read("author/runs/capital_fable_s2/delta.pt"))) as patch:
        storage = [patch.read(n) for n in patch.namelist() if re.search(r"/data/[0-9]+$",n)]
    for n in NAMES:
        ids = [i*4864+4234 for i in range(896)] if "down_proj" in n else [4234*896+i for i in range(896)]
        assert final["original_indices"][n] == ids and buffers["delta",n] in storage and struct.pack("<896q",*ids) in storage
    support = []
    for arm in ARMS:
        allowed = set(NAMES) if arm == "adam32_lr001" else {n for n,b in zip(NAMES,arm[-3:]) if b == "1"}
        counts,norms = {},{}
        for n in NAMES:
            old,active = buffers["before",n],buffers[arm+"/active",n]
            assert buffers[arm+"/restored",n] == old
            if arm.startswith("subset_"):
                wanted = b"".join(struct.pack("<f",a+b) for a,b in zip(floats(old),floats(buffers["delta",n]))) if n in allowed else old
                assert active == wanted
            counts[n] = sum(old[i:i+4] != active[i:i+4] for i in range(0,3584,4))
            delta = [b-a for a,b in zip(floats(old),floats(active))]
            norms[n] = {"l2_f64":math.sqrt(math.fsum(v*v for v in delta)),"max_abs":max(map(abs,delta))}
        metric = result["metrics"][arm+"/support"]
        assert metric["declared_scalar_support"] == 896*len(allowed) and metric["actual_changed_stored_words"] == sum(counts.values())
        for item in metric["slices"]:
            n = item["name"]
            assert item["changed_stored_f32_words"] == counts[n] and item["allowed"] == (n in allowed)
            assert math.isclose(item["actual_delta_l2_f64_diagnostic"],norms[n]["l2_f64"],rel_tol=1e-12,abs_tol=1e-15)
            assert item["actual_delta_max_abs_f64_diagnostic"] == norms[n]["max_abs"]
        support.append({"arm":arm,"declared_support":896*len(allowed),"changed_words":counts,"actual_delta_norms":norms,"restored_slice_bytes_exact":True})
    return buffers,{"full_manifests_reviewed":20,"unique_parameters":494032768,"initial_final_files_byte_identical":True,
        "initial_manifest_file_sha256":sha(raw_initial),"alias_and_buffer_identity_preserved":True,"manifests":manifests,
        "raw_slice_bytes":len(raw),"per_arm_support":support,
        "limit":"Full checkpoint identity uses cloud per-tensor manifests, not local raw 1.98GB. Downloaded slice bytes are independently checked."}

def training_review(art,split,templates,buffers,result):
    groups = defaultdict(list)
    for r in jsonl(art/"TRAINING.jsonl"): groups[r["event"]].append(r)
    reference_path = ROOT/"analysis/V2_TRAIN16_PROMPT_TOKEN_REFERENCE.json"
    assert sha(reference_path.read_bytes()) == "02b1150349de577db0a9c47f2bfd1bdff031951536dfb345b27916a51edc7a58"
    references = read_json(reference_path)["rows"]
    assert len(groups["FROZEN_TEACHER_BATCH"]) == len(groups["FIXED_OPTIMIZER_CREATED"]) == len(groups["TRAINING_COMPLETE"]) == 1
    teacher = groups["FROZEN_TEACHER_BATCH"][0]; width = teacher["shape"][1]
    assert len(teacher["rows"]) == teacher["shape"][0] == 16 and 1 <= width <= 64
    targets = 0
    for i,r in enumerate(teacher["rows"]):
        x,answers = split["train"][i]
        assert r["row"] == i and r["input"] == x and r["canonical_answer"] == answers[0]
        assert r["all_accepted_answers_not_used_as_additional_targets"] == answers
        assert r["prompt"] == templates["train"][0].format(x=x) and r["completion"] == " "+answers[0]
        ids,labels,n = r["input_ids_unpadded"],r["labels_unpadded"],r["prompt_tokens"]
        assert 1 <= n < len(ids) <= width and labels == [-100]*n+ids[n:]
        ref = references[i]
        assert (ref["row"],ref["input"],ref["prompt"]) == (i,x,r["prompt"])
        assert ids[:n] == ref["input_ids_without_left_padding"] and n == len(ref["input_ids_without_left_padding"])
        assert r["supervised_tokens"] == len(ids)-n
        assert teacher["padded_input_ids"][i][:len(ids)] == ids and len(teacher["padded_input_ids"][i]) == width
        assert teacher["attention_masks"][i] == [1]*len(ids)+[0]*(width-len(ids))
        assert teacher["padded_labels"][i] == labels+[-100]*(width-len(ids))
        targets += len(ids)-n
    assert targets == teacher["supervised_tokens_per_step"]
    assert teacher["padding_side"] == "right" and teacher["pad_label"] == -100
    assert teacher["EOS_or_newline_target_added"] is False and teacher["train_examples_only"] is True
    assert teacher["dev_or_test_used_for_training_or_selection"] is False
    opt = groups["FIXED_OPTIMIZER_CREATED"][0]
    wanted = {"steps":32,"lr":.01,"betas":[.9,.999],"eps":1e-8,"weight_decay":0,"amsgrad":False,
        "foreach":False,"fused":False,"maximize":False,"capturable":False,"differentiable":False,
        "decoupled_weight_decay":False,"clip_global_l2_norm":1.,"trainable_leaf_tensors":3,
        "trainable_leaf_scalar_coordinates":2688,"dense_base_model_trainable_parameters":0,
        "learning_rate_selection_or_early_stopping":False}
    assert all(opt[k] == v for k,v in wanted.items())
    for event in ("BACKWARD_BEGIN","BACKWARD_RETURN","OPTIMIZER_BEGIN","OPTIMIZER_RETURN","STEP_COMPLETE"):
        assert [r["step"] for r in groups[event]] == list(range(1,33))
        if event != "STEP_COMPLETE": assert [r["ordinal"] for r in groups[event]] == list(range(1,33))
    raw = (art/"TRAINING_STATE.bin").read_bytes(); assert len(raw) == 2064384
    stages = ["parameters_before","gradient_before_clip","gradient_used","parameters_after","adam_first_moment","adam_second_moment"]
    assert [(r["step"],r["stage"]) for r in groups["RAW_TRAINING_STATE"]] == [(i,s) for i in range(1,33) for s in stages]
    states,cursor = {},0
    for r in groups["RAW_TRAINING_STATE"]:
        assert [v["name"] for v in r["slices"]] == NAMES
        for v in r["slices"]:
            assert v["offset"] == cursor and v["bytes"] == 3584
            body = raw[cursor:cursor+3584]
            assert sha(body) == v["sha256"] and len(floats(body)) == 896
            states[r["step"],r["stage"],v["name"]] = body; cursor += 3584
    assert cursor == len(raw)
    diagnostics = {n:{"coordinates":0,"max_abs_error":0.,"max_bound_ratio":0.} for n in ("norm","clip","first_moment","second_moment","parameter_update")}
    def compare(kind,actual,ideal,bound):
        error = abs(actual-ideal)
        assert math.isfinite(actual) and math.isfinite(ideal) and error <= bound, ("numeric_diagnostic",kind,actual,ideal,bound)
        d = diagnostics[kind]; d["coordinates"] += 1
        d["max_abs_error"] = max(d["max_abs_error"],error)
        d["max_bound_ratio"] = max(d["max_bound_ratio"],error/bound)
    for step in range(1,33):
        r = groups["STEP_COMPLETE"][step-1]; norm = r["gradient_global_l2_before_clip"]
        assert struct.pack("<f",norm).hex() == r["gradient_norm_f32_hex"]
        assert struct.pack("<f",r["loss_before_update"]).hex() == r["loss_f32_hex"]
        assert r["teacher_examples"] == 16 and r["teacher_supervised_tokens"] == targets
        gradients = [x for n in NAMES for x in floats(states[step,"gradient_before_clip",n])]
        norm64 = math.sqrt(math.fsum(x*x for x in gradients))
        compare("norm",norm,norm64,32*EPS*max(norm,norm64)+TINY)
        coefficient = min(1.,1./(norm+1e-6))
        for n in NAMES:
            old_raw = states[step,"parameters_before",n]
            assert old_raw == (buffers["before",n] if step == 1 else states[step-1,"parameters_after",n])
            old,grad,used,new,m,v = [floats(states[step,s,n]) for s in stages]
            pm = (0.,)*896 if step == 1 else floats(states[step-1,"adam_first_moment",n])
            pv = (0.,)*896 if step == 1 else floats(states[step-1,"adam_second_moment",n])
            for j in range(896):
                ideal = grad[j]*coefficient
                compare("clip",used[j],ideal,8*EPS*max(abs(used[j]),abs(ideal))+TINY)
                compare("first_moment",m[j],.9*pm[j]+.1*used[j],8*EPS*(abs(pm[j])+abs(used[j]))+TINY)
                compare("second_moment",v[j],.999*pv[j]+.001*used[j]**2,8*EPS*(abs(pv[j])+used[j]**2)+TINY)
                assert v[j] >= 0
                update = .01*(m[j]/(1-.9**step))/(math.sqrt(v[j]/(1-.999**step))+1e-8)
                compare("parameter_update",new[j],old[j]-update,32*EPS*(abs(old[j])+abs(update))+TINY)
            if step == 32: assert states[step,"parameters_after",n] == buffers["adam32_lr001/active",n]
    forward = groups["TEACHER_FORWARD_RETURN"]
    tags = ["actual_original_baseline","functional_initial"]+[f"adam_step_{i:02d}" for i in range(1,33)]+["functional_final","committed_final"]
    assert [r["tag"] for r in forward] == tags
    assert forward[0]["identity"] == forward[1]["identity"] and forward[-2]["identity"] == forward[-1]["identity"]
    for r in forward:
        assert struct.pack("<f",r["loss"]).hex() == r["loss_f32_hex"]
        assert r["gradient_enabled"] == r["tag"].startswith("adam_step_") and r["supervised_tokens"] == targets
        assert r["functional_weights"] == (r["tag"] not in {"actual_original_baseline","committed_final"})
    metric = result["metrics"]["training"]
    assert metric["initial_loss"] == groups["STEP_COMPLETE"][0]["loss_before_update"] and metric["final_loss"] == forward[-1]["loss"]
    assert metric["steps"] == 32 and metric["lr"] == .01
    return forward,{"teacher_examples":16,"supervised_tokens_per_step":targets,"teacher_forwards":36,
        "backwards":32,"optimizer_steps":32,"raw_state_bytes":len(raw),"raw_state_vectors":576,
        "teacher_prompt_token_prefixes_match_saved_V2_original_input_ids":True,
        "saved_prompt_reference_sha256":sha(reference_path.read_bytes()),
        "initial_consecutive_committed_parameter_words_match":True,"functional_and_actual_logits_identity_pairs_match":True,
        "numeric_diagnostics":diagnostics,"initial_loss":metric["initial_loss"],"final_loss":metric["final_loss"],
        "steps":groups["STEP_COMPLETE"],
        "limit":"Saved gradients and logits hashes are internally checked. Full-network gradients, tokenization and CE are not independently recomputed."}

def cost_review(art,result,costs,rows,teachers):
    events = jsonl(art/"FORWARDS.jsonl")
    assert len(events)%2 == 0 and len(events)//2 <= 1548
    begins = {}
    for i in range(len(events)//2):
        a,b = events[2*i:2*i+2]
        assert a["event"] == "BEGIN" and b["event"] == "RETURN"
        assert a["ordinal"] == b["ordinal"] == i+1 and a["phase"] == b["phase"]
        assert a["batch_rows"] == a["input_shape"][0] and a["input_token_slots"] == math.prod(a["input_shape"])
        begins[i+1] = a
    batches,used = {},set()
    for r in rows:
        key = (r["condition"],r["template"],r["split"],r["batch_start"])
        interval = (r["forward_first_ordinal"],r["forward_last_ordinal"])
        assert batches.setdefault(key,interval) == interval
        first,last = interval; assert 1 <= last-first+1 <= 8
        phase = "/".join(key[:3])+"/batch"+str(key[3]//32)
        assert all(begins[i]["phase"] == phase and not begins[i]["grad_enabled"] for i in range(first,last+1))
        assert begins[first]["input_shape"][1] == len(r["input_ids"])
        used.update(range(first,last+1))
    assert len(batches) == 180
    tids = set()
    for r in teachers:
        i = r["forward_ordinal"]; assert i not in tids and i not in used; tids.add(i)
        assert begins[i]["phase"] == "teacher/"+r["tag"] and begins[i]["grad_enabled"] == r["gradient_enabled"]
        assert begins[i]["input_shape"][0] == 16 and begins[i]["input_shape"][1] <= 64
    remaining = set(begins)-used-tids; assert len(remaining) == 72
    assert all("/wikitext/" in begins[i]["phase"] and begins[i]["input_shape"] == [1,512] and not begins[i]["grad_enabled"] for i in remaining)
    observed = {"model_forward_started":len(begins),"model_forward_returned":len(begins),
        "input_token_slots_in_forward_calls":sum(r["input_token_slots"] for r in begins.values()),
        "attention_mask_slots_observed":sum(r["attention_mask_slots"] for r in begins.values()),
        "sequence_rows_in_forward_calls":sum(r["batch_rows"] for r in begins.values()),
        "generate_calls_started":180,"generate_calls_returned":180,"generation_sequences_durably_saved":5130,
        "ppl_windows_returned":72,"teacher_forwards_started":36,"teacher_forwards_returned":36,
        "target_backward_started":32,"target_backward_returned":32,"target_optimizer_started":32,"target_optimizer_returned":32,
        "full_parameter_hash_passes_started":20,"full_parameter_hash_passes_returned":20,"training_additional_tokenizer_calls":32}
    assert all(result["operations"][k] == costs["operations"][k] == v for k,v in observed.items())
    assert observed["input_token_slots_in_forward_calls"] <= 437958 and observed["attention_mask_slots_observed"] <= 2807064
    assert observed["sequence_rows_in_forward_calls"] <= 41688
    toy = costs["operations"]["toy_operation_counts"]
    assert toy["toy_cpu_model_forward_started"] == toy["toy_cpu_model_forward_returned"] == 3
    assert toy["toy_cpu_backward_started"] == toy["toy_cpu_backward_returned"] == 2
    assert toy["toy_optimizer_steps"] == toy["target_model_calls"] == 0
    assert costs["gpu_peak_allocated_bytes"] <= 10*1024**3 and costs["gpu_peak_reserved_bytes"] <= 12*1024**3
    assert costs["worker_maxrss_KiB"]*1024 <= 12*1024**3
    wiki = jsonl(art/"WIKITEXT.jsonl"); losses = [r for r in wiki if r["event"] == "LOSS"]
    frozen = [r for r in wiki if r["event"] == "FROZEN_WINDOWS"]
    assert len(losses) == 72 and len(frozen) == 1 and len(frozen[0]["tokens"]) == 12288
    ppl = {}
    for arm in ("subset_000","subset_111","adam32_lr001"):
        ws = sorted((r for r in losses if r["condition"] == arm),key=lambda r:r["window"])
        assert [r["window"] for r in ws] == list(range(24))
        assert all(r["tokens"] == 512 and r["causal_scored_tokens"] == 511 for r in ws)
        assert all(struct.pack("<f",r["loss"]).hex() == r["loss_original_bytes_hex"] for r in ws)
        metric = result["metrics"][arm+"/wikitext"]
        assert [r["loss"] for r in ws] == metric["losses"]
        total = sum(r["loss"] for r in ws); assert total == metric["sum_loss"]
        mean = struct.pack("<f",total/24); assert mean.hex() == metric["mean_tensor_f32_hex"]
        assert struct.pack("<f",metric["perplexity"]).hex() == metric["ppl_tensor_f32_hex"]
        ppl[arm] = {"windows":24,"loss_and_mean_words_match":True,"perplexity":metric["perplexity"],"sum_loss":total,
            "libm_exp_then_f32_bits_equal":struct.pack("<f",math.exp(struct.unpack("<f",mean)[0])).hex() == metric["ppl_tensor_f32_hex"]}
    return {"observed_target_operations":observed,"toy_operations_separate":toy,"generation_forward_calls":len(used),
        "teacher_forward_calls":len(tids),"ppl_forward_calls":len(remaining),"ppl":ppl,
        "memory_and_wall":{k:costs[k] for k in ("worker_wall_seconds","worker_own_cpu_seconds","worker_maxrss_KiB","gpu_peak_allocated_bytes","gpu_peak_reserved_bytes")},
        "downloads":costs["downloads"],"host_forward_timings_are_not_gpu_synchronized":True}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--artifacts",type=Path,required=True); ap.add_argument("--output",type=Path,required=True)
    args = ap.parse_args(); art = args.artifacts.resolve(strict=True); out = args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    wall,cpu = time.perf_counter(),time.process_time()
    inputs = {p.name:pin(p) for p in sorted(art.iterdir()) if p.is_file()}
    try:
        config = read_json(ROOT/"CONFIG_FROZEN.json"); expected = set(config["artifacts"])
        assert set(inputs) == expected and len(expected) == 32
        index = read_json(art/"OUTPUT_INDEX.json")
        assert {r["name"] for r in index["artifacts"]} == expected-{"OUTPUT_INDEX.json"}
        for r in index["artifacts"]:
            assert r["bytes"] == inputs[r["name"]]["bytes"] and r["sha256"] == inputs[r["name"]]["sha256"]
        assert index["count_excluding_index"] == 31 and index["bytes_excluding_index"] == sum(r["bytes"] for r in index["artifacts"])
        assert all(r["bytes"] <= 4*1024**2 for r in inputs.values()) and sum(r["bytes"] for r in inputs.values()) <= 32*1024**2
        result,costs,process = [read_json(art/n) for n in ("RESULT.json","COSTS.json","CLOUD_PROCESS.json")]
        assert read_json(art/"PROTOCOL.json") == read_json(ROOT/"PROTOCOL_FROZEN.json")
        assert result["overall_passed"] is True and process["overall_passed"] is True
        assert result["arms_completed"] == result["arms_requested"] == ARMS
        assert result["status"] == "FIXED_COMPARISON_COMPLETED" and result["failure"] is None
        unused = {f"GENERATIONS_{i:02d}.jsonl" for i in range(1,4) if inputs[f"GENERATIONS_{i:02d}.jsonl"]["bytes"] == 0}
        assert set(process["not_produced_artifacts"]) == unused
        assert {r["name"] for r in index["artifacts"] if r["not_produced"]} == unused
        assert inputs["GENERATIONS_00.jsonl"]["bytes"] > 0
        runtime = read_json(art/"RUNTIME.json")
        assert (runtime["torch"],runtime["cuda"],runtime["numpy"]) == ("2.14.1+cu130","13.0","2.4.6")
        assert read_json(art/"DECODE_LENGTH.json")["max_new_tokens"] == 8
        with zipfile.ZipFile(art/"SOURCE_EVIDENCE.zip") as z:
            assert z.testzip() is None
            for name,wanted in config["worker_sources"].items():
                body = z.read("source/"+name)
                assert len(body) == wanted["bytes"] and sha(body) == wanted["sha256"]
            split = json.loads(z.read("CAPITAL_SPLIT_FROZEN.json"))
            normalize,scorer,templates,pins = load_author(z,runtime)
            rows,audited,generations = generation_review(art,result,split,normalize,scorer,templates)
            buffers,model = model_review(art,result,z)
        teachers,training = training_review(art,split,templates,buffers,result)
        costs_reviewed = cost_review(art,result,costs,rows,teachers)
        before,after = [read_json(art/n) for n in ("MODULES_BEFORE.json","MODULES_AFTER.json")]
        by_path = {r["path"]:r for r in after["files"]}
        assert all(by_path.get(r["path"]) == r for r in before["files"])
        restoration = read_json(art/"RESTORATION.json"); assert restoration == result["restoration"]
        assert all(restoration[k] is True for k in ("attempted","slices_restored","full_parameter_identity_passed","baseline_generation_recheck_passed"))
        assert [r["arm"] for r in restoration["arms"]] == ARMS
        assert all(r["generation_differences"] == [] and r["recheck_rows"] == 114 for r in restoration["arms"])
        assert {p.name:pin(p) for p in sorted(art.iterdir()) if p.is_file()} == inputs
        report = {"schema":"icl-v3-independent-saved-evidence-review-v1","passed":True,
            "primary_scoring_function_sha256":pins,"secondary_metrics_are_descriptive_not_selection":True,
            "generation_review":generations,"model_and_slice_review":model,"training_state_review":training,
            "cost_and_forward_review":costs_reviewed,"explicit_unused_empty_generation_shards":sorted(unused),
            "loaded_module_files_unchanged":True,"inputs_unchanged":True,"inputs":inputs,
            "new_model_forwards":0,"new_backward_calls":0,"new_optimizer_steps":0,"new_tokenizer_calls":0,"network_calls":0,
            "historical_author_search_not_replayed_and_total_discovery_cost_not_matched":True,
            "review_wall_seconds":time.perf_counter()-wall,"review_cpu_seconds":time.process_time()-cpu,
            "script_sha256":sha(Path(__file__).read_bytes()),"audit_plan_sha256":sha((ROOT/"analysis/OFFLINE_AUDIT_PLAN.json").read_bytes())}
        with (out/"INDEPENDENT_GENERATION_AUDIT.jsonl").open("xb") as f:
            for r in audited: f.write(encoded(r))
        (out/"INDEPENDENT_REVIEW_RESULT.json").write_bytes(encoded(report))
        print(json.dumps({"passed":True,"rows":len(rows),"groups":generations["groups"],
            "result_sha256":sha((out/"INDEPENDENT_REVIEW_RESULT.json").read_bytes()),"metrics":generations["metrics"],
            "training_diagnostics":training["numeric_diagnostics"],"costs":costs_reviewed},ensure_ascii=False))
        return 0
    except BaseException as error:
        failure = {"schema":"icl-v3-offline-audit-exception-v1","exception_type":type(error).__name__,"exception":str(error),
            "traceback":traceback.format_exc(),"inputs":inputs,"script_sha256":sha(Path(__file__).read_bytes()),
            "new_model_forwards":0,"new_backward_calls":0,"new_tokenizer_calls":0}
        (out/"REVIEW_FAILURE.json").write_bytes(encoded(failure))
        raise

if __name__ == "__main__":
    raise SystemExit(main())
