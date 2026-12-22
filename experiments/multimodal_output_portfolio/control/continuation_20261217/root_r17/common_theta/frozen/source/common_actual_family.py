"""Nine fixed terminal-gradient roles, with exact policy/count/membership gates."""
import gc
import hashlib
import io
import math
import struct
import zipfile
from fractions import Fraction as F
from common_seed_admission import need, sha, pair, fraction, SEED, ORIGIN, LAWS
ARMS = ("mean", "ndu", "resource")
STEPS = (("lambda_1", 1.0), ("lambda_1_2", 0.5), ("lambda_1_4", 0.25))
LABELS = tuple(arm+"_"+label for arm in ARMS for label, _ in STEPS)
FILE_CAP = 8 << 20
RUNTIME = None
COUNTS, PROGRESS = {}, {}
SCOPES = []

def configure(runtime):
    global RUNTIME, COUNTS, PROGRESS, SCOPES
    need(RUNTIME is None, "one actual family per clean process")
    RUNTIME, COUNTS, PROGRESS, SCOPES = runtime, {}, runtime.progress, []

def check():
    RUNTIME.check()

def canonical(value):
    return RUNTIME.canonical(value)

def zip_bytes(members):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
        for name, raw in members:
            need(type(raw) is bytes and len(raw) <= FILE_CAP, "archive member cap")
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type, info.create_system, info.external_attr = zipfile.ZIP_STORED, 3, 0o100600 << 16
            archive.writestr(info, raw)
    result = buffer.getvalue()
    need(len(result) <= FILE_CAP, "complete per-context archive cap")
    return result


class Capture:
    """Transparent per-call observations; never change a model/codec return value."""
    def __init__(self, model, media, codec):
        self.model, self.media, self.codec = model, media, codec
        self.calls, self.emitted, self.counts, self.saved = [], [], {}, {}
        self.last_head = None

    def enter(self, family, method):
        check()
        key = family + "_" + method
        self.counts[key + "_entered"] = self.counts.get(key + "_entered", 0) + 1
        COUNTS[key + "_entered"] = COUNTS.get(key + "_entered", 0) + 1
        limit = {"model_initial": 72, "model_advance": 576, "model_policy": 648,
                 "model_head": 5472, "codec_emit": 5472, "codec_decode": 5472,
                 "codec_feedback": 5472, "codec_quality": 5472}[key]
        need(COUNTS[key + "_entered"] <= limit, "fixed actual operation cap: " + key)
        PROGRESS["operation"] = key
        PROGRESS["current_tree_counts"] = self.counts

    def returned(self, family, method):
        key = family + "_" + method
        self.counts[key + "_returned"] = self.counts.get(key + "_returned", 0) + 1
        COUNTS[key + "_returned"] = COUNTS.get(key + "_returned", 0) + 1

    def initial(self, embedding, mask):
        self.enter("model", "initial")
        result = self.model.initial(embedding, mask)
        raw = self.media.tensor_words(result)
        self.calls.append({"kind": "initial", "embedding_f32_sha256": sha(self.media.tensor_words(embedding)),
                           "mask_f32_hex": self.media.tensor_words(mask).hex(), "state_f32_hex": raw.hex()})
        self.returned("model", "initial")
        return result

    def advance(self, state, action, observation, remaining, mask):
        self.enter("model", "advance")
        result = self.model.advance(state, action, observation, remaining, mask)
        self.calls.append({"kind": "advance", "state_f32_hex": self.media.tensor_words(state).hex(),
                           "action": action, "observation_f32_hex": self.media.tensor_words(observation).hex(),
                           "remaining": remaining, "result_f32_hex": self.media.tensor_words(result).hex()})
        self.returned("model", "advance")
        return result

    def policy(self, state, remaining, mask):
        self.enter("model", "policy")
        result = self.model.policy(state, remaining, mask)
        self.calls.append({"kind": "policy", "state_f32_hex": self.media.tensor_words(state).hex(),
                           "remaining": remaining, "probabilities_f32_hex": self.media.tensor_words(result).hex()})
        self.returned("model", "policy")
        return result

    def head(self, state, mode, innovation=0):
        self.enter("model", "head")
        result = self.model.head(state, mode, innovation)
        raw = self.media.tensor_words(result)
        self.last_head = raw
        self.calls.append({"kind": "head", "argument_f32_hex": self.media.tensor_words(state).hex(),
                           "mode": mode, "innovation": innovation, "bytes": len(raw), "sha256": sha(raw)})
        self.returned("model", "head")
        return result

    def __enter__(self):
        for name in ("emit", "decode", "feedback", "quality"):
            original = getattr(self.codec, name)
            self.saved[name] = original
            def observed(*args, _name=name, _original=original, **kwargs):
                self.enter("codec", _name)
                value = _original(*args, **kwargs)
                item = {"kind": "codec_" + _name, "mode": args[0]}
                if _name == "emit":
                    self.emitted.append((args[0], value))
                    item.update(bytes=len(value), sha256=sha(value))
                elif _name == "decode":
                    item.update(input_bytes=len(args[1]), input_sha256=sha(args[1]),
                                valid=value[0], status=value[2])
                elif _name == "feedback":
                    item["f64_hex"] = struct.pack("<16d", *value).hex()
                else:
                    item["quality"] = [str(value.numerator), str(value.denominator)]
                self.calls.append(item)
                self.returned("codec", _name)
                return value
            setattr(self.codec, name, observed)
        return self

    def __exit__(self, _kind, _value, _trace):
        for name, original in self.saved.items():
            setattr(self.codec, name, original)

    def members(self):
        return [(f"media/{i:03d}.{('txt', 'png', 'wav', 'avi')[mode]}", raw)
                for i, (mode, raw) in enumerate(self.emitted)]


