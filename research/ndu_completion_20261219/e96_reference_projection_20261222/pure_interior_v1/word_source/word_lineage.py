"""Pinned numeric H/result/header/products join; no optimizer or matrix solve."""
from pathlib import Path
from vertex_lp_work import Work, ZERO, RETURN_BITS, need, record
from vertex_lp_check import same
from vertex_matrix_io import Lines
from vertex_saved_calls import failure,compact
from pure_interior_witness import PINS

NUMERIC_MANIFEST = dict(bytes=2187,sha256="1c72f32b1b472b24bc5fd245b4ce17cbac7aaf7869300a225be5cbf9972e6970")
NUMERIC_RESULT = dict(bytes=542977,sha256="eaadd0bd3d37e390469e64ae51129dbe88edb7984bcb1b911aa74a4f0b2f9c6f")
NUMERIC_SOURCE = dict(bytes=1492,sha256="65cc3d7f1a7ccf1280f6ac8a9426f86aaec8126927fe62db6afce824eff75805")


def admitted_H(public):
    need(type(public) is dict and set(public)=={"job_id","request_digest","exit_code",
        "complete","durable","terminal_confirmed","stdout_eof","stderr_eof"},
        "bounded_actual_numeric_H_projection")
    need(public["job_id"]=="1a2a8f836d2-d253-1e574"
         and public["request_digest"]=="fff0798483686a65717fba56d41a41d276195e0681b00a964fcfbcc753b4eced"
         and type(public["exit_code"]) is int and public["exit_code"]==0
         and all(public[k] is True for k in ("complete","durable","terminal_confirmed",
                                             "stdout_eof","stderr_eof")),
         "same_actual_successful_numeric_H")


