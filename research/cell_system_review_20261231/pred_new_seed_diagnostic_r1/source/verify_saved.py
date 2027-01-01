"""Read all saved states with independent probability equations, never actors."""
from fractions import Fraction
import hashlib
import math
from pathlib import Path
import struct

import numpy as np

import diagnostic_contract as C
from family_trace import independent_frames, method_order
import independent_reference as R


def close_sequence(actual, expected, tolerance, label, maxima):
    C.require(len(actual) == len(expected), label+" shape")
    C.require(all(math.isfinite(float(x)) for x in (*actual,*expected)), label+" finite")
    error = max((abs(float(a)-float(b)) for a,b in zip(actual,expected)), default=0.0)
    maxima[label] = max(maxima.get(label,0.0),error)
    C.require(error <= tolerance,label+" tolerance")


def read_arrays(path):
    with np.load(path,allow_pickle=False) as archive:
        names = ("prior","transition","emission","readout","regime_prior","reset")
        C.require(set(archive.files) == {*names,"metadata"}, "independent NPZ members")
        arrays = {n:archive[n].copy() for n in names}
    C.require(all(x.dtype == np.dtype("<f4") for x in arrays.values()), "original F32 arrays")
    return arrays


def saved_log_projection(raw, expected_digest):
    C.require(raw.shape == (12,2) and raw.dtype == np.dtype("<f8"), "saved log joint layout")
    C.require(np.isfinite(raw).all() and C.sha(raw.tobytes()) == expected_digest,
              "complete original log state byte identity")
    values = tuple(math.exp(float(x)) for x in raw.ravel())
    C.require(abs(math.fsum(values)-1) <= 1e-12, "saved baseline normalization")
    return values


def log_class_probability(raw, truth):
    values = tuple(float(x) for x in raw[:,0 if truth == 1 else 1])
    maximum = max(values)
    return maximum+math.log(math.fsum(math.exp(x-maximum) for x in values))


def independent_score_record(record, maxima):
    """Separate scalar evaluation of the same declared scoring distribution."""
    for method in C.METHODS:
        columns = {k:[] for k in C.METRICS}
        shifts, raws = [], []
        C.require(len(record["per_step_scores"][method]) == 64, "all step scores")
        for t in range(64):
            truth,observed = record["latent_truth"][t],record["observations"][t]
            a,b,c,d = map(int,record["oracle"][t])
            q_star,f_star = Fraction(a,b),Fraction(c,d)
            if method == "known_law_oracle":
                forecast,plus,minus = float(f_star),float(q_star),float(1-q_star)
            else:
                forecast,plus,minus = record["steps"][method][t][:3]
            total = math.fsum((plus,minus))
            C.require(plus > 0 and minus > 0 and 0 < forecast < 1, "positive scoring input")
            C.require(abs(total-1) <= 1e-12, "scoring copy normalization")
            q_plus,q_minus = plus/total,minus/total
            log_plus,log_minus = math.log(q_plus),math.log(q_minus)
            decision = 1 if plus > minus else -1
            optimal = 1 if 2*a > b else -1
            oq,om,of,og = float(q_star),float(1-q_star),float(f_star),float(1-f_star)
            forecast_logs = (math.log(forecast),math.log1p(-forecast))
            row = {
                "latent_nll": -(log_plus if truth == 1 else log_minus),
                "latent_brier": (q_plus-(truth == 1))**2,
                "classification_utility": int(decision == truth),
                "observation_nll": -forecast_logs[0 if observed == 1 else 1],
                "observation_brier": (forecast-(observed == 1))**2,
                "conditional_latent_kl": math.fsum((oq*math.log(oq/q_plus),
                                                    om*math.log(om/q_minus))),
                "conditional_latent_brier": (q_plus-oq)**2,
                "conditional_classification_regret": float(abs(2*q_star-1))*int(decision != optimal),
                "conditional_observation_kl": math.fsum((of*(math.log(of)-forecast_logs[0]),
                                                         og*(math.log(og)-forecast_logs[1]))),
                "conditional_observation_brier": (forecast-of)**2,
                "normalization_shift": abs(q_plus-plus),
                "raw_latent_nll": -math.log(plus if truth == 1 else minus),
                "action": decision,
            }
            close_sequence(record["per_step_scores"][method][t],
                           [row[k] for k in C.SCORE_FIELDS],C.METRIC_TOLERANCE,
                           "saved_step_scores",maxima)
            for k in C.METRICS:
                columns[k].append(row[k])
            shifts.append(row["normalization_shift"])
            raws.append(row["raw_latent_nll"])
        expected = {k:math.fsum(v)/64 for k,v in columns.items()}
        expected.update(terminal_latent_nll=columns["latent_nll"][-1],
                        terminal_classification_utility=columns["classification_utility"][-1],
                        raw_latent_nll=math.fsum(raws)/64,
                        maximum_normalization_shift=max(shifts))
        C.require(set(record["metrics"][method]) == set(expected), "complete metrics")
        close_sequence([record["metrics"][method][k] for k in sorted(expected)],
                       [expected[k] for k in sorted(expected)],C.METRIC_TOLERANCE,
                       "saved_stream_metrics",maxima)
    return True


