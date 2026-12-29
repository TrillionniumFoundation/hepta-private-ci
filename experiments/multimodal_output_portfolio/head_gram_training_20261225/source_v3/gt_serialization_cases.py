"""Six actual JSON-storage boundary cases; no QP/model/old scientific inputs."""
import ast
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
import traceback
from checked_io import write_bytes,write_json
from qp_store import encoded,plain
from gt_v3_gate import SERIAL_CASES


def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def attempt(call):
    try:return {"value":call(),"error":None}
    except BaseException as error:
        return {"value":None,"error":{"type":type(error).__name__,"message":str(error),
                                     "traceback":traceback.format_exc()}}


def actual_store(source):
    path=source/"head_source/qualified_optional/qualified_observation/observation_store.py"
    name="_gram_v3_original_physics_store"
    if name in sys.modules:
        raise ValueError("The original storage module name is already occupied")
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    spec.loader.exec_module(module)
    return module.Store,{"path":str(path.relative_to(source)),**identity(path.read_bytes()),
                         "actual_unmodified_source_loaded":True}


def check_export_wire(source):
    raw=(source/"gt_bridge.py").read_bytes()
    tree=ast.parse(raw,filename="gt_bridge.py")
    imports=[node for node in tree.body if isinstance(node,ast.ImportFrom) and node.module=="qp_store"]
    if not any(any(x.name=="plain" and x.asname is None for x in node.names) for node in imports):
        raise AssertionError("The real bridge does not import the frozen plain converter")
    functions=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=="request"]
    if len(functions)!=1:
        raise AssertionError("The real request function is not unique")
    returns=[node for node in ast.walk(functions[0]) if isinstance(node,ast.Return)]
    expected=ast.parse('def f():\n    return req,plain({**bindings,"request_identity":req.identity})\n').body[0].body[0]
    if len(returns)!=1 or ast.dump(returns[0],include_attributes=False)!=ast.dump(expected,include_attributes=False):
        raise AssertionError("The actual report export differs from the frozen conversion boundary")
    return {"bridge":identity(raw),"request_return_AST_matched":True,
            "candidate_request_function_executions":0,"HeadRequest_not_reconstructed":True}


