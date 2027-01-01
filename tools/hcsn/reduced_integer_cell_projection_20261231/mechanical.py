"""Mechanical qualification of the immutable reduced typed query.
Every projection and score here is an explicit CPU test double.
"""
import argparse
from dataclasses import replace
from fractions import Fraction as F
import hashlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import numpy as np
from . import binding
from ..exact_integer_cell_projection_20261231.test_binding import ReferenceProjection, ReferenceAlpha
from ..exact_integer_belief_20261231.test_integer import fixture

RETAINED = None
EVIDENCE = []
COUNTERS = dict(projection_test_double=0,alpha_test_double=0,native=0)

class Projection(ReferenceProjection):
    def project(self,payload):
        COUNTERS["projection_test_double"]+=1
        return super().project(payload)

class Alpha(ReferenceAlpha):
    def query(self,config,state):
        COUNTERS["alpha_test_double"]+=1
        return super().query(config,state)

class ReducedTests(unittest.TestCase):
    def setUp(self):
        self.p,self.a=Projection(),Alpha()
        self.bank=binding.BoundExactBank(fixture().dumps(),binding.full.QUALIFIED_BANK_RUNTIME,50,49)
        self.runtime=binding.runtime_identity(self.p,self.a,self.bank)[0]
        self.raw,_=binding.legacy.compiler.compile_head(self.bank.model,np.eye(2,dtype="<f4"),
            np.zeros(2,dtype="<f4"),np.array([1/64],dtype="<f4"),np.ones(1,dtype="<f4"),2)
        self.head=binding.BoundReducedNDUHead(self.raw,self.bank,self.runtime)

    def test_view_is_derived_immutable_and_original_children_remain(self):
        for table,keep in self.head.retained.items():
            self.assertEqual(tuple(sorted(keep)),keep)
            self.assertIs(type(self.head.plans[table]),bytes)
            plan=json.loads(self.head.plans[table])
            self.assertEqual(plan["kept_original_rows"],list(keep))
            plan["kept_original_rows"]=[]
            self.assertEqual(tuple(json.loads(self.head.plans[table])["kept_original_rows"]),keep)
        with self.assertRaises(TypeError):self.head.retained["genesis_2"]=()
        with self.assertRaises(TypeError):self.head.configs["genesis_2"]=b"bad"
        with self.assertRaises(AttributeError):self.head.view_id="0"*64
        with self.assertRaises(ValueError):self.head.head.weights["genesis_2"].setflags(write=True)

    def test_all_identity_and_source_changes_reject_before_query(self):
        state=self.bank.initial()
        for field in ("model_id","weights_id","config_id","budget_id","runtime_id"):
            with self.assertRaises(ValueError):self.head.query(self.p,self.a,replace(state,**{field:"0"*64}),0)
        with self.assertRaises(ValueError):replace(self.head,runtime_id="0"*64).query(self.p,self.a,state,0)
        original=Path.read_bytes
        for target in (Path(binding.__file__),Path(binding.reduce.__file__)):
            def changed(p):
                data=original(p)
                return data+b"changed" if p==target else data
            with patch.object(Path,"read_bytes",changed):
                with self.assertRaises(ValueError):self.head.query(self.p,self.a,state,0)
        self.assertEqual((len(self.p.calls),len(self.a.calls)),(0,0))

    def test_runtime_differs_and_keeps_exact_state(self):
        self.assertNotEqual(self.runtime,binding.full.runtime_identity(self.p,self.a,self.bank)[0])
        state=self.bank.initial();before=self.bank.checkpoint(state)
        _,projected=binding.projection_raw.reference(state.payload,binding.projection_raw.pack_output(1,50))
        self.p.fixed=(state.payload,projected)
        with patch.object(binding.legacy,"project",side_effect=AssertionError("host quotient forbidden")),patch.object(binding.projection_raw,"reference",side_effect=AssertionError("projection oracle forbidden")):
            d,_=self.head.query(self.p,self.a,state,2)
        self.assertEqual(d["selected_row"],d["scored_original_rows"][d["compact_selected_row"]])
        self.assertEqual(d["child_rows"],self.head.head.weights[d["table"]+"_policy"][d["selected_row"],1:].tolist())
        self.assertEqual(before,self.bank.checkpoint(state))
        self.assertFalse(d["host_projection_quotient_used"])

    def test_changed_stored_coefficient_fails_complete_readmission(self):
        meta,arrays=binding.legacy.alpha_model.unpack(self.raw)
        arrays["genesis_0"][0,0]=np.float32(.25)
        out=io.BytesIO()
        np.savez(out,metadata=np.frombuffer(binding.canonical(meta),dtype="u1"),**arrays)
        with self.assertRaises(ValueError):binding.BoundReducedNDUHead(out.getvalue(),self.bank,self.runtime)

    def test_large_table_retains_identity_view(self):
        raw,_=binding.legacy.compiler.compile_head(self.bank.model,np.eye(2,dtype="<f4"),
            np.zeros(2,dtype="<f4"),np.array([1/64],dtype="<f4"),np.ones(1,dtype="<f4"),3)
        head=binding.BoundReducedNDUHead(raw,self.bank,self.runtime)
        for table in ("genesis_3","ordinary_3"):
            self.assertEqual(head.retained[table],tuple(range(1446)))
            self.assertEqual(head.configs[table],head.original_configs[table])

    def test_retained_eighteen_queries_match_original_values_and_indices(self):
        protocol=json.loads((RETAINED/"PROTOCOL.json").read_text())
        entries=json.loads((RETAINED/"DECISIONS.json").read_text())
        entries.append(dict(name="cold-retained-query",state="dense64/32",
            decision=json.loads((RETAINED/"COLD_RESULT.json").read_text())["decision"]))
        heads={binding.digest(p.read_bytes()):p.read_bytes() for p in RETAINED.glob("*.head.npz")}
        banks={}
        fields=("head_id","head_archive","model_id","bank_archive","bank_config","bank_budget","bank_runtime",
            "state_payload_sha256","projection_output_sha256","cursor","table","remaining_horizon",
            "selected_row","action","kind","child_rows","value_at_projected_belief_fraction",
            "projected_mass_units","projected_mass_deficit","projection_l1_error_fraction",
            "projection_l1_bound_fraction","optimal_value_interval_at_exact_belief",
            "selected_policy_regret_bound_fraction","action_stable_at_exact_belief")
        cached={}
        for entry in entries:
            profile=entry["state"].split("/")[0];spec=protocol["profiles"][profile]
            if profile not in banks:
                banks[profile]=binding.BoundExactBank((RETAINED/spec["weights_file"]).read_bytes(),
                    binding.full.QUALIFIED_BANK_RUNTIME,spec["limbs"],spec["max_steps"])
            bank=banks[profile];old=entry["decision"];key=(profile,old["head_archive"])
            if key not in cached:
                rt=binding.runtime_identity(self.p,self.a,bank)[0]
                cached[key]=binding.BoundReducedNDUHead(heads[old["head_archive"]],bank,rt)
            head=cached[key]
            state=replace(bank.initial(),payload=bytes.fromhex(protocol["fixed_states"][entry["state"]]["payload_hex"]))
            before=bank.checkpoint(state)
            d,_=head.query(self.p,self.a,state,old["requested_horizon"])
            for field in fields:self.assertEqual(d[field],old[field],(entry["name"],field))
            keep=d["scored_original_rows"]
            self.assertEqual(d["row_error_radius_fractions"],[old["row_error_radius_fractions"][i] for i in keep])
            self.assertEqual(d["original_alpha_config_sha256"],old["alpha_config_sha256"])
            self.assertEqual(before,bank.checkpoint(state))
            EVIDENCE.append(dict(name=entry["name"],decision=d,old_alpha_output=old["alpha_output_sha256"],
                source_kind="CPU test double compared to retained actual HIA decision; no new native"))
        self.assertEqual(len(entries),18)

    def test_mutated_score_view_does_not_modify_recurrence(self):
        state=self.bank.initial();before=self.bank.checkpoint(state);self.a.damage=True
        with self.assertRaises(RuntimeError):self.head.query(self.p,self.a,state,2)
        self.assertEqual(before,self.bank.checkpoint(state))

    def test_budget_and_invalid_horizon_reject_before_invocation(self):
        for h in (True,-1,3):
            with self.assertRaises(ValueError):self.head.query(self.p,self.a,self.bank.initial(),h)
        bank=binding.BoundExactBank(self.bank.weights,binding.full.QUALIFIED_BANK_RUNTIME,2,4)
        state=replace(bank.initial(),payload=binding.legacy.codec.encode_payload([1<<40,1<<40],1,2,2))
        rt=binding.runtime_identity(self.p,self.a,bank)[0]
        head=binding.BoundReducedNDUHead(self.raw,bank,rt)
        d,_=head.query(self.p,self.a,state)
        self.assertEqual((d["remaining_horizon"],d["kind"]),(0,"terminal"))
        counts=(len(self.p.calls),len(self.a.calls))
        with self.assertRaises(ValueError):head.query(self.p,self.a,state,1)
        self.assertEqual((len(self.p.calls),len(self.a.calls)),counts)

