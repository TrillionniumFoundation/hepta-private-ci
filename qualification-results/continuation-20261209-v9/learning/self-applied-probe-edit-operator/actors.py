"""A persistent worker sees either the public hypothesis catalogue or the private world owner."""
import json,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from functions import run
from game import encoded,open_value,probe,select_hypothesis

def execute(req,store,mode):
    answer=[];op=req['op'];start=time.perf_counter_ns();cpu=time.process_time_ns()
    for item in req['items']:
        world=store[item[0]]
        if mode=='public' and op=='plan':
            value=probe(req['order'],world)
        elif mode=='public' and op=='select':
            value=select_hypothesis(world,item[1],item[2])
        elif mode=='public' and op=='selected_run':
            value=run(world['family'],world['named'][item[1]],world['query'])
        elif mode=='owner' and op in ('acquire','adjudicate'):
            arg=world['query'] if op=='adjudicate' else world['probes'][item[1]]
            value=run(world['family'],world['hidden_impl'],arg)
        else:raise ValueError('different authority required')
        answer.append(value)
    return dict(op=op,values=answer,wall_ns=time.perf_counter_ns()-start,cpu_ns=time.process_time_ns()-cpu)

if __name__=='__main__':
    mode=sys.argv[1];store=open_value(Path(sys.argv[2]),sys.argv[3])
    for line in sys.stdin:
        print(encoded(execute(json.loads(line),store,mode)).decode(),flush=True)
