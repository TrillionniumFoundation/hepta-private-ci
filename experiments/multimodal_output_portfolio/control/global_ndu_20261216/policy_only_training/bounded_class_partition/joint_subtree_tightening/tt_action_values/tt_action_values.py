"""Same-state terminal q from authenticated cached rows; no CDF/actor/RNG.

Selector words are host references and requests, not native runs. An external
bounded caller authenticates this source closure and the input-index SHA.
"""
import hashlib
import json

from strict_intervals import from_bounds
from partition_rows import B, ETA, BINS, packed
from tighten_ttt_pairs import need, decode, identity, ORIGINAL_PINS, COORDINATES
from rational_odds_oracle import LAYOUT
from tt_value_rows import Values, ROLES, MASK, TAIL_COUNT, DELTA, quantized

RESULT_BLOB = "593ab9a193a92cf5ab392d3dba66e5f9f3592d18"
INDEX_SCHEMA = "hepta.teacher-tt-action-values.inputs.v1"
REPORT_LIMIT, TOTAL_LIMIT = 64 * 1024, 1024 * 1024


def encoded(value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False) + "\n").encode("ascii")
    need(len(raw) <= REPORT_LIMIT, "bounded complete action-value record")
    return raw


class Producer(Values):
    def prompt(self, record):
        target = record["target"]
        role_t = ROLES[int(target != 0)]
        role_a, role_i = ROLES[int(target != 1)], ROLES[int(target != 2)]
        initial_roles = tuple(role for role in ROLES if role in (role_a, role_i))
        initial, initial_audit = self.full_count(record["initial_row"], initial_roles)
        rows = record["gap_rows"]
        need(len(rows) == 9, "all original input-gap bins required")
        continuation, audits = [], []
        for row, (left, right) in zip(rows, BINS):
            need(row["gap"] == packed(from_bounds(left, right)), "same nine gap-bin identities")
            value, audit = self.full_count(row, (role_t,))
            continuation.append(value[role_t])
            audits.append(audit)
        catalog, catalog_ids = [], {}

        def register(value):
            lo, hi, lword, uword = quantized(value)
            key = lo, hi
            if key not in catalog_ids:
                catalog_ids[key] = len(catalog)
                catalog.append({"interval": packed(from_bounds(lo, hi)),
                                "lower_word": str(lword), "upper_word": str(uword)})
            return catalog_ids[key]

        states, tau_upper, partition_lowers, partition_uppers = [], [], [], []
        for bin_index, m_t in enumerate(continuation):
            self.check()
            qt = self.slack1 * self.C * m_t
            for n in range(8):
                current = self.C * self.weights[role_t][n]
                qs = self.slack3 * current
                qa, qi = current * initial[role_a], current * initial[role_i]
                # Checks do not remove legal actions or replace their q values.
                if role_a == ROLES[1]:
                    need(qa.lo > qs.hi, "unvisited wrong AUDIO must be cost-dominated")
                if role_i == ROLES[1]:
                    need(qi.lo > qs.hi, "unvisited wrong IMAGE must be cost-dominated")
                if role_t == ROLES[1] and n == 0:
                    need(qt.lo > qs.hi, "zero-count wrong TEXT must be cost-dominated")
                refs = [register(v) for v in (qt, qa, qi, qs)]
                optimistic, feasible, tau, low, high = self.selection(catalog, refs)
                states.append([bin_index, n, refs, optimistic, feasible, str(tau.hi)])
                tau_upper.append(tau.hi)
                partition_lowers.append(low)
                partition_uppers.append(high)
        need(len(states) == 72 and len(catalog) <= 33, "fixed state/catalog closure")
        return {
            "prompt": record["prompt"], "target": target,
            "state_before_policy": {"step": 2, "total_remaining": 6, "decoder_reserve": 2,
                                    "free_remaining": 4, "other_counts": [0, 0, 0]},
            "gap_bins": [[str(x), str(y)] for x, y in BINS],
            "common_C": packed(self.C), "slack3": packed(self.slack3), "slack1": packed(self.slack1),
            "initial_full_count": initial_audit, "gap_full_counts": audits,
            "q_catalog": catalog, "state_records": states,
            "state_record_fields": ["gap_bin", "latest_T_count", "q_catalog_T_A_I_STOP",
                                    "optimistic_Rhi", "feasible_Rlo", "tau_upper"],
            "selector_fields": ["numerator", "denominator", "high_mask", "packed_u64"],
            "legal_mask": str(MASK), "inactive_VIDEO_word": "65535", "wire_layout": LAYOUT,
            "eta": str(ETA), "Delta": str(DELTA), "exact_q_domain": ["1/3", "1"],
            "future_count_tail_upper": str(TAIL_COUNT),
            "tau_upper_range": [str(min(tau_upper)), str(max(tau_upper))],
            "selector_partition_range": [str(min(partition_lowers)), str(max(partition_uppers))],
            "host_reference_only": True, "native_calls": 0,
            "shared85_representability_verified": False,
        }


