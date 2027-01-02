"""State type, admission identity, temporary projection and decision bounds."""
from dataclasses import replace
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

from . import binding
from ..exact_integer_belief_20261231 import codec, model as cpu
from ..exact_integer_belief_20261231.test_integer import fixture
from ..ndu_alpha_20261231.compiler import compile_head


class NeverInvoke:
    def __init__(self):
        self.receipt = dict(source=dict(bytes=1, sha256="1"*64), native_image=dict(bytes=1, sha256="2"*64),
                            installation=dict(test_fixture="host admission only; no actual HIA execution"))
        self.calls = []

    def step(self, *args):
        raise AssertionError("invalid input reached native invocation")

    def query(self, *args):
        raise AssertionError("invalid query reached native invocation")


class ReferenceScorer(NeverInvoke):
    def query(self, config, state):
        self.calls.append((config, state))
        code, after = binding.alpha_raw.reference(config, state)
        return code, after, dict(kind="mechanical reference only; not native qualification")


class BindingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.weights = fixture().dumps()
        cls.fake = NeverInvoke()
        cls.integer_runtime = binding.runtime_identity(cls.fake, "integer-recurrence")[0]
        cls.bank = binding.BoundExactBank(cls.weights, cls.integer_runtime, limbs=50, max_steps=49)
        cls.head_weights, _ = compile_head(cls.bank.model, np.eye(2, dtype="<f4"),
            np.zeros(2,dtype="<f4"),np.array([1/64],dtype="<f4"),np.ones(1,dtype="<f4"),2)

    def test_cpu_checkpoint_is_not_native(self):
        reference = cpu.ExactBank(self.weights,50,49)
        with self.assertRaises(ValueError):
            self.bank.validate(reference.initial())
        with self.assertRaises(ValueError):
            self.bank.restore(reference.checkpoint(reference.initial()))
        state = self.bank.initial()
        self.assertEqual(self.bank.restore(self.bank.checkpoint(state)),state)

    def test_all_state_identities_are_checked_before_call(self):
        for key in ("model_id","weights_id","config_id","budget_id","runtime_id"):
            state = replace(self.bank.initial(), **{key:"0"*64})
            with self.assertRaises(ValueError):
                self.bank.step(self.fake,1,state)
        with self.assertRaises(ValueError):
            self.bank.step(self.fake,True)
        with self.assertRaises(ValueError):
            self.bank.validate(replace(self.bank.initial(),payload=codec.encode_payload([3,1],1,50,0)))

    def test_checkpoint_duplicate_and_payload_mismatch_rejected(self):
        raw = self.bank.checkpoint(self.bank.initial())
        duplicate = b'{"schema":"wrong",'+raw[1:]
        with self.assertRaises(ValueError):
            self.bank.restore(duplicate)
        value = json.loads(raw)
        value["payload_sha256"]="0"*64
        with self.assertRaises(ValueError):
            self.bank.restore(binding.canonical(value))

    def test_budget_exhaustion_is_preinvoke(self):
        state = replace(self.bank.initial(),payload=codec.encode_payload([1,1],1,50,49))
        with self.assertRaises(cpu.StepRejected) as caught:
            self.bank.step(self.fake,1,state)
        self.assertEqual(caught.exception.status,14)
        self.assertEqual(self.bank.validate(state)[0],49)

    def test_projection_never_erases_recurrent_mass(self):
        for masses in ((1,3),(1,2**10000),tuple((j+1)**7 for j in range(128))):
            before = tuple(masses)
            words,error,bound = binding.project(masses)
            self.assertEqual(masses,before)
            self.assertLessEqual(error,bound)
            self.assertLessEqual(bound,F(2*(len(masses)-1),binding.alpha_raw.Q30))
            self.assertEqual(error,sum((abs(F(q,sum(words))-F(m,sum(masses))) for q,m in zip(words,masses)),F(0)))
        self.assertEqual(binding.project((1,2**10000))[0][0],0)
        self.assertEqual(binding.project((1,3))[1],0)

    def test_dependency_changes_reject_before_invocation(self):
        dependencies = (binding.codec,binding.admission,binding.admission.floating,binding.integer_raw,
                        binding.compiler,binding.alpha_model,binding.alpha_raw,binding.hia_loader,
                        binding.native_f32_patch_adapter)
        with tempfile.TemporaryDirectory(prefix="hcsn-exact-runtime-") as directory:
            alternate = Path(directory)/"changed.py"
            for module in dependencies:
                original = module.__file__
                alternate.write_bytes(Path(original).read_bytes()+b"\n# changed identity\n")
                try:
                    module.__file__ = str(alternate)
                    self.assertNotEqual(binding.runtime_identity(self.fake,"integer-recurrence")[0],self.integer_runtime)
                    with self.assertRaises(ValueError):
                        self.bank.step(self.fake,1)
                finally:
                    module.__file__ = original

    def test_projected_readout_interval_contains_exact_policy_value(self):
        scorer = ReferenceScorer()
        head = binding.BoundExactNDUHead(self.head_weights,self.bank,
            binding.runtime_identity(scorer,"alpha-readout")[0])
        for masses,cursor in (((1,1),0),((1,2**1000),19),((3**24,3**25),49),((1048575,1048576),2)):
            state = self.bank.initial() if not cursor else replace(self.bank.initial(),payload=codec.encode_payload(masses,1,50,cursor))
            before = self.bank.checkpoint(state)
            result,_ = head.query(scorer,state)
            self.assertEqual(before,self.bank.checkpoint(state))
            table = result["table"]
            joint = tuple(F(m,sum(masses)) for m in masses)
            exact_values = [sum((F.from_float(float(a))*p for a,p in zip(row,joint)),F(0))
                            for row in head.head.weights[table]]
            low,high = map(F,result["optimal_value_interval_at_exact_belief"])
            self.assertLessEqual(low,max(exact_values))
            self.assertGreaterEqual(high,max(exact_values))
            regret = max(exact_values)-exact_values[result["selected_row"]]
            self.assertLessEqual(regret,F(result["selected_policy_regret_bound_fraction"]))
            if result["action_stable_at_exact_belief"]:
                exact_best = max(range(len(exact_values)),key=lambda j:exact_values[j])
                self.assertEqual(int(head.head.weights[table+"_policy"][exact_best,0]),result["action"])
            self.assertFalse(result["recurrent_projection_feedback"])

    def test_planning_respects_remaining_observation_budget(self):
        bank=binding.BoundExactBank(self.weights,self.integer_runtime,limbs=50,max_steps=1)
        scorer=ReferenceScorer()
        head=binding.BoundExactNDUHead(self.head_weights,bank,binding.runtime_identity(scorer,"alpha-readout")[0])
        state=replace(bank.initial(),payload=codec.encode_payload([3,1],1,50,1))
        decision,_=head.query(scorer,state)
        self.assertEqual((decision["remaining_horizon"],decision["feasible_horizon"],decision["kind"]),(0,0,"terminal"))
        before=len(scorer.calls)
        with self.assertRaises(ValueError):head.query(scorer,state,1)
        self.assertEqual(len(scorer.calls),before)

    def test_planning_respects_all_branches_of_integer_capacity(self):
        bank=binding.BoundExactBank(self.weights,self.integer_runtime,limbs=2,max_steps=4)
        scorer=ReferenceScorer()
        head=binding.BoundExactNDUHead(self.head_weights,bank,binding.runtime_identity(scorer,"alpha-readout")[0])
        reference=cpu.ExactBank(self.weights,2,4)
        first,_=reference.step(1)
        second,_=reference.step(-1,first)
        state=replace(bank.initial(),payload=second.payload)
        self.assertEqual(codec.reference_step(bank.config,codec.envelope(state.payload),1)[0],13)
        self.assertEqual(bank.available_observations(state,2),0)
        decision,_=head.query(scorer,state)
        self.assertEqual((decision["remaining_horizon"],decision["kind"]),(0,"terminal"))
        with self.assertRaises(ValueError):head.query(scorer,state,1)
        first_native=replace(bank.initial(),payload=first.payload)
        self.assertEqual(bank.available_observations(first_native,2),1)
        with self.assertRaises(ValueError):head.query(scorer,first_native,2)

    def test_long_exact_fractions_keep_process_limit_unchanged(self):
        limit=sys.get_int_max_str_digits()
        bank=binding.BoundExactBank(self.weights,self.integer_runtime,limbs=1023,max_steps=1024)
        scorer=ReferenceScorer()
        head=binding.BoundExactNDUHead(self.head_weights,bank,binding.runtime_identity(scorer,"alpha-readout")[0])
        state=replace(bank.initial(),payload=codec.encode_payload([65535**1023,1],1,1023,1023))
        decision,_=head.query(scorer,state,0)
        text=decision["projection_l1_error_fraction"]
        self.assertGreater(len(text),4300)
        self.assertEqual(binding.parse_fraction_text(text),binding.project(bank.validate(state)[1])[1])
        huge=F((1<<65535)+1,(1<<65535)+3)
        self.assertEqual(binding.parse_fraction_text(binding.fraction_text(huge)),huge)
        for invalid in ("00","1/01","2/2","-0","1/0","-1/-2"):
            with self.assertRaises(ValueError):binding.parse_fraction_text(invalid)
        self.assertEqual(sys.get_int_max_str_digits(),limit)


if __name__ == "__main__":
    unittest.main()
