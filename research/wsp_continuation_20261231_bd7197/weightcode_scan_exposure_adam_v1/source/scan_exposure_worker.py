"""Post-publication SCAN teacher-exposure Adam, one fixed execution.

This is a mini-batch adaptation, NOT the unchanged SG.adam_checkpoints routine.
Official SG.rebuild/token_loss, Transformer export and NumPy forward stay intact.
No test gold is constructed until both fixed trajectories and eight snapshots
are durable. All teacher predictions come from the original unedited parent.
"""
from __future__ import annotations
import argparse, ast, dataclasses, hashlib, json, math, os, pathlib, signal, sys, time, traceback
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import once_common as C

LR_VALUES = (1e-3, 1e-2)
STEPS = (10, 30, 100, 300)
EDIT_NAMES = ("tok_emb.weight", "head.weight", "head.bias")
GRAMMAR_U = ["walk", "look", "run", "jump"]


def _commands():
    vs = []
    for d in GRAMMAR_U + ["turn"]:
        for dirn in ["left", "right"]:
            vs += [d + " opposite " + dirn, d + " around " + dirn, d + " " + dirn]
    vs += GRAMMAR_U
    ss = []
    for v in vs:
        ss += [v, v + " twice", v + " thrice"]
    cs = list(ss)
    for a in ss:
        for b in ss:
            cs.append(a + " and " + b)
            cs.append(a + " after " + b)
    return cs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--config-sha256", required=True)
    ap.add_argument("--deadline", type=float, required=True)
    args = ap.parse_args()
    started = time.monotonic()
    C.need(math.isfinite(args.deadline) and 0 < args.deadline-started <= C.SUCCESS_S,
           "absolute worker deadline")
    def limit_signal(signum, frame):
        raise TimeoutError("WORKER_SIGNAL_%d" % signum)
    for sig in (signal.SIGALRM, signal.SIGTERM, signal.SIGINT, signal.SIGXCPU):
        signal.signal(sig, limit_signal)
    signal.setitimer(signal.ITIMER_REAL, max(.001, args.deadline-time.monotonic()))
    signal.pthread_sigmask(signal.SIG_UNBLOCK,
                          {signal.SIGALRM, signal.SIGTERM, signal.SIGINT, signal.SIGXCPU})
    c, config_desc, review = C.config_load(args.config, args.config_sha256)
    C.runtime_verify(c)
    root = pathlib.Path(c["execution_root"])
    C.need(root.is_dir() and (root/"OWNER_INTENT.json").is_file(), "owner intent")
    out = root/"outputs"
    out.mkdir(mode=0o700)
    C.fsync_dir(root)
    events = (out/"EVENTS.jsonl").open("x", encoding="utf-8")
    counts = {k: 0 for k in (
        "numpy_forward_attempts", "numpy_forward_returns", "numpy_forward_rows",
        "numpy_internal_chunks_source_inferred_completed",
        "teacher_rows_completed", "teacher_batches_completed",
        "parity_attempts", "parity_returns", "torch_manual_seed_calls",
        "torch_model_rebuild_attempts", "torch_model_rebuild_returns",
        "evidence_loader_attempts", "evidence_loader_returns", "evidence_cache_replay_calls",
        "shuffle_generators_created", "shuffle_permutation_attempts", "shuffle_permutation_returns",
        "fit_calls_attempted", "fit_calls_returned",
        "train_forward_attempts", "train_forward_returns", "train_forward_rows",
        "backward_attempts", "backward_returns", "optimizer_step_attempts", "optimizer_step_returns",
        "gradient_mask_applications", "checkpoint_forward_attempts",
        "checkpoint_forward_returns", "checkpoint_forward_rows",
        "gradient_diagnostics_saved", "adam_snapshots_returned", "adam_snapshots_persisted",
        "adam_snapshots_evaluated", "coordinate_archives_saved", "prediction_archives_saved",
        "npz_archives_saved", "test_builder_attempts", "test_builder_returns",
        "reference_child_evaluated", "base_evaluated")}
    result_desc = None
    failure = None
    base_identity = {}
    completed_arms = []
    current_tag, phase = "base", "load"
    forwarded, fitted, diagnostics, trajectories = [], [], [], []
    def due():
        C.need(time.monotonic() < args.deadline, "absolute scientific deadline")
    def event(kind, **fields):
        C.json_event(events, {"event": kind, "phase": phase,
                             "elapsed_s": time.monotonic()-started, **fields})
    try:
        frozen, roles, before = C.verify_inputs(c["input_freeze"])
        C.need(frozen["layout"] == c["layout"] and frozen["complete_input_closure"] is True,
               "input layout and closure")
        repo = pathlib.Path(c["layout"]["repository_root"])
        hf = pathlib.Path(c["layout"]["hf_root"])
        raw = pathlib.Path(c["layout"]["scan_raw_root"])
        inst = hf/"weights"/"instances"/"ncc5c260f"
        C.need(roles["base_npz"]["path"] == str(inst/"model.npz") and
               roles["forward"]["path"] == str(inst/"forward.py") and
               roles["forward"]["sha256"] == C.FORWARD_SHA and
               roles["final_program"]["sha256"] == C.PROGRAM_SHA, "fixed source roles")
        # Compare only syntax here. Never import or call the original update().
        original_text = pathlib.Path(roles["final_program"]["path"]).read_bytes()
        C.need(hashlib.sha256(original_text).hexdigest() == C.PROGRAM_SHA, "program bytes")
        original_ast = ast.parse(original_text)
        local_ast = ast.parse(pathlib.Path(__file__).read_bytes())
        original_fn = [n for n in original_ast.body if isinstance(n, ast.FunctionDef)
                       and n.name == "_commands"]
        local_fn = [n for n in local_ast.body if isinstance(n, ast.FunctionDef)
                    and n.name == "_commands"]
        C.need(len(original_fn) == len(local_fn) == 1 and
               ast.dump(original_fn[0], include_attributes=False) ==
               ast.dump(local_fn[0], include_attributes=False), "byte-derived grammar AST")
        original_grammar = [n.value for n in original_ast.body if isinstance(n, ast.Assign)
                            and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
                            and n.targets[0].id == "GRAMMAR_U"]
        C.need(len(original_grammar) == 1 and ast.literal_eval(original_grammar[0]) == GRAMMAR_U,
               "original grammar order")

        sys.path.insert(0, str(repo))
        import numpy as np
        import torch
        C.need(np.__version__ == c["numpy_version"] and torch.__version__ == c["torch_version"],
               "numerical versions")
        torch.set_num_threads(4)
        torch.set_num_interop_threads(1)
        C.need(torch.get_num_threads() == 4 and torch.get_num_interop_threads() == 1,
               "actual Torch thread profile")
        from weightcode.baselines.instance_io import load_instance
        from weightcode.common.identity import load_params, params_sha256
        from weightcode.baselines.fit.runner import load_scan_evidence
        from weightcode.baselines.fit import seqgrad as SG
        from weightcode.models import transformer as T
        C.need(SG.N_HEADS == 4 and SG.S.PAD == 0 and SG.S.IGNORE == -1 and
               SG.ADAM_BETAS == (.9, .999) and SG.ADAM_EPS == 1e-8,
               "official model/loss/optimizer constants")
        due()
        instance = load_instance(inst)
        base = instance.params
        C.need(params_sha256(base) == C.PARENT_SHA == instance.params_sha256 and
               sum(a.size for a in base.values()) == 803975 and len(base) == 70,
               "fixed original parent")
        base_identity["before"] = params_sha256(base)
        child = load_params(roles["published_child_npz"]["path"])
        C.need(params_sha256(child) == C.CHILD_SHA, "fixed child used only for later readout")
        previous = C.read_bound(roles["published_result_json"])
        C.need(previous["status"] == "completed" and previous["replay"]["exact"] is True and
               previous["replay"]["child_sha256"] == C.CHILD_SHA and
               previous["replay"]["n_changed"] == 257, "previous fixed replay identity")
        masks = {name: np.zeros(base[name].shape, dtype=bool) for name in EDIT_NAMES}
        C.need(base["tok_emb.weight"].shape == (17,128) and
               base["head.weight"].shape == (7,128) and base["head.bias"].shape == (7,),
               "exact editable tensor shapes")
        masks["tok_emb.weight"][7,:] = True
        masks["head.weight"][3,:] = True
        masks["head.bias"][3] = True

        def inspect(candidate, expected_total=None):
            C.need(set(candidate) == set(base), "candidate tensor closure")
            changed = 0
            for name, p in base.items():
                q = candidate[name]
                C.need(q.dtype == p.dtype == np.float32 and q.shape == p.shape
                       and np.isfinite(q).all(), "finite native F32 candidate")
                pb = np.ascontiguousarray(p).view(np.uint32)
                qb = np.ascontiguousarray(q).view(np.uint32)
                if name not in masks:
                    C.need(np.array_equal(qb,pb), "fixed tensor changed: "+name)
                else:
                    C.need(np.array_equal(qb[~masks[name]],pb[~masks[name]]),
                           "fixed coordinate changed: "+name)
                changed += int(np.count_nonzero(qb != pb))
            C.need(changed <= 257, "at most 257 mutable words")
            if expected_total is not None:
                C.need(changed == expected_total, "fixed changed-word count")
            return changed

        def save_npz(name, arrays):
            due()
            C.need(all(not a.dtype.hasobject for a in arrays.values()), "no object array output")
            p = out/(name+".npz")
            with p.open("xb") as f:
                os.fchmod(f.fileno(),0o600)
                np.savez(f, **arrays)
                f.flush()
                os.fsync(f.fileno())
            C.fsync_dir(out)
            counts["npz_archives_saved"] += 1
            return {"file": C.file_desc(p), "canonical_sha256": params_sha256(arrays),
                    "arrays": {k: {"shape": list(a.shape), "dtype": a.dtype.str,
                                   "bytes": int(a.nbytes)} for k,a in arrays.items()}}

        def save_coordinates(tag, params):
            packed = {"tok_emb_jump": np.array(params["tok_emb.weight"][7,:],copy=True),
                      "head_jump": np.array(params["head.weight"][3,:],copy=True),
                      "bias_jump": np.array(params["head.bias"][3:4],copy=True)}
            d = save_npz(tag+".coordinates",packed)
            counts["coordinate_archives_saved"] += 1
            d.update(words=257, replacement_not_rounded_additive_delta=True)
            return d

        inspect(child,257)
        for p in base.values(): p.flags.writeable = False
        for p in child.values(): p.flags.writeable = False
        original_forward = instance.forward
        registry = {"base": base, "published_child": child}
        parity_cache = {}
        def counted_forward(params,x):
            due()
            ref = registry[current_tag]
            C.need(set(params) == set(ref) and all(params[k] is ref[k] for k in ref),
                   "unregistered forward parameters")
            ev = {"index":counts["numpy_forward_attempts"], "phase":phase,
                  "arm":current_tag, "rows":len(x), "input_shape":list(x.shape)}
            event("numpy_forward_intent", **ev)
            counts["numpy_forward_attempts"] += 1
            value = original_forward(params,x)
            counts["numpy_forward_returns"] += 1
            counts["numpy_forward_rows"] += len(x)
            counts["numpy_internal_chunks_source_inferred_completed"] += (len(x)+511)//512
            C.need(value.shape == (len(x),59,7) and value.dtype == np.float32 and
                   np.isfinite(value).all(), "finite original forward logits")
            if phase == "parity":
                C.need(not parity_cache, "single parity logits cache")
                parity_cache["x"] = np.array(x,copy=True)
                parity_cache["logits"] = np.array(value,copy=True)
            forwarded.append(ev)
            event("numpy_forward_return", **ev, output_shape=list(value.shape))
            return value

        # Assemble the fixed65 x rows, then reuse the one parity NumPy result in
        # the unchanged evidence checker. This is a counted cache callback, not
        # another model forward or a change to load_scan_evidence's checks.
        C.need(params_sha256(instance.evidence) == C.EXPERIENCE_SHA,
               "original evidence bytes including stored predictions and roles")
        parity_x = np.concatenate([instance.evidence["x_prim"],instance.evidence["x_old"]])
        C.need(parity_x.dtype == np.int64 and parity_x.shape == (65,59), "parity65")
        phase = "parity"
        torch.manual_seed(0)
        counts["torch_manual_seed_calls"] += 1
        counts["torch_model_rebuild_attempts"] += 1
        parity_model = SG.rebuild(base)
        counts["torch_model_rebuild_returns"] += 1
        event("parity_intent", rows=65)
        counts["parity_attempts"] += 1
        parity_diff, parity_bound = SG.seq_parity(parity_model,base,counted_forward,parity_x)
        counts["parity_returns"] += 1
        event("parity_return", max_abs_logit_diff=parity_diff, bound=parity_bound)
        del parity_model
        def evidence_cache_forward(params,x):
            C.need(counts["evidence_cache_replay_calls"] == 0 and phase == "evidence_validation",
                   "one original evidence callback")
            C.need(set(params) == set(base) and all(params[k] is base[k] for k in base) and
                   x.dtype == np.int64 and np.array_equal(x,parity_cache["x"]),
                   "exact same65 original parent inputs")
            counts["evidence_cache_replay_calls"] += 1
            event("evidence_cache_replay", rows=65, new_model_forward=False)
            return parity_cache["logits"]
        phase = "evidence_validation"
        counts["evidence_loader_attempts"] += 1
        evidence = load_scan_evidence(dataclasses.replace(instance,forward=evidence_cache_forward))
        counts["evidence_loader_returns"] += 1
        C.need(evidence.x.shape == evidence.y.shape == (65,59) and evidence.n_rand == 1
               and evidence.n_replay == 64 and evidence.sha256 == C.EXPERIENCE_SHA
               and counts["evidence_cache_replay_calls"] == 1, "unchanged evidence qualification")
        del parity_cache
        spec_role = "data:hf/weights/instances/ncc5c260f/model_spec.json"
        C.need(roles[spec_role]["path"] == str(inst/"model_spec.json") and
               roles[spec_role]["sha256"] == instance.private["model_spec_sha256"],
               "layout source identity")
        layout = C.read_bound(roles[spec_role])
        toks = {v["name"]:v["id"] for v in layout["input"]["tokens"]}
        classes = list(layout["classes"])
        out_id, seq_len = toks["OUT"], int(layout["input"]["shape"][0])
        pad = int(layout["input"].get("pad_id",0))
        C.need(seq_len == 59 and pad == 0 and toks["jump"] == 7 and
               classes.index("I_JUMP") == 3 and len(classes) == 7 and
               len(toks) == 17 and len(set(toks.values())) == 17, "fixed token/label mapping")
        prim = ["walk","look","run"]
        primitive_classes = [classes.index("I_"+p.upper()) for p in prim]
        jump_class = classes.index("I_JUMP")
        n_out = int((instance.evidence["x_prim"][0] == out_id).sum())
        C.need(0 < n_out <= 59 and np.array_equal(evidence.y != SG.S.IGNORE,
                                                  evidence.x == out_id),
               "only OUT supervised in original65")
        def enc(command):
            row = [toks["BOS"]]+[toks[w] for w in command.split()]+[toks["SEP"]]+[out_id]*n_out
            C.need(len(row) <= seq_len, "fixed command fits original sequence")
            return row+[pad]*(seq_len-len(row))
        all_commands = _commands()
        old_commands = [v for v in all_commands if "jump" not in v.split()]
        jump_commands = [v for v in all_commands if "jump" in v.split() and v != "jump"][::8]
        C.need(len(all_commands) == 20910 and len(old_commands) == 13203 and
               len(jump_commands) == 964, "predeclared original grammar sizes and order")
        refs, pidx, chosen = [], [], []
        for command in jump_commands:
            words = command.split()
            p = [q for q in prim if q not in words][0]
            chosen.append(p)
            refs.append(" ".join(p if w == "jump" else w for w in words))
            pidx.append(primitive_classes[prim.index(p)])
        x_old = np.array([enc(v) for v in old_commands],dtype=np.int64)
        x_jump = np.array([enc(v) for v in jump_commands],dtype=np.int64)
        x_ref = np.array([enc(v) for v in refs],dtype=np.int64)
        C.need(np.array_equal(x_jump == out_id,x_ref == out_id),
               "replacement preserves every output-slot index")
        old_pred = np.empty((13203,59),dtype=np.int8)
        phase = "teacher_old_grammar"
        for start in range(0,13203,1024):
            due()
            logits = counted_forward(base,x_old[start:start+1024])
            old_pred[start:start+len(logits)] = logits.argmax(-1).astype(np.int8)
            counts["teacher_rows_completed"] += len(logits)
            counts["teacher_batches_completed"] += 1
            event("teacher_targets_completed", source="original_parent", start=start,
                  rows=len(logits), total=counts["teacher_rows_completed"])
            del logits
        phase = "teacher_jump_reference"
        ref_logits = counted_forward(base,x_ref)
        ref_pred = ref_logits.argmax(-1).astype(np.int8)
        del ref_logits
        y_old = np.where(x_old == out_id,old_pred,SG.S.IGNORE).astype(np.int64)
        y_jump = np.where(x_jump == out_id,
                         np.where(ref_pred == np.array(pidx,dtype=np.int8)[:,None],
                                  jump_class,ref_pred),SG.S.IGNORE).astype(np.int64)
        counts["teacher_rows_completed"] += 964
        counts["teacher_batches_completed"] += 1
        event("teacher_targets_completed", source="original_parent_absent_primitive_mapping",
              rows=964,total=counts["teacher_rows_completed"])
        x_all = np.concatenate([x_old,x_jump,evidence.x]).astype(np.int64,copy=False)
        y_all = np.concatenate([y_old,y_jump,evidence.y]).astype(np.int64,copy=False)
        supervised_mask = y_all != SG.S.IGNORE
        C.need(x_all.shape == y_all.shape == (14232,59) and
               np.array_equal(supervised_mask,x_all == out_id) and
               np.all((y_all[supervised_mask] >= 0)&(y_all[supervised_mask] < 7)),
               "teacher and gold shape/range/OUT-only mask")
        C.need(counts["teacher_rows_completed"] == 14167 and
               counts["teacher_batches_completed"] == 14, "fixed teacher budget")
        source_kind = np.array([0]*13203+[1]*964+[2]*65,dtype=np.int8)
        phase = "dataset_persist"
        dataset_archive = save_npz("teacher_dataset",{
            "x":x_all,"y":y_all,"supervised_mask":supervised_mask,"source_kind":source_kind,
            "old_parent_argmax":old_pred,"jump_reference_x":x_ref,
            "jump_reference_parent_argmax":ref_pred,
            "jump_reference_class":np.array(pidx,dtype=np.int8)})
        token_names = {v:k for k,v in toks.items()}
        def command_only(row):
            pos = np.flatnonzero(row == toks["SEP"])
            C.need(len(pos) == 1 and row[0] == toks["BOS"], "existing supervised row syntax")
            return " ".join(token_names[int(v)] for v in row[1:int(pos[0])])
        gold_commands = [command_only(row) for row in evidence.x]
        row_map = ([{"row":i,"role":"old_parent_pseudolabel","command":v,
                     "teacher_input":v,"original_old_grammar_index":i}
                    for i,v in enumerate(old_commands)] +
                   [{"row":13203+i,"role":"jump_mapped_parent_pseudolabel","command":v,
                     "teacher_input":refs[i],"absent_primitive":chosen[i],
                     "reference_class":pidx[i],"mapped_class":jump_class}
                    for i,v in enumerate(jump_commands)] +
                   [{"row":14167+i,"role":"official_gold_primitive" if i == 0 else
                     "official_gold_old","command":v,"original_evidence_row":i}
                    for i,v in enumerate(gold_commands)])
        row_map_desc = C.create_json(out/"TEACHER_ROW_MAP.json",{
            "schema":"hepta.weightcode.scan.teacher-row-map.v1",
            "order":"13203 old grammar, 964 jump calibration, 1 primitive +64 replay",
            "teacher_parent_sha256":C.PARENT_SHA,"program_sha256":C.PROGRAM_SHA,
            "gold_evidence_sha256":C.EXPERIENCE_SHA,"rows":row_map,
            "no_true_actions_generated_from_grammar":True})
        counts["shuffle_generators_created"] += 1
        schedule_rng = np.random.Generator(np.random.PCG64(0))
        permutations = []
        for _ in range(2):
            counts["shuffle_permutation_attempts"] += 1
            perm = schedule_rng.permutation(14232).astype(np.int64,copy=False)
            counts["shuffle_permutation_returns"] += 1
            permutations.append(perm)
        batches = np.concatenate(permutations)[:300*65].reshape(300,65)
        C.need(batches.shape == (300,65) and np.all((0 <= batches)&(batches < 14232)),
               "fixed300x65 schedule")
        schedule_archive = save_npz("batch_schedule",{
            "permutation_0":permutations[0],"permutation_1":permutations[1],
            "batch_row_indices":batches})
        dataset_summary = {
            "schema":"hepta.weightcode.scan.teacher-dataset.v1",
            "original_parent_sha256":C.PARENT_SHA,"teacher_rows":14167,"true_gold_rows":65,
            "combined_rows":14232,"class_names":classes,"tokens":toks,
            "output_slots_per_row":n_out,"dataset_archive":dataset_archive,
            "row_map":row_map_desc,"batch_schedule":schedule_archive,
            "schedule_rule":"PCG64(0),two consecutive permutations of14232;first19500 indices;reshape300x65",
            "same_saved_schedule_reused_for_both_arms":True,
            "epoch_boundary_batch_219":"62 first-epoch tail rows plus3 second-epoch rows; no dropping",
            "label_mask":"Every OUT slot, including END padding; all other positions IGNORE=-1",
            "teacher_prediction_not_gold":True,"heldout_gold_used":False,
            "full_logit_or_centroid_margin_information_matched":False,
            "ordered_multiset_no_deduplication":True,
            "distinct_command_count":len(set(old_commands+jump_commands+gold_commands)),
            "supervised_tokens":int(supervised_mask.sum())}
        C.create_json(out/"TEACHER_DATASET.json",dataset_summary)
        for a in (x_all,y_all,batches): a.flags.writeable = False
        # Separate writable copies for Torch avoid aliasing the durable teacher arrays.
        x_t = torch.from_numpy(np.array(x_all,copy=True))
        y_t = torch.from_numpy(np.array(y_all,copy=True))
        phase = "fit"

        def adapted_adam(lr):
            """Explicit mini-batch research adapter over unchanged official primitives."""
            due()
            trajectory_started = time.monotonic()
            torch.manual_seed(0)
            counts["torch_manual_seed_calls"] += 1
            counts["torch_model_rebuild_attempts"] += 1
            model = SG.rebuild(base).to("cpu")
            counts["torch_model_rebuild_returns"] += 1
            named = dict(model.named_parameters())
            trainable = sorted(EDIT_NAMES)
            C.need(set(trainable) <= set(named), "trainable parameters exist")
            for name,tensor in named.items():
                tensor.requires_grad_(name in trainable)
            gradient_masks = {key:torch.from_numpy(value.astype(np.float32))
                              for key,value in masks.items()}
            optimizer = torch.optim.Adam([named[k] for k in trainable],lr=lr,
                                         betas=SG.ADAM_BETAS,eps=SG.ADAM_EPS,
                                         weight_decay=0.0,foreach=False)
            local_tags = []
            for step in range(1,301):
                due()
                ids_np = np.array(batches[step-1],copy=True)
                ids = torch.from_numpy(ids_np)
                bx,by = x_t.index_select(0,ids),y_t.index_select(0,ids)
                optimizer.zero_grad(set_to_none=True)
                event("train_forward_intent",lr=lr,step=step,rows=65)
                counts["train_forward_attempts"] += 1
                loss = SG.token_loss(model,bx,by)
                counts["train_forward_returns"] += 1
                counts["train_forward_rows"] += 65
                loss_value = float(loss.detach())
                C.need(math.isfinite(loss_value),"finite minibatch CE")
                event("train_forward_return",lr=lr,step=step,ce=loss_value)
                due()
                event("backward_intent",lr=lr,step=step)
                counts["backward_attempts"] += 1
                loss.backward()
                counts["backward_returns"] += 1
                event("backward_return",lr=lr,step=step)
                for key,mask in gradient_masks.items():
                    grad = named[key].grad
                    C.need(grad is not None and torch.isfinite(grad).all().item(),
                           "finite full gradient before fixed mask")
                    grad.mul_(mask)
                    counts["gradient_mask_applications"] += 1
                    C.need(torch.isfinite(grad).all().item(),"finite masked gradient")
                if step in (1,300):
                    # This uses the already-returned backward, no additional loss call.
                    gparts = [named["tok_emb.weight"].grad[7,:],
                              named["head.weight"].grad[3,:],
                              named["head.bias"].grad[3:4]]
                    g = torch.cat([v.detach().reshape(-1) for v in gparts])
                    C.need(g.dtype == torch.float32 and g.numel() == 257,"257 gradient words")
                    grad_array = g.cpu().numpy().copy()
                    norm = float(torch.linalg.vector_norm(g.to(torch.float64)).item())
                    C.need(math.isfinite(norm),"finite diagnostic gradient norm")
                    diagnostic = {
                        "lr":lr,"step":step,"batch_ce_before_update":loss_value,
                        "masked_gradient_l2_float64":norm,
                        "masked_gradient_nonzero_words":int(np.count_nonzero(grad_array)),
                        "gradient_coordinate_order":["tok_emb.weight[7,:]","head.weight[3,:]","head.bias[3]"],
                        "gradient_scope":"after257mask, beforeAdam update; analytic autograd ignores rounding",
                        "no_extra_model_forward_or_backward":True,
                        "archive":save_npz(f"adam_lr{lr:g}_step{step}.diagnostic",{
                            "batch_row_indices":ids_np,"masked_gradient_f32":grad_array})}
                    C.create_json(out/f"adam_lr{lr:g}_step{step}.diagnostic.json",diagnostic)
                    counts["gradient_diagnostics_saved"] += 1
                    diagnostics.append(diagnostic)
                due()
                event("optimizer_step_intent",lr=lr,step=step)
                counts["optimizer_step_attempts"] += 1
                optimizer.step()
                counts["optimizer_step_returns"] += 1
                event("optimizer_step_return",lr=lr,step=step)
                if step in STEPS:
                    due()
                    event("checkpoint_forward_intent",lr=lr,step=step,rows=65)
                    counts["checkpoint_forward_attempts"] += 1
                    with torch.no_grad():
                        checkpoint_loss = float(SG.token_loss(model,bx,by))
                    counts["checkpoint_forward_returns"] += 1
                    counts["checkpoint_forward_rows"] += 65
                    C.need(math.isfinite(checkpoint_loss),"finite postupdate checkpoint batch CE")
                    event("checkpoint_forward_return",lr=lr,step=step,ce=checkpoint_loss)
                    params = T.export_seq_params(model)
                    changed = inspect(params)
                    tag = f"adam_lr{lr:g}_step{step}"
                    C.need(tag not in registry,"unique predeclared snapshot")
                    for value in params.values(): value.flags.writeable = False
                    registry[tag] = params
                    counts["adam_snapshots_returned"] += 1
                    fit = {"tag":tag,"lr":lr,"steps":step,"seed":0,
                           "training_adapter":"explicit_minibatch_adam_v1_not_SG_adam_checkpoints",
                           "changed_coordinates":changed,"canonical_sha256":params_sha256(params),
                           "checkpoint_postupdate_batch_ce":checkpoint_loss,
                           "checkpoint_batch_index":step-1,"checkpoint_loss_rows":65,
                           "full_dataset_loss_evaluated":False,
                           "elapsed_since_trajectory_start_before_snapshot_fsync_s":
                               time.monotonic()-trajectory_started,
                           "coordinate_archive":save_coordinates(tag,params)}
                    C.create_json(out/(tag+".fit.json"),fit)
                    fitted.append(fit)
                    local_tags.append(tag)
                    counts["adam_snapshots_persisted"] += 1
                    event("adam_snapshot_persisted",lr=lr,step=step,tag=tag,
                          canonical_sha256=fit["canonical_sha256"],
                          snapshots_persisted=counts["adam_snapshots_persisted"])
            C.need(len(local_tags) == 4,"four predeclared durable snapshots")
            return {"lr":lr,"steps":300,"batch_rows":65,"seed":0,
                    "schedule_sha256":schedule_archive["canonical_sha256"],
                    "snapshot_tags":local_tags,
                    "elapsed_s":time.monotonic()-trajectory_started,
                    "elapsed_scope":"rebuild+optimizer+300steps+diagnostics+checkpointloss+durable_snapshots",
                    "no_claim_of_pure_compute_time":True}

        for lr in LR_VALUES:
            due()
            entry = {"index":counts["fit_calls_attempted"],"lr":lr,
                     "checkpoints":list(STEPS),"seed":0,"dataset_rows":14232,
                     "batch_rows":65,"mutable_coordinates":257}
            event("adam_fit_intent",**entry)
            counts["fit_calls_attempted"] += 1
            trajectory = adapted_adam(lr)
            counts["fit_calls_returned"] += 1
            trajectories.append(trajectory)
            C.create_json(out/f"adam_lr{lr:g}.trajectory.json",trajectory)
            event("adam_trajectory_return",**entry,elapsed_s_in_trajectory=trajectory["elapsed_s"],
                  snapshots_persisted=counts["adam_snapshots_persisted"],
                  actual_backward_returns=counts["backward_returns"],
                  actual_optimizer_returns=counts["optimizer_step_returns"])
        C.need(counts["fit_calls_returned"] == 2 and counts["adam_snapshots_persisted"] == 8,
               "both fixed trajectories and snapshots durable before test gold")
        base_identity["after_fit"] = params_sha256(base)
        C.need(base_identity["after_fit"] == C.PARENT_SHA,"parent preserved by training")
        C.need(params_sha256(child) == C.CHILD_SHA,"fixed comparison child preserved")
        # The unchanged official builder reads/reconstructs true test labels only here.
        due()
        phase = "test_reconstruction"
        from weightcode.examples.scan import test_rows
        from weightcode.evalkit import scanskill as K
        from weightcode.evalkit.patch_check import predict
        event("test_builder_intent",fits_returned=2,snapshots_persisted=8)
        counts["test_builder_attempts"] += 1
        new,old = test_rows(raw,instance.private)
        counts["test_builder_returns"] += 1
        C.need(len(new["x"]) == 2568 and len(old["x"]) == 1000,"fixed test sizes")
        event("test_builder_return",new_rows=2568,old_rows=1000,
              internal_numpy_generator_calls_from_unchanged_source=1,
              internal_permutation_calls_from_unchanged_source=2)
        phase,current_tag = "test_base","base"
        base_pred = {name:predict(counted_forward,base,arrays["x"],1024)
                     for name,arrays in (("new",new),("old",old))}
        predictions = {"base_new":base_pred["new"].astype(np.int8),
                       "base_old":base_pred["old"].astype(np.int8)}
        def summarize(pred):
            result = {name:K.part_summary(np.asarray(arrays["y"]),base_pred[name],pred[name])
                      for name,arrays in (("new",new),("old",old))}
            yn = np.asarray(new["y"])
            result["new_by_construction"] = {
                name:K.part_summary(yn[m],base_pred["new"][m],pred["new"][m]) if m.any() else {"n":0}
                for name,m in K.construction_masks(np.asarray(new["x"])).items()}
            result["gain_points"] = 100*result["new"]["delta"]
            result["clean_points"] = 100*result["old"]["delta"]
            result["joint_points"] = result["gain_points"]+result["clean_points"]
            return result
        base_readout = summarize(base_pred)
        counts["base_evaluated"] += 1
        C.create_json(out/"base.json",{"tag":"base","canonical_sha256":C.PARENT_SHA,
                                     "readout":base_readout})
        completed_arms.append("base")
        def evaluate(tag):
            nonlocal current_tag,phase
            due()
            current_tag,phase = tag,"test_"+tag
            params = registry[tag]
            pred = {}
            for name,arrays in (("new",new),("old",old)):
                pred[name] = predict(counted_forward,params,arrays["x"],1024)
                C.need(np.all((0 <= pred[name])&(pred[name] < 7)),"prediction range")
                predictions[tag+"_"+name] = pred[name].astype(np.int8)
            return summarize(pred)
        child_readout = evaluate("published_child")
        C.need(child_readout == previous["readout"],"fixed child complete prior readout reproduces")
        counts["reference_child_evaluated"] += 1
        C.create_json(out/"published_child.json",{
            "tag":"published_child","canonical_sha256":C.CHILD_SHA,"readout":child_readout,
            "not_teacher_or_initialization":True})
        completed_arms.append("published_child")
        adam_results = []
        for fit in fitted:
            reading = evaluate(fit["tag"])
            record = {**fit,"readout":reading}
            adam_results.append(record)
            counts["adam_snapshots_evaluated"] += 1
            C.create_json(out/(fit["tag"]+".json"),record)
            completed_arms.append(fit["tag"])

        phase = "final_identity_and_output"
        expected_counts = {
            "numpy_forward_attempts":55,"numpy_forward_returns":55,"numpy_forward_rows":49912,
            "numpy_internal_chunks_source_inferred_completed":109,
            "teacher_rows_completed":14167,"teacher_batches_completed":14,
            "parity_attempts":1,"parity_returns":1,"torch_manual_seed_calls":3,
            "torch_model_rebuild_attempts":3,"torch_model_rebuild_returns":3,
            "evidence_loader_attempts":1,"evidence_loader_returns":1,"evidence_cache_replay_calls":1,
            "shuffle_generators_created":1,"shuffle_permutation_attempts":2,
            "shuffle_permutation_returns":2,"fit_calls_attempted":2,"fit_calls_returned":2,
            "train_forward_attempts":600,"train_forward_returns":600,"train_forward_rows":39000,
            "backward_attempts":600,"backward_returns":600,
            "optimizer_step_attempts":600,"optimizer_step_returns":600,
            "gradient_mask_applications":1800,
            "checkpoint_forward_attempts":8,"checkpoint_forward_returns":8,
            "checkpoint_forward_rows":520,"gradient_diagnostics_saved":4,
            "adam_snapshots_returned":8,"adam_snapshots_persisted":8,
            "adam_snapshots_evaluated":8,"coordinate_archives_saved":8,
            "test_builder_attempts":1,"test_builder_returns":1,
            "reference_child_evaluated":1,"base_evaluated":1}
        for key,value in expected_counts.items():
            C.need(type(counts[key]) is int and counts[key] == value,"fixed completed count: "+key)
        C.need(len(completed_arms) == 10 and len(fitted) == 8 and
               len(trajectories) == 2 and len(diagnostics) == 4,"all predeclared outputs")
        pred_archive = save_npz("predictions",predictions)
        counts["prediction_archives_saved"] += 1
        C.need(counts["prediction_archives_saved"] == 1 and counts["npz_archives_saved"] == 15,
               "complete array archive count")
        input_row_bytes = {row.tobytes() for row in x_all}
        test_input_overlap = {
            name:sum(row.tobytes() in input_row_bytes for row in arrays["x"])
            for name,arrays in (("new",new),("old",old))}
        base_identity["after_readout"] = params_sha256(base)
        C.need(base_identity["after_readout"] == C.PARENT_SHA and params_sha256(child) == C.CHILD_SHA,
               "parent and fixed reference child retained")
        _,_,after = C.verify_inputs(c["input_freeze"])
        C.need(before == after,"all frozen input bytes retained")
        C.source_verify(c["source_freeze"])
        C.fsync_dir(out)
        due()
        summary = {
            "schema":"hepta.weightcode.scan.exposure-adam-result.v1","status":"completed",
            "execution_id":c["execution_id"],"science_key":c["science_key"],
            "config":config_desc,"source_freeze":c["source_freeze"],"input_freeze":c["input_freeze"],
            "final_review":c["final_review"],"all_fixed_arms_completed":True,
            "reference_child_sha256":C.CHILD_SHA,"parent_integrity":base_identity,
            "input_files_preserved":len(after),"counts":dict(counts),"forward_events":forwarded,
            "parity":{"max_abs_logit_diff":parity_diff,"bound":parity_bound,"rows":65,
                      "official_float32_parity_rule":True,
                      "all_training_or_test_rows_parity_qualified":False,
                      "one_cached_original_forward_result_reused_by_official_evidence_checker":True},
            "environment":{"python":sys.version,"numpy":np.__version__,"torch":torch.__version__,
                           "torch_threads":torch.get_num_threads(),
                           "torch_interop_threads":torch.get_num_interop_threads()},
            "teacher_dataset":dataset_summary,"trajectories":trajectories,
            "gradient_diagnostics":diagnostics,"base":base_readout,
            "published_child":child_readout,"adam":adam_results,
            "training_implementation":{
                "adapter":"explicit_minibatch_adam_v1",
                "unchanged_official_functions":["SG.rebuild","SG.token_loss","T.export_seq_params","SG.seq_parity"],
                "SG_adam_checkpoints_called":False,"model_training_mode":"eval, as in official Adam",
                "trainable_tensor_elements":3079,"mutable_coordinates":257,
                "total_parameters":803975,"fixed_parameter_words":803718,
                "betas":[.9,.999],"eps":1e-8,"weight_decay":0.0,"foreach":False,
                "gradient_mask_before_optimizer":True,"gradient_clipping":False,
                "checkpoint_parameter_projection":False,
                "fixed_outside_mask_F32_bits_verified_for_all_snapshots":True},
            "work_accounting":{
                "actual_numPy_external_forwards":55,"actual_numpy_rows":49912,
                "numpy_internal_512_chunks":109,
                "numpy_internal_count_basis":"unchanged forward.py CHUNK=512 and successful returned input sizes",
                "observed_training_forwards":600,"observed_checkpoint_loss_forwards":8,
                "parity_torch_forwards_source_inferred":1,"total_torch_model_forwards":609,
                "torch_rows":39585,"observed_backwards":600,"observed_optimizer_steps":600,
                "gradient_diagnostic_vectors":4,"gradient_diagnostic_words":1028,
                "teacher_cache_replay_not_a_model_forward":1,
                "shuffle_rng":{"implementation":"NumPy Generator PCG64","seed":0,
                               "generators":1,"permutations":2,"raw_draw_count":None},
                "model_setup_rng":{"torch_manual_seed_resets":3,"rebuilds":3,
                                   "constructor_RNG_calls_counted_exactly":False,
                                   "raw_draw_count":None,"cost_not_claimed_zero":True},
                "test_builder_rng":{"basis":"one successful unchanged test_rows/build_condition_splits",
                                    "generator_calls":1,"permutation_calls":2,"raw_draw_count":None},
                "new_LLM_calls":0,"new_program_searches":0},
            "primary_reference":{"tag":"adam_lr0.001_step300","predeclared":True},
            "selection":{"test_based_selection":False,"selected_winner":None,
                         "secondary_arms":"all8 checkpoints of2 dependent fixed trajectories"},
            "comparability":{
                "same_original_parent":True,"same257_mutable_coordinates":True,
                "same65_official_gold_rows":True,
                "teacher_old_inputs_match_original_program_grammar":True,
                "teacher_jump_reference_and_target_inputs_match_original_program":True,
                "parent_teacher_argmax_mapping_exposure_aligned":True,
                "teacher_original_child_used":False,
                "all_information_matched":False,"compute_matched":False,
                "direct_program_full_logits_margins_centroid_arithmetic_not_mirrored_by_hard_CE":True,
                "heldout_gold_used_for_teacher_training_selection":False,
                "training_input_overlap_with_test_counted_after_training":test_input_overlap,
                "scope":"post-publication teacher-exposure-aligned mechanism study on one fixed public session",
                "prospective_unseen_generalization_claimed":False,
                "generic_BP_upper_bound_or_Hepta_profit_or_NDU_claimed":False,
                "old_small_loss_does_not_imply_zero_gradient":True},
            "prediction_archive":pred_archive,
            "timing_semantics":{
                "trajectory_intervals_include_rebuild_diagnostics_fsync_and_checkpoint_loss":True,
                "teacher_forward_output_hash_and_IO_cost_in_total_worker_interval":True,
                "elapsed_minus_trajectory_not_called_pure_readout":True},
            "elapsed_before_result_fsync_s":time.monotonic()-started}
        result_desc = C.create_json(out/"RESULT.json",summary)
        due()
    except BaseException as exc:
        failure = {"type":type(exc).__name__,"message":str(exc),
                   "traceback":traceback.format_exc()}
    finally:
        events.flush()
        os.fsync(events.fileno())
        events.close()
    terminal = {
        "schema":"hepta.weightcode.scan.exposure-worker-terminal.v1",
        "status":"completed" if failure is None else "failed","failure":failure,
        "counts":dict(counts),"completed_arms":completed_arms,"result":result_desc,
        "parent_integrity":base_identity,
        "count_semantics":{
            "attempt_counters":"incremented immediately before invocation after a durable intent when applicable",
            "return_counters":"successful operation returns, not necessarily valid outputs or later persistence",
            "numpy_forward_rows":"rows from successful original NumPy forward returns",
            "teacher_rows_completed":"parent argmax targets completed; full dataset durable only after TEACHER_DATASET",
            "saved_counters":"completed create-only writes with file and directory fsync",
            "fit_return":"explicit adapted trajectory completed300updates and4 durable snapshots",
            "partial_hard_kill":"only durable events/certificates prove lower bounds; unrecorded in-flight work UNKNOWN",
            "mixed_attempt_and_completed_ledger_not_total_failure_cost":True,
            "no_automatic_retry":True},
        "elapsed_before_terminal_fsync_s":time.monotonic()-started}
    C.create_json(out/"WORKER_TERMINAL.json",terminal)
    C.need(time.monotonic() <= args.deadline,"terminal fsync within absolute deadline")
    return 0 if failure is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