def produce(result_raw, prompt_raws, index_raw, index_sha256, emit_prompt, deadline):
    """One frozen family; exceptions never turn partial states into success."""
    need(callable(emit_prompt), "bounded create-only output callback required")
    need(type(index_sha256) is str and len(index_sha256) == 64
         and hashlib.sha256(index_raw).hexdigest() == index_sha256, "externally bound input index")
    index = decode(index_raw, REPORT_LIMIT)
    names = ["prompt_%02d.json" % i for i in range(16)]
    need(index["schema"] == INDEX_SCHEMA
         and index["original_inventory_git_blob"] == "80955dc549b63dbb2815e045ecf37361a82a7ee6"
         and index["original_transport_git_blob"] == "fad3a81029b35e79b93d54991fefce78bcce9804"
         and index["original_17_input_index_git_blob"] == "49bdfda2b473405651dd2951e33d160d803e8ae8"
         and set(index["files"]) == set(names + ["result.json"]), "original 17-input provenance")
    need(type(prompt_raws) is tuple and len(prompt_raws) == 16, "complete immutable prompt bytes")
    originals = dict(zip(names, prompt_raws))
    originals["result.json"] = result_raw
    for name, raw in originals.items():
        need(type(raw) is bytes and identity(raw) == index["files"][name], "changed original: " + name)
    need(identity(result_raw)["git_blob"] == RESULT_BLOB, "fixed coarse result")
    original = decode(result_raw, REPORT_LIMIT)
    need(original["arithmetic_complete"] is True
         and original["source_pins_declared_not_self_authenticated"] == ORIGINAL_PINS
         and original["grid"] == "original_heldout16_only" and original["eta"] == str(ETA)
         and original["barrier"] == str(B), "original ideal-real physical profile")
    work, summaries, output_bytes = Producer(deadline), [], 0
    for i, raw in enumerate(prompt_raws):
        work.check()
        record = decode(raw, 512 * 1024)
        expected = [COORDINATES[i // 4], COORDINATES[i % 4]]
        target = 2 * int(i // 4 >= 2) + int(i % 4 >= 2)
        old = original["prompt_summaries"][i]
        need(record["prompt"] == old["prompt"] == expected and old["index"] == i
             and record["target"] == old["target"] == target and old["record_bytes"] == len(raw),
             "fixed prompt/target/source order")
        report = work.prompt(record)
        report.update(index=i, original_identity=index["files"][names[i]])
        out = encoded(report)
        output_bytes += len(out)
        need(output_bytes <= TOTAL_LIMIT, "fixed complete payload cap")
        emit_prompt(i, out)
        work.check()
        summaries.append({"index": i, "prompt": expected, "target": target,
                          "record_identity": identity(out), "q_catalog_size": len(report["q_catalog"]),
                          "tau_upper_range": report["tau_upper_range"],
                          "selector_partition_range": report["selector_partition_range"]})
    need((work.physical_rows, work.tail_images, work.cached_cdf_reads, work.lp_calls,
          work.states, work.selector_requests) == (160, 160, 320, 168, 1152, 2304),
         "fixed complete work closure")
    result = {
        "schema": "hepta.teacher.tt-terminal-action-values.v1", "arithmetic_complete": True,
        "accepted": False, "statistical_acceptance": False, "training_modified": False,
        "ideal_real_constants_only": True, "F64_sampler_error_verified": False,
        "input_index_sha256": index_sha256, "original_result_identity": index["files"]["result.json"],
        "original_physical_source_priors": ORIGINAL_PINS, "source_identity_requires_external_runner": True,
        "state_family": "original16 prompts x original9 gap bins x latest T count0..7 after TT",
        "covers_all_reachable_states": False, "shared85_representability_verified": False,
        "new_CDF_calls": 0, "actor_calls": 0, "RNG_calls": 0, "native_calls": 0,
        "host_reference_only": True, "mesh_refinements": 0,
        "work": {"physical_rows": 160, "tail_image_exp": 160, "cached_CDF_reads": 320,
                 "nine_probability_LP": 168, "LP_extrema": 336, "states": 1152,
                 "legal_action_values": 4608, "selector_requests": 2304, "reference_corners": 36864},
        "prompt_summaries": summaries,
        "interpretation": "U: feasible local Rlo upper value; L: optimistic Rhi lower value",
        "remaining_evidence": "Native full-word outputs need authenticated execution; no old native cohort replay",
    }
    final = encoded(result)
    need(output_bytes + len(final) <= TOTAL_LIMIT, "complete prompt+result payload cap")
    work.check()
    return result
