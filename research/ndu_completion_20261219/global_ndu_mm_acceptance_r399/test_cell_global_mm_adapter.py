"""SOURCE_ONLY behavioral qualifications; no candidate calls have been made.

Run only under a separately admitted bounded qualification owner. No Rust
owner, provider, training, saved experiment or activation is exercised here.
"""
from dataclasses import replace
from fractions import Fraction as F
import unittest

from cell_global_mm_adapter import Parameters, compare_declared_policies
from cell_terminal_law import (CommonContract, CostMode, EvaluationError, FrozenLaw,
                               ObjectiveFamily, TerminalAtom, identity)


class FinitePolicyComparisonTests(unittest.TestCase):
    def setUp(self):
        self.contract = CommonContract(ObjectiveFamily.GLOBAL_TERMINAL_NDU,
            CostMode.SUBTRACT_DECLARED_FEES, b"paired-inputs-v1", b"terminal-v1",
            b"fees-v1", b"utility-unit-v1", ("execution",), (F(-4), F(0)))
        self.error = EvaluationError("declared_finite_objective", F(0), b"exact finite atoms")
        self.old = FrozenLaw(self.contract, "old.v1", b"old complete policy", b"old complete run",
                             (TerminalAtom("a", 1, F(-1, 2), (F(0),)),), self.error)
        self.new = replace(self.old, policy_version="new.v1", policy_declaration=b"new complete policy",
                           execution_declaration=b"new complete run",
                           atoms=(TerminalAtom("a", 1, F(-7, 16), (F(0),)),))
        self.parameters = Parameters(F(1, 2), F(1), F(-1, 2), F(1), (F(1), F(1)), F(0))

    def compare(self, old, new, parameters=None):
        journal = {}
        result = compare_declared_policies(old, new, parameters or self.parameters, journal)
        self.assertEqual(journal["status"], "COMPLETE")
        self.assertIs(result, journal["prepared_result"])
        self.assertEqual({key: result[key] for key in ("actual_coverage_admitted", "cost_ledger_admitted",
            "policy_activation", "parameter_update_performed", "output_mixing_performed",
            "global_policy_optimum_claimed")}, dict.fromkeys(("actual_coverage_admitted", "cost_ledger_admitted",
            "policy_activation", "parameter_update_performed", "output_mixing_performed",
            "global_policy_optimum_claimed"), False))
        return result, journal

    def test_real_fee_in_payoff_reverses_the_same_quality_improvement(self):
        gross, prefix = self.compare(self.old, self.new)
        self.assertEqual(gross["core_result"]["actual_J_gain_lower"], F(63, 1024))
        self.assertEqual(gross["decision"], "CANDIDATE_MATHEMATICAL_ADVICE")
        paid = replace(self.new, atoms=(replace(self.new.atoms[0], fees=(F(1, 8),)),))
        net, journal = self.compare(self.old, paid)
        self.assertEqual(net["core_result"]["actual_J_gain_lower"], F(-65, 1024))
        self.assertEqual(net["decision"], "KEEP_NOT_CERTIFIED")
        self.assertEqual(journal["laws"]["candidate"]["moments"],
                         {"mean": F(-9, 16), "second": F(81, 256), "variance": F(0)})
        self.assertEqual(prefix["combined_checked_operations"], 68)
        self.assertIs(net["core_result"], journal["core_result"])

    def test_fee_outcome_coupling_changes_risk_with_identical_means(self):
        old = replace(self.old, atoms=(TerminalAtom("a", 1, F(-1), (F(0),)),
                                      TerminalAtom("b", 1, F(0), (F(1),))))
        new = replace(self.new, atoms=(TerminalAtom("a", 1, F(-1), (F(1),)),
                                      TerminalAtom("b", 1, F(0), (F(0),))))
        result, journal = self.compare(old, new, replace(self.parameters, eta=F(-1)))
        self.assertEqual(journal["laws"]["baseline"]["moments"],
                         {"mean": F(-1), "second": F(1), "variance": F(0)})
        self.assertEqual(journal["laws"]["candidate"]["moments"],
                         {"mean": F(-1), "second": F(2), "variance": F(1)})
        self.assertEqual(result["core_result"]["actual_J_gain_lower"], F(-1, 4))

    def test_strict_equality_and_explicit_error_keep_baseline(self):
        for new, params in ((self.new, replace(self.parameters, threshold=F(63, 1024))),
                            (replace(self.new, evaluation_error=replace(self.error, bound=F(63, 1024))),
                             self.parameters), (self.old, self.parameters)):
            with self.subTest(new=new.policy_version, threshold=params.threshold):
                result, _ = self.compare(self.old, new, params)
                self.assertEqual(result["decision"], "KEEP_NOT_CERTIFIED")
                self.assertEqual(result["core_result"]["surplus_above_threshold"], F(0))

    def test_identical_random_fee_cannot_be_cancelled_from_net_laws(self):
        contract = replace(self.contract, payoff_box=(F(-4), F(4)))
        old = replace(self.old, contract=contract, atoms=(TerminalAtom("a", 1, F(0), (F(0),)),
                                                        TerminalAtom("b", 1, F(0), (F(1),))))
        new = replace(self.new, contract=contract, atoms=(replace(old.atoms[0], terminal=F(-1, 2)),
                                                        replace(old.atoms[1], terminal=F(1, 2))))
        net, _ = self.compare(old, new, replace(self.parameters, scale=F(9, 8), baseline_root=(F(1), F(9, 8))))
        self.assertEqual(net["payoff_semantics"], "net_terminal")
        self.assertEqual(net["core_result"]["actual_J_gain_lower"], F(5, 96))
        quality_contract = replace(contract, family=ObjectiveFamily.GLOBAL_TERMINAL_EMPIRICAL_QUALITY,
                                   cost_mode=CostMode.EXCLUDED_SIDE_LEDGER)
        quality, _ = self.compare(replace(old, contract=quality_contract), replace(new, contract=quality_contract),
                                  replace(self.parameters, eta=F(0)))
        self.assertEqual(quality["payoff_semantics"], "quality_only")
        self.assertEqual(quality["core_result"]["actual_J_gain_lower"], F(-1, 16))

    def test_unknown_fields_hold_before_core_and_quality_remains_non_net(self):
        unknown_fee = replace(self.new, atoms=(replace(self.new.atoms[0], fees=(None,)),))
        unknown_error = replace(self.new, evaluation_error=replace(self.error, bound=None, evidence=None))
        for new, reason in ((unknown_fee, "UNKNOWN_COST_IN_NET_TERMINAL_LAW"),
                            (unknown_error, "UNKNOWN_EVALUATION_ERROR")):
            result, journal = self.compare(self.old, new)
            self.assertEqual(result["reason"], reason)
            self.assertEqual((journal["core_entered"], result["finite_law_checked"]), (False, False))
        quality = replace(self.contract, family=ObjectiveFamily.GLOBAL_TERMINAL_EMPIRICAL_QUALITY,
                          cost_mode=CostMode.EXCLUDED_SIDE_LEDGER)
        result, journal = self.compare(replace(self.old, contract=quality), replace(unknown_fee, contract=quality))
        self.assertEqual(result["objective_family"], "global_terminal_empirical_quality")
        self.assertEqual(result["decision"], "CANDIDATE_MATHEMATICAL_ADVICE")
        self.assertEqual(journal["laws"]["candidate"]["rows"][0]["fees"], [None])

    def test_complete_maximum_finite_menu_preserves_original_work_limit(self):
        contract = replace(self.contract, cost_components=tuple("fee_" + str(i) for i in range(8)))
        rows = tuple(TerminalAtom(str(i), 1, F(-1, 2), (F(0),) * 8) for i in range(64))
        old = replace(self.old, contract=contract, atoms=rows)
        new = replace(self.new, contract=contract, atoms=tuple(replace(row, terminal=F(-7, 16)) for row in rows))
        result, journal = self.compare(old, new)
        self.assertEqual(journal["combined_checked_operations"], 1972)
        self.assertEqual(result["core_result"]["actual_J_gain_lower"], F(63, 1024))

    def test_refusals_have_exact_stage_message_and_retained_prefix(self):
        cases = []
        for family in (ObjectiveFamily.CONTRIBUTION_VECTOR, ObjectiveFamily.H36_RECURSIVE):
            contract = replace(self.contract, family=family)
            cases.append((replace(self.old, contract=contract), replace(self.new, contract=contract),
                          self.parameters, "contribution/H36 are not global terminal objectives", False))
        cases.extend([
            (self.old, replace(self.new, contract=replace(self.contract, unit_manifest=b"different unit")),
             self.parameters, "same complete input/terminal/cost/units contract required", False),
            (self.old, replace(self.new, atoms=(replace(self.new.atoms[0], sample_id="b"),)),
             self.parameters, "same ordered complete finite input law required", False),
            (self.old, replace(self.new, atoms=(replace(self.new.atoms[0], fees=()),)),
             self.parameters, "complete declared fee vector required", False),
            (self.old, replace(self.new, atoms=self.new.atoms + (TerminalAtom("z", 0, float("nan"), (F(0),)),)),
             self.parameters, "exact Fraction required", False),
            (self.old, replace(self.new, evaluation_error=replace(self.error, scope="population")),
             self.parameters, "finite-law error scope required; population anchor is not supplied", False),
            (self.old, replace(self.new, policy_version=""), self.parameters,
             "explicit bounded policy version required", False),
            (self.old, replace(self.new, evaluation_error=replace(self.error, bound=F(-1))),
             self.parameters, "nonnegative evaluation error required", False),
            (self.old, self.new, replace(self.parameters, baseline_root=(F(2), F(2))),
             "root interval fails full actual-variance enclosure", True),
            (self.old, replace(self.new, policy_declaration=b"x" * 65537), self.parameters,
             "complete bounded declaration bytes required: candidate.policy", False),
            (self.old, replace(self.new, atoms=(replace(self.new.atoms[0], count=True),)),
             self.parameters, "nonnegative bounded count required", False),
            (self.old, replace(self.new, atoms=self.new.atoms * 65), self.parameters,
             "original finite atom count bound", False),
            (self.old, self.new, replace(self.parameters, beta=F(1 << 256)),
             "fraction bit bound", False),
            (self.old, {"policy_digest": "a" * 64}, self.parameters,
             "two complete FrozenLaw objects required; digest-only receipts refused", False),
        ])
        for old, new, params, message, entered in cases:
            with self.subTest(message=message):
                journal = {}
                with self.assertRaisesRegex(ValueError, "^" + message + "$"):
                    compare_declared_policies(old, new, params, journal)
                self.assertEqual(journal["first_error"], {"type": "ValueError", "message": message})
                self.assertEqual((journal["status"], journal["core_entered"], journal["core_returned"]),
                                 ("REFUSED", entered, False))
                if entered:
                    self.assertEqual(journal["core_journal"]["first_error"], journal["first_error"])
                if message == "exact Fraction required":
                    self.assertEqual(journal["current_atom"], ("candidate", 1))
                    self.assertFalse(journal["laws"]["candidate"]["rows"][1]["complete"])


    def test_comparison_freeze_binds_candidate_version_and_execution(self):
        candidates = (self.new, replace(self.new, policy_version="new.v2"),
                      replace(self.new, execution_declaration=b"replacement candidate execution"))
        results = [self.compare(self.old, candidate) for candidate in candidates]
        preimages = [journal["parameter_freeze_preimage"] for _, journal in results]
        freezes = [journal["parameter_freeze"] for _, journal in results]
        self.assertEqual(len(set(freezes)), 3)
        for (result, journal), preimage in zip(results, preimages):
            self.assertEqual(journal["parameter_freeze"], identity(preimage))
            self.assertEqual(journal["comparison"]["parameter_freeze"], journal["parameter_freeze"])
            self.assertEqual(result["core_result"]["actual_J_gain_lower"], F(63, 1024))
            for key in ("common", "baseline", "auxiliary", "evaluation_errors"):
                self.assertEqual(preimage[key], preimages[0][key])
        self.assertNotEqual(preimages[0]["candidate"]["policy"], preimages[1]["candidate"]["policy"])
        self.assertEqual(preimages[0]["candidate"]["execution_law"], preimages[1]["candidate"]["execution_law"])
        self.assertEqual(preimages[0]["candidate"]["policy"], preimages[2]["candidate"]["policy"])
        self.assertNotEqual(preimages[0]["candidate"]["execution_law"], preimages[2]["candidate"]["execution_law"])


if __name__ == "__main__":
    unittest.main()
