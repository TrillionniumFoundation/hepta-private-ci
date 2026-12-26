"""Two type-only negatives on one caller-supplied retained expanded Tree.

No forward, pullback, bank, codec or numerical fixture construction occurs here.
The caller must retain the complete legitimate seed tree before calling this file.
"""
from dataclasses import replace
import initial_field_core as core
import natural400_input as inp


class _SameIdentityNonWeights:
    """A deliberate wrong-type fixture; it is never admitted for computation."""
    def __init__(self, original):
        if type(original) is not inp.Weights:
            raise TypeError("Exact fixture seed input owner")
        self._original = original
        self.identity = original.identity

    def validate(self):
        return self

    def __getattr__(self, name):
        return getattr(self._original, name)


def run(tree, *, retain):
    """retain(tag, plain_value) must durably retain the value before returning."""
    if type(tree) is not core.Tree or not callable(retain):
        raise TypeError("Retained expanded Tree and durable retainer")
    tree.validate()
    seed = {"tree_identity": tree.identity,
            "core_owner_identity": tree.owner.identity,
            "input_tape_identity": tree.input_tape.identity,
            "input_owner_identity": tree.owner.input_weights.identity,
            "source_manifest_sha256": tree.initial_tape.source_manifest_sha256}
    retain("input_owner_type_seed", seed)
    proxy = _SameIdentityNonWeights(tree.owner.input_weights)
    wrong_owner = replace(tree.owner, input_weights=proxy)
    wrong_tape = replace(tree.input_tape, owner=proxy)
    wrong_tree = replace(tree, input_tape=wrong_tape)
    cases = (
        ("owner_input_weights_type", wrong_owner.validate,
         "Exact natural input owner"),
        ("tree_input_tape_owner_type", wrong_tree.validate,
         "Exact retained input-tape owner"),
    )
    completed = []
    for name, operation, expected_message in cases:
        retain(name + "_intent", {"case": name, "seed": seed,
               "replacement_type": type(proxy).__name__,
               "copied_identity": proxy.identity,
               "array_words_modified": False, "seals_recomputed": False,
               "expected_exception": "TypeError",
               "expected_message": expected_message})
        failure = None
        returned = False
        try:
            operation()
            returned = True
        except BaseException as error:
            failure = error
        # Retain the actual return/error before inspecting its type or message.
        actual = {"case": name, "operation_returned": returned,
                  "error": None if failure is None else {
                      "module": type(failure).__module__,
                      "type": type(failure).__name__,
                      "message": str(failure)}}
        retain(name + "_actual", actual)
        if failure is None:
            raise AssertionError(name + ": wrong-type owner was admitted")
        if type(failure) is not TypeError or str(failure) != expected_message:
            raise failure
        completed.append(actual)
    result = {"schema": "hepta.initial-law.input-owner-types.v1",
              "status": "PASSED", "seed": seed, "cases": completed,
              "seed_tree_validations": 1, "negative_guard_calls": 2,
              "new_forward_calls": 0, "new_pullback_calls": 0,
              "new_bank_reads": 0, "new_codec_calls": 0,
              "array_words_modified": False, "seals_recomputed": False}
    retain("input_owner_type_result", result)
    return result
