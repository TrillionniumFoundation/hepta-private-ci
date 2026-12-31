"""Second explicit discovery list. Keep the signed historical inventory unchanged."""
from importlib import import_module

MODULES = (
    'bitod_name_test',
    'bitod_tests',
    'booking_bound_test',
    'booking_ticket_check',
    'human_digit_test',
    'noise_read_test',
    'seqtest_tests',
)

def load_tests(loader, tests, pattern):
    for name in MODULES:
        module=import_module(f'{__package__}.{name}' if __package__ else name)
        if name=="booking_ticket_check":
            # The standalone entry point gets this fixture from argv. setUpClass verifies its digest.
            module.REFERENCE=module.ROOT/"booking_reference.jsonl"
        tests.addTests(loader.loadTestsFromModule(module,pattern=pattern))
    return tests
