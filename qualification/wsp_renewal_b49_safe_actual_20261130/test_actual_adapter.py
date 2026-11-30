"""New adapter controls on manufactured data; no original research inputs or LP."""
import copy
import json
from pathlib import Path
import tempfile
import types
import unittest
import numpy as np
import safe_belief_cell as core
import parent_study
import candidate
from reference import prior_factorial as F
from reference import data_contract as dc
from reference import value_graph as vg


def fixture():
    head=np.zeros((4,49),dtype='<f8');head[:3,48]=-1.;head[3,48]=-.25
    base={'network':dict(w1=np.zeros((48,85)).tolist(),b1=np.zeros(48).tolist(),
        w2=head[:,:48].tolist(),b2=head[:,48].tolist()),'fixture_only':True}
    hidden=np.zeros((2,49),dtype='<f8');hidden[:,48]=1.
    terminal=np.zeros((2,6));terminal[:,4]=-1.;terminal[:,5]=1.
    graph=dict(states=[{'tick':0},{'tick':1}],masks=[[True,False,False,False,True,True]]*2,
        terminal=terminal.tolist(),posterior=[1.,1.],qstar=terminal.tolist(),
        optimal_values=[1.,1.],order=[0,1],initial=0,edges=[[[],[],[]],[[],[],[]]])
    scores,_,_=vg.strict_scores(head,hidden);report,detail=vg.evaluate(graph,scores)
    graphs=[dict(graph=copy.deepcopy(graph),hidden=hidden.copy(),
        old=dict(report=copy.deepcopy(report),detail={k:v.copy() for k,v in detail.items()},
            identity=dict(fit=11,ordinal=i,world_index=i,fixture_only=True))) for i in range(32)]
    return dict(base=base,head=head,graphs=graphs)


class ManufacturedProposal:
    OPTIONS={'manufactured_return_only':True}
    def __init__(self, mode='good'):self.mode=mode;self.calls=0
    def source_identity(self):return dict(manufactured=True,native_LP_calls=0)
    def propose(self,matrix,rhs,head,work,budget,prefix):
        self.calls+=1;work['manufactured_proposal_calls']=self.calls
        report=dict(status=0,success=True,manufactured=True)
        rows=head.copy();rows[3,48]=.25 if self.mode=='good' else -.24
        if self.mode=='outside':rows[3,48]=10.
        if self.mode=='protected':rows[0,0]=.01
        vectors=dict(head=rows,LP_solution=np.r_[rows[3]-head[3],.5],
                     lower_residual=np.r_[np.full(49,np.inf),.5])
        prefix.update(report=report,vectors=vectors)
        if self.mode=='budget_after_return':
            raise TimeoutError('manufactured post-return budget gate')
        return rows,report,vectors


def invoke(current, proposal, directory, selected_core=core):
    return parent_study.execute(11,current,directory,vg,selected_core,proposal,candidate,dc,F,{},lambda:None)