def binding(rows):
    # Synthetic metadata only, never admitted to or solved by HeadRequest.
    words=tuple(tuple("0x0.0p+0" for _ in range(42)) for _ in range(9))
    features=tuple(tuple(["0x0.0p+0"]*8+["0x1.0000000000000p+0"]) for _ in range(rows))
    value={"label":"serialization_fixture","anchor":"0"*64,"cache":"1"*64,
        "generation":"2"*64,"evaluation":"3"*64,"head":"4"*64,
        "mode":"static" if rows==2 else "query",
        "row_map_event_then_context":tuple((i//2,i%2) for i in range(rows)),
        "x_words":features,"theta_words":words,"gradient_words":words,
        "metric_weights":tuple(Fraction(1,rows) for _ in range(rows)),
        "targets_enter_only_offline_objective_gradient":True}
    value["request_identity"]="serialization_fixture/"+hashlib.sha256(encoded(value)).hexdigest()
    return value


def files_at(root):
    return {str(path.relative_to(root)):{"raw_hex":path.read_bytes().hex(),**identity(path.read_bytes())}
            for path in sorted(root.rglob("*")) if path.is_file()}


def one_case(name,root,Store):
    root.mkdir()
    store=Store(root/"actual_store")
    raw=None;converted=None;extra={};original_before=None
    if name in ("static_two_rows","query_four_rows","raw_event_refused","raw_finish_prefix"):
        rows=4 if name=="query_four_rows" else 2
        raw=binding(rows);original_before=encoded(raw)
        write_bytes(root/"INPUT_QP_ENCODING.json",original_before)
        if name in ("static_two_rows","query_four_rows"):
            public=plain(raw)
            converted={"mode":raw["mode"],"visible_rows":rows,"columns":42,
                "row_map":public["row_map_event_then_context"],"request_binding":public,
                "status":"proposed","candidate_statuses":["admissible"]*3,
                "new_parameter_updates":0,"candidate_model_forwards":0}
            def call():
                store.event("assembly_returned_before_assert",record=converted)
                store.child("synthetic_training").event("iteration_complete",record=converted)
                store.finish("RESULT.fixture.json",{"assembly_cases":[converted],
                    "query_history":[converted],"static_history":[converted]})
                return {"written":True}
            operation=attempt(call)
            extra={"metric_expected":[{"numerator_hex":"1","denominator_hex":"2" if rows==2 else "4"}]*rows,
                "input_unchanged":encoded(raw)==original_before,
                "raw_weights_remain_Fraction":all(type(x) is Fraction for x in raw["metric_weights"]),
                "report_encoding_equal":encoded(public)==original_before}
        elif name=="raw_event_refused":
            operation=attempt(lambda:store.event("assembly_returned_before_assert",record={"request_binding":raw}))
        else:
            operation=attempt(lambda:store.finish("RESULT.fixture.json",{"request_binding":raw}))
    elif name=="nested_exact_values":
        raw={"weights":(Fraction(0),Fraction(-7,8),Fraction(1,3),
                        Fraction(1,(1<<200)+3),Fraction((1<<201)+1)),
             "nested":[{"alpha":Fraction(1,8),"literal":"1/8","integer":1,"boolean":True,"binary64":-.0}]}
        original_before=encoded(raw);write_bytes(root/"INPUT_QP_ENCODING.json",original_before)
        converted=plain(raw)
        def call():
            store.event("nested_exact_return",record=converted)
            store.finish("RESULT.fixture.json",converted)
            return {"written":True}
        operation=attempt(call)
        extra={"expected_weights":[{"numerator_hex":"0","denominator_hex":"1"},
            {"numerator_hex":"-7","denominator_hex":"8"},{"numerator_hex":"1","denominator_hex":"3"},
            {"numerator_hex":"1","denominator_hex":format((1<<200)+3,"x")},
            {"numerator_hex":format((1<<201)+1,"x"),"denominator_hex":"1"}],
            "input_unchanged":encoded(raw)==original_before,"report_encoding_equal":encoded(converted)==original_before}
    elif name=="unsupported_value":
        write_json(root/"INPUT_SPEC.json",{"declared_value_type":"object","expected_error_type":"TypeError"})
        operation=attempt(lambda:plain({"unsupported":object()}))
    else:
        raise ValueError("Unknown fixed serialization case")
    finalization=attempt(store.close)
    originals=files_at(root/"actual_store")
    for path,record in originals.items():
        if path.endswith("RESULT.fixture.json"):
            # Copy the actual complete or partial original after the attempted operation.
            write_bytes(root/"RETURNED_RESULT.original",bytes.fromhex(record["raw_hex"]))
    result={"case":name,"operation":operation,"finalization":finalization,
        "actual_store_sequence":store.sequence,"actual_store_counted_bytes":store.bytes_written,
        "original_files":originals,"extra":extra,
        "converted_report":converted,"synthetic_metadata_only":True,
        "new_QP_solves":0,"new_model_calls":0,"old_scientific_input_reads":0,
        "transcendental_calls":0,"new_parameter_updates":0}
    write_json(root/"RETURN_BEFORE_ASSERT.json",result)
    return result


def check(record):
    name=record["case"];error=record["operation"]["error"]
    if record["finalization"]["error"] is not None:
        raise AssertionError("Actual original Store close failed")
    originals=record["original_files"]
    journal=bytes.fromhex(originals["journal.jsonl"]["raw_hex"])
    if name in ("static_two_rows","query_four_rows","nested_exact_values"):
        if error is not None:
            raise AssertionError("The exact metadata export failed at an actual Store boundary")
        converted=record["converted_report"];extra=record["extra"]
        rows=[json.loads(raw) for raw in journal.splitlines()]
        saved=json.loads(bytes.fromhex(originals["RESULT.fixture.json"]["raw_hex"]))
        if not extra["input_unchanged"] or not extra["report_encoding_equal"]:
            raise AssertionError("Serialization changed the actual exact input or canonical encoding")
        if name=="nested_exact_values":
            if (len(rows)!=1 or rows[0]["record"]!=converted or saved!=converted
                    or converted["weights"]!=extra["expected_weights"]
                    or converted["nested"][0]["alpha"]!={"numerator_hex":"1","denominator_hex":"8"}
                    or converted["nested"][0]["literal"]!="1/8"
                    or type(converted["nested"][0]["integer"]) is not int
                    or type(converted["nested"][0]["boolean"]) is not bool):
                raise AssertionError("Exact rationals or independent scalar types were conflated")
        else:
            if (len(rows)!=2 or any(row["record"]!=converted for row in rows)
                    or rows[1].get("scope")!="synthetic_training"
                    or saved!={"assembly_cases":[converted],"query_history":[converted],"static_history":[converted]}
                    or not extra["raw_weights_remain_Fraction"]
                    or converted["request_binding"]["metric_weights"]!=extra["metric_expected"]):
                raise AssertionError("The actual event/sink/finish binding roundtrip differs")
    elif name=="unsupported_value":
        if (error is None or error["type"]!="TypeError"
                or error["message"]!="Unsupported result value: object"
                or journal!=b"" or record["actual_store_sequence"]!=0
                or "RESULT.fixture.json" in originals):
            raise AssertionError("An unsupported type was coerced or written")
    else:
        if (error is None or error["type"]!="TypeError"
                or error["message"]!="Object of type Fraction is not JSON serializable"
                or journal!=b"" or record["actual_store_sequence"]!=0):
            raise AssertionError("The original raw-Fraction failure was not preserved exactly")
        if name=="raw_event_refused":
            if "RESULT.fixture.json" in originals:
                raise AssertionError("The rejected event fabricated a result")
        elif name=="raw_finish_prefix":
            raw=bytes.fromhex(originals["RESULT.fixture.json"]["raw_hex"])
            if not raw:
                raise AssertionError("The original partial result was lost")
            parsed=attempt(lambda:json.loads(raw))
            if parsed["error"] is None or parsed["error"]["type"]!="JSONDecodeError":
                raise AssertionError("The incomplete raw-Fraction finish became valid JSON")
        else:
            raise AssertionError("Unrecognized fixed negative case")
    if any(record[k]!=0 for k in ("new_QP_solves","new_model_calls","old_scientific_input_reads",
                                  "transcendental_calls","new_parameter_updates")):
        raise AssertionError("Serialization fixture entered scientific work")
    return True


def run(root,source,deadline):
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    source=Path(source).resolve()
    wire=check_export_wire(source)
    Store,loaded=actual_store(source)
    write_json(root/"SOURCE_CALL_BINDING.json",{"wire":wire,"actual_store":loaded,
        "imports_numpy_for_original_store":True,"no_ledger_or_model_module_imported":True})
    result=[]
    for name in SERIAL_CASES:
        if time.monotonic()>deadline:
            raise TimeoutError("Serialization cooperative budget exhausted before next fixed case")
        returned=one_case(name,root/name,Store)
        if time.monotonic()>deadline:
            raise TimeoutError("Serialization cooperative budget exhausted; current originals are retained")
        check(returned)
        write_json(root/name/"CASE_RESULT.json",{"passed":True,"case":name})
        result.append(returned)
    return {"passed":True,"role":"serialization","fixed_cases":6,"passed_names":list(SERIAL_CASES),
        "cases":result,"source_call_binding":{"wire":wire,"actual_store":loaded},
        "new_QP_solves":0,"new_model_calls":0,"old_scientific_input_reads":0,
        "transcendental_calls":0,"new_parameter_updates":0,
        "new_previous_IO_replays":0,"fixture_scope":"Data-only exact metadata and actual unmodified Store I/O",
        "source_defect_addressed":"Report binding Fraction serialization; HeadRequest/math unchanged"}
