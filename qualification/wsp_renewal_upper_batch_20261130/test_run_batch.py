"""Bounded manufactured512 partition, original hidden/head/DP and actual files."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
import zipfile
import numpy as np
import data_contract as DC
import exact_dag_certificate as E
import value_graph as VG
import paired_world as P
from test_paired_world import fixture
import upper_schedule as S
import world_journal as J
import run_batch as R


class OriginalNumerics:
    def __init__(self,fail=None):self.WORK=VG.WORK;self.fail=fail;self.builds=0;self.policies=0
    def build(self,ctx,public,base,cap,budget):
        self.builds+=1;self.WORK["own_graphs"]+=1
        if self.builds==2 and self.fail=="second_graph":raise ArithmeticError("manufactured second graph")
        graph=copy.deepcopy(fixture()[0]);graph["public"]=public
        for key in ("masks","posterior","terminal","qstar","optimal_values"):
            graph[key]=np.asarray(graph[key],dtype=bool if key=="masks" else np.float64)
        if cap<3:raise OverflowError("manufactured full state cap")
        self.WORK["own_optimal_DPs"]+=1
        return graph
    def semantic_inputs(self,ctx,public,policy,states,budget):
        self.WORK["semantic_complete_rows"]+=3;self.WORK["semantic_physical_calls"]+=1
        ctx.arithmetic_audit["manufactured_feature_calls"]+=1
        return np.zeros((3,85)),dict(physical_feature_keys=1,complete_feature_rows=3)
    strict_hidden=staticmethod(VG.strict_hidden)
    strict_scores=staticmethod(VG.strict_scores)
    def evaluate(self,*args):
        self.policies+=1
        if self.policies==3 and self.fail=="third_policy":raise ArithmeticError("manufactured third policy")
        return VG.evaluate(*args)


class BatchControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fields=["duration","drive","reliability","read_price","read_delay","prior_distance",
                    "latency_price","repair_price","failure_probability"]
        entropy=b"".join(i.to_bytes(32,"little") for i in range(2048))
        history=P.canonical(sorted(hashlib.sha256(("manufactured-history"+str(i)).encode()).hexdigest()
                                   for i in range(4276)))+b"\n"
        report,_=S.build_table(entropy,history,dict(bytes=len(history),sha256=J.digest(history)),
            "1"*64,cls.fields,[],{})
        cls.seeds=entropy[:16384];cls.partition=report["partitions"][0]

    def setUp(self):
        self.before=dict(VG.WORK);VG.WORK.update({k:0 for k in VG.WORK})
    def tearDown(self):VG.WORK.clear();VG.WORK.update(self.before)
    def args(self,root,fail=None):
        _,_,heads,_=fixture()
        # Fixed illegal action3 gives a nonzero original ball, without changing policy.
        for head in heads.values():head[2,48]=2.
        keep=heads["KEEP"]
        base=dict(network=dict(w1=np.zeros((48,85)).tolist(),b1=np.zeros(48).tolist(),
            w2=keep[:,:48].tolist(),b2=keep[:,48].tolist()))
        ctx=SimpleNamespace(NumpyPolicy=lambda _:object(),arithmetic_audit={"manufactured_feature_calls":0})
        return dict(root=root,seeds=self.seeds,partition=self.partition,schedule_fields=self.fields,
            base=base,heads=heads,head_pins={a:P.array_hash(w) for a,w in heads.items()},world_cap=3,
            ctx=ctx,vg=OriginalNumerics(fail),exact=E,dc=DC,work={})

    def test_complete512_real_hidden_head_dp_and_exact_raw_word_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"output";args=self.args(root);record=R.run_batch(**args)
            self.assertEqual((record["complete_worlds"],record["complete_states"]),(512,1536))
            self.assertEqual((args["work"]["hidden_calls_completed"],args["work"]["head_calls_completed"],
                args["work"]["hard_policy_DPs_completed"],args["work"]["exact_policy_DPs_completed"]),(512,1536,1536,2048))
            self.assertEqual(len(list(root.iterdir())),32)
            self.assertEqual((root/"CURRENT_WORLD.bin").read_bytes(),b"")
            manifest=json.loads((root/"MANIFEST.json").read_bytes())
            for index in (0,511):
                member=manifest["worlds"][index]
                with zipfile.ZipFile(root/member["group"]) as archive:raw=archive.read(member["name"])
                self.assertEqual(J.digest(raw),member["sha256"])
                state=J.recover(raw,{})["checkpoint"]
                self.assertIsInstance(state["construction"]["original_build_return"]["masks"],np.ndarray)
                self.assertIsInstance(state["construction"]["graph"]["masks"],list)
                self.assertEqual(state["construction"]["hidden"].shape,(3,49))
                for arm in P.ARMS[1:]:
                    self.assertEqual(record["differences_f64_le_hex"][arm][index],
                                     state["prefix"]["differences"][arm]["f64_le_hex"])
            self.assertFalse(record["statistical_claim_eligible"])

    def test_second_graph_failure_retains_first_world_and_no_replacement(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"output";args=self.args(root,"second_graph")
            with self.assertRaisesRegex(ArithmeticError,"second graph"):R.run_batch(**args)
            manifest=json.loads((root/"MANIFEST.json").read_bytes())
            self.assertEqual(len(manifest["worlds"]),1)
            state=J.recover((root/"CURRENT_WORLD.bin").read_bytes(),{})["checkpoint"]
            self.assertEqual((state["index"],state["stage"]),(1,"BATCH_FAILED"))
            self.assertEqual((args["work"]["graph_builds_attempted"],args["work"]["graph_builds_completed"]),(2,1))
            self.assertEqual(args["work"]["head_calls_completed"],3)

    def test_third_arm_failure_actual_current_preserves_previous_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"output";args=self.args(root,"third_policy")
            with self.assertRaisesRegex(ArithmeticError,"third policy"):R.run_batch(**args)
            state=J.recover((root/"CURRENT_WORLD.bin").read_bytes(),{})["checkpoint"]
            self.assertEqual(set(state["prefix"]["reports"]),set(P.ARMS[:2]))
            self.assertEqual(set(state["prefix"]["raw"][P.ARMS[2]]),{"scores"})
            self.assertEqual((args["work"]["head_calls_completed"],args["work"]["hard_policy_DPs_completed"]),(3,2))
            self.assertEqual(len(json.loads((root/"MANIFEST.json").read_bytes())["worlds"]),0)

    def test_presealed_schedule_mismatch_refuses_before_output_or_graph(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"output";args=self.args(root)
            args["partition"]=dict(self.partition,schedule_rows_sha256="0"*64)
            with self.assertRaisesRegex(ValueError,"presealed512"):R.run_batch(**args)
            self.assertFalse(root.exists());self.assertEqual(VG.WORK["own_graphs"],0)
            self.assertEqual(args["work"]["replay_public_samplers_completed"],512)


if __name__=="__main__":unittest.main()
