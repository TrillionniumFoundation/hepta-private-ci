"""One explicit old/sharp saved-data ray stage and independent actual-word checks."""
import time
from vertex_lp_fields import ORDER
from vertex_lp_work import need
from vertex_lp_check import same
from vertex_saved_calls import failure
from robust_word_slot import prepare_matrix
from pure_interior_witness import verify as verify_interior, PINS
from word_lineage import consume as numeric_lineage
from ray_matrix_origin import origin, records
from ray_T_lineage import consume as T_lineage
from ray_T_profile import project
from ray_saved_calls import RayCalls
from ray_math import Account, prepare_T, construct
from ray_words import form, verify


def execute(plan, reader, book, output, checkpoint, final_checkpoint, public, profile, state):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    calls, account = RayCalls(book, output, checkpoint, state), Account(checkpoint)
    old = plan["original_word_plan"]
    state.update(seed_outcomes={str(s):dict(status="not_run",slots=[]) for s in old["fixed_seeds"]},
        input_admission_complete=False,numeric_lineage={},T_lineage={},new_ray_account=None,
        coefficient_profile=profile)
    primary = None
    def closing(stream, callback):
        first = None
        try:
            return callback()
        except BaseException as error:
            first = error
            raise
        finally:
            try:
                stream.close()
            except BaseException as cleanup:
                state["cleanup_failures"].append(failure(cleanup))
                if first is not None:
                    first.add_note(str(cleanup))
                else:
                    raise
    def prepare(raw, seed, role):
        stream = reader.lines_from_bytes(raw,"S"+str(seed)+"_"+role)
        holder = {}
        def callback(observation):
            value = prepare_matrix(records(stream),identifiers,list(ORDER),checkpoint,observation)
            need(value["seed"] == seed,"same_prepared_ray_seed")
            holder["matrix"] = value
            return dict(schema="hepta.e96.nominal-PSD-ray.matrix-preparation.v1",seed=seed,
                role=role,complete=True,observation=observation,coefficient_profile=profile,
                root_denominator_bits=value["root_denominator_bits"],
                full_matrix_retained_only_in_memory=True)
        closing(stream,lambda:calls.invoke("S"+str(seed)+"_"+role,"matrix_prepare",callback))
        return holder["matrix"]
    def checked_interior(raw, seed, proposal):
        stream = reader.lines_from_bytes(raw,"S"+str(seed)+"_interior_reference")
        answer = closing(stream,lambda:calls.invoke("S"+str(seed)+"_pure_interior_check",
            "interior_reference_check",lambda obs:verify_interior(records(stream),identifiers,
                list(ORDER),proposal,PINS[seed],checkpoint,obs)))
        last = state["api_calls"][-1]
        state["seed_outcomes"][str(seed)]["interior_check"] = dict(file=last["output_file"],
            identity=last["output_identity"],status=answer["status"],
            positive_direction_verified=answer["positive_direction_verified"])
        return answer
    def T_prepared(raw, matrix, role):
        stream = reader.T_lines_from_bytes(raw,role)
        observation = {}
        state["seed_outcomes"][str(matrix["seed"])].setdefault("T_preparations",[]).append(observation)
        work = account.new(role)
        def values():
            for unused in range(512):
                yield stream.next()
            stream.finish()
        def callback():
            value = prepare_T(values(),matrix,work,observation)
            return project(value,profile,work,observation)
        try:
            return closing(stream,callback)
        except BaseException as error:
            observation.update(complete=False,failure=failure(error))
            raise
        finally:
            observation["arithmetic"] = work.bound_report()
    def ray_call(matrix, checked, T, label, saved=None):
        def callback(observation):
            start = calls.product_records
            value = construct(matrix,checked,T,account,label,observation,
                lambda row:calls.proof(label,row),None if saved is None else saved["ray"])
            proof = calls.seal_proof(start)
            return dict(schema="hepta.e96.nominal-PSD-ray.saved-ray.v1",ray=value,
                coefficient_profile=profile,original_T_vertices=plan["pins"][
                    "T/S"+str(matrix["seed"])+"_T_VERTICES.jsonl.gz"],
                saved_products=proof,observation=observation)
        return calls.invoke(label,"ray_construct" if saved is None else "ray_check",callback)
    def formed(matrix, original, checked, ray, T, k, label, observation):
        slot = form(matrix,original,checked,ray,T,k,account,label,observation)
        return dict(schema="hepta.e96.nominal-PSD-ray.saved-word-form.v1",
                    coefficient_profile=profile,slot=slot,observation=observation)
    def verified(matrix, original, checked, ray, T, k, saved, source, label, observation):
        need(saved["coefficient_profile"] == profile,"same_saved_word_coefficient_profile")
        answer = verify(matrix,original,checked,ray,T,k,saved["slot"],account,label,observation)
        return dict(schema="hepta.e96.nominal-PSD-ray.saved-word-check.v1",
            seed=matrix["seed"],k=k,complete=True,qualified=answer,coefficient_profile=profile,
            reference_status=saved["slot"]["status"],source_form=source,
            independent_full_2048_rows=True,independent_nominal_pixel_512_rows=True,
            observation=observation,actual_endpoints_evaluated=False)
    try:
        need(plan["schema"] == "hepta.e96.nominal-PSD-ray.inputs.v1"
             and profile in ("old","sharp_quarter") and profile in plan["coefficient_profiles"]
             and old["schema"] == "hepta.e96.pure-interior.word-inputs.v1"
             and old["fixed_seeds"] == [7103,8207,9301] and old["fixed_k"] == list(range(8))
             and old["fixed_radius"] == [1,16] and old["fixed_epsilon"] == [1,512]
             and old["fixed_eta"] == 5,"same_fixed_training_ray_domain")
        output.append("EVENTS.jsonl.gz",dict(event="fixed_saved_ray_stage_started",
            coefficient_profile=profile,seeds=old["fixed_seeds"],k=old["fixed_k"],
            delta=None,machine_difference_bound=None,new_model_AD_LP_calls=0))
        identifiers = origin(reader,old["matrix_plan"])
        proposals = numeric_lineage(old,reader,book,public["numeric_H"],checkpoint,state["numeric_lineage"])
        T_volumes, unused = T_lineage(plan,reader,public["T_H"],checkpoint,state["T_lineage"])
        state["input_admission_complete"] = True
        for seed in old["fixed_seeds"]:
            key = str(seed)
            outcome = state["seed_outcomes"][key]
            outcome["status"] = "started"
            original = reader.json(key+"/original_words")
            need(original["seed"] == seed and same(original["original_checkpoint_pin"],
                 old["original_checkpoint_pins"][key]),"same_original_96_bias_checkpoint_words")
            raw = reader.read(key+"/vertices")
            checked = checked_interior(raw,seed,proposals[seed])
            if checked["positive_direction_verified"] is not True:
                outcome.update(status="original_interior_not_certified",complete=True,
                    slots=[dict(k=k,status="not_run",qualified=None,
                        reason="original_interior_not_certified") for k in old["fixed_k"]])
                del raw
                continue
            producer = prepare(raw,seed,"producer_matrix")
            T0 = T_prepared(T_volumes[seed],producer,"S"+key+"_producer_T")
            ray_call(producer,checked,T0,"S"+key+"_ray_form")
            source = dict(file=state["api_calls"][-1]["output_file"],
                          identity=state["api_calls"][-1]["output_identity"])
            saved, observed = book.json(output.root/source["file"],source["identity"],8 << 20)
            need(same(observed,source["identity"]) and saved["coefficient_profile"] == profile
                 and saved["observation"]["complete"] is True,"durable_full_ray_before_independent_check")
            independent = prepare(raw,seed,"verifier_matrix")
            T1 = T_prepared(T_volumes[seed],independent,"S"+key+"_verifier_T")
            verified_ray = ray_call(independent,checked,T1,"S"+key+"_ray_check",saved)
            ray = verified_ray["ray"]
            outcome["ray"] = dict(status=ray["status"],positive=ray["positive_direction_verified"],
                alpha=ray["alpha"],alpha_cap=ray["alpha_cap"],limiting=ray["limiting_pixel_vertices"],
                form=source,check=dict(file=state["api_calls"][-1]["output_file"],
                                      identity=state["api_calls"][-1]["output_identity"]))
            if not ray["positive_direction_verified"]:
                outcome.update(status=ray["status"],complete=True,slots=[dict(k=k,status="not_run",
                    qualified=None,reason=ray["status"]) for k in old["fixed_k"]])
                del producer,independent,T0,T1,raw
                continue
            forms = []
            for k in old["fixed_k"]:
                label = "S"+key+"_k"+str(k)+"_form"
                calls.invoke(label,"word_form",lambda obs,k=k,label=label:
                    formed(producer,original,checked,ray,T0,k,label,obs))
                item = state["api_calls"][-1]
                forms.append(dict(file=item["output_file"],identity=item["output_identity"]))
            del producer,T0
            for k,source in enumerate(forms):
                saved, observed = book.json(output.root/source["file"],source["identity"],8 << 20)
                need(same(observed,source["identity"]) and saved["observation"]["complete"] is True
                     and saved["observation"]["status"] == "formed","durable_full_word_before_check")
                label = "S"+key+"_k"+str(k)+"_check"
                value = calls.invoke(label,"word_check",lambda obs,k=k,saved=saved,source=source,label=label:
                    verified(independent,original,checked,ray,T1,k,saved,source,label,obs))
                outcome["slots"].append(dict(k=k,status=value["reference_status"],
                    qualified=value["qualified"],form=source,
                    check=dict(file=state["api_calls"][-1]["output_file"],
                               identity=state["api_calls"][-1]["output_identity"])))
            outcome.update(status="complete_positive_nominal_ray_word_grid",complete=True)
            del independent,T1,raw
        need(set(reader.before) == set(plan["pins"]) and not state["cleanup_failures"],
             "complete_original_word_and_seventeen_T_inputs")
        checkpoint()
        outcomes = list(state["seed_outcomes"].values())
        original_positive = sum(v["interior_check"]["positive_direction_verified"] is True for v in outcomes)
        ray_positive = sum(v.get("ray",{}).get("positive") is True for v in outcomes)
        qualified = sum(s["qualified"] is True for v in outcomes for s in v["slots"])
        expected_calls = 3+4*original_positive+16*ray_positive
        need(len(state["api_calls"]) == expected_calls
             and all(all(c[k] is True for k in ("attempted","returned","saved"))
                     for c in state["api_calls"])
             and calls.product_records == 2*original_positive*2561
             and len(account.works) == 4*original_positive+16*ray_positive
             and all(v["complete"] is True and len(v["slots"]) == 8 for v in outcomes),
             "complete_actual_API_Work_proof_and_slot_counts")
        artifacts = [v["output_file"] for v in state["api_calls"]]
        artifacts += sorted(output.streams)
        return dict(schema="hepta.e96.nominal-PSD-ray.study.v1",passed=True,complete=True,
            coefficient_profile=profile,seed_outcomes=state["seed_outcomes"],artifacts=artifacts,
            original_positive_seed_count=original_positive,positive_nominal_ray_count=ray_positive,
            nominal_ray_candidates_exist=ray_positive > 0,physical_method_success=None,
            completed_interior_checks=3,completed_ray_forms=original_positive,
            completed_independent_ray_checks=original_positive,completed_word_forms=8*ray_positive,
            completed_independent_word_checks=8*ray_positive,qualified_slots=qualified,
            all_slots_qualified=qualified == 24,unrun_slots=24-8*ray_positive,
            expected_API_count=3+4*original_positive+16*ray_positive,
            expected_proof_records=2*original_positive*2561,
            uniform_objective_unchanged=True,no_holdout_direction_selection=True,
            radius=[1,16],epsilon=[1,512],eta=5,k=list(range(8)),alpha_grid_bits=20,
            finite_grid_success_guaranteed=False,global_optimality_claimed=False,
            delta=None,machine_difference_bound=None,actual_endpoint_feasibility=None,
            actual_nine_gates_evaluated=False,new_model_calls=0,new_AD_calls=0,new_LP_calls=0)
    except BaseException as error:
        primary = error
        state["failure"] = failure(error)
        raise
    finally:
        try:
            reader.recheck(final_checkpoint)
        except BaseException as cleanup:
            state["cleanup_failures"].append(failure(cleanup))
            if primary is not None:
                primary.add_note(str(cleanup))
            else:
                raise
        finally:
            state.update(call_accounting=calls.report(),new_ray_account=account.report(),
                         wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu)
