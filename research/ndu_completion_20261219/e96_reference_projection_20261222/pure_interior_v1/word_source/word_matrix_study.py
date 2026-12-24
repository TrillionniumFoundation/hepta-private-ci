"""Three original interior proposals, newly checked at alpha zero, then the fixed word grid."""
import time
from vertex_lp_fields import ORDER
from vertex_lp_work import need
from vertex_lp_check import same
from vertex_matrix_study import origin,records
from vertex_saved_calls import failure
from robust_word_slot import prepare_matrix,form,verify
from word_saved_calls import WordCalls
from word_lineage import consume
from pure_interior_witness import verify as verify_interior, PINS


def execute(plan,reader,book,output,checkpoint,final_checkpoint,public,state):
    wall,cpu = time.perf_counter_ns(),time.process_time_ns()
    calls = WordCalls(book,output,checkpoint,state)
    state.update(seed_outcomes={str(s):dict(status="not_run",slots=[]) for s in plan["matrix_plan"]["seeds"]},
        input_admission_complete=False,numeric_lineage={},call_accounting=None)
    primary = None
    def prepare(raw,seed,role):
        stream = reader.lines_from_bytes(raw,"S"+str(seed)+"_"+role)
        holder,first = {},None
        def callback(observation):
            value = prepare_matrix(records(stream),identifiers,list(ORDER),checkpoint,observation)
            need(value["seed"]==seed,"same_prepared_word_seed")
            holder["matrix"] = value
            return dict(schema="hepta.robust-vertex.word-preparation.v1",seed=seed,role=role,
                complete=True,root_denominator_bits=value["root_denominator_bits"],observation=observation,
                full_matrix_retained_only_in_memory=True,new_model_calls=0,new_AD_calls=0,new_LP_calls=0)
        try:
            calls.invoke("S"+str(seed)+"_"+role,"matrix_prepare",callback)
            return holder["matrix"]
        except BaseException as error:
            first = error
            raise
        finally:
            try:
                stream.close()
            except BaseException as cleanup:
                state["cleanup_failures"].append(failure(cleanup))
                if first is not None: first.add_note(str(cleanup))
                else: raise
    def checked_interior(raw,seed,proposal):
        stream = reader.lines_from_bytes(raw,"S"+str(seed)+"_interior_reference")
        primary = None
        try:
            answer = calls.invoke("S"+str(seed)+"_pure_interior_check","interior_reference_check",
                lambda obs:verify_interior(records(stream),identifiers,list(ORDER),
                                           proposal,PINS[seed],checkpoint,obs))
            last = state["api_calls"][-1]
            state["seed_outcomes"][str(seed)]["interior_check"] = dict(
                file=last["output_file"],identity=last["output_identity"],
                status=answer["status"],positive_direction_verified=answer["positive_direction_verified"])
            return answer
        except BaseException as error:
            primary = error
            raise
        finally:
            try:
                stream.close()
            except BaseException as cleanup:
                state["cleanup_failures"].append(failure(cleanup))
                if primary is not None: primary.add_note(str(cleanup))
                else: raise
    def formed(matrix,original,witness,k,observation):
        value = form(matrix,original,witness,k,checkpoint,observation)
        return dict(schema="hepta.robust-vertex.saved-word-form.v1",slot=value,observation=observation)
    def verified(matrix,original,witness,k,saved,source,observation):
        answer = verify(matrix,original,witness,k,saved["slot"],checkpoint,observation)
        return dict(schema="hepta.robust-vertex.saved-word-check.v1",seed=matrix["seed"],k=k,
            complete=True,qualified=answer,reference_status=saved["slot"]["status"],
            source_form=source,independent_full_2048_rows=True,observation=observation,
            new_model_calls=0,new_AD_calls=0,new_LP_calls=0,actual_endpoints_evaluated=False)
    try:
        need(plan["schema"]=="hepta.e96.pure-interior.word-inputs.v1"
             and plan["fixed_seeds"]==[7103,8207,9301] and plan["fixed_k"]==list(range(8))
             and plan["fixed_radius"]==[1,16] and plan["fixed_epsilon"]==[1,512]
             and plan["fixed_eta"]==5,"unchanged_word_stage_domain")
        output.append("EVENTS.jsonl.gz",dict(event="fixed_word_stage_started",
            seeds=plan["fixed_seeds"],k=plan["fixed_k"],matrix_preparations_upper=6,
            word_forms_upper=24,word_checks_upper=24,independent_interior_checks_upper=3,
            alpha=[0,1],new_model_calls=0,new_AD_calls=0,new_LP_calls=0))
        identifiers = origin(reader,plan["matrix_plan"])
        proposals = consume(plan,reader,book,public,checkpoint,state["numeric_lineage"])
        state["input_admission_complete"] = True
        for seed in plan["fixed_seeds"]:
            key,orig_role = str(seed),str(seed)+"/original_words"
            original = reader.json(orig_role)
            need(original["seed"]==seed and same(original["original_checkpoint_pin"],
                 plan["original_checkpoint_pins"][key]),"same_actual_original_checkpoint_words")
            state["seed_outcomes"][key]["status"] = "started"
            raw = reader.read(key+"/vertices")
            witness = checked_interior(raw,seed,proposals[seed])
            if witness["positive_direction_verified"] is not True:
                state["seed_outcomes"][key].update(status="interior_not_certified",complete=True,
                    slots=[dict(k=k,status="not_run",qualified=False,
                                reason="pure_interior_reference_witness_not_certified") for k in plan["fixed_k"]])
                del raw
                continue
            matrix = prepare(raw,seed,"producer_matrix")
            forms = []
            for k in plan["fixed_k"]:
                label = "S"+key+"_k"+str(k)+"_form"
                calls.invoke(label,"word_form",lambda obs,k=k:formed(matrix,original,witness,k,obs))
                last = state["api_calls"][-1]
                forms.append(dict(file=last["output_file"],identity=last["output_identity"]))
            del matrix
            independent = prepare(raw,seed,"verifier_matrix")
            for k,source in enumerate(forms):
                saved,observed = book.json(output.root/source["file"],source["identity"],1 << 20)
                need(same(observed,source["identity"]) and saved["observation"]["complete"] is True
                     and saved["observation"]["status"]=="formed","durable_full_saved_form_before_verification")
                checked = calls.invoke("S"+key+"_k"+str(k)+"_check","word_check",
                    lambda obs,k=k,saved=saved,source=source:verified(
                        independent,original,witness,k,saved,source,obs))
                state["seed_outcomes"][key]["slots"].append(dict(k=k,
                    status=checked["reference_status"],qualified=checked["qualified"],
                    form=source,check=dict(file=state["api_calls"][-1]["output_file"],
                                         identity=state["api_calls"][-1]["output_identity"])))
            need(len(state["seed_outcomes"][key]["slots"])==8,"complete_predeclared_word_grid")
            state["seed_outcomes"][key].update(status="complete",complete=True)
            del independent,raw
        need(set(reader.before)==set(plan["pins"]) and not state["cleanup_failures"],
             "all_nineteen_fixed_word_inputs_consumed")
        checkpoint()
        values = list(state["seed_outcomes"].values())
        admitted = sum(v["interior_check"]["positive_direction_verified"] is True for v in values)
        return dict(schema="hepta.e96.pure-interior.word-study.v1",passed=True,
            all_three_witnesses_admitted=admitted==3,positive_seed_count=admitted,
            completed_independent_interior_checks=3,alpha=[0,1],
            proposal_policy="predeclared_pure_interior_alpha_zero",
            seed_outcomes=state["seed_outcomes"],
            completed_forms=8*admitted,completed_independent_word_checks=8*admitted,
            qualified_slots=sum(s["qualified"] for v in values for s in v["slots"]),
            all_slots_qualified=all(s["qualified"] for v in values for s in v["slots"]),
            physical_model_eligibility_requires_same_saved_verified_slot=True,
            finite_grid_success_guaranteed=False,new_model_calls=0,new_AD_calls=0,new_LP_calls=0,
            actual_endpoints_evaluated=False,actual_robust_endpoint_evaluated=False,
            closed_root_upper_from_zero_dual=True,reference_optimality_claimed=False,
            uniform_objective_unchanged=True,epsilon=[1,512],eta=5,radius=[1,16],k=list(range(8)),
            reference_rows_are_not_integer_qplus_derivatives=True,unexposed_data_used=False)
    except BaseException as error:
        primary = error
        state["failure"] = failure(error)
        raise
    finally:
        try:
            reader.recheck(final_checkpoint)
        except BaseException as cleanup:
            state["cleanup_failures"].append(failure(cleanup))
            if primary is not None: primary.add_note(str(cleanup))
            else: raise
        finally:
            state.update(call_accounting=calls.report(),wall_ns=time.perf_counter_ns()-wall,
                         cpu_ns=time.process_time_ns()-cpu)
