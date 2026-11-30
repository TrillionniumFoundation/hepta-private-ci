"""New adapter-only manufactured controls; no original inputs or providers."""
import copy
import gzip
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import numpy as np
import data_contract as dc
import value_graph as vg
import exact_dag_certificate as exact
import ray_interval as R
import ray_inputs as I
from numeric_contract import StrictCall
from ray_records import RayRecords
from ray_trial import ActualProblem,ActualFrontier,midpoint
from records import encoded


def fixture(count=1):
    base={'network':{'w2':np.zeros((4,48)).tolist(),'b2':[-1.,-4.,-4.,.5]},'protected':{'signed':-0.}}
    h=np.zeros((2,49));h[:,48]=1.
    g=dict(schema='hepta-own-law-full-task-v1',public={'deadline':6},states=[{'tick':0},{'tick':1}],
        order=[0,1],initial=0,masks=[[True,True,False,False,True,True],[True,False,False,False,True,True]],
        edges=[[[[1.,1,.1]],[],[]],[[],[],[]]],posterior=[.625,1.],
        terminal=[[0.,0.,0.,0.,-.25,.25],[0.,0.,0.,0.,-1.,1.]],
        qstar=[[0.,.9,0.,0.,-.25,.25],[0.,0.,0.,0.,-1.,1.]],optimal_values=[.9,1.])
    score,_,_=vg.strict_scores(dc.head(base),h);report,detail=vg.evaluate(g,score)
    worlds=[dict(graph=copy.deepcopy(g),h=h.copy(),world_index=i,score=score.copy(),
        report=copy.deepcopy(report),detail={k:v.copy() for k,v in detail.items()}) for i in range(count)]
    end=dc.head(base);end[0,48]=1.
    return base,[end.copy() for _ in range(4)],worlds


