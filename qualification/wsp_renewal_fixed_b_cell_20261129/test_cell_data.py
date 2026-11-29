"""Source-binding and exact-Bellman controls using public synthetic arrays only."""
from fractions import Fraction
import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
import numpy as np
from cell_data import fixed_b_optimum, source_manifest, preflight_parent
from cell_io import bound, digest, save_arrays


def graph():
    return dict(schema="hepta-own-law-full-task-v1",public=dict(deadline=6),
        states=[dict(tick=0),dict(tick=1)],order=[0,1],initial=0,
        masks=[[True,True,False,False,True,True],[True,False,False,False,True,True]],
        terminal=[[0,0,0,0,-.125,.125],[0,0,0,0,-.75,.75]],
        edges=[[[(1.,1,.125)],[],[]],[[],[],[]]])


class DataTests(unittest.TestCase):
    def test_true_bellman_target_is_rebuilt_not_trusted(self):
        scores=np.asarray([[0.,.75,0.,0.,-.875,.875]]*2)
        work={}
        value=fixed_b_optimum(graph(),scores,[1,5],work,lambda:None)
        self.assertEqual(value["initial"],dict(numerator="5",denominator="8"))
        self.assertEqual(value["optimal_actions"],[[1],[5]])
        self.assertTrue(value["support_unique"])
        self.assertEqual(work["fixed_b_exact_DPs_completed"],1)
        with self.assertRaisesRegex(ValueError,"saved UB policy") as caught:
            fixed_b_optimum(graph(),scores,[5,5],{},lambda:None)
        self.assertIn("expected_action",str(caught.exception))
        self.assertIn("rebuilt_action",str(caught.exception))

    def test_terminal_tie_keeps_stop_in_fixed_b_family(self):
        g=graph();g["masks"][0][1]=False;g["edges"][0][0]=[]
        value=fixed_b_optimum(g,np.zeros((2,6)),[0,0],{},lambda:None)
        self.assertEqual(value["initial"],dict(numerator="0",denominator="1"))


    def test_reachable_bellman_tie_blocks_uniqueness_upgrade(self):
        g=graph();g["edges"][0][0]=[(1.,1,.625)]
        scores=np.asarray([[0.,.75,0.,0.,-.875,.875]]*2)
        work={}
        result=fixed_b_optimum(g,scores,[1,5],work,lambda:None)
        self.assertEqual(result["optimal_actions"],[[1,5],[5]])
        self.assertFalse(result["support_unique"])
        self.assertEqual(work["fixed_b_exact_DPs_completed"],1)

    def test_whole_source_graph_set_must_match(self):
        rows=[dict(world_index=i,graph_sha256="g"+str(i)) for i in range(32)]
        spec=dict(graphs=[dict(world_index=i,graph=dict(sha256="g"+str(i))) for i in range(32)])
        bank=dict(status="BANK83_GENERATION_DIAGNOSTIC_COMPLETE",source_reconstruction=rows)
        self.assertEqual(set(source_manifest(spec,bank)),set(range(32)))
        rows[0]["graph_sha256"]="substitute"
        with self.assertRaisesRegex(ValueError,"graph identities"):
            source_manifest(spec,bank)

    def test_npz_source_tamper_refuses_before_array_decode(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/"target.npz"
            pin=save_arrays(p,target=np.asarray([1,5],dtype=np.int8))
            self.assertEqual(digest(bound(p,pin["sha256"])),pin["sha256"])
            raw=p.read_bytes();p.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
            with self.assertRaises(ValueError):
                bound(p,pin["sha256"])

    def test_score_bit_mismatch_fails_before_any_bellman_or_candidate(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);(root/"11").mkdir()
            targets={str(i)+"/"+kind:np.asarray([1,5],dtype=np.int8)
                for i in range(32) for kind in ("terminal_winners","fixed_b_actions","all_actions")}
            pin=save_arrays(root/"11/ENVELOPE_ACTIONS.npz",**targets)
            h=np.zeros((2,49));h[:,-1]=1.
            items=[dict(graph=graph(),H=h,world_index=i,graph_pin=dict(sha256="g"+str(i))) for i in range(32)]
            spec=dict(model=dict(sha256="parent"),hidden=dict(sha256="hidden"),
                graphs=[dict(world_index=i,graph=dict(sha256="g"+str(i))) for i in range(32)])
            rows=[dict(world_index=i,graph_sha256="g"+str(i),
                scores_sha256=dict(original_belief="wrong")) for i in range(32)]
            bank=dict(parents={"11":dict(status="BANK83_GENERATION_DIAGNOSTIC_COMPLETE",source_reconstruction=rows)})
            calls=[]
            def scores(parent,hidden):
                calls.append("synthetic_score_return")
                return np.zeros((2,6)),None,None
            modules=(SimpleNamespace(gen_items=lambda *a:({},items)),
                SimpleNamespace(strict_scores=scores),
                SimpleNamespace(head=lambda base:np.zeros((4,49))))
            work={}
            with self.assertRaisesRegex(ValueError,"NUMERICAL_PROFILE_UNQUALIFIED") as caught:
                preflight_parent(11,root,dict(fits={"11":spec}),bank,root,
                    dict(target_archive_sha256={"11":pin["sha256"]}),modules,work,lambda:None)
            self.assertIn("world_index",str(caught.exception))
            self.assertIn("observed_sha256",str(caught.exception))
            self.assertIn("expected_sha256",str(caught.exception))
            self.assertEqual(calls,["synthetic_score_return"])
            self.assertEqual(work["parent_score_calls_completed"],1)
            self.assertNotIn("fixed_b_exact_DP_attempts",work)
            self.assertNotIn("parent_F64_DP_attempts",work)


if __name__=="__main__":
    unittest.main()
