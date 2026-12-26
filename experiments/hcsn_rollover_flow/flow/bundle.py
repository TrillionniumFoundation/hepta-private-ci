"""Make a single offline script, with the same solver as the local run."""
from pathlib import Path
import sys
root = Path(__file__).resolve().parents[1]
parts = ['import os\nfor name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS"):os.environ[name]="1"']
for path in ('theory/hx.py','theory/contact.py','flow/kernel.py','flow/'+sys.argv[1]+'.py'):
    parts.append('\n'.join(line for line in (root/path).read_text().splitlines()
                       if not line.startswith(('from .hx import','from theory.contact import','from flow.kernel import'))))
Path(sys.argv[2]).write_text('\n\n'.join(parts)+'\n')