class Controls(unittest.TestCase):
    def test_numeric_midpoint_complete_cover_and_adjacent_terminal_words(self):
        intervals=[(0,R.ONE_KEY),(0,1),(1,2),(0,2),(R.ONE_KEY-1,R.ONE_KEY),
            (R.key_of(.5),R.key_of(.5000000000000001)),(R.key_of(.25),R.key_of(.75))]
        self.assertEqual(midpoint(0,R.ONE_KEY),R.key_of(.5))
        for lo,hi in intervals:
            m=midpoint(lo,hi);self.assertGreaterEqual(m,lo);self.assertLess(m,hi)
            self.assertEqual((m-lo+1)+(hi-m),hi-lo+1)
            self.assertEqual(R.parameter(lo)<=R.parameter(m)<R.parameter(hi),True)
        self.assertEqual(midpoint(R.ONE_KEY,R.ONE_KEY),R.ONE_KEY)
        self.assertEqual(midpoint(0,0),0)

    def test_original_materialized_sum_observation_and_complete_serialized_search(self):
        h=np.zeros((257,49));h[:,48]=1.;head=np.zeros((4,49));head[:,48]=[-1.,-4.,-4.,.5]
        work={};bound=StrictCall(vg,work,lambda:None)
        result=bound(head,h)
        self.assertEqual(result[0].shape,(257,6));self.assertEqual(work['original_sum_calls_observed'],2)
        self.assertEqual(work['original_sum_rows_verified'],257);self.assertIsNone(sys.getprofile())
        with tempfile.TemporaryDirectory() as directory:
            base,ends,worlds=fixture();before=encoded(base)
            store=RayRecords(directory,np,11,work,vg.WORK,lambda:None)
            problem=ActualProblem(11,base,ends,worlds,(dc,vg,exact),store,work,lambda:None,bound)
            frontier=ActualFrontier(problem,max_points=6,max_bounds=12);outcome=frontier.advance()
            self.assertEqual(float(frontier.best['objective']),.9)
            self.assertIn(outcome,('FULL_RAY_OBJECTIVE_OPTIMUM','POINT_CAP_FULL_COVER','BOUND_CAP_FULL_COVER'))
            state=frontier.snapshot();self.assertFalse(state['original_quality_gate_used_for_pruning'])
            self.assertEqual(encoded(base),before);self.assertEqual(store.current,{})
            with zipfile.ZipFile(Path(directory)/'BEST.zip') as archive:
                p=json.loads(archive.read('POINT.json'));self.assertGreater(p['point_index'],0)
                self.assertTrue(p['serialized_model_verified']);self.assertTrue(p['original_strict_scores_replayed'])
                self.assertTrue(p['original_evaluate_replayed']);self.assertEqual(len(p['worlds']),1)
                self.assertEqual(archive.testzip(),None)
            store.finish()

    def test_third_world_failure_preserves_prior_returned_prefix_and_original_best(self):
        with tempfile.TemporaryDirectory() as directory:
            work={};base,ends,worlds=fixture(3);before=encoded(base)
            store=RayRecords(directory,np,11,work,vg.WORK,lambda:None)
            problem=ActualProblem(11,base,ends,worlds,(dc,vg,exact),store,work,lambda:None,StrictCall(vg,work,lambda:None))
            old=(Path(directory)/'BEST.zip').read_bytes();original=vg.evaluate;calls=[]
            def failing(*args,**kw):
                calls.append(1)
                if len(calls)==3:raise RuntimeError('injected third world evaluate failure')
                return original(*args,**kw)
            with patch.object(vg,'evaluate',failing):
                with self.assertRaisesRegex(RuntimeError,'third world'):problem.point(0,R.key_of(.75))
            self.assertEqual(vg.evaluate,original);self.assertIsNone(sys.getprofile())
            self.assertEqual((Path(directory)/'BEST.zip').read_bytes(),old)
            for world in (0,1):
                self.assertTrue((Path(directory)/f'CURRENT_1_W{world}_SCORE.npz').is_file())
                self.assertTrue((Path(directory)/f'CURRENT_1_W{world}_POLICY.npz').is_file())
                self.assertTrue((Path(directory)/f'CURRENT_1_W{world}_CERT.json').is_file())
            self.assertTrue((Path(directory)/'CURRENT_1_W2_SCORE.npz').is_file())
            self.assertFalse((Path(directory)/'CURRENT_1_W2_POLICY.npz').exists())
            self.assertEqual(work['point_original_evaluate_attempted'],3)
            self.assertEqual(work['point_original_evaluate_completed'],2)
            self.assertEqual(work['point_exact_certificate_completed'],2)
            self.assertEqual(work.get('actual_points_completed',0),0)
            self.assertEqual(encoded(base),before)

    def test_prior_external_failure_rejects_before_archive_or_array_decode(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);protocol={'status':'FROZEN_FOR_ONE_LOCAL_STUDY'}
            protocol_raw=encoded(protocol);request={'protocol_sha256':I.sha(protocol_raw)};request_raw=encoded(request)
            process={}
            archive=b'not an archive and must never be decoded'
            objects={'protocol':protocol_raw,'request':request_raw,'archive':archive,'process':encoded(process),
                'result':encoded({}),'readback':encoded({}),
                'outer_exit':encoded({'request_sha256':I.sha(request_raw),'exit_code':1,'timeout':False}),
                'final':encoded({'schema':'hepta-single-python-owned-final-v1','terminal':'SUCCEEDED',
                    'scientific_complete':True,'readback_error':None,'process':process,
                    'request_sha256':I.sha(request_raw),'protocol_sha256':I.sha(protocol_raw),'archive':I.pin(archive)})}
            paths={};pins={}
            for n,b in objects.items():
                (root/n).write_bytes(b);paths[n]=str(root/n);pins[n]=I.pin(b)
            with patch.object(np,'load',side_effect=AssertionError('must not decode arrays')):
                with self.assertRaisesRegex(ValueError,'owner/external exit'):
                    I.load_calibration(paths,pins,{}, {},11,np,dc,{},lambda:None)


if __name__=='__main__':unittest.main()