def archive_tree(actual, capture, tree_module, packet, checkpoint_sha):
    record = tree_module.text_memory_tree_record(actual)
    need(len(capture.emitted) == 76 and all(mode == payload["mode"] and raw == payload["raw"]
         for (mode, raw), payload in zip(capture.emitted, actual["payloads"])), "all actual output bytes captured")
    expected = {"model_initial": 1, "model_advance": 8, "model_policy": 9, "model_head": 76,
                "codec_emit": 76, "codec_decode": 76, "codec_feedback": 76, "codec_quality": 76}
    need(capture.counts == {name + suffix: n for name, n in expected.items()
                           for suffix in ("_entered", "_returned")}, "exact actual per-tree call menu")
    record.update(video_id=packet["video_id"], targets_sha256=packet["target_sha256"],
                  inputs_sha256=packet["input_sha256"], checkpoint_sha256=checkpoint_sha,
                  payloads_fully_saved=True,
                  payload_storage=[{"name": name, "bytes": len(raw), "sha256": sha(raw)}
                                   for name, raw in capture.members()],
                  all_raw_head_tensors_saved=False, all_raw_head_tensor_commitments_saved=True)
    members = [("TREE.json", canonical(record)), ("CALLS.json", canonical({
        "calls": capture.calls, "counts": capture.counts, "transparent_observations": True,
        "model_input_targets": False}))]
    members.extend(capture.members())
    return zip_bytes(members), record



