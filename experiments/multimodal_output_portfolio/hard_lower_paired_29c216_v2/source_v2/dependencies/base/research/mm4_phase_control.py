"""Two-stage phase lifetimes and actual retained-return accounting."""
from pathlib import Path
import time
from modal_recording import Recorder
from mm4_recording import PhaseRetention
from mm4_contract import RESOURCES, SCIENCE_MATRIX, PROFILE
from mm4_public import save
CALLS={'inputs':74,'baseline_generation':1028,'targets':22,'baseline_score':463,
       'training':59,'shared':1491,'direct':749,'summary':1}

class BoundedRecorder(Recorder):
    def __init__(self,limits,phase,guard):
        super().__init__(limits,phase.retain,max_calls=4096);self._guard=guard
    def call(self,label,work,fn,*args,**kwargs):
        def checked(*a,**k):self._guard();return fn(*a,**k)
        return super().call(label,work,checked,*args,**kwargs)

class Coordinator:
    def __init__(self,output,source_sha,publication,work_seconds):
        self.output=Path(output);self.source_sha=source_sha;self.publication=publication
        self.started=time.monotonic()
        if not 0<work_seconds<=RESOURCES['science_seconds']:
            raise ValueError('Positive remaining share of fixed A+B work budget')
        self.deadline=self.started+work_seconds;self.phases=[];self.references={};self.finalized=False
    def guard(self):
        if time.monotonic()>=self.deadline:raise TimeoutError('Complete A+B budget includes durable readback')
    def make(self,phase_id,kind,limits,*,identities=None,split_role=None,saved_generation=None):
        self.guard()
        if phase_id not in CALLS or any(x['phase_id']==phase_id for x in self.phases):
            raise ValueError('One use of each fixed phase')
        admission={'profile':PROFILE,'phase_id':phase_id,'published_commit':self.publication['commit'],
            'source_manifest_sha256':self.source_sha,'declared_work':dict(limits),
            'target_timing':'Stage A closed, then operator release; Stage B development training',
            'science_matrix':SCIENCE_MATRIX,'global_A_plus_B_work_seconds':RESOURCES['science_seconds']}
        if kind in ('full','direct'):
            if type(identities) is not dict:raise ValueError('Actual admitted cohort/source/owners')
            admission.update(identities)
        elif identities is not None:raise ValueError('No invented auxiliary owner identity')
        if split_role=='score_saved':
            if type(saved_generation) is not dict:raise ValueError('Verified complete Stage A authority')
            admission['saved_generation']=saved_generation
        phase=PhaseRetention(str(self.output/'phases'/phase_id),phase_id=phase_id,kind=kind,
            split_role=split_role,seconds=min(RESOURCES['phase_seconds'][phase_id],self.deadline-time.monotonic()),
            raw_cap=RESOURCES['phase_raw_bytes'][phase_id],source_manifest_sha256=self.source_sha,admission=admission)
        def guard():self.guard();phase.before_compute()
        rec=BoundedRecorder(limits,phase,guard)
        row={'phase_id':phase_id,'phase':phase,'recorder':rec,'close_attempted':False}
        self.phases.append(row);return row,guard
    def close(self,row):
        if row['close_attempted']:raise RuntimeError('No retry of a phase close')
        row['close_attempted']=True
        ref=row['phase'].close(row['recorder'],expected_named=CALLS[row['phase_id']])
        self.references[row['phase_id']]=ref;return ref
    def finish(self,*,error=None,stage):
        if self.finalized:raise RuntimeError('Once-only finalization')
        self.finalized=True;failures=[]
        for row in self.phases:
            if not row['close_attempted']:
                try:
                    if error is not None:row['phase'].note_failure(error)
                    self.close(row)
                except BaseException as caught:
                    failures.append({'phase_id':row['phase_id'],'type':type(caught).__name__,'message':str(caught)})
        value={'stage':stage,'references':dict(self.references),
            'original_exception':None if error is None else {'type':type(error).__name__,'message':str(error)},
            'phase_close_failures':failures,'actual_named_calls':{r['phase_id']:len(r['recorder'].rows) for r in self.phases},
            'actual_recorder_ledgers':{r['phase_id']:r['recorder'].record() for r in self.phases},
            'elapsed_seconds':time.monotonic()-self.started,'phase_close_attempted_exactly_once':True}
        save(self.output/'ACTUAL_PHASE_CONTROL.json',value)
        if failures:raise RuntimeError('Phase close failure remains scientific failure')
        return value

def endpoint_ids(base,owner,control,public,kernel=None):
    value={'cohort_identity':public['cohort_identity'],
        'observation_identities':tuple(p.identity for p in public['packets']),
        'base_identity':base.identity,'actuator_identity':owner.identity,
        'actuator_source_manifest_sha256':owner.source_manifest_sha256}
    if kernel is not None:value.update(kernel_identity=kernel.source_id,critic_identity=control.identity)
    return value
