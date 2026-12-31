"""One bootstrap: lower inherited FSIZE, preserve exact flags, then exec the frozen entry."""
import os
import resource
# Bound both inherited scientific log streams before any binding reads.
resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))
from pathlib import Path
import sys

HERE = Path(__file__).resolve(strict=True).parent
sys.path.insert(0, str(HERE))
from actions_io import put
from transport_binding import arguments, load_binding, resources, science_argv


def main():
    args = arguments()
    run, root, admission = load_binding(args)
    observed = resources(run, child=True)
    argv = science_argv(root, run)
    expected = [run['python_binary']['path'], '-B', '-I',
                str(root / 'science_source' / 'qualify_f64.py'),
                '--source-root', str(root / 'science_source'),
                '--source-freeze', str(root / 'science_source' / 'SOURCE_FREEZE_V1.json'),
                '--source-freeze-sha256', run['science_freeze']['sha256'],
                '--output', str(root / 'actual' / 'science')]
    if argv != expected:
        raise ValueError('EXACT_SCIENCE_ARGV')
    put(root / 'actual', 'CHILD_GATE.json', {'schema': 'hepta.f64-residual32.child-gate.v1',
        'resources': observed, 'admission': admission, 'argv': argv,
        'candidate_calls_before_exec': 0, 'reference_calls_before_exec': 0})
    os.execve(argv[0], argv, dict(os.environ))


if __name__ == '__main__':
    raise SystemExit(main())