class Controls(unittest.TestCase):
    def test_selected_class_complete_original32_evaluations(self):
        current=fixture();proposal=ManufacturedProposal();before=vg.WORK.copy()
        with tempfile.TemporaryDirectory() as root:
            output=Path(root)/'parent';result=invoke(current,proposal,output)
            self.assertEqual(result['status'],'ACCEPTED_SAFE_B49');self.assertTrue(result['accepted'])
            self.assertEqual(len(result['worlds']),32);self.assertEqual(proposal.calls,1)
            self.assertTrue(all(w['utility_difference']==2. for w in result['worlds']))
            self.assertEqual(vg.WORK['readout_forward_calls']-before['readout_forward_calls'],32)
            self.assertEqual(vg.WORK['complete_policy_DPs']-before['complete_policy_DPs'],32)
            with np.load(output/'VECTORS.npz',allow_pickle=False) as saved:
                self.assertEqual(len([k for k in saved.files if k.startswith('must_flip_')]),32)
                self.assertTrue(saved['must_flip_00'].all())
                self.assertTrue(np.isinf(saved['solver_lower_residual'][:49]).all())
            with np.load(output/'WORLD_31.npz',allow_pickle=False) as saved:
                meta=json.loads(saved['METADATA_JSON'].tobytes());self.assertTrue(meta['observed']['qualified'])
    def test_no_eligible_and_exact_H_conflict_do_not_call_proposal(self):
        current=fixture()
        for item in current['graphs']:item['old']['detail']['occupancy'][:]=0.
        with tempfile.TemporaryDirectory() as root:
            proposal=ManufacturedProposal();result=invoke(current,proposal,Path(root)/'none')
            self.assertEqual(result['status'],'KEEP_NO_OCCUPIED_WRONG_SUBMIT');self.assertEqual(proposal.calls,0)
        current=fixture();last=current['graphs'][-1]
        last['graph']['terminal'][1][4]=1.;last['graph']['terminal'][1][5]=-1.
        with tempfile.TemporaryDirectory() as root:
            proposal=ManufacturedProposal();result=invoke(current,proposal,Path(root)/'conflict')
            self.assertEqual(result['status'],'ABSTAIN_TARGET_PROXY_SIGN_ALIAS_CONFLICT')
            self.assertEqual(proposal.calls,0);self.assertFalse(result['accepted'])
    def test_post_return_budget_retains_configuration_and_all_vectors(self):
        current=fixture();proposal=ManufacturedProposal('budget_after_return');before=vg.WORK.copy()
        with tempfile.TemporaryDirectory() as root:
            output=Path(root)/'parent';result=invoke(current,proposal,output)
            self.assertEqual(result['status'],'BUDGET_EXHAUSTED');self.assertEqual(proposal.calls,1)
            self.assertTrue((output/'LP_CONFIGURATION.json').is_file())
            self.assertEqual(result['proposal']['status'],0)
            with np.load(output/'VECTORS.npz',allow_pickle=False) as saved:
                self.assertIn('solver_LP_solution',saved.files);self.assertIn('solver_lower_residual',saved.files)
            self.assertEqual(vg.WORK,before)
    def test_failed_policy_retains_all32_and_never_reproposes(self):
        current=fixture();proposal=ManufacturedProposal('still_wrong');before=vg.WORK.copy()
        with tempfile.TemporaryDirectory() as root:
            output=Path(root)/'parent';result=invoke(current,proposal,output)
            self.assertEqual(result['status'],'REJECTED_ACTUAL_GATES');self.assertEqual(result['selected'],'KEEP')
            self.assertEqual(len(result['worlds']),32);self.assertEqual(proposal.calls,1)
            self.assertTrue(all(not r['policy_gate']['selected_class_correct'] for r in result['worlds']))
            self.assertEqual(len(list(output.glob('WORLD_*.npz'))),32)
            self.assertEqual(vg.WORK['readout_forward_calls']-before['readout_forward_calls'],32)
    def test_ball_and_protected_words_block_candidate_forward(self):
        for mode,status in [('outside','REJECTED_EXACT_BALL'),('protected','FAILED')]:
            current=fixture();proposal=ManufacturedProposal(mode);before=vg.WORK.copy()
            with tempfile.TemporaryDirectory() as root:
                output=Path(root)/mode;result=invoke(current,proposal,output)
                self.assertEqual(result['status'],status);self.assertEqual(proposal.calls,1)
                self.assertFalse(list(output.glob('WORLD_*.npz')));self.assertEqual(vg.WORK,before)
                self.assertTrue((output/'VECTORS.npz').is_file())
    def test_global_parent_row_cap_precedes_any_LP(self):
        current=fixture();proposal=ManufacturedProposal()
        proxy=types.SimpleNamespace(**{k:getattr(core,k) for k in dir(core) if not k.startswith('__')})
        proxy.MAX_ROWS=1
        with tempfile.TemporaryDirectory() as root:
            result=invoke(current,proposal,Path(root)/'parent',proxy)
            self.assertEqual(result['status'],'FAILED');self.assertEqual(proposal.calls,0)
            self.assertIn('complete parent constraint row/byte cap',result['error']['traceback'])


if __name__=='__main__':
    try:unittest.main()
    finally:print(json.dumps(dict(schema='hepta-b49-safe-adapter-manufactured-controls-v1',
        original_inputs=0,original_model_calls=0,native_LP_calls=0,source_work=vg.WORK,
        solver_scope='Manufactured return contract; real native LP separately qualified by original six core controls'),sort_keys=True))
