"""Pre-salt capability probe on a fixed miniature graph. Never generates protected inputs."""
import json
import platform
import sys
import time
import traceback
from pathlib import Path

def check():
    from ortools.constraint_solver import pywrapcp,routing_enums_pb2
    import ortools
    from ortools.constraint_solver import _pywrapcp
    import hashlib
    assert ortools.__version__=='9.15.6755'
    mat=[[0,2,4,2],[2,0,2,4],[4,2,0,2],[2,4,2,0]]
    m=pywrapcp.RoutingIndexManager(4,1,0);r=pywrapcp.RoutingModel(m)
    idx=r.RegisterTransitCallback(lambda a,b:mat[m.IndexToNode(a)][m.IndexToNode(b)]);r.SetArcCostEvaluatorOfAllVehicles(idx)
    p=pywrapcp.DefaultRoutingSearchParameters();p.first_solution_strategy=routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    p.local_search_metaheuristic=routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    seen=[]
    def cb():
        seen.append(r.CostVar().Value())
    r.AddAtSolutionCallback(cb);r.CloseModelWithParameters(p)
    initial=r.ReadAssignmentFromRoutes([[2,1,3]],True);assert initial is not None and initial.ObjectiveValue()==12
    p.time_limit.FromMilliseconds(30);ans=r.SolveFromAssignmentWithParameters(initial,p)
    assert ans and ans.ObjectiveValue()==8 and 8 in seen
    return dict(ok=True,version=ortools.__version__,native_sha=hashlib.sha256(Path(_pywrapcp.__file__).read_bytes()).hexdigest(),
                wrapper_sha=hashlib.sha256(Path(pywrapcp.__file__).read_bytes()).hexdigest(),initial=12,returned=8,calls=len(seen))
if __name__=='__main__':
    t=time.monotonic()
    try:result=check()
    except BaseException:result=dict(ok=False,error=traceback.format_exc())
    result.update(python=sys.version,wall_s=time.monotonic()-t)
    print(json.dumps(result,sort_keys=True));raise SystemExit(0 if result['ok'] else 1)
