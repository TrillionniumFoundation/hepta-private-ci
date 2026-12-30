#!/usr/bin/env python3
"""One frozen HIA qualification. Python supplies transport and an independent numeric oracle."""
import argparse
from collections import Counter
import ctypes
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
sys.dont_write_bytecode = True
from cases import row_cases, group_cases

ROOT = Path(__file__).resolve().parent
MAX64 = (1 << 64) - 1
ROW_TAG = 0x5257000000000000
GROUP_TAG = 0x4752000000000000
ARITY = {"price_row_first":6, "price_row_finish":5,
         "price_group_begin":2, "price_group_add":2, "price_quality_decide":2}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def as_float(word):
    return struct.unpack("<f", struct.pack("<I", word))[0]

def packed(words):
    require(len(words) == 8, "one ABI batch is eight FP32 slots")
    require(all(type(x) is int and 0 <= x < (1 << 32) for x in words), "u32 slots only")
    return tuple(words[2*i] | (words[2*i+1] << 32) for i in range(4))

def row_word(n, label, winner, best, pending=0):
    return ROW_TAG | best | (winner << 32) | (label << 36) | (n << 40) | (pending << 45)

def group_word(rows, n, seen=0, correct=0):
    return GROUP_TAG | seen | (correct << 7) | (rows << 14) | (n << 21)

def quality_word(rows, n, before, after):
    return int(after > before) | (before << 8) | (after << 16) | (rows << 24) | (n << 32)

def oracle_row(n, label, words, first=False):
    if not (2 <= n <= 16 and 0 <= label < n):
        return MAX64
    end = 8 if first or n <= 8 else 16
    used = min(n, end)
    if any(words[used:end]):
        return MAX64
    values = [as_float(x) for x in words[:used]]
    if not all(math.isfinite(x) for x in values):
        return MAX64
    winner = max(range(used), key=lambda i: values[i])
    return row_word(n, label, winner, words[winner], int(first and n > 8))

class Native:
    def __init__(self, path, observations):
        self.library = ctypes.CDLL(str(path))
        self.observations = observations
        self.calls = Counter()
        self.categories = Counter()
        self.category = "unclassified"
        for name, arity in ARITY.items():
            fn = getattr(self.library, name)
            fn.argtypes = [ctypes.c_uint64] * arity
            fn.restype = ctypes.c_uint64
    def call(self, name, *args, expected):
        require(name in ARITY and len(args) == ARITY[name], "closed scalar ABI")
        require(all(type(x) is int and 0 <= x <= MAX64 for x in args), "u64 transport input")
        require(sum(self.calls.values()) < 25000, "frozen native call ceiling exceeded")
        self.calls[name] += 1
        self.categories[self.category] += 1
        observed = int(getattr(self.library, name)(*args))
        row = {"category":self.category, "function":name,
               "arguments_hex":[f"{x:016x}" for x in args],
               "observed_hex":f"{observed:016x}", "expected_hex":f"{expected:016x}",
               "matches":observed == expected}
        self.observations.write(json.dumps(row, sort_keys=True) + "\n")
        self.observations.flush()
        require(observed == expected, "native differential mismatch: " + json.dumps(row))
        return observed
    def row(self, n, label, words):
        require(len(words) == 16, "test transport contains 16 canonical slots")
        state = self.call("price_row_first", n, label, *packed(words[:8]),
                          expected=oracle_row(n,label,words,first=True))
        if state == MAX64:
            return state
        if n > 8:
            state = self.call("price_row_finish", state, *packed(words[8:]),
                              expected=oracle_row(n,label,words))
        else:
            require(state == oracle_row(n,label,words), "completed first batch differs")
        return state
    def group(self, words_rows, labels, n):
        rows = len(words_rows)
        require(rows == len(labels) and 1 <= rows <= 64, "fixed group row contract")
        state = self.call("price_group_begin", rows, n, expected=group_word(rows,n))
        correct = 0
        for index,(words,label) in enumerate(zip(words_rows,labels)):
            row = self.row(n,label,words)
            require(row != MAX64, "valid group fixture became invalid")
            expected_row = oracle_row(n,label,words)
            winner = (expected_row >> 32) & 15
            correct += int(winner == label)
            state = self.call("price_group_add", state,row,
                              expected=group_word(rows,n,index+1,correct))
        return state,correct

def synthetic_matrix(rows,n,correct):
    output = []
    for index in range(rows):
        winner = 0 if index < correct else 1
        output.append([0x40000000 if j == winner else 0x3f800000 for j in range(n)] + [0]*(16-n))
    return output