def freeze(seed, directions, modules):
    """Nine simultaneous proposals from one thetaF, never sequential arm training."""
    media, torch, norm, step = (modules[k] for k in
                               ("neural_media_model", "torch", "anchored_norm_matrix", "shared_ndu_step"))
    need(tuple(directions) == ARMS, "complete ordered three directions")
    saved = []
    for arm in ARMS:
        direction = directions[arm]
        need(direction.dtype == torch.float64 and tuple(direction.shape) == (827123,)
             and bool(torch.isfinite(direction).all()), "full finite F64 direction")
        need(all(bool((direction[a:b] == 0).all()) for a,b,_ in norm.FROZEN_RANGES),
             "original protected and thetaF-policy direction words are exactly zero")
        if arm == "resource":
            need(bool((direction == 0).all()), "canonical structural-zero resource direction")
        for label, scale in STEPS:
            check()
            name = arm+"_"+label
            model = media.from_checkpoint(seed["seed_raw"], seed["layout"])
            offset, arithmetic = 0, []
            with torch.no_grad():
                for block, shape in media.SHAPES:
                    check()
                    parameter = model.weights[block]
                    size = math.prod(shape)
                    current = direction[offset:offset+size]
                    index = torch.nonzero(current != 0, as_tuple=False).reshape(-1)
                    before = seed["seed_raw"][4*offset:4*(offset+size)]
                    need(media.tensor_words(parameter) == before, "original common seed block words")
                    projected = 0
                    if index.numel():
                        need(block not in norm.FROZEN_NAMES, "no original-protected or seed-policy parameter update")
                        product = current[index]*scale
                        proposal = parameter.detach().reshape(-1)[index].double()+product
                        need(bool(torch.isfinite(product).all()) and bool(torch.isfinite(proposal).all()),
                             "separate finite F64 multiply and add")
                        bounded = torch.clamp(proposal, -4, 4)
                        rounded = bounded.to(torch.float32)
                        need(bool(torch.isfinite(rounded).all()), "complete finite F32 endpoint")
                        parameter.reshape(-1)[index] = rounded
                        projected = int((bounded != proposal).sum().item())
                    arithmetic.append(dict(name=block, offset_words=offset, words=size,
                                           written_nonzero_direction_words=int(index.numel()),
                                           box_projected_words=projected,
                                           exact_zero_words_copied=True))
                    offset += size
            raw, layout = model.checkpoint()
            need(offset == 827123 and layout["sha256"] == sha(raw), "all full candidate words")
            for a,b,block in norm.PROTECTED_RANGES:
                need(raw[4*a:4*b] == seed["seed_raw"][4*a:4*b]
                     == seed["origin_raw"][4*a:4*b], "all original protected block bytes")
            for a,b,block in norm.POLICY_RANGES:
                need(raw[4*a:4*b] == seed["seed_raw"][4*a:4*b],
                     "all 115 policy words remain thetaF bytes, including signed zeros")
            if arm == "resource":
                need(raw == seed["seed_raw"], "all three resource zero roles reproduce thetaF checkpoint bytes")
            # Each zero-direction word is copied. In particular, -0 is not add-zero rewritten.
            before_words = torch.frombuffer(bytearray(seed["seed_raw"]), dtype=torch.int32)
            after_words = torch.frombuffer(bytearray(raw), dtype=torch.int32)
            zeros = direction == 0
            need(bool((before_words[zeros] == after_words[zeros]).all()), "all exact-zero bytes copied")
            edit = step.exact_parameter_edit(seed["origin_raw"], raw)
            squared = F(int(edit["squared_edit_units_2pow_minus298"]), 1 << 298)
            edit.update(actual_original_L2_squared=pair(squared),
                        original_radius_pass=squared <= F(1,64),
                        protected_original_bytes=True, policy_frozen_to_common_seed=True,
                         frozen_parameter_words=292035, update_free_parameter_words=535088, box4=True,
                        original_theta0_sha256=ORIGIN, common_seed_sha256=SEED,
                        separate_F64_multiply_add_box_then_F32=True)
            checkpoint = RUNTIME.write("checkpoints/"+name+".f32le", raw)
            layout_pin = RUNTIME.json("checkpoints/"+name+".layout.json", layout)
            edit_pin = RUNTIME.json("checkpoints/"+name+".edit.json",
                                    dict(edit=edit, arithmetic=arithmetic, arm=arm, step=label))
            saved.append(dict(label=name, arm=arm, step=label, checkpoint=checkpoint,
                              layout=layout_pin, edit_file=edit_pin, edit=edit))
            del model, raw, before_words, after_words, zeros
            gc.collect()
    need(tuple(row["label"] for row in saved) == LABELS, "all nine roles retained including duplicates")
    return saved

def structure(cohort, anchors, modules):
    roots, children, old_roots, old_children = {}, {}, {}, {}
    contexts = []
    for context, (tree, anchor) in enumerate(zip(cohort, anchors)):
        roots.setdefault(tree["root_key"], []).append(context)
        old_roots.setdefault(anchor["root"], []).append(context)
        for branch, key in enumerate(anchor["child_keys"]):
            old_children.setdefault(key, []).extend(
                [[context,i] for i in range(1+9*branch,10+9*branch)])
        for branch in tree["branches"]:
            children.setdefault(branch["key"], []).extend([[context,i] for i in branch["leaves"]])
        nodes = [tree["root_node"]]+[branch["node"] for branch in tree["branches"]]
        need(len(anchor["nodes"]) == len(nodes) == 9, "all original and actual count nodes")
        changed = [i for i,(old,new) in enumerate(zip(anchor["nodes"],nodes))
                   if old["integer_counts"] != new["integer_counts"]]
        contexts.append(dict(context=context, legacy_changed_nodes=changed,
                              original_legacy_integer_counts=[n["integer_counts"] for n in anchor["nodes"]],
                              actual_legacy_integer_counts=[n["integer_counts"] for n in nodes],
                             all_five_actions=all(n["legal_actions"] == list(range(5)) for n in nodes),
                             actual_text_checks=tree["text_payload_checks"],
                             all_text_bytes_equal=all(t["exact_target_bytes_equal"]
                                                      for t in tree["text_payload_checks"]),
                             all_leaf_text_quality_one=all(row["quality"][0] == 1 for row in tree["leaves"]),
                             domain_failures=tree["domain_failures"],
                             incomplete_paths=tree["incomplete_paths"]))
    old_r, new_r = sorted(old_roots.values()), sorted(roots.values())
    old_c, new_c = sorted(old_children.values()), sorted(children.values())
    return dict(contexts=contexts, original_root_classes=old_r, actual_root_classes=new_r,
                original_child_members=old_c, actual_child_members=new_c,
                algorithm_cell_status="CELL_EXIT" if any(c["legacy_changed_nodes"] for c in contexts)
                                      else "UNCHANGED",
                algorithm_partition_status="UNCHANGED" if (old_r,old_c)==(new_r,new_c)
                                           else "PARTITION_CHANGED",
                legacy_counts_and_membership_are_eligibility_requirements=True,
                 count_law="legacy_hamilton16", actual_actor_nodes_checked=72,
                 fine64_actual_quality_gate_still_required=True)

