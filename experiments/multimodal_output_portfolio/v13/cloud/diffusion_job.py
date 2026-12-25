"""Emit the self-contained dynamic-preference convergence job for HeptaRuntime."""
from pathlib import Path
src = Path(__file__).resolve().parents[1]/'preferences'
p = (src/'conditional.py').read_text()
q = (src/'diffusion.py').read_text().replace('from conditional import conditional','')
print(p)
print(q.split('if __name__==')[0])
print('''
import platform
rows=[solve(l) for l in [5,10,20,40,80]]
for lo,hi in zip(rows,rows[1:]):
    for var in ("max_action","max_value"):
        assert 3.6 < lo[var]/hi[var] < 4.4
with open('result.json','w') as f:
    json.dump(dict(grid=rows,numpy=np.__version__,python=platform.python_version()),f,allow_nan=False)
''')
