"""Local JSON transition runner. No networking, model access, or optimization."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
from affine_exact import Rejected
from envelope_ledger import apply,join,query
from ledger_codec import restore_state,restore_message,restore_query,shape
from ledger_model import state_wire,state_digest,rational_wire

MAX_INPUT_BYTES=8*1024**2
MAX_OUTPUT_BYTES=8*1024**2
MAX_OPERATIONS=64


def run(document):
    shape(document,('schema','initial_state','operations'),'CLI input')
    if document['schema']!='hepta.affine-ledger.cli-input.v1':raise Rejected('unknown CLI schema')
    if type(document['operations']) is not list or len(document['operations'])>MAX_OPERATIONS:
        raise Rejected('CLI operation count cap exceeded')
    initial_trace={}
    state=restore_state(document['initial_state'],trace=initial_trace)
    initial=state_digest(state)
    events=[]
    for index,item in enumerate(document['operations']):
        before=state_digest(state)
        event=dict(index=index,status='running',before_state_sha256=before,decode_trace={},transition_trace={})
        events.append(event)
        try:
            if type(item) is not dict or 'op' not in item:raise Rejected('operation object required')
            if item['op']=='apply':
                shape(item,('op','message'),'apply operation')
                message=restore_message(item['message'],state.context,trace=event['decode_trace'])
                state=apply(state,message,trace=event['transition_trace'])
            elif item['op']=='join':
                shape(item,('op','state'),'join operation')
                other=restore_state(item['state'],expected_context=state.context,trace=event['decode_trace'])
                state=join(state,other,trace=event['transition_trace'])
            elif item['op']=='query':
                shape(item,('op','u'),'query operation')
                u=restore_query(item['u'],state.context,trace=event['decode_trace'])
                event['values']=[rational_wire(x) for x in query(state,u,trace=event['transition_trace'])]
            else:raise Rejected('unsupported operation')
            event['status']='completed'
        except Exception as exc:
            if state_digest(state)!=before:raise ArithmeticError('rejected transition changed original state')
            event.update(status='rejected',error_type=type(exc).__name__,error=str(exc),
                         original_state_preserved=True,preserved_state=state_wire(state))
        event['after_state_sha256']=state_digest(state)
    return dict(schema='hepta.affine-ledger.cli-result.v1',status='completed',
                initial_state_sha256=initial,initial_restore_trace=initial_trace,
                final_state_sha256=state_digest(state),state=state_wire(state),events=events,
                actual_npz_reads=0,actual_candidate_constructions=0,model_forwards=0,
                network_distributed_experiments=0)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--input',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    started,cpu=time.perf_counter(),time.process_time()
    input_path,output_path=Path(args.input),Path(args.output)
    if input_path.resolve()==output_path.resolve():raise Rejected('input must remain immutable')
    with input_path.open('rb') as src:data=src.read(MAX_INPUT_BYTES+1)
    input_hash=hashlib.sha256(data).hexdigest()
    if len(data)>MAX_INPUT_BYTES:raise Rejected('CLI input byte cap exceeded')
    result=run(json.loads(data))
    result.update(input_bytes=len(data),input_sha256=input_hash,
                  measured_cli_wall_seconds=time.perf_counter()-started,
                  measured_cli_cpu_seconds=time.process_time()-cpu)
    encoded=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    if len(encoded)>MAX_OUTPUT_BYTES:raise Rejected('CLI output byte cap exceeded')
    with output_path.open('xb') as dst:dst.write(encoded)
    if hashlib.sha256(input_path.read_bytes()).hexdigest()!=input_hash:
        raise ArithmeticError('CLI input changed during execution')
    print(json.dumps(dict(status='completed',output_bytes=len(encoded),
                         output_sha256=hashlib.sha256(encoded).hexdigest(),events=len(result['events']))))
    return 0


if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception as exc:
        print(json.dumps(dict(status='rejected',error_type=type(exc).__name__,error=str(exc))),file=sys.stderr)
        raise SystemExit(2)