def run_controls(native):
    native.category = "state_phase_and_bounds"
    controls = []
    zero_words = [0]*16
    done7 = native.row(7,0,zero_words)
    empty7 = native.call("price_group_begin",3,7,expected=group_word(3,7))
    done2 = native.row(2,0,zero_words)
    native.call("price_row_finish",done2,0,0,0,0,expected=MAX64)
    controls.append("finish_rejects_already_complete_short_row")
    pending9 = native.call("price_row_first",9,0,0,0,0,0,
                          expected=row_word(9,0,0,0,1))
    empty9 = native.call("price_group_begin",1,9,expected=group_word(1,9))
    native.call("price_group_add",empty9,pending9,expected=MAX64)
    controls.append("group_rejects_missing_second_half")
    done9 = native.call("price_row_finish",pending9,0,0,0,0,expected=row_word(9,0,0,0))
    native.call("price_row_finish",done9,0,0,0,0,expected=MAX64)
    controls.append("finish_rejects_repeat")
    native.call("price_row_finish",pending9,0x80000000 << 32,0,0,0,expected=MAX64)
    controls.append("second_half_unused_negative_zero_rejected")
    invalid_rows = [
        ("row_reserved",done7 ^ (1<<46)),
        ("row_tag",done7 ^ (1<<48)),
        ("row_nonfinite_best",row_word(7,0,0,0x7f800000)),
        ("row_label",row_word(7,7,0,0)),
        ("row_winner",row_word(7,0,7,0)),
        ("row_n_low",row_word(1,0,0,0)),
        ("row_n_high",row_word(17,0,0,0)),
        ("pending_short_row",row_word(7,0,0,0,1)),
        ("pending_second_half_winner",row_word(9,0,8,0,1)),
        ("row_invalid_sentinel",MAX64),
    ]
    for name,row in invalid_rows:
        native.call("price_group_add",empty7,row,expected=MAX64)
        controls.append(name)
    for rows,n in [(0,7),(65,7),(MAX64,7),(1,0),(1,1),(1,17),(1,MAX64)]:
        native.call("price_group_begin",rows,n,expected=MAX64)
        controls.append("invalid_group_dimensions_" + str(rows) + "_" + str(n))
    completed7,_ = native.group([zero_words]*3,[0]*3,7)
    invalid_groups = [
        ("group_reserved",empty7 ^ (1<<26)),
        ("group_tag",empty7 ^ (1<<48)),
        ("seen_exceeds_rows",group_word(3,7,4,0)),
        ("correct_exceeds_seen",group_word(3,7,1,2)),
        ("group_rows_zero",group_word(0,7)),
        ("group_rows_65",group_word(65,7)),
        ("group_n_one",group_word(3,1)),
        ("group_n_17",group_word(3,17)),
        ("correct_exceeds_64",group_word(64,7,64,127)),
        ("group_invalid_sentinel",MAX64),
    ]
    for name,state in invalid_groups:
        native.call("price_group_add",state,done7,expected=MAX64)
        native.call("price_quality_decide",state,completed7,expected=2)
        controls.append(name)
    native.call("price_quality_decide",empty7,empty7,expected=2)
    partial = native.call("price_group_add",empty7,done7,expected=group_word(3,7,1,1))
    native.call("price_quality_decide",partial,partial,expected=2)
    partial = native.call("price_group_add",partial,done7,expected=group_word(3,7,2,2))
    native.call("price_quality_decide",partial,partial,expected=2)
    native.call("price_group_add",completed7,done7,expected=MAX64)
    native.call("price_group_add",empty7,done2,expected=MAX64)
    controls += ["empty_groups_invalid","incomplete_groups_invalid",
                 "missing_last_row_invalid","extra_row_invalid","row_group_n_mismatch"]
    complete_one7,_ = native.group([zero_words],[0],7)
    complete_one2,_ = native.group([zero_words],[0],2)
    native.call("price_quality_decide",complete_one7,completed7,expected=2)
    native.call("price_quality_decide",complete_one7,complete_one2,expected=2)
    controls += ["comparison_row_count_mismatch","comparison_class_count_mismatch"]

    # Deliberate scope control: valid encoded counters do not authenticate history.
    native.category = "scope_limit_not_history_authentication"
    fabricated_before = group_word(3,7,3,0)
    fabricated_after = group_word(3,7,3,1)
    forged_decision = native.call("price_quality_decide",fabricated_before,fabricated_after,
                                 expected=quality_word(3,7,0,1))
    require((forged_decision & 255) == 1, "expected format-only boundary changed")
    host_rejections = 0
    for value in [-1,MAX64+1,True,1.0]:
        calls_before = sum(native.calls.values())
        try:
            native.call("price_group_begin",value,7,expected=0)
        except RuntimeError:
            require(sum(native.calls.values()) == calls_before, "host rejection invoked native")
            host_rejections += 1
        else:
            raise RuntimeError("invalid Python transport type accepted")
    return {
        "control_names":controls,
        "control_groups":len(controls),
        "host_transport_rejections":host_rejections,
        "syntactically_valid_fabricated_history_can_pass":True,
        "fabricated_history_native_calls":1,
        "fabricated_history_is_model_quality_evidence":False,
    }


