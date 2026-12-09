"""Complete fixed 240-case evidence-only risk and innovation audit.

No model import/construction, forward, autograd, random draw, checkpoint load,
kernel reexecution, alpha reservation, or modification of scientific evidence.
"""
from pathlib import Path, PurePosixPath
from fractions import Fraction as F
from collections import Counter, defaultdict
import argparse
import ast
import gzip
import hashlib
import io
import json
import math
import re
import statistics
import sys
import time

TASKS = Path("/home/qq/HeptaRuntimeTasks")
STUDY = TASKS / "ndu-rr-constrained-training-b388-ai395-v2"
SOURCE = TASKS / "ndu-media-cv-b388-ai395-cross-profile-v1/admitted/v5/source"
RR_SOURCE = TASKS / "ndu-neural-positive-rr-b388-ai395-v1/candidate"
DATA = TASKS / "ndu-media-cv-b388-linux-v2/admitted/data"
ANALYSIS_SHA = "d0e9cd50d26b2160c8dac7cea32c6df76627c265fab4c8f94a8ff7fbe799f566"
PARENT_SHA = "a48728f2f56c1599d4b5f312a7cc62d1809a296a7d39e1fd96bd3bf50093799e"
RR_SHA = "d5b7d2eb2d4eedcc678141ec49f00f9813c30016da2bc62d198fe6f4df950536"
LOSS_SHA = "f699cc311a8dcaf4edffb0971eb3a9aaca28b881016e099ae440076a61a4d56f"
MODELS = ("ancestor", "cv_fixed_risk-seed202612091801")
PROFILES = ("joint", "marginal", "image", "audio", "video", "text")
MODALITIES = ("image", "audio", "video", "text")
PATTERNS = ((0, 0), (0, 1), (1, 0), (1, 1))
EXACT = "exact_actual_mass_binary64_kernel_linear_value"

def need(value, message):
    if not value:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def rational(value):
    return F(int(value[0]), int(value[1]))

def write(path, value):
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")

def digest(value):
    return sha(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())

def text_labels(raw):
    match = re.fullmatch(rb"action=(0|[1-9][0-9]*);sound=(0|[1-9][0-9]*)\n", raw)
    need(match is not None, "Original text codec schema changed")
    values = tuple(map(int, match.groups()))
    need(0 <= values[0] < 63 and 0 <= values[1] < 17, "Original text alphabet changed")
    return values

class Evidence:
    def __init__(self, directory, inventory, records):
        self.directory, self.inventory, self.records = directory, inventory, records

    def bytes(self, relative):
        name = PurePosixPath(relative)
        need(not name.is_absolute() and ".." not in name.parts, "Unsafe evidence reference")
        path = self.directory / relative
        record = self.inventory["files"][relative]
        need(path.is_file() and not path.is_symlink() and path.stat().st_size == record["bytes"],
             "Original evidence size or type changed")
        data = path.read_bytes()
        need(sha(data) == record["sha256"], "Original evidence changed: " + str(path))
        self.records[str(path)] = {"bytes": len(data), "sha256": record["sha256"]}
        return data

    def json(self, relative):
        return json.loads(self.bytes(relative))

    def packet(self, relative, torch):
        # Only retained forward packets under the fixed confirmation case are allowed.
        need(relative.endswith(("/RAW_EMISSION.pt", "/CORE.pt")) and "case-" in relative,
             "This reader never opens a private model/Adam checkpoint")
        return torch.load(io.BytesIO(self.bytes(relative)), map_location="cpu", weights_only=True)

def scalar_table(loss):
    records = loss["kernel_tables"]["complete_pattern_profile_records"]
    table = {}
    for row in records:
        key = (tuple(row["address"]), row["profile"])
        need(key not in table, "Repeated original pair/profile record")
        value = float.fromhex(row["cpu_hex"])
        need(value.hex() == float(row["cpu_value"]).hex(), "Original kernel CPU fields disagree")
        table[key] = F.from_float(value)
    def at(address, profile):
        if profile != "marginal":
            return table[tuple(address), profile]
        # Preserve original _scalar_records CPU marginal addition order.
        value = math.fsum(float(table[tuple(address), m]) for m in MODALITIES) / 4
        return F.from_float(value)
    return at

