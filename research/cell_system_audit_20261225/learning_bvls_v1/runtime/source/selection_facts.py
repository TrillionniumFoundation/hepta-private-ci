"""Complete actual A2 evaluation facts; labels are opened only after all predictions."""
import pathlib
from bindings import require,pin,put_json
from schedule_bridge import evaluation_chunks
import chain_bridge

def selection_of(actual):
    return pin(pathlib.Path(actual["facts"]["invocation"]["output_directory"])/"OWNER_HEAD_SELECTION.json",65536)

def payload_of(actual):
    return pin(pathlib.Path(actual["facts"]["invocation"]["output_directory"])/"SELECTED_HEAD.bytes",65536)

def source(actual):
    return {"kind":"owner","selection":selection_of(actual)}

def evaluate(*,session,curator,chain,generation,stage,slot,head,head_sha,profile_pin,modules,prefix=None):
    role="E" if stage.startswith("E_") else "V"+str(generation)
    chunks=evaluation_chunks(curator.rows(role))
    values=[] if prefix is None else list(prefix)
    require(not values or (generation==1 and stage=="validation_parent" and session.arm=="frozen"
            and len(values)==1 and values[0]["facts"]["invocation"]["windows"]==[w.a2() for w in chunks[0]]),
            "only the original frozen bootstrap chunk is reused")
    for ordinal in range(len(values),len(chunks)):
        values.append(session.a2(generation=generation,stage=stage,ordinal=ordinal,checkpoint_slot=slot,
            windows=chunks[ordinal],head=head,expected_head_sha=head_sha,profile_pin=profile_pin,chain=chain))
    score,_=session.host(f"g{generation}.{stage}.exact-score",generation,stage,
        lambda phase:chain_bridge.evaluation([v["facts"] for v in values],curator=curator,chain=chain,
            arm=session.arm,seed=session.seed,generation=generation,stage=stage,references=modules))
    return score,values

def retain_closure(session,generation,closed):
    record=put_json(session.root/f"GENERATION_{generation}_RECORD.json",closed["record"],8*1048576)
    event=put_json(session.root/f"GENERATION_{generation}_EVENT.json",closed["event"],65536)
    return {"record":record,"event":event}
