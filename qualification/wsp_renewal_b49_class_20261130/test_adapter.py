"""Original APIs on manufactured data; never original research model execution."""
import copy
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
import numpy as np
import baseline
import candidate
import belief_cell as core
from reference import prior_factorial as F
import data_contract as dc
import value_graph as vg


def bits(b): return dict(bytes=len(b), sha256=hashlib.sha256(b).hexdigest())
def encoded(j): return (json.dumps(j, sort_keys=True, separators=(',', ':'))+'\n').encode()


def fixture():
    rows=np.zeros((4,49));rows[:3,48]=-1;rows[3,48]=-.25
    base={'network':dict(w1=np.zeros((48,85)).tolist(),b1=np.zeros(48).tolist(),w2=rows[:,:48].tolist(),b2=rows[:,48].tolist()),'fixture_only':True}
    h=np.zeros((2,49));h[:,48]=1
    terminal=np.zeros((2,6));terminal[:,4]=-1;terminal[:,5]=1
    graph=dict(states=[{'tick':0},{'tick':1}],masks=[[True,False,False,False,True,True]]*2,
        terminal=terminal.tolist(),posterior=[1.,1.],qstar=terminal.tolist(),optimal_values=[1.,1.],
        order=[0,1],initial=0,edges=[[[],[],[]],[[],[],[]]])
    return base,rows,h,graph


def prior_fixture(root, bad_exit=False, bad_array=False):
    base,head,h,graph=fixture();scores=np.zeros((2,6));actions=np.zeros(2,dtype='<i8');occ=np.array([1.,0.])
    detail=dict(scores=scores,actions=actions,occupancy=occ,values=np.zeros(2),raw_gap=np.zeros(2))
    arrays={a+'/'+k:v.copy() for a in baseline.ARMS for k,v in detail.items()}
    arrays.update(belief=np.full(2,.5),logits=np.zeros((2,4)),posterior=np.array(graph['posterior']))
    arrays['FULL/scores'][:,4:]=np.asarray(graph['terminal'])[:,4:]
    pins={k:dict(shape=list(v.shape),dtype=str(v.dtype),sha256=F.sha(v.tobytes())) for k,v in arrays.items()}
    if bad_array:arrays['KEEP/scores'][0,5]=.5
    buffer=io.BytesIO();np.savez_compressed(buffer,**arrays);npz=buffer.getvalue()
    report=dict(utility=0.,action_sha256=F.sha(actions.tobytes()),occupancy_sha256=F.sha(occ.tobytes()))
    records={};files={};item=dict(world_index=0,graph={'sha256':'1'*64});model={'sha256':'2'*64}
    for fit in F.FITS:
        records[str(fit)]=[]
        for ordinal in range(32):
            record=dict(fit=fit,ordinal=ordinal,world_index=ordinal,graph_sha256='1'*64,
                hidden_slice_sha256=F.sha(h.tobytes()),model_sha256='2'*64,head_sha256=F.sha(head.tobytes()),
                whole_world_complete=True,reports={a:report for a in baseline.ARMS},
                certificate={'full_terminal_winner_matches_graph_everywhere':True})
            records[str(fit)].append(record)
            files[f'{fit}_{ordinal}/WORLD.json']=encoded(dict(result=record,completed_arms=list(baseline.ARMS),reports=record['reports'],arrays=pins))
            files[f'{fit}_{ordinal}/ARRAYS.npz']=npz
    whole=encoded(dict(status='COMPLETE',fits=records,work={'exact_graph_validation_calls_completed':160}))
    files.update({'RESULT.json':whole,'INPUTS.json':b'{}','NUMERIC_BEFORE.json':b'{}','NUMERIC_AFTER.json':b'{}','PROGRESS.jsonl':b''})
    archive=io.BytesIO()
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for name,body in files.items():z.writestr(name,body)
        z.writestr('ARTIFACT_MEMBERS.json',encoded({k:bits(v) for k,v in files.items()}))
    rawzip=archive.getvalue();protocol='a'*64;request=encoded({'protocol_sha256':protocol})
    process=dict(child_reaped=True,all_children_absent_echild=True,scientific_cost_complete=True,
        cleanup_certain=True,unexpected_descendants=False,timed_out=False,errors=[],child_exit_code=0,child_signal=None)
    final=dict(process=process,terminal='SUCCEEDED',scientific_complete=True,readback_error=None,
        request_sha256=F.sha(request),protocol_sha256=protocol,whole_cpu_seconds=.1,whole_wall_seconds=.2,
        archive=dict(bits(rawzip),members=326))
    bodies={'REQUEST.json':request,'owner/OWNED_FINAL.json':encoded(final),'owner/PROCESS_RESULT.json':encoded(process),
        'EXEC_COMPLETE.tool.json':encoded(dict(exit_code=1 if bad_exit else 0,output=json.dumps(final))), 'owner/RESULTS.zip':rawzip}
    for name,body in bodies.items():p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(body)
    return dict(prior={'files':{k:bits(v) for k,v in bodies.items()},'protocol_sha256':protocol,'result':bits(whole)}),item,model,head,h,graph