def weights(left, right):
    a = sum((x * y for x, y in zip(left[0], right[0], strict=True)), F())
    b = sum((x * y for x, y in zip(left[1], right[1], strict=True)), F())
    ta = sum(left[0], F()) * sum(right[0], F())
    tb = sum(left[1], F()) * sum(right[1], F())
    return a, b, ta, tb

def onehot(labels):
    return tuple(tuple(F(int(i == label)) for i in range(n))
                 for label, n in zip(labels, (63, 17), strict=True))

def contraction_parts(values, mass):
    k00, k01, k10, k11 = values
    a, b, ta, tb = mass
    parts = (k11 * ta * tb, (k01 - k11) * a * tb,
             (k10 - k11) * ta * b, (k00 - k01 - k10 + k11) * a * b)
    literal = (a*b, a*(tb-b), (ta-a)*b, (ta-a)*(tb-b))
    need(sum(parts, F()) == sum((p*k for p,k in zip(literal, values, strict=True)), F()),
         "Four-pattern polynomial decomposition differs")
    return parts

def direct_profile(at, profile, heads, targets, q):
    pp_parts, pq_parts = [F() for _ in range(4)], [F() for _ in range(4)]
    for i in range(4):
        for j in range(i + 1, 4):
            values = [at(("student_student", i, j, *pattern), profile) for pattern in PATTERNS]
            parts = contraction_parts(values, weights(heads[i], heads[j]))
            pp_parts = [x + y / 6 for x, y in zip(pp_parts, parts, strict=True)]
        for s, target in enumerate(targets):
            values = [at(("student_target", i, s, *pattern), profile) for pattern in PATTERNS]
            parts = contraction_parts(values, weights(heads[i], onehot(target)))
            pq_parts = [x + q[s] * y / 4 for x, y in zip(pq_parts, parts, strict=True)]
    qq = sum((q[s] * q[t] * (1 if s == t else 2) *
              at(("target_target", s, t), profile)
              for s in range(len(q)) for t in range(s, len(q))), F())
    pp, pq = sum(pp_parts, F()), sum(pq_parts, F())
    return {"PP": pp, "PQ": pq, "QQ": qq, "risk": pp - 2 * pq + qq,
            "PP_four_pattern_parts": pp_parts, "PQ_four_pattern_parts": pq_parts}

def encode_form(form):
    return {k: [str(x) for x in v] if isinstance(v, list) else str(v) for k, v in form.items()}

def target_dependence(labels, q, target_rows):
    a, b, ab = defaultdict(F), defaultdict(F), defaultdict(F)
    media, text, both = defaultdict(F), defaultdict(F), defaultdict(F)
    for label, weight, row in zip(labels, q, target_rows, strict=True):
        a[label[0]] += weight
        b[label[1]] += weight
        ab[label] += weight
        signature = tuple(row["media_sha256"][m] for m in ("image", "audio", "video"))
        media[signature] += weight
        text[label] += weight
        both[signature, label] += weight
    head_tv = sum((abs(ab.get((x,y), F()) - a[x]*b[y]) for x in a for y in b), F()) / 2
    media_tv = sum((abs(both.get((m,t), F()) - media[m]*text[t]) for m in media for t in text), F()) / 2
    return {"exact_Q_head_product_TV": str(head_tv), "exact_Q_media_vs_text_TV": str(media_tv),
            "head0_support": len(a), "head1_support": len(b), "joint_text_support": len(ab),
            "interpretation": "Complete conditional target Q only, not an impossibility theorem for a shared-latent generator"}