def run(retained,out):
    global RETAINED
    RETAINED=retained
    out.mkdir(parents=True,exist_ok=False)
    files=[Path(__file__),Path(binding.__file__),Path(binding.reduce.__file__)]
    files += [Path(binding.full.__file__)]+[Path(m.__file__) for m in binding.full.dependencies()]
    hashes={str(p.relative_to(Path(binding.__file__).resolve().parents[3])):binding.digest(p.read_bytes()) for p in files}
    originals={p.name:binding.digest(p.read_bytes()) for p in retained.iterdir()
        if p.is_file() and (p.name in ("PROTOCOL.json","DECISIONS.json","COLD_RESULT.json") or p.suffix==".npz")}
    (out/"PROTOCOL.json").write_bytes(binding.canonical(dict(schema="hepta.reduced-typed-mechanical.v1",
        sources=hashes,retained_inputs=originals,planned_tests=8,retained_query_comparisons=18,native_calls=0)))
    for p in files:
        rel=p.relative_to(Path(binding.__file__).resolve().parents[3]);target=out/"source"/rel
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(p.read_bytes())
    log=io.StringIO()
    result=unittest.TextTestRunner(stream=log,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(ReducedTests))
    (out/"TEST_LOG.txt").write_text(log.getvalue())
    (out/"RETAINED_COMPARISONS.json").write_text(json.dumps(EVIDENCE,indent=2)+"\n")
    report=dict(status="passed" if result.wasSuccessful() else "failed",tests=result.testsRun,
        failures=len(result.failures),errors=len(result.errors),counts=COUNTERS,retained_decisions=len(EVIDENCE),
        scope="CPU mechanical test doubles, not actual native execution")
    (out/"RESULT.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report));print(log.getvalue())
    if not result.wasSuccessful():raise SystemExit(1)

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--retained",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True);args=parser.parse_args();run(args.retained,args.output)
