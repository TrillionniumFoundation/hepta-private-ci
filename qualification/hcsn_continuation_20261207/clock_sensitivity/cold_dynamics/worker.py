"""Fresh OS process: validated capsule plus explicit public events, never training archives."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
from codec import load,sha,write,ROOT
import numpy as np


def run(args):
    began=time.perf_counter();args.output.mkdir(parents=True,exist_ok=False);opened=[];steps=kernel_calls=0
    allowed_npz={(args.capsule/'arrays.npz').resolve(),args.events.resolve()}
    def audit(event,arguments):
        if event!='open' or not isinstance(arguments[0],(str,bytes)):return
        path=Path(os.fsdecode(arguments[0])).resolve();mode=arguments[1]
        reading=mode is None or isinstance(mode,str) and not any(c in mode for c in 'wax+')
        if reading and path.suffix=='.npz':
            if path not in allowed_npz:raise PermissionError('unbundled_model_archive_read:'+str(path))
            opened.append(str(path))
    sys.addaudithook(audit)
    try:
        contract,arrays,anchor=load(args.capsule,args.anchor,args.anchor_sha)
        if sha(args.events)!=contract['events_test_fixture_sha256']:raise ValueError('continuation_event_identity')
        raw=np.load(args.events,allow_pickle=False)['raw'];restore_seconds=time.perf_counter()-began
        from engine import Engine
        results={};rows=[];continuation=time.perf_counter()
        for meta in contract['models']:
            prefix=meta['id']+'__';values={n[len(prefix):]:v for n,v in arrays.items() if n.startswith(prefix)}
            engine=Engine(meta,values)
            for at in contract['resume_checkpoints']:
                read=engine.advance(raw,round(at/meta['dt']))
                for n,v in read.items():results[prefix+str(at)+'__read.'+n]=v
                _,state=engine.export()
                for n,v in state.items():
                    if n.startswith(('fast.','eligibility.','slow.')):results[prefix+str(at)+'__'+n]=v
            rows.append({'id':meta['id'],'restored_tick':meta['tick'],'final_tick':engine.tick,
                'state_steps':engine.steps,'kernel_calls':engine.kernel_calls,'parameter_digest_unchanged':engine.parameter_digest()==engine.static_digest})
            steps+=engine.steps;kernel_calls+=engine.kernel_calls
        buffer=io.BytesIO();np.savez_compressed(buffer,**results);payload=buffer.getvalue()
        if (args.output/'CONTINUED.npz').write_bytes(payload)!=len(payload):raise OSError('incomplete_output_write')
        result={'status':'RESTORED','rows':rows,'restore_seconds':restore_seconds,
            'continuation_and_output_seconds':time.perf_counter()-continuation,
            'output_sha256':hashlib.sha256(payload).hexdigest(),'capsule_manifest_sha256':sha(args.capsule/'MANIFEST.json')}
    except Exception as error:
        result={'status':'REJECTED','error_type':type(error).__name__,'reason':str(error)}
    result.update(pid=os.getpid(),ppid=os.getppid(),state_steps=steps,kernel_calls=kernel_calls,
        opened_npz_paths=opened,seconds=time.perf_counter()-began,new_fits=0,new_populations=0,
        adoption_status='HOLD',old_unknown_recomputed=False)
    write(args.output/'RESULT.json',result);print(json.dumps(result),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for n in ('capsule','anchor','events','output'):parser.add_argument('--'+n,required=True,type=Path)
    parser.add_argument('--anchor-sha',required=True);run(parser.parse_args())
