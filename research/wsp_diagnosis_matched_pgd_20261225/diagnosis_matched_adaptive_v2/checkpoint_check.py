"""Durable state before each exact check; no reference model is an input."""
import os
import time
import numpy as np
from stop_rule import evaluate
from io_utils import dump,save_array,sha


def make_check(case,name,rows,stats,W,info,folder,result_root,activity,persist,last_check):
    def check(step,D,settings):
        assert step in (1,2,4,8,16,32,64,128,256,512,1024)
        activity['checks_attempted']+=1
        activity['inflight']={'case':case,'arm':name,'phase':'cell_check_intent','step':step}
        c=time.process_time();w=time.perf_counter();persist()
        stem=folder/'checks'/name/('step_'+str(step).zfill(4))
        state_path=stem.with_suffix('.npz')
        state_sha=save_array(state_path,continuous_delta=D)
        for directory in (state_path.parent,state_path.parent.parent,folder):
            descriptor=os.open(directory,os.O_RDONLY)
            try:os.fsync(descriptor)
            finally:os.close(descriptor)
        with np.load(state_path,allow_pickle=False) as bank:
            assert bank['continuous_delta'].tobytes()==D.tobytes()
        io_CPU=time.process_time()-c;io_wall=time.perf_counter()-w
        edited,evidence=evaluate(stats,W,D,rows,info,settings['lr'])
        evidence.update(step=step,rows=list(rows),state_artifact=str(state_path.relative_to(result_root)),
                        state_NPZ_SHA256=state_sha,continuous_D_SHA256=sha(D.tobytes()),
                        candidate_head_SHA256=sha(edited.tobytes()),
                        original_H_exact_SHA256=stats['H_sha256'],T_F64_SHA256=stats['T_sha256'])
        c=time.process_time();w=time.perf_counter()
        evidence_path=stem.with_suffix('.json');assert not evidence_path.exists()
        evidence_sha=dump(evidence_path,evidence)
        activity['checks_completed']+=1
        activity['inflight']={'case':case,'arm':name,'phase':'cell_check_complete','step':step,
                              'stop_proved':evidence['stop_proved']}
        persist()
        io_CPU+=time.process_time()-c;io_wall+=time.perf_counter()-w
        last_check.clear();last_check.update(evidence)
        return {'step':step,'stop_proved':evidence['stop_proved'],
                'evidence_file':str(evidence_path.relative_to(result_root)),
                'evidence_SHA256':evidence_sha,'D_NPZ_SHA256':state_sha,
                'exact_check_CPU_seconds':evidence['CPU_seconds'],
                'exact_check_wall_seconds':evidence['wall_seconds'],
                'check_IO_CPU_seconds':io_CPU,'check_IO_wall_seconds':io_wall}
    return check