def fresh_scope():
    return dict(snapshot_count=0, reconstructed_node_laws=0, cohort_assessments=0,
                inverse_calls=0, inverse_comparisons=0, local_evaluations=0,
                legacy_enclosures=0, exact_quality_rows=0)

def evaluate_candidate(candidate, seed, modules):
    label = candidate["label"]
    need(len(SCOPES) < 9 and label == LABELS[len(SCOPES)], "fixed whole nine-candidate order")
    model = modules["neural_media_model"].from_checkpoint(
        RUNTIME.read_created(candidate["checkpoint"]),
        RUNTIME.parse(RUNTIME.read_created(candidate["layout"])))
    cohort, archives, shared = [], [], {}
    scope = fresh_scope()
    tree_api, assessment = modules["neural_media_tree"], modules["actual_ndu_assessment"]
    for context, packet in enumerate(seed["packets"]):
        check()
        PROGRESS.update(stage="actual_tree", label=label, context=context)
        capture = Capture(model, modules["neural_media_model"], modules["neural_media_codecs"])
        try:
            with modules["torch"].inference_mode(), capture:
                actual = tree_api.build_tree_text_memory(
                    capture, packet["embedding"], packet["mask"], shared)
                tree_api.evaluate_tree(actual, packet["targets"])
            raw, record = archive_tree(actual, capture, tree_api, packet, candidate["checkpoint"]["sha256"])
            need(len(raw) <= 2 << 20, "whole context archive cap")
            archives.append(RUNTIME.write("trees/"+label+"/train/"+f"{context:02d}.zip", raw))
            reduced = assessment.snapshot(actual, packet["video_id"], check, scope)
            target = bytes(packet["targets"][0][1])
            reduced["text_payload_checks"] = [
                dict(payload=i, bytes=len(p["raw"]), sha256=sha(p["raw"]), target_sha256=sha(target),
                     exact_target_bytes_equal=p["raw"] == target, exact_quality_one=p["quality"] == 1)
                for i,p in enumerate(actual["payloads"]) if p["mode"] == 0]
            need(len(reduced["text_payload_checks"]) == 19, "all 19 actual text outputs")
            cohort.append(reduced)
            del actual, raw, record
        except Exception as error:
            try:
                failure = dict(label=label, context=context, error=str(error),
                               calls=capture.calls, counts=capture.counts,
                               complete_family=False, actual_emission_prefix_retained=True)
                RUNTIME.write("failure/"+label+f"-{context:02d}.zip",
                              zip_bytes([("FAILURE.json",canonical(failure))]+capture.members()),
                              reserve=True)
            except Exception as publication_error:
                PROGRESS["prefix_publication_error"] = str(publication_error)
            raise
        del capture
        gc.collect()
    floors = [[fraction(p) for p in row] for row in seed["floors"]]
    result = assessment.assess(cohort, modules["empirical_entropic_interval"], check, scope, floors)
    need(scope["snapshot_count"] == 8 and scope["reconstructed_node_laws"] == 72
         and scope["cohort_assessments"] == scope["legacy_enclosures"] == 1
         and scope["local_evaluations"] <= 672 and scope["inverse_calls"] <= 240
         and scope["inverse_comparisons"] == 80*scope["inverse_calls"]
         and scope["exact_quality_rows"] <= 96, "finite single-cohort assessment scope")
    SCOPES.append(dict(label=label, counts=dict(scope)))
    assessment_pin = RUNTIME.json("assessments/"+label+"-train.json", result)
    structure_report = structure(cohort, seed["anchors"], modules)
    structure_pin = RUNTIME.json("structure/"+label+".json", structure_report)
    quality = []
    for law in LAWS:
        data = result["laws"][law]
        if not data["available"]:
            quality.extend(dict(law=law, context=c, mode=m, available=False)
                           for c in range(8) for m in range(4))
            continue
        need(len(data["quality"]) == 32, "all quality coordinates per available law")
        for item in data["quality"]:
            c,m = item["context"], item["modality"]
            q,k = fraction(item["expected"]),floors[c][m]
            need(fraction(item["floor"]) == k, "original floor retained")
            quality.append(dict(law=law, context=c, mode=m, available=True, quality=pair(q),
                                kappa=pair(k), passed=q >= k, deficit=pair(max(F(0),k-q))))
    need(len(quality) == 96, "all original positions retained")
    all_quality = all(row.get("passed",False) for row in quality)
    complete = not result["incomplete_paths"] and not result["domain_failures"]
    all_profiles = all(result["laws"][law]["available"]
                       and all(p["available"] for p in result["laws"][law]["profiles"].values())
                       for law in LAWS)
    text = all(c["all_text_bytes_equal"] and c["all_leaf_text_quality_one"]
               and c["all_five_actions"] for c in structure_report["contexts"])
    expected_fees = {}
    for law in LAWS:
        if any(tree["laws"][law] is None for tree in cohort):
            expected_fees[law] = None
        else:
            value = sum((mass*F((10,15,19)[leaf["depth"]],64)
                         for tree in cohort for mass,leaf in zip(tree["laws"][law],tree["leaves"])),F(0))/8
            expected_fees[law] = pair(value)
    primary = result["laws"]["legacy_hamilton16"]
    objectives = {name: primary["profiles"][name].get("interval")
                  for name in ("mean","implicit_cubic_q8over9")}
    counts_membership = (structure_report["algorithm_cell_status"] == "UNCHANGED"
                         and structure_report["algorithm_partition_status"] == "UNCHANGED")
    eligible = bool(all_quality and complete and all_profiles and text and counts_membership
                    and candidate["edit"]["original_radius_pass"]
                    and candidate["edit"]["policy_frozen_to_common_seed"])
    summary = dict(schema="terminal-common-theta-actual-candidate.v1", label=label, arm=candidate["arm"],
                   step=candidate["step"], common_seed_sha256=SEED, candidate=candidate,
                   actual_original_quality_rows=quality, all_original_96_pass=all_quality,
                   domain_and_complete=complete, all_laws_profiles_available=all_profiles,
                   exact_text_and_actions=text, scientific_eligible=eligible, archives=archives,
                    counts_membership_eligible=counts_membership,
                    policy_frozen_to_thetaF=True, fine64_actual_gate_required=True,
                   assessment=assessment_pin, structure=structure_pin,
                   expected_fees=expected_fees, objectives=objectives, assessment_counters=dict(scope),
                   cell_status=structure_report["algorithm_cell_status"],
                   partition_status=structure_report["algorithm_partition_status"],
                   heldout_used=False, foundation_encoder_forwards=0)
    pin = RUNTIME.json("endpoints/"+label+".json", summary)
    del model, cohort
    gc.collect()
    return dict(summary=summary, endpoint=pin)

def complete_family():
    need(tuple(row["label"] for row in SCOPES) == LABELS, "all nine scopes preserved")
    expected = dict(model_initial=72, model_advance=576, model_policy=648, model_head=5472,
                    codec_emit=5472, codec_decode=5472, codec_feedback=5472, codec_quality=5472)
    need(COUNTS == {key+suffix:n for key,n in expected.items()
                   for suffix in ("_entered","_returned")}, "all actual physical calls completed")
    totals = {key:sum(row["counts"].get(key,0) for row in SCOPES) for key in SCOPES[0]["counts"]}
    need(totals["snapshot_count"] == 72 and totals["reconstructed_node_laws"] == 648
         and totals["cohort_assessments"] == totals["legacy_enclosures"] == 9
         and totals["local_evaluations"] <= 6048 and totals["inverse_calls"] <= 2160
         and totals["inverse_comparisons"] == 80*totals["inverse_calls"]
         and totals["exact_quality_rows"] <= 864, "cumulative scope totals, no unbounded reset")
    return dict(physical_calls=dict(COUNTS), local_scopes=list(SCOPES), totals=totals,
                exact_fixed_candidates=9, raw_encoder_forwards=0, hidden_candidate_retries=0)
