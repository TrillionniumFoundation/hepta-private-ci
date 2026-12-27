"""Transparent call instrumentation; numerical bodies/files remain original."""
import hashlib
import importlib.util
from pathlib import Path
import sys


def definitions(name, path):
    path = Path(path)
    raw = path.read_bytes()
    if name in sys.modules:
        raise ValueError('Fresh module name required')
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        exec(compile(raw, str(path), 'exec'), module.__dict__)
    except BaseException:
        del sys.modules[name]
        raise
    if path.read_bytes() != raw:
        raise ValueError('Definition source changed')
    return module, {'path': str(path), 'bytes': len(raw),
        'sha256': hashlib.sha256(raw).hexdigest(), 'definitions_only_loaded': True}


class Boundaries:
    def __init__(self, strict, errors, journal):
        self.strict, self.errors, self.journal = strict, errors, journal
        self.Interval = strict.Interval
        self.original_lse = strict.logsumexp_enclosure
        self.original_ce = strict.action_ce_intervals
        self.original_action_errors = errors.action_errors
        self.original_log_point = strict.log_point
        self.installed = False

    def install(self):
        if self.installed or self.strict.logsumexp_enclosure is not self.original_lse:
            raise ValueError('Unexpected backend mutation')
        self.installed_lse = self.logsumexp_enclosure
        # Observe also the four nested LSE calls in the untouched CE body.
        self.strict.logsumexp_enclosure = self.installed_lse
        self.installed = True

    def logsumexp_enclosure(self, values):
        return self.journal.invoke('strict.logsumexp_enclosure', self.original_lse, values)

    def action_ce_intervals(self, **kwargs):
        return self.journal.invoke('strict.action_ce_intervals', self.original_ce, **kwargs)

    def action_errors(self, *args, **kwargs):
        return self.journal.invoke('error.action_errors', self.original_action_errors, *args, **kwargs)

    def log_integer_oracle(self, value):
        return self.journal.invoke('oracle.log_point', self.original_log_point, value)

    def restore(self):
        if not self.installed or self.strict.logsumexp_enclosure is not self.installed_lse:
            raise ValueError('Backend hook changed unexpectedly')
        self.strict.logsumexp_enclosure = self.original_lse
        self.installed = False
        return {'original_LSE_function_restored': self.strict.logsumexp_enclosure is self.original_lse,
            'original_CE_function_unchanged': self.strict.action_ce_intervals is self.original_ce,
            'original_error_function_unchanged': self.errors.action_errors is self.original_action_errors,
            'source_files_modified': False}
