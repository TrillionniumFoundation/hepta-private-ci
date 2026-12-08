"""Mechanical fixtures only: no execution of any frozen 16-task DEV candidate."""

from copy import deepcopy
import unittest

from .continual_software_policy import (advance, choose, expression, feature, new_model,
                                        specification, support, validate_public)
from .model_protocol import digest
from .test_finite_event_contract import event


def task(m=47, family="ceil_div", b=12):
    contract = dict(family=family, divisor=m)
    if family == "wrap_shift":
        contract["offset"] = b
    sources = ([f"(x + {m} - 1) // {m}", f"x // {m}"] if family == "ceil_div"
               else [f"(x + {b}) % {m}", f"x + ({b} % {m})"])
    views = [dict(schema="hepta.software-view.v1", context="bounded public integer tool",
                  specification=specification(contract), source="def solve(x):\n    return "+source+"\n") for source in sources]
    return dict(schema="hepta.continual-software-public-task.v1", contract=contract,
                population=[-m-1, -m, -1, 0, 1, m-1, m, m+1],
                candidates=[dict(candidate_id=digest(view), view=view) for view in views])


def receipts(public):
    result = []
    for index, candidate in enumerate(public["candidates"]):
        target = event("uniform_without_replacement")
        target["test_protocol"]["planned_check_count"] = 8
        target["test_protocol"]["marginal"]["population_size"] = 8
        target["test_protocol"]["checker"]["public_specification_sha256"] = digest(candidate["view"]["specification"])
        operation = digest(["mechanical fixture", candidate["candidate_id"]])
        checks = [dict(kind="returned", input_sha256=digest([value]), actual=dict(type="int", value=index),
                       expected=dict(type="int", value=0)) for value in public["population"]]
        result.append(dict(schema="hepta.event-scoped-observation.v1", operation_id=operation, public=candidate["view"],
            event=target, source_group="mechanical.continual-policy-fixture", split="train", checks=checks,
            origin=dict(attempt_sha256=operation, execution_receipt_sha256=digest(["fixture", operation]))))
    return result


def journal(rows):
    return [dict(kind="observe", receipt=row, receipt_sha256=digest(row)) for row in rows]


def probes(public):
    checks = [dict(kind="returned", input_sha256=digest([0]), actual=dict(type="int", value=0),
                   expected=dict(type="int", value=0)) for _ in range(2)]
    return {c["candidate_id"]: deepcopy(checks) for c in public["candidates"]}


class ContinuedPolicyTests(unittest.TestCase):
    def test_features_transfer_public_parameter_roles_but_preserve_other_literals(self):
        a, b = task(), task(53)
        self.assertEqual(feature(a["candidates"][0]["view"]), feature(b["candidates"][0]["view"]))
        changed = dict(b["candidates"][0]["view"], source="def solve(x):\n    return (x + 54 - 1) // 53\n")
        self.assertNotEqual(feature(changed), feature(b["candidates"][0]["view"]))
        self.assertNotEqual(feature(a["candidates"][0]["view"]), feature(a["candidates"][1]["view"]))

    def test_annotations_extra_statements_hidden_fields_and_bool_domain_rejected(self):
        original = task()
        for source in ("def solve(x: print('effect')):\n    return x\n", "flag = 1\ndef solve(x):\n    return x\n",
                       "def solve(x):\n    return missing + x\n", "def solve(x):\n    return True\n"):
            with self.assertRaises(ValueError):
                expression(dict(original["candidates"][0]["view"], source=source))
        hidden = dict(original, phase="transfer_new")
        with self.assertRaises(ValueError):
            validate_public(hidden)
        invalid = deepcopy(original)
        invalid["population"][0] = True
        with self.assertRaises(ValueError):
            validate_public(invalid)

    def test_original_event_labels_change_new_source_choice_support(self):
        old, new = task(), task(53)
        rows = receipts(old)
        model = advance(new_model("adaptive_memory"), old, rows)
        choice = choose(model, new, probes(new), journal(rows))
        self.assertEqual(choice["candidate_id"], new["candidates"][0]["candidate_id"])
        self.assertEqual([r["training_support"] for r in choice["candidates"]], [dict(count=1, errors=0), dict(count=1, errors=1)])
        self.assertEqual(len(choice["source_event_support"]), 2)
        with self.assertRaises(ValueError):
            advance(model, old, rows)

    def test_frozen_model_stops_after_four_tasks_and_stateless_keeps_no_training(self):
        models = {arm: new_model(arm) for arm in ("adaptive_memory", "frozen_memory", "no_history")}
        for m in (47, 53, 59, 61, 67):
            public = task(m)
            models = {arm: advance(model, public, receipts(public)) for arm, model in models.items()}
        self.assertEqual({arm: len(model["trained_operations"]) for arm, model in models.items()},
                         dict(adaptive_memory=10, frozen_memory=8, no_history=0))
        self.assertEqual({len(model["seen_tasks"]) for model in models.values()}, {5})

    def test_conflict_or_retraction_removes_effective_support_without_deleting_source(self):
        public = task()
        rows = receipts(public)
        model, history = advance(new_model("adaptive_memory"), public, rows), journal(rows)
        altered = deepcopy(rows[0])
        altered["checks"][0]["actual"]["value"] = 99
        conflicted = history+journal([altered])
        self.assertEqual(len(support(model, conflicted)["original_event_identities"]), 1)
        withdrawn = history+[dict(kind="retract", operation_id=rows[0]["operation_id"])]
        self.assertEqual(len(support(model, withdrawn)["original_event_identities"]), 1)
        self.assertEqual(len(history), 2)

    def test_strong_control_uses_public_arithmetic_without_reference_labels(self):
        public = task()
        choice = choose(new_model("public_analysis"), public, probes(public), [])
        self.assertEqual(choice["candidate_id"], public["candidates"][0]["candidate_id"])
        self.assertEqual(choice["static_candidate_domain_evaluations"], 16)
        self.assertGreater(choice["static_scalar_operations"], 0)
        self.assertIsNone(choice["qualified_risk"])
        self.assertFalse(choice["native_authority"])

    def test_analysis_budget_limit_is_unknown_and_probe_types_are_exact(self):
        public = task()
        view = dict(public["candidates"][1]["view"], source="def solve(x):\n    return 10000 * 10000 * 10000 * 10000\n")
        public["candidates"][1] = dict(candidate_id=digest(view), view=view)
        choice = choose(new_model("public_analysis"), public, probes(public), [])
        self.assertEqual(choice["candidates"][1]["public_analysis_unknown"], 8)
        self.assertEqual(choice["candidates"][1]["public_analysis_failures"], 0)
        invalid = probes(public)
        invalid[public["candidates"][0]["candidate_id"]][0]["actual"]["value"] = False
        with self.assertRaises(ValueError):
            choose(new_model("no_history"), public, invalid, [])

    def test_incomplete_full_event_keeps_task_exposure_without_training_credit(self):
        public = task()
        rows = receipts(public)
        rows[1]["checks"].pop()
        model = advance(new_model("adaptive_memory"), public, rows)
        self.assertEqual((len(model["seen_tasks"]), len(model["trained_operations"])), (1, 1))
        self.assertEqual(len(rows[1]["checks"]), 7)


if __name__ == "__main__":
    unittest.main()