class Controls(unittest.TestCase):
    def test_original_model_roundtrip_and_real_scores_DP(self):
        base,head,h,graph=fixture();rows=head.copy();rows[3,48]=.25
        with tempfile.TemporaryDirectory() as t:
            actual,gate=candidate.serialized(base,rows,t,dc,F);self.assertTrue(gate['complete_model_roundtrip'])
            scores,_,_=vg.strict_scores(head,h);report,detail=vg.evaluate(graph,scores)
            work={};prefix={};out=candidate.evaluate(graph,h,actual,dict(report=report,detail=detail),vg,core,work,prefix,lambda:None)
            self.assertTrue(out['qualified']);self.assertEqual(out['utility_difference'],2.)
            candidate.persist(Path(t)/'WORLD.npz',prefix,out,F)
            with np.load(Path(t)/'WORLD.npz',allow_pickle=False) as z:
                meta=json.loads(z['METADATA_JSON'].tobytes());self.assertEqual(meta['report'],out['report'])
                self.assertEqual(F.sha(z['scores'].tobytes()),meta['arrays']['scores']['sha256'])
    def test_protected_Q_change_rejected_before_forward(self):
        base,head,_,_=fixture();rows=head.copy();rows[0,0]=.01;before=vg.WORK.copy()
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaisesRegex(ArithmeticError,'row mask'):candidate.serialized(base,rows,t,dc,F)
        self.assertEqual(vg.WORK,before)
    def test_outside_ball_retains_keep_without_candidate_file(self):
        base,head,_,_=fixture();rows=head.copy();rows[3,48]=10
        with tempfile.TemporaryDirectory() as t:
            actual,gate=candidate.serialized(base,rows,t,dc,F);self.assertIsNone(actual)
            self.assertEqual(gate['status'],'OUTSIDE_ORIGINAL_SHARED_BALL');self.assertFalse(list(Path(t).iterdir()))
    def test_full_prior_archive_and_original23_arrays(self):
        with tempfile.TemporaryDirectory() as t:
            p,item,model,head,h,graph=prior_fixture(Path(t));work={};z,r=baseline.open_prior(t,p,F,work,lambda:None)
            try:old=baseline.world(z,r,11,0,item,model,head,h,graph,F,work)
            finally:z.close()
            self.assertEqual(work['prior_arrays_authenticated'],23);self.assertEqual(old['report']['utility'],0.)
    def test_external_exit_failure_blocks_prior(self):
        with tempfile.TemporaryDirectory() as t:
            p,*_=prior_fixture(Path(t),bad_exit=True)
            with self.assertRaisesRegex(ValueError,'external exit'):baseline.open_prior(t,p,F,{},lambda:None)
    def test_inner_score_word_tamper_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            p,item,model,head,h,graph=prior_fixture(Path(t),bad_array=True);z,r=baseline.open_prior(t,p,F,{},lambda:None)
            try:
                with self.assertRaisesRegex(ValueError,'array identity'):baseline.world(z,r,11,0,item,model,head,h,graph,F,{})
            finally:z.close()


if __name__=='__main__':unittest.main()
