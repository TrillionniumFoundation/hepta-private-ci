"""Read complete saved reference words; no NPZ, cost extraction, gradient, or LP."""
from pathlib import Path
import time
from margin_certificate import ProofArithmetic,need,parse_record
from strict_slots import word

SEEDS=(7103,8207,9301)

def read(gate,config,seed,observation):
    need(type(observation) is dict and not observation,"fresh_input_observation")
    work=ProofArithmetic();wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    try:
        pin=config["references"][str(seed)]
        identity={k:pin[k] for k in ("bytes","sha256")}
        data=gate.read_json(Path(pin["path"]),identity,65536)
        need(set(data)=={"LP","cost_gradient","cost_publication","cost_source","gradients","original_bias_hex","schema","seed"}
             and data["schema"]=="hepta.hard-mac.direction-certificate.v1"
             and type(data["seed"]) is int and data["seed"]==seed
             and data["cost_publication"]==config["cost_publication"]
             and data["cost_source"]==pin["cost_source"],"fixed_saved_reference_provenance")
        need(type(data["gradients"]) is list and len(data["gradients"])==3
             and all(type(row) is list and len(row)==64 for row in data["gradients"])
             and type(data["cost_gradient"]) is list and len(data["cost_gradient"])==64,
             "exact_four_saved_gradient_vectors")
        reference=tuple(tuple(parse_record(x,work) for x in row)
                        for row in data["gradients"]+[data["cost_gradient"]])
        need(type(data["original_bias_hex"]) is list and len(data["original_bias_hex"])==64,
             "complete_saved_bias_words")
        for value in data["original_bias_hex"]:word(value,work)
        observation.update(complete=True,input_file=pin,read_bytes=identity["bytes"])
        return data,reference
    except BaseException as error:
        observation.update(complete=False,failure=dict(type=type(error).__name__,message=str(error)))
        raise
    finally:
        observation.update(fraction_checks=work.report(),wall_ns=time.perf_counter_ns()-wall,
                           cpu_ns=time.process_time_ns()-cpu)