def case_commitments():
    digest = hashlib.sha256()
    categories = Counter()
    for category,n,label,words in row_cases():
        categories[category] += 1
        digest.update((json.dumps([category,n,label,words],separators=(",",":"))+"\n").encode())
    groups = list(group_cases())
    gdigest = sha((json.dumps(groups,separators=(",",":"))+"\n").encode())
    return {"row_case_counts":dict(categories), "row_cases":sum(categories.values()),
            "row_case_stream_sha256":digest.hexdigest(),
            "group_case_count":len(groups), "group_case_stream_sha256":gdigest}

def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--compiler",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    started = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU,(60,70))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,16<<20))
    signal.alarm(180)
    affinity = os.sched_getaffinity(0)
    os.sched_setaffinity(0,{min(affinity)})
    os.nice(10)
    require(sys.platform == "linux" and os.uname().machine == "x86_64"
            and sys.byteorder == "little" and ctypes.sizeof(ctypes.c_void_p) == 8,
            "qualified execution target is Linux x86-64 LP64 little endian")
    output = args.output.resolve()
    output.mkdir(exist_ok=False)
    native = None
    protocol_bytes = (ROOT/"PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    try:
        for name,expected in protocol["source_files_sha256"].items():
            require(sha((ROOT/name).read_bytes()) == expected, "frozen source mismatch: "+name)
        require(case_commitments() == protocol["case_commitments"], "frozen cases changed")
        compiler = args.compiler.resolve(strict=True)
        for name,expected in protocol["compiler_module_sha256"].items():
            require(sha((compiler/name).read_bytes()) == expected, "compiler source mismatch: "+name)
        sys.path.insert(0,str(compiler))
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program_native import compile_program_machine, emit_program_machine
        source = (ROOT/"price_group_quality.hepta").read_bytes()
        core = assemble_program(source)
        document = core.as_dict() if hasattr(core,"as_dict") else core
        (output/"core.json").write_text(json.dumps(document,indent=2,sort_keys=True)+"\n")
        image = emit_program_machine(core)
        require(image.implementation_sha256 == protocol["backend_implementation_sha256"],
                "whole selected backend identity changed")
        (output/"price_group_quality.o").write_bytes(image.object_bytes)
        receipt = compile_program_machine(image,program=core,
            output=output/"price_group_quality.so",linker="ld",timeout_seconds=30)
        (output/"build_receipt.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
        require(receipt["object_sha256"] == sha(image.object_bytes), "linked object differs")
        require(receipt["toolchain"]["sha256"] == protocol["linker_sha256"], "linker identity changed")
        require(set(ARITY) == set(receipt["exports"]), "native export inventory differs")
        library = output/"price_group_quality.so"
        require(sha(library.read_bytes()) == receipt["artifact_sha256"], "linked ELF identity mismatch")
        with (output/"observations.jsonl").open("x") as observations:
            native = Native(library,observations)
            row_counts = Counter()
            for category,n,label,words in row_cases():
                native.category = category
                native.row(n,label,words)
                row_counts[category] += 1
            group_results = []
            native.category = "strict_group_comparison"
            for rows,n,before_count,after_count in group_cases():
                labels = [0]*rows
                before,bc = native.group(synthetic_matrix(rows,n,before_count),labels,n)
                after,ac = native.group(synthetic_matrix(rows,n,after_count),labels,n)
                require((bc,ac) == (before_count,after_count), "reference group count differs")
                word = native.call("price_quality_decide",before,after,
                                   expected=quality_word(rows,n,bc,ac))
                group_results.append({"rows":rows,"n":n,"before":bc,"after":ac,
                                      "native_word_hex":f"{word:016x}","status":word&255})
            controls = run_controls(native)
            native.category = "known_real_fixture_replay"
            fixture = json.loads((ROOT/"KNOWN_PRICE_FIXTURE.json").read_bytes())
            parent_rows = fixture["groups"]["child"]
            candidate_rows = fixture["groups"]["unprotected_direct_guarded_ball"]
            require([r["measurement_index"] for r in parent_rows] == [0,15,31]
                    == [r["measurement_index"] for r in candidate_rows], "fixed row identity changed")
            labels = [r["label"] for r in parent_rows]
            require(labels == [r["label"] for r in candidate_rows], "fixed label binding changed")
            for row in parent_rows+candidate_rows:
                require(len(row["logits_u32"]) == 7, "known fixture width")
                for value,bits in zip(row["logits_decimal"],row["logits_u32"]):
                    require(math.isfinite(value) and as_float(bits) == value
                            and struct.unpack("<I",struct.pack("<f",value))[0] == bits,
                            "known JSON logit lost its exact F32 identity")
            before,bc = native.group([r["logits_u32"]+[0]*9 for r in parent_rows],labels,7)
            after,ac = native.group([r["logits_u32"]+[0]*9 for r in candidate_rows],labels,7)
            word = native.call("price_quality_decide",before,after,expected=quality_word(3,7,0,0))
            require((bc,ac) == (0,0) and (word&255) == 0, "known no-improvement fixture must reject")
            real = {"source_result_sha256":fixture["source_sha256"]["RESULT.public.json"],
                    "fixture_sha256":sha((ROOT/"KNOWN_PRICE_FIXTURE.json").read_bytes()),
                    "rows":3,"n":7,"child_correct":bc,"candidate_correct":ac,
                    "native_word_hex":f"{word:016x}","status":word&255,
                    "accepted":(word&255)==1,"known_result_replay":True,
                    "new_model_calls":0,"new_observations":0}
        for name,expected in protocol["source_files_sha256"].items():
            require(sha((ROOT/name).read_bytes()) == expected, "frozen source changed during execution")
        result = {
            "schema":"hepta.price-group-quality.native-qualification.v1",
            "result":"PASS_FROZEN_NUMERICAL_COMPONENT",
            "timestamp_utc":datetime.now(timezone.utc).isoformat(),
            "protocol_sha256":sha(protocol_bytes),
            "source_sha256":sha(source),
            "driver_sha256":sha(Path(__file__).read_bytes()),
            "backend_implementation_sha256":image.implementation_sha256,
            "object_sha256":sha(image.object_bytes),
            "artifact_sha256":sha(library.read_bytes()),
            "build_receipt_sha256":sha((output/"build_receipt.json").read_bytes()),
            "observations_sha256":sha((output/"observations.jsonl").read_bytes()),
            "row_case_counts":dict(row_counts),
            "row_cases":sum(row_counts.values()),
            "native_abi_call_counts":dict(native.calls),
            "native_abi_calls":sum(native.calls.values()),
            "native_calls_by_category":dict(native.categories),
            "strict_group_comparisons":group_results,
            "controls":controls,
            "known_real_fixture":real,
            "all_oracle_comparisons_match":True,
            "native_hia_executed":True,
            "native_counter_and_decision_not_python":True,
            "host_role":"exact packing, bounded row dispatch, independent reference checking and receipt writing",
            "python":sys.version,"platform":os.uname().sysname+" "+os.uname().machine,
            "CPU_affinity_count":len(os.sched_getaffinity(0)),
            "total_process_CPU_seconds":time.process_time(),
            "qualification_main_wall_seconds":time.monotonic()-started,
            "maxrss_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "limits":protocol["limits"],
            "independent_machine_refinement_proof":False,
            "trusted_external_evaluation_binding":False,
            "MCP_quality_route_implemented":False,
            "automatic_artifact_restore_executed":False,
            "sparse_candidate_mask_supported":False,
            "NDU_or_financial_return_evaluated":False,
            "new_model_calls":0,"new_fitting_steps":0,"new_observations":0,
            "production_changes":False,
            "runtime_CI_source_changed":False,
        }
        (output/"qualification.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
        signal.alarm(0)
        print(json.dumps({"result":result["result"],"row_cases":result["row_cases"],
                          "native_abi_calls":result["native_abi_calls"],
                          "known_real_fixture":real,"qualification_sha256":sha((output/"qualification.json").read_bytes())}))
    except Exception as error:
        failure = {"schema":"hepta.price-group-quality.qualification-failure.v1",
                   "protocol_sha256":sha(protocol_bytes),"error_type":type(error).__name__,
                   "error":str(error),"native_calls":dict(native.calls) if native is not None else {},
                   "partial_artifacts_preserved":True}
        with (output/"failure.json").open("x") as stream:
            json.dump(failure,stream,indent=2);stream.write("\n")
        raise

if __name__ == "__main__":
    main()