def consume(plan,reader,book,public,checkpoint,observation):
    need(type(observation) is dict and not observation,"fresh_word_numeric_lineage")
    admitted_H(public)
    work,stream,primary = Work(checkpoint,"saved_numeric_products_join"),None,None
    metadata = plan["numeric_metadata"]
    observation.update(complete=False,book_pins={},header_pins={},interior_pins={},groups=[])
    try:
        need(set(metadata)=={"manifest","result","products"},"exact_prior_numeric_metadata")
        documents = {}
        for role in ("manifest","result"):
            pin = metadata[role]
            value,observed = book.json(Path(pin["path"]),pin,1 << 20)
            observation["book_pins"][role] = dict(path=pin["path"],**observed)
            documents[role] = value
        manifest,actual = documents["manifest"],documents["result"]
        need(same({k:metadata["manifest"][k] for k in ("bytes","sha256")},NUMERIC_MANIFEST)
             and same({k:metadata["result"][k] for k in ("bytes","sha256")},NUMERIC_RESULT)
             and manifest["schema"]=="hepta.robust-vertex.numeric-files.v1"
             and same(manifest["files"]["RESULT.json"],NUMERIC_RESULT),
             "fixed_numeric_original_result_and_manifest")
        study = actual["study"]
        need(actual["schema"]=="hepta.robust-vertex.numeric-direct-result.v1"
             and actual["stage"]=="actual" and actual["passed"] is True and actual["failure"] is None
             and same(actual["source_manifest"],NUMERIC_SOURCE)
             and actual["source_before_after_equal"] is actual["runtime_before_after_equal"] is True
             and actual["progress"]["cleanup_failures"]==[] and actual["output"]["errors"]==[]
             and same(actual["inputs"]["before"],actual["inputs"]["after"])
             and study["passed"] is True and study["positive_seed_count"]==3
             and study["all_three_independently_classified"] is True
             and study["new_model_calls"]==study["new_AD_calls"]==0
             and study["actual_endpoints_evaluated"] is False,"closed_original_numeric_stage")
        wanted = {role:{k:v[k] for k in ("bytes","sha256")}
                  for role,v in plan["matrix_plan"]["pins"].items()}
        need(same(actual["inputs"]["before"],wanted),"same_all_ten_original_matrix_inputs")
        checks = {}
        for seed in plan["matrix_plan"]["seeds"]:
            role = str(seed)+"/numeric_check"
            value = reader.json(role)
            pin = {k:reader.pins[role][k] for k in ("bytes","sha256")}
            name = "S"+str(seed)+"_independent_check.json"
            need(same(pin,manifest["files"][name]) and value["seed"]==seed
                 and value["complete"] is value["positive_direction_verified"] is True
                 and value["verified_witness_all_2048_original_rows"] is True
                 and study["seed_outcomes"][str(seed)]["independent_result"]==name
                 and study["seed_outcomes"][str(seed)]["positive_direction_verified"] is True,
                 "same_three_actual_positive_check_headers")
            matches = [c for c in actual["progress"]["api_calls"] if c["label"]==name[:-5]]
            need(len(matches)==1 and all(matches[0][k] is True for k in ("attempted","returned","saved"))
                 and same(matches[0]["output_identity"],pin),"same_durable_independent_API_identity")
            observation["header_pins"][str(seed)] = pin
            checks[seed] = value
        interiors = {}
        for seed in plan["matrix_plan"]["seeds"]:
            role = str(seed)+"/interior_proposal"
            value = reader.json(role)
            pin = {k:reader.pins[role][k] for k in ("bytes","sha256")}
            name = "S"+str(seed)+"_interior_proposal.json"
            matches = [c for c in actual["progress"]["api_calls"] if c["label"]==name[:-5]]
            need(same(pin,PINS[seed]) and same(pin,manifest["files"][name])
                 and len(matches)==1 and matches[0]["role"]=="proposal"
                 and all(matches[0][k] is True for k in ("attempted","returned","saved"))
                 and matches[0]["output_file"]==name and same(matches[0]["output_identity"],pin)
                 and study["seed_outcomes"][str(seed)]["strict_interior"]["file"]==name
                 and value["seed"]==seed and value["mode"]=="strict_interior"
                 and value["complete"] is True and value["observation"]["complete"] is True
                 and same(compact(value["observation"]),matches[0]["observation"]),
                 "whole_original_interior_bytes_join_actual_durable_API")
            observation["interior_pins"][str(seed)] = pin
            interiors[seed] = value
        pin = metadata["products"]
        need(same({k:pin[k] for k in ("bytes","sha256")},manifest["files"]["CHECK_PRODUCTS.jsonl.gz"]),
             "whole_original_products_gzip_identity")
        raw,observed = book.read(Path(pin["path"]),pin,1 << 20,True)
        observation["book_pins"]["products"] = dict(path=pin["path"],**observed)
        need(len(reader.streams)<12,"original_total_decode_stream_cap")
        stream = Lines(raw,"original_numeric_products",6432,128 << 20,checkpoint)
        reader.streams.append(stream)
        position = 0
        for seed,value in checks.items():
            groups = (("chosen_hard_bounds",1536),("chosen_root_bounds",512),("original_dual_residual_bounds",96))
            saved = value["saved_products"]
            need(saved["file"]=="CHECK_PRODUCTS.jsonl.gz" and saved["start_record"]==position
                 and saved["end_record"]==position+2144 and same(saved["groups"],dict(groups))
                 and saved["final_complete_gzip_SHA_in_final_MANIFEST"] is True,
                 "complete_ordered_original_numeric_groups")
            upper = work.checked(ZERO)
            for group,count in groups:
                for index in range(count):
                    checkpoint()
                    row = stream.next()
                    need(set(row)=={"api","group","index","value"}
                         and row["api"]=="S"+str(seed)+"_independent_check"
                         and row["group"]==group and type(row["index"]) is int and row["index"]==index,
                         "every_saved_original_product_position")
                    pair = row["value"]
                    need(type(pair) is dict and set(pair)=={"lo","hi"},"saved_bound_pair")
                    lo,hi = (work.read(pair[k],RETURN_BITS) for k in ("lo","hi"))
                    need(lo<=hi and (hi<=0 if group=="chosen_hard_bounds" else
                         lo>0 if group=="chosen_root_bounds" else True),"saved_reference_sign_bounds")
                    if group=="original_dual_residual_bounds":
                        upper = work.add(upper,work.checked(max(abs(lo),abs(hi))))
                    position += 1
                observation["groups"].append(dict(seed=seed,group=group,count=count))
            lower = work.read(value["uniform_root_lower"],RETURN_BITS)
            need(lower>0 and lower==work.read(value["chosen_uniform_bounds"]["lo"],RETURN_BITS)
                 and upper==work.read(value["closed_root_upper"],RETURN_BITS)
                 and work.sub(upper,lower)==work.read(value["objective_gap_upper"],RETURN_BITS)
                 and upper>=lower,"same_saved_positive_lower_and_nonnegative_gap")
        stream.finish()
        checkpoint()
        observation.update(complete=True,products=6432,registered_scope="Saved interval consistency only; "
            "original row products are recomputed on every future actual stored step.",actual_H=public)
        return interiors
    except BaseException as error:
        primary = error
        observation["failure"] = failure(error)
        raise
    finally:
        try:
            if stream is not None: stream.close()
        except BaseException as error:
            observation["close_failure"] = failure(error)
            if primary is not None: primary.add_note(str(error))
            else: raise
        finally:
            observation["arithmetic"] = work.report()
