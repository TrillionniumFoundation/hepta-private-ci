"""Common price table preparation on host. Excludes synthetic fixture generation."""
import json
import platform
import sys
import time
from pathlib import Path
import numpy as np
from scipy.interpolate import CubicSpline

root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent/"deep-native-direct"))
start=time.perf_counter()
from native_graph import prices
native_contract_import=time.perf_counter()-start
times=[]
for _ in range(11):
    start=time.perf_counter();grid=np.linspace(0,1.8,1025);values=np.column_stack(prices(grid));c=CubicSpline(grid,values).c
    times.append(time.perf_counter()-start)
with np.load(root/"fixture.npz") as data:assert np.array_equal(c,data["cubic"])
d=dict(environment=platform.platform(),python=platform.python_version(),original_contract_import_seconds=native_contract_import,first_table_seconds=times[0],median_next_ten_seconds=float(np.median(times[1:])),all_seconds=times,dtype=str(c.dtype),knot_count=len(grid))
(root/"common_table_time.json").write_text(json.dumps(d,indent=2)+"\n")
print(d)
