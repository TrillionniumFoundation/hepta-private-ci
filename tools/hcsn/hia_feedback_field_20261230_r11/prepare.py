"""One compact construction plus independent audit and frozen HIA workload."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct
import time

import compile_field
import independent_check
from reference import Table, bits, integer_reference
from resource_utils import require, save, sha


def run(field, output, execution_id, source_commit, deadline):
    output = Path(output)
    output.mkdir()
    started = time.monotonic()
    result = dict(schema="hepta.hcsn.financial-feedback.prepare.v1",
                  execution_id=execution_id, source_commit=source_commit,
                  accepted=False, new_financial_calls=0, new_ode_calls=0,
                  new_lp_calls=0, native_calls=0, construction_calls=0,
                  independent_checks=0, workload_reference_attempted=0, workload_reference_evaluations=0,
                  checks={}, failures=[])
    construction, independent = {}, {}
    try:
        raw = Path(field).read_bytes()
        require(time.monotonic() < deadline, "Shared 60-second construction budget")
        result["construction_calls"] = 1
        save(output/"RESULTS.json", result)
        table_raw = compile_field.construct(raw, construction,
            lambda r: save(output/"CONSTRUCTION.json", r),
            seconds=min(60., deadline-time.monotonic()))
        table_path = output/"FIELD_Q58.bin"
        table_path.write_bytes(table_raw)
        actual = table_path.read_bytes()
        require(actual == table_raw, "Exact stored table bytes")
        result["independent_checks"] = 1
        save(output/"RESULTS.json", result)
        independent_check.audit(raw, actual, construction, independent, deadline,
                                lambda r: save(output/"INDEPENDENT_CHECK.json", r))
        table = Table(actual, construction["table_sha256"])
        word = bits(17/20)
        result["workload_reference_attempted"] = 1
        save(output/"RESULTS.json", result)
        expected = integer_reference(table, word)
        result["workload_reference_evaluations"] = 1
        output_bytes = struct.pack("<Q", expected["word"])
        def observation(index, kind, data):
            return dict(argument=index, kind=kind, byte_length=len(data),
                        sha256=hashlib.sha256(data).hexdigest())
        sentinel = bytes([165])*8
        workload = dict(schema="hepta.hia.agent.workload.v2",
            foreign_buffer_exports=[dict(function="financial_feedback_g64", max_buffer_bytes=1048576)],
            cases=[
                dict(function="financial_feedback_g64",
                     arguments=[dict(bytes_hex=actual.hex()), dict(byte_length=8,fill_byte=165), word],
                     expected=dict(status="returned", values=[0],
                                   buffers=[observation(0,"readbuf",actual),
                                            observation(1,"mutbuf",output_bytes)])),
                dict(function="financial_feedback_g64",
                     arguments=[dict(bytes_hex=""), dict(byte_length=8,fill_byte=165), word],
                     expected=dict(status="trapped",
                                   buffers=[observation(0,"readbuf",b""),
                                            observation(1,"mutbuf",sentinel)]))],
            warmup_iterations=0, repetitions=1)
        workload_raw = (json.dumps(workload, separators=(",",":"))+"\n").encode()
        require(len(workload_raw) <= 65536, "HIA inline workload character/byte budget")
        (output/"WORKLOAD.json").write_bytes(workload_raw)
        save(output/"OBJECTIVE.json", dict(schema="hepta.hia.agent.objective.v1",
            metric="latency_ns", required_claims=["core_admission","encoding_check"],
            allow_unchanged=True, min_improvement_ratio=0, require_net_benefit=False))
        save(output/"COST_POLICY.json", dict(schema="hepta.hia.agent.cost-policy.v1",
            external_costs=dict(model_tokens=None,model_wall_ns=None,discovery_wall_ns=None),
            external_costs_complete=False,expected_invocations="0"))
        require(time.monotonic() <= deadline, "Shared construction and checker final deadline")
        result.update(accepted=True, table_sha256=construction["table_sha256"],
                      table_bytes=len(actual), workload_bytes=len(workload_raw),
                      workload_sha256=hashlib.sha256(workload_raw).hexdigest(),
                      workload_case_count=2,
                      numeric_bounds=construction["uniform_bounds"],
                      checks=dict(construction_accepted=construction["status"]=="accepted",
                                  independent_accepted=independent["accepted"],
                                  actual_storage_identical=True, inline_workload_admitted=True))
    except BaseException as exc:
        result["failures"].append(dict(type=type(exc).__name__, message=str(exc)))
        result["accepted"] = False
    finally:
        result["elapsed_seconds"] = time.monotonic()-started
        save(output/"CONSTRUCTION.json", construction)
        save(output/"INDEPENDENT_CHECK.json", independent)
        result["construction_sha256"] = sha(output/"CONSTRUCTION.json")
        result["independent_check_sha256"] = sha(output/"INDEPENDENT_CHECK.json")
        save(output/"RESULTS.json", result)
    return result
