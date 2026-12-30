"""Register local checks outside unittest's default discovery conventions."""
from importlib import import_module
import unittest

# Explicitly enumerate modules. Never import all experiment or replay scripts.
EXTRA_MODULES = (
    "g4_risk_checks",
    "graph_cert_checks",
    "graph_delta_checks",
    "group_risk_gsc_test",
    "group_risk_test",
    "intent_attention_checks",
    "multi_coupling_checks",
    "organ_loop_test",
    "organ_out_test",
    "plastic_fast_checks",
    "speech_gate_test",
)

FUNCTIONS = (
    ("test_hia_action", "test_action_head"),
    ("compact_check", "test_fields"),
    ("mobile_next_nl_test", "tests"),
    ("mobile_next_nlx_test", "examples"),
)


def sibling(name):
    return import_module(f"{__package__}.{name}" if __package__ else name)


def _case(function):
    class RegisteredFunction(unittest.FunctionTestCase):
        def id(self):
            return f"{function.__module__}.{function.__name__}"

    return RegisteredFunction(function)


def load_tests(loader, tests, pattern):
    for name in EXTRA_MODULES:
        tests.addTests(loader.loadTestsFromModule(sibling(name), pattern=pattern))
    for module, function in FUNCTIONS:
        tests.addTest(_case(getattr(sibling(module), function)))
    return tests