def input_contract(rows, group):
    family,denominator = C.FAMILIES[group]
    C.require(len(rows) == 32, "complete saved family inputs")
    for pair in range(16):
        for parity,mirror in enumerate((1,-1)):
            row = rows[2*pair+parity]
            C.require(set(row) == {"family","family_index","pair","seed","mirror",
                                  "hazard_denominator","latent_truth","observations"},
                      "saved input field set")
            C.require(all(type(row[k]) is int for k in
                          ("family_index","pair","seed","mirror","hazard_denominator")),
                      "exact integer input identities")
            C.require((row["family"],row["family_index"],row["pair"],row["seed"],
                       row["mirror"],row["hazard_denominator"]) ==
                      (family,group,pair,C.SEED_BASE+C.FAMILY_OFFSET*group+pair,mirror,denominator),
                      "fixed saved input identity")
            for key in ("latent_truth","observations"):
                C.require(len(row[key]) == 64 and all(type(x) is int and x in (-1,1)
                                                       for x in row[key]), "complete signs")
        for key in ("latent_truth","observations"):
            C.require(rows[2*pair+1][key] == [-x for x in rows[2*pair][key]], "whole mirror pair")


def verify_saved(source_root, output_root, original_inputs, original_records, identities, call):
    source_root,output_root = Path(source_root),Path(output_root)
    tables = call("independent_table_construct",R.independent_tables)
    literals = R.rule_literals((source_root/"rules/RULE_uniform_upper_n33.json").read_bytes(),
                               (source_root/"rules/RULE_uniform_lower_n33.json").read_bytes())
    arrays = {m:call("independent_baseline_load",read_arrays,source_root/"weights"/spec[0])
              for m,spec in zip(C.METHODS[2:4],C.ARTIFACTS)}
    maxima,logical_digests = {},{}
    all_records,slots_total,frames_total = [],0,0
    for group,(family,denominator) in enumerate(C.FAMILIES):
        folder = output_root/family
        rows = C.loads((folder/"INPUTS.json").read_bytes())
        input_contract(rows,group)
        C.require(rows == original_inputs[group*32:(group+1)*32], "generated input byte projection")
        C.require((folder/"RECORDS.jsonl").stat().st_size <= 32*256*1024,
                  "bounded whole record file before reading")
        with (folder/"RECORDS.jsonl").open("rb") as stream:
            wire = stream.readlines(16*1024**2+1)
        C.require(len(wire) == 32 and all(len(x) <= 256*1024 and x.endswith(b"\n") for x in wire),
                  "complete bounded serialized records")
        records = [C.loads(x) for x in wire]
        C.require(records == original_records[group*32:(group+1)*32], "original complete record projection")
        logs = np.load(folder/"BASELINE_LOG_JOINT.npy",mmap_mode="r",allow_pickle=False)
        C.require(logs.shape == (2,32,65,12,2) and logs.dtype == np.dtype("<f8"),
                  "complete saved baseline array")
        reader = iter(independent_frames(folder/"STATES.f64b"))
        logical = hashlib.sha256(b"hepta.new-seed.raw-state-bits.v1")
        for local,row in enumerate(rows):
            flow,record = group*32+local,records[local]
            C.require(record["flow"] == flow and all(record[k] == v for k,v in row.items()),
                      "record input and flow identity")
            C.require(set(record["steps"]) == set(C.METHODS[:4])
                      and set(record["metrics"]) == set(C.METHODS)
                      and set(record["per_step_scores"]) == set(C.METHODS), "complete method set")
            C.require(len(record["oracle"]) == 64 and all(len(record["steps"][m]) == 64
                                                          for m in C.METHODS[:4]), "complete timeline")
            integer_plus = integer_minus = 1
            for cursor,observed in enumerate(row["observations"]):
                integer_plus,integer_minus,f,q = call("independent_integer_oracle",
                    R.integer_oracle_step,integer_plus,integer_minus,observed,cursor,denominator)
                expected = [str(q.numerator),str(q.denominator),str(f.numerator),str(f.denominator)]
                C.require(record["oracle"][cursor] == expected, "independent exact oracle and timing")
            for j,method in enumerate(C.METHODS[2:4]):
                C.require(len(record["baseline_log_state_sha256"][method]) == 65, "all raw log identities")
                prior = call("independent_baseline_initial",R.baseline_initial,arrays[method])
                for cursor in range(65):
                    saved = call("baseline_saved_projection",saved_log_projection,
                                 logs[j,local,cursor],record["baseline_log_state_sha256"][method][cursor])
                    if cursor:
                        prior,forecast,readout,evidence = call("independent_baseline_transition",
                            R.baseline_step,arrays[method],prior,cursor-1,row["observations"][cursor-1])
                        raw_step = record["steps"][method][cursor-1]
                        C.require(len(raw_step) == 5, "baseline record shape")
                        close_sequence(raw_step[:4],(forecast,*readout,evidence),C.SUMMARY_TOLERANCE,
                                       "baseline_prediction",maxima)
                        nll = -log_class_probability(logs[j,local,cursor],row["latent_truth"][cursor-1])
                        close_sequence((raw_step[4],),(nll,),C.METRIC_TOLERANCE,
                                       "original_baseline_nll",maxima)
                    close_sequence(saved,prior,C.JOINT_TOLERANCE,"baseline_joint",maxima)
            running = {"gaussian":call("independent_gaussian_initial",R.gaussian_initial,literals),
                       "direct":(.5,.5)}
            for cursor in range(65):
                for method in method_order(flow,cursor):
                    ordinal,metadata,masses,sparse,words = call("decoded_frames",next,reader)
                    expected = dict(flow=flow,method=method,cursor=cursor,model_id=identities[method])
                    C.require(type(metadata) is dict and type(metadata.get("flow")) is int
                              and type(metadata.get("cursor")) is int, "typed state metadata")
                    C.require(metadata == expected and sparse == (method == "direct"),
                              "ordered complete state metadata")
                    C.require(ordinal == 2*(65*local+cursor)+method_order(flow,cursor).index(method),
                              "frame ordinal")
                    C.require(len(masses) == (2178 if method == "gaussian" else
                                              2 if cursor == 0 else 2*cursor*(cursor+1)), "state shape")
                    raw_meta = C.canonical(metadata)
                    logical.update(struct.pack("<II",len(raw_meta),len(words)))
                    logical.update(raw_meta)
                    logical.update(struct.pack("<"+str(len(words))+"Q",*words))
                    slots_total += len(words)
                    frames_total += 1
                    if cursor:
                        fn = R.gaussian_step if method == "gaussian" else R.direct_step
                        parameter = literals if method == "gaussian" else tables
                        running[method],forecast,evidence = call("independent_"+method+"_transition",
                            fn,running[method],cursor-1,row["observations"][cursor-1],parameter)
                        raw_step = record["steps"][method][cursor-1]
                        C.require(len(raw_step) == 10, "continuous record shape")
                        close_sequence((raw_step[0],raw_step[3]),(forecast,evidence),
                                       C.SUMMARY_TOLERANCE,method+"_prediction",maxima)
                        half = len(masses)//2
                        C.require(raw_step[1] == math.fsum(masses[half:])
                                  and raw_step[2] == math.fsum(masses[:half]),
                                  "original saved sign output")
                    close_sequence(masses,running[method],C.JOINT_TOLERANCE,method+"_joint",maxima)
                    summary = call("independent_summary",R.independent_summary,
                                   masses,cursor,method,tables,literals)
                    written = (record["initial_summary"][method] if cursor == 0 else
                               record["steps"][method][cursor-1][4:])
                    close_sequence(written,summary,C.SUMMARY_TOLERANCE,method+"_summary",maxima)
            call("independent_record_scores",independent_score_record,record,maxima)
        try:
            next(reader)
        except StopIteration:
            pass
        else:
            raise ValueError("unexpected extra family frame")
        info = C.loads((folder/"TRACE_INFO.json").read_bytes())
        C.require(info == dict(frames=4160,slots=10387584,
                              bytes=(folder/"STATES.f64b").stat().st_size,
                              original_state_bits_sha256=logical.hexdigest()),
                  "complete original state bit identity")
        logical_digests[family] = logical.hexdigest()
        all_records.extend(records)
        del logs
    C.require((frames_total,slots_total) == (8320,20775168), "all states and slots")
    C.require(len(all_records) == 64, "complete saved records")
    return dict(accepted_saved_states=True,frames=frames_total,slots=slots_total,
                exact_integer_oracle_steps=4096,independent_continuous_transitions=8192,
                independent_baseline_transitions=8192,complete_records=64,
                independent_score_rows=20480,original_state_bits_sha256=logical_digests,
                maximum_errors=maxima,actor_imports_by_verifier=0,actor_calls_by_verifier=0,
                regenerated_observations=0,privileged_oracle_not_an_actor=True,
                finite_panel_only=True)