def run(destination):
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    rng_before = torch.get_rng_state().clone()
    wall, cpu = time.perf_counter(), time.process_time()
    original_analysis = (STUDY / "analysis/RESULTS.json").read_bytes()
    need(sha(original_analysis) == ANALYSIS_SHA, "Original complete study result changed")
    analysis = json.loads(original_analysis)
    source_manifest = (SOURCE / "NUMERICAL_SOURCE_MANIFEST.json").read_bytes()
    rr_manifest = (RR_SOURCE / "SOURCE_MANIFEST.json").read_bytes()
    need(sha(source_manifest) == PARENT_SHA and sha(rr_manifest) == RR_SHA, "Original source identity changed")
    need(sha((SOURCE / "proper_joint_rb_v1/loss.py").read_bytes()) == LOSS_SHA, "Original loss changed")
    rr_declared = json.loads(rr_manifest)["files"]
    seed_source = (RR_SOURCE / "plan.py").read_bytes()
    need(sha(seed_source) == rr_declared["plan.py"], "Original seed source changed")
    node = [x for x in ast.parse(seed_source).body if isinstance(x, ast.FunctionDef) and x.name == "seed"]
    need(len(node) == 1, "Original seed function missing")
    seed_globals = {"json": json, "hashlib": hashlib}
    exec(compile(ast.Module(body=node, type_ignores=[]), str(RR_SOURCE / "plan.py"), "exec"), seed_globals)
    owned_seed = seed_globals["seed"]
    records, case_rows, ownership = {}, [], {}
    seed_to_owners = defaultdict(set)
    seed_findings, rng_findings, all_seed_rows = [], [], []
    kernel_verifications = 0
    known_initial_states = {}
    complete_blocks = []
    selected_core_packets = selected_emission_packets = all_edges = all_deliveries = 0

    with gzip.open(destination / "CASES.jsonl.gz", "xt", encoding="utf-8") as case_stream:
        for endpoint in MODELS:
            matching = [r for r in analysis["all101_jobs"]
                        if r["job_id"].startswith("CONFIRMATION/" + endpoint + "/")]
            need(len(matching) == 2, "Fixed confirmation shard population changed")
            for block in sorted(matching, key=lambda r: r["job_id"]):
                directory = STUDY / "blocks" / block["job_id"]
                inv_raw, result_raw = (directory / "ALL_FILES.json").read_bytes(), (directory / "RESULTS.json").read_bytes()
                need(sha(inv_raw) == block["inventory_sha256"] and sha(result_raw) == block["result_sha256"],
                     "Original completed block identity differs")
                inventory, result = json.loads(inv_raw), json.loads(result_raw)
                need(result["endpoint"] == endpoint and len(result["cases"]) == 60
                     and result["actual_autograd_calls"] == result["actual_optimizer_updates"] == 0,
                     "Unexpected original confirmation population")
                evidence = Evidence(directory, inventory, records)
                complete_blocks.append({"job_id": block["job_id"], "result_sha256": block["result_sha256"],
                                        "inventory_sha256": block["inventory_sha256"]})
                for declared_row in result["cases"]:
                    previous_edges, previous_deliveries = all_edges, all_deliveries
                    prefix = f"case-{declared_row['index']:03d}"
                    case = evidence.json(prefix + "/CASE.json")
                    case_result = evidence.json(prefix + "/RESULTS.json")
                    need(case_result == declared_row and case["case_id"] == declared_row["case_id"],
                         "Original per-case identity differs")
                    loss_raw = evidence.bytes(prefix + "/RISK_LOSS.json.gz")
                    need(sha(loss_raw) == declared_row["risk_loss_sha256"], "Original risk binding differs")
                    loss = json.loads(gzip.decompress(loss_raw))
                    target_raw = evidence.bytes(prefix + "/TARGETS.json")
                    need(sha(target_raw) == declared_row["target_receipt_sha256"], "Original target binding differs")
                    target = json.loads(target_raw)
                    forms = {(f["arm"], f["estimator"]): f for f in loss["new_forms"]}
                    q = tuple(rational(x) for x in forms["joint", "target_text_rb"]["target_weights_exact"])
                    need(sum(q, F()) == 1 and len(q) == target["full_support_count"], "Complete Q mass differs")
                    labels = []
                    for support, weight in zip(target["full_support"], q, strict=True):
                        need(rational(support["weight"]) == weight, "Q weight mismatch")
                        relative = PurePosixPath(support["template_reference"])
                        need(not relative.is_absolute() and ".." not in relative.parts, "Unsafe target reference")
                        path = DATA / str(relative) / "media/text.txt"
                        raw = path.read_bytes()
                        need(sha(raw) == support["media_sha256"]["text"], "Original target text changed")
                        records[str(path)] = {"bytes": len(raw), "sha256": sha(raw)}
                        labels.append(text_labels(raw))
                    heads, sampled_heads, selected_seeds = [], [], []
                    need(len(case["root_namespaces"]) == len(set(case["root_namespaces"])) == 4,
                         "The four designated roots do not have distinct namespaces")
                    for root_index, namespace in enumerate(case["root_namespaces"]):
                        root_rel = prefix + f"/tree-{root_index:02d}"
                        root_dir = directory / root_rel
                        for purpose, filename in (("core", "EDGE.json"), ("emission", "DELIVERY.json")):
                            wanted = {name for name in inventory["files"]
                                      if name.startswith(root_rel + "/") and name.endswith("/" + filename)}
                            observed = {path.relative_to(directory).as_posix() for path in root_dir.rglob(filename)}
                            need(observed == wanted and wanted, "Actual innovation metadata population changed")
                            for rel in sorted(wanted):
                                path = directory / rel
                                entry = evidence.json(rel)
                                address = tuple(entry["address"])
                                expected = owned_seed(namespace, case["mask"], purpose, address)
                                actual = entry["seed" if purpose == "core" else "emission_seed"]
                                need(type(actual) is int and 0 <= actual < 2**63, "Original seed type or range changed")
                                owner = json.dumps([namespace, case["mask"], purpose, list(address)], separators=(",", ":"))
                                if actual != expected:
                                    seed_findings.append({"owner": owner, "actual": str(actual), "expected": str(expected)})
                                if owner in ownership and ownership[owner] != actual:
                                    seed_findings.append({"owner": owner, "reason": "same coordinate changed across fixed paired models"})
                                ownership[owner] = actual
                                seed_to_owners[actual].add(owner)
                                all_seed_rows.append({"endpoint": endpoint, "case_id": case["case_id"],
                                    "root": root_index, "purpose": purpose, "address": list(address),
                                    "owned_coordinate": owner, "seed_decimal_string": str(actual),
                                    "source_metadata_sha256": sha(json.dumps(entry, sort_keys=True).encode()),
                                    "original_file_sha256": records[str(path)]["sha256"]})
                                all_edges += purpose == "core"
                                all_deliveries += purpose == "emission"
                        leaf = root_rel + "/child-00/child-00/child-00"
                        packet = evidence.packet(leaf + "/RAW_EMISSION.pt", torch)
                        selected_emission_packets += 1
                        expected = owned_seed(namespace, case["mask"], "emission", (0,0,0))
                        need(packet["seed"] == expected, "Selected actual emission used another seed")
                        sampled = tuple(int(x) for x in packet["sampled"]["text"].reshape(-1).tolist())
                        raw_text = evidence.bytes(leaf + "/media/text.txt")
                        need(text_labels(raw_text) == sampled, "Actual sampled and delivered text differ")
                        tables = packet["text_probabilities"]
                        need(len(tables) == 2 and [tuple(t.shape) for t in tables] == [(63,), (17,)]
                             and all(t.dtype == torch.float64 and not t.requires_grad and bool(torch.isfinite(t).all())
                                     and bool((t >= 0).all()) for t in tables), "Literal returned head table differs")
                        literal = tuple(tuple(F.from_float(x) for x in t.tolist()) for t in tables)
                        for h, values in enumerate(literal):
                            need(sum(values, F()) == rational(loss["probabilities"][root_index][h]["exact_binary64_mass"]),
                                 "Actual probability mass receipt mismatch")
                        heads.append(literal)
                        sampled_heads.append(onehot(sampled))
                        selected_seeds.append(str(expected))
                        packets = [(packet, expected, "emission", (0,0,0))]
                        for depth in (1,2,3):
                            rel = root_rel + "/child-00" * depth + "/CORE.pt"
                            cp = evidence.packet(rel, torch)
                            selected_core_packets += 1
                            packets.append((cp, owned_seed(namespace, case["mask"], "core", (0,)*depth),
                                            "core", (0,)*depth))
                        for payload, seed_value, family, address in packets:
                            if seed_value not in known_initial_states:
                                # Initializing a private Generator draws no random value.
                                known_initial_states[seed_value] = torch.Generator(device="cpu").manual_seed(seed_value).get_state()
                            before = payload["rng_before"]
                            if not torch.equal(before, known_initial_states[seed_value]):
                                rng_findings.append({"namespace": namespace, "family": family, "address": list(address),
                                                     "reason": "saved before state differs from owned seeded Generator"})
                        del packets, packet
                    need(len(set(selected_seeds)) == 4, "Designated emission seeds are aliased")
                    need(all_edges - previous_edges == declared_row["actual_core_transitions"]
                         and all_deliveries - previous_deliveries == declared_row["actual_outputs"],
                         "Seed audit omitted part of the original complete RR population")
                    at = scalar_table(loss)
                    direct = {}
                    for profile in PROFILES:
                        for estimator, head_population in (("target_rb", sampled_heads), ("target_text_rb", heads)):
                            value = direct_profile(at, profile, head_population, labels, q)
                            if profile in ("joint", "marginal"):
                                certificate = forms[profile, estimator]
                                exact_r = rational(certificate["risk"][EXACT])
                                c = sum((rational(row[EXACT]) for row in certificate["coefficients"]), F())
                                need(value["risk"] == exact_r and value["PP"] == c - exact_r + value["QQ"]
                                     and value["PQ"] == c / 2 - exact_r + value["QQ"],
                                     "Direct literal head/pattern sum differs from the original exact certificates")
                                actual = float.fromhex(certificate["risk"]["actual_cpu_hex"])
                                if profile == "joint":
                                    field = "joint_sampled_text" if estimator == "target_rb" else "joint"
                                    need(actual.hex() == float(declared_row[field]).hex(), "Original CPU risk binding differs")
                                value["original_cpu_risk_exact"] = F.from_float(actual)
                                value["original_cpu_minus_exact_reference"] = F.from_float(actual) - exact_r
                                kernel_verifications += 1
                            direct[profile + "/" + estimator] = encode_form(value)
                    differences = {}
                    for profile in PROFILES:
                        sampled = direct[profile + "/target_rb"]
                        integrated = direct[profile + "/target_text_rb"]
                        differences[profile] = {name: str(F(sampled[name]) - F(integrated[name]))
                                                for name in ("PP","PQ","QQ","risk")}
                        need(F(differences[profile]["QQ"]) == 0, "Same-Q forms changed QQ")
                    row = {"endpoint": endpoint, "case_id": case["case_id"], "shard": block["job_id"].split("/")[-1],
                        "index": case["index"], "mask": case["mask"], "risk_loss_sha256": sha(loss_raw),
                        "target_receipt_sha256": sha(target_raw), "forms": direct,
                        "sampled_minus_student_text_integrated": differences,
                        "target_dependence": target_dependence(labels, q, target["full_support"]),
                        "designated_emission_seeds_decimal_strings": selected_seeds,
                        "head_mass_defects": [[str(sum(h, F()) - 1) for h in pair] for pair in heads],
                        "new_forward_calls": 0}
                    case_stream.write(json.dumps(row, sort_keys=True) + "\n")
                    case_stream.flush()
                    case_rows.append(row)
    need(len(case_rows) == 240 and Counter(r["endpoint"] for r in case_rows) == Counter({m:120 for m in MODELS}),
         "Incomplete fixed 240-case audit")
    collisions = [{"seed_decimal_string": str(seed_value), "distinct_owned_coordinates": sorted(owners)}
                  for seed_value, owners in seed_to_owners.items() if len(owners) > 1]
    with gzip.open(destination / "OWNED_INNOVATIONS.jsonl.gz", "xt", encoding="utf-8") as stream:
        for row in all_seed_rows:
            stream.write(json.dumps(row, sort_keys=True) + "\n")
    with gzip.open(destination / "INPUT_FILES.json.gz", "xt", encoding="utf-8") as stream:
        json.dump({"files": records, "count": len(records)}, stream, sort_keys=True)
    summaries = {}
    for endpoint in MODELS:
        rows = [r for r in case_rows if r["endpoint"] == endpoint]
        values = {}
        for profile in PROFILES:
            values[profile] = {}
            for field in ("PP", "PQ", "QQ", "risk"):
                delta = [F(r["sampled_minus_student_text_integrated"][profile][field]) for r in rows]
                values[profile][field] = {"mean_difference_exact": str(sum(delta, F()) / len(delta)),
                    "mean_difference": float(sum(delta, F()) / len(delta)),
                    "case_SD_descriptive": statistics.stdev(map(float, delta)),
                    "case_min": float(min(delta)), "case_max": float(max(delta))}
            for estimator in ("target_rb", "target_text_rb"):
                values[profile][estimator] = {field: float(sum((F(r["forms"][profile+"/"+estimator][field])
                    for r in rows), F()) / len(rows)) for field in ("PP","PQ","QQ","risk")}
        summaries[endpoint] = {"cases": len(rows), "profiles": values,
            "target_head_product_TV_range": [min(float(F(r["target_dependence"]["exact_Q_head_product_TV"])) for r in rows),
                                           max(float(F(r["target_dependence"]["exact_Q_head_product_TV"])) for r in rows)]}
    need(torch.equal(rng_before, torch.get_rng_state()), "Evidence readback changed global CPU RNG")
    return {"schema": "hepta.complete-old-risk-innovation-readback.f5db.v1", "status": "complete",
        "original_analysis_sha256": ANALYSIS_SHA, "models": list(MODELS), "cases": 240,
        "original_confirmation_blocks": complete_blocks, "source_loss_sha256": LOSS_SHA,
        "original_RR_seed_source_sha256": sha(seed_source), "exact_certificate_comparisons": kernel_verifications,
        "selected_emission_packets": selected_emission_packets, "selected_core_packets": selected_core_packets,
        "all_actual_edge_metadata": all_edges, "all_actual_delivery_metadata": all_deliveries,
        "actual_owned_coordinates": len(ownership), "paired_model_coordinate_records": len(all_seed_rows),
        "distinct_seed_collisions": collisions, "seed_owner_findings": seed_findings, "rng_before_findings": rng_findings,
        "shared_encoder_is_deterministic_conditioning_not_a_stochastic_root_reuse": True,
        "paired_model_same_coordinate_reuse_is_intended_common_random_numbers": True,
        "ideal_independence_of_deterministic_PRNG_streams_certified": False,
        "summaries": summaries, "input_files_hashed": len(records),
        "four_pattern_order": ["all_mismatch_baseline", "head0_equality", "head1_equality", "head_equality_product"],
        "QQ_not_decomposed_into_unrecorded_counterfactual_target_patterns": True,
        "no_head_mass_renormalization": True,
        "risk_decomposition_is_exact_finite_table_arithmetic_not_rounded_program_RB_identity": True,
        "fixed_old_grid_not_fresh_nu_seed_population": True,
        "joint_vs_marginal_profiles_are_different_kernels_not_causal_attribution": True,
        "sample_standard_deviations_are_descriptive_not_new_inference_or_alpha": True,
        "numerical_totality_natural_generalization_or_architectural_impossibility_proved": False,
        "model_instances_constructed": 0, "new_neural_forward_calls": 0, "new_autograd_calls": 0,
        "new_scientific_random_draws": 0, "new_alpha_claims": 0, "private_checkpoints_read": False,
        "global_cpu_rng_unchanged": True, "original_scientific_evidence_modified": False,
        "elapsed": {"wall_seconds": time.perf_counter()-wall, "cpu_seconds": time.process_time()-cpu}}

if __name__ == "__main__":
    need(not sys.flags.optimize, "Do not disable evidence checks")
    sys.dont_write_bytecode = True
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        result = run(args.output)
        write(args.output / "RESULT.json", result)
        print(json.dumps({"status": result["status"], "cases": result["cases"],
            "result_sha256": sha((args.output/"RESULT.json").read_bytes()), "new_forward_calls": 0,
            "seed_owner_findings": len(result["seed_owner_findings"]),
            "rng_before_findings": len(result["rng_before_findings"]),
            "distinct_seed_collisions": len(result["distinct_seed_collisions"])}, sort_keys=True))
    except BaseException as error:
        write(args.output / "FAILED.json", {"exception": type(error).__name__, "message": str(error),
            "original_science_modified": False, "new_forward_calls": 0, "partial_readback_retained": True})
        raise
