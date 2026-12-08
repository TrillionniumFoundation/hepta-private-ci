"""Fresh-process complete-state continuation, with all inputs and failed work accounted."""
import argparse
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
from capsule import load,save,sha,write
import numpy as np


def run(args):
    began=time.perf_counter();args.output.mkdir(parents=True,exist_ok=False);opened=[];engine=None
    steps=calls=attempts=0;kernel_seconds=0.;rows=[];allowed={(args.capsule/'arrays.npz').resolve(),args.events.resolve()}
    def audit(event,arguments):
        if event!='open' or not isinstance(arguments[0],(str,bytes)):return
        path=Path(os.fsdecode(arguments[0])).resolve();mode=arguments[1]
        reading=mode is None or isinstance(mode,str) and not any(c in mode for c in 'wax+')
        if reading and path.suffix=='.npz':
            if path not in allowed:raise PermissionError('unbundled_model_archive_read:'+str(path))
            opened.append(str(path))
    sys.addaudithook(audit)
    try:
        contract,arrays,anchor=load(args.capsule,args.anchor,args.anchor_sha)
        if sha(args.events)!=contract['events_test_fixture_sha256']:raise ValueError('continuation_event_identity')
        raw=np.load(args.events,allow_pickle=False)['raw'];restore_seconds=time.perf_counter()-began
        from stream import Engine
        results={};final_arrays={};final_models=[]
        for meta in contract['models']:
            prefix=meta['id']+'__';values={n[len(prefix):]:v for n,v in arrays.items() if n.startswith(prefix)}
            context_started=time.perf_counter();engine=Engine(meta,values);segments=[]
            for at in contract['resume_checkpoints']:
                start=time.perf_counter();old_kernel=engine.kernel_seconds
                read=engine.advance(raw,round(at/meta['dt']))
                segments.append({'to':at,'seconds':time.perf_counter()-start,'kernel_seconds':engine.kernel_seconds-old_kernel})
                for n,v in read.items():results[prefix+str(at)+'__read.'+n]=v
                _,state=engine.export()
                for n,v in state.items():
                    if n.startswith(('fast.','eligibility.','slow.')):results[prefix+str(at)+'__'+n]=v
            final_meta,state=engine.export();final_models.append(final_meta)
            final_arrays.update({prefix+n:v for n,v in state.items()})
            rows.append({'id':meta['id'],'populations':meta['populations'],'segments':segments,
                'state_steps':engine.steps,'kernel_calls':engine.kernel_calls,'kernel_attempts':engine.kernel_attempts,
                'kernel_seconds':engine.kernel_seconds,'seconds':time.perf_counter()-context_started,
                'static_digest_unchanged':engine.parameter_digest()==engine.static_digest})
            steps+=engine.steps;calls+=engine.kernel_calls;attempts+=engine.kernel_attempts;kernel_seconds+=engine.kernel_seconds;engine=None
        buffer=io.BytesIO();np.savez_compressed(buffer,**results);payload=buffer.getvalue()
        if (args.output/'CONTINUED.npz').write_bytes(payload)!=len(payload):raise OSError('incomplete_output_write')
        final_contract=copy.deepcopy(contract);final_contract['models']=final_models;final_contract['resume_checkpoints']=[]
        final_contract['checkpoint_seconds']=final_models[0]['tick']*final_models[0]['dt']
        packing=time.perf_counter();final_anchor=save(args.output/'capsule',final_contract,final_arrays)
        write(args.output/'ANCHOR.json',final_anchor)
        result={'status':'RESTORED','rows':rows,'restore_seconds':restore_seconds,'packing_seconds':time.perf_counter()-packing,
            'output_sha256':hashlib.sha256(payload).hexdigest(),'final_anchor_sha256':sha(args.output/'ANCHOR.json')}
    except Exception as error:
        if engine is not None:
            steps+=engine.steps;calls+=engine.kernel_calls;attempts+=engine.kernel_attempts;kernel_seconds+=engine.kernel_seconds
        result={'status':'REJECTED','error_type':type(error).__name__,'reason':str(error),'completed_rows':rows}
    result.update(pid=os.getpid(),ppid=os.getppid(),state_steps=steps,kernel_calls=calls,kernel_attempts=attempts,
        kernel_seconds=kernel_seconds,opened_npz_paths=opened,seconds=time.perf_counter()-began,
        new_fits=0,new_populations=0,adoption_status='HOLD',old_unknown_recomputed=False)
    write(args.output/'RESULT.json',result);print(json.dumps(result),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for n in ('capsule','anchor','events','output'):parser.add_argument('--'+n,required=True,type=Path)
    parser.add_argument('--anchor-sha',required=True);run(parser.parse_args())
