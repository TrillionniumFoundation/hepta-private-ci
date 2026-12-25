"""Consume all fixed strict S2 wrappers; independent proof/word checks, no new formation."""
from pathlib import Path
import time
from backtrack_math import admit,candidate,need
from strict_admission_io import Reader
from strict_contract import SEEDS,PROFILE,ADMISSION_PLAN,index_check,publication_check

def load_tables(root,checkpoint,observation):
    need(type(observation) is dict and not observation,"fresh_complete_admission_observation")
    root=Path(root);wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    observation.update(schema="hepta.strict-margin.endpoint-admission-observation.v1",
        plan=ADMISSION_PLAN,complete=False,status="admitting",IO={},seeds={},
        new_LP_solves=0,new_slot_formations=0,new_models=0,new_gradients=0)
    reader=Reader(checkpoint,observation["IO"])
    try:
        index,index_pin=reader.read(root/"fixed_directions/INDEX.json",limit=65536)
        index_check(index);pins=index["files"]
        receipt,_=reader.read(root/"fixed_directions/PUBLICATION.json",
                             pins["fixed_directions/PUBLICATION.json"],65536)
        parent,_=reader.read(root/"fixed_directions/PARENT_RESULT.json",
                            pins["fixed_directions/PARENT_RESULT.json"])
        publication_check(receipt,parent,index)
        files={};originals={};tables={}
        for seed in SEEDS:
            checkpoint();label=str(seed);detail=dict(direction={},slots=[])
            observation["seeds"][label]=detail
            old_name="fixed_references/CERTIFICATE_"+label+".json"
            original,original_pin=reader.read(root/old_name,pins[old_name],65536)
            originals[old_name]=original_pin
            name="fixed_directions/CERTIFICATE_"+label+".json"
            saved,proof_pin=reader.read(root/name,pins[name]);files[name]=proof_pin
            admitted=admit(saved,original,original_pin,proof_pin,detail["direction"])
            need(admitted["seed"]==seed and admitted["positive"] is True,
                 "fixed_actual_three_positive_strict_S2_results")
            tables[seed]=[]
            for k in range(8):
                checkpoint();slot_observation={}
                detail["slots"].append(dict(k=k,observation=slot_observation))
                name="fixed_directions/CANDIDATE_"+label+"_"+str(k)+".json"
                saved,pin=reader.read(root/name,pins[name]);files[name]=pin
                proposed=candidate(admitted,k,saved,slot_observation)
                need(proposed["qualified"] is True,"fixed_all_24_strict_S2_slots_qualified")
                tables[seed].append(proposed)
        for name,pin in sorted(pins.items()):
            checkpoint();reader.read(root/name,pin,65536 if
                name.startswith("fixed_references/") or name.endswith("/PUBLICATION.json") else 1048576)
        reader.read(root/"fixed_directions/INDEX.json",index_pin,65536)
        reader.finish();observation.update(complete=True,status="verified")
        return tables,dict(files=files,original_references=originals,index=index_pin,
            direction_publication=receipt["publication"],parent_result=receipt["parent_result"],
            LP_profile=PROFILE,old_cost_increasing_reference_mixing=False,
            objective="four-row normalized max-min reference margin; not root-primary optimum",
            all_24_slots_preserved=True,explicit_stored_slot_subobject=True,
            reused_reverse_API_calls=4608,new_reverse_API_calls=0,actual_endpoint_evaluations_here=0,
            no_USPS_result_selection=True)
    except BaseException as error:
        observation.update(complete=False,status="unresolved_incomplete",
            failure=dict(type=type(error).__name__,message=str(error)))
        raise
    finally:
        observation.update(wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu)
