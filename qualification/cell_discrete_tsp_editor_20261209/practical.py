"""Same end-to-end deadline for the standard package and two anytime multistart controls."""
import multiprocessing as mp
import os
import time
import traceback
from task import length,solve

def probe():
    import ortools
    from ortools.constraint_solver import pywrapcp,routing_enums_pb2
    from pathlib import Path
    import hashlib
    from ortools.constraint_solver import _pywrapcp
    return {'version':ortools.__version__,'routing_wrapper_sha':hashlib.sha256(Path(pywrapcp.__file__).read_bytes()).hexdigest(),
            'routing_native_sha':hashlib.sha256(Path(_pywrapcp.__file__).read_bytes()).hexdigest()}

def worker(conn,g,which,cfg,key,soft):
    t0=time.process_time_ns();obs=[0,0,0];best=[g.l0]
    def offer(t,L):
        if L<best[0]:
            assert sorted(t)==list(range(g.n)) and length(g.tab,t)==L
            best[0]=L;conn.send(('best',time.monotonic_ns(),t,L))
    try:
        if which=='or_gls':
            from ortools.constraint_solver import pywrapcp,routing_enums_pb2
            manager=pywrapcp.RoutingIndexManager(g.n,1,0)
            routing=pywrapcp.RoutingModel(manager)
            def cost(i,j):
                obs[0]+=1;return g.tab[manager.IndexToNode(i)][manager.IndexToNode(j)]
            idx=routing.RegisterTransitCallback(cost)
            routing.SetArcCostEvaluatorOfAllVehicles(idx)
            p=pywrapcp.DefaultRoutingSearchParameters()
            p.first_solution_strategy=routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
            p.local_search_metaheuristic=routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
            def on_solution():
                obs[1]+=1;L=routing.CostVar().Value()
                if L<best[0]:
                    u=routing.Start(0);t=[]
                    while not routing.IsEnd(u):
                        t.append(manager.IndexToNode(u));u=routing.NextVar(u).Value()
                    offer(t,L)
            routing.AddAtSolutionCallback(on_solution)
            routing.CloseModelWithParameters(p)
            initial=routing.ReadAssignmentFromRoutes([g.initial[1:]],True)
            assert initial is not None and initial.ObjectiveValue()==g.l0
            if time.monotonic_ns()<soft:
                p.time_limit.FromMilliseconds(max(1,(soft-time.monotonic_ns())//1_000_000))
                ans=routing.SolveFromAssignmentWithParameters(initial,p)
                if ans:
                    u=routing.Start(0);t=[]
                    while not routing.IsEnd(u):
                        t.append(manager.IndexToNode(u));u=ans.Value(routing.NextVar(u))
                    offer(t,ans.ObjectiveValue())
        else:
            j=0
            while time.monotonic_ns()<soft:
                r=solve(g,*cfg,[*key,'restart',j]);j+=1
                obs[0]+=r['cost'][0];obs[1]+=1;obs[2]+=r['cost'][4];offer(r['tour'],r['L'])
        conn.send(('done',time.monotonic_ns(),obs,time.process_time_ns()-t0))
    except BaseException:conn.send(('failure',time.monotonic_ns(),traceback.format_exc(),obs))
    finally:conn.close()

def timed(g,which,cfg,key):
    # Shared coordinates/metric/neighbour list + initial tour are built once; debit that exact setup.
    start=time.monotonic_ns();deadline=start+250_000_000-g.setup_ns
    soft=deadline-35_000_000
    ctx=mp.get_context('fork');read,write=ctx.Pipe(duplex=False)
    p=ctx.Process(target=worker,args=(write,g,which,cfg,key,soft));p.start();write.close()
    best=g.initial;score=g.l0;status='timeout';work=None;cpu=None;events=0;error=None
    proof=[];late=[]
    def consume(msg):
        nonlocal score,best,status,work,cpu,events,error
        kind,t,*rest=msg
        if kind=='best':
            arrival=time.monotonic_ns()
            tour,L=rest
            assert sorted(tour)==list(range(g.n)) and length(g.tab,tour)==L
            verified=time.monotonic_ns()
            evidence=[t-start,arrival-start,verified-start,L]
            if t<=deadline and verified<=deadline:
                assert L<score
                best,score=tour,L;events+=1;proof.append(evidence)
            else:late.append(evidence)
        if kind=='done':work,cpu=rest;status='complete' if t<=deadline else 'late_completion'
        if kind=='failure':error,work=rest;status='exception'
    try:
        while time.monotonic_ns()<deadline and status=='timeout':
            if not read.poll(max(0,(deadline-time.monotonic_ns())/1e9)):break
            consume(read.recv())
    except EOFError:pass
    p.join(.01)
    killed=p.is_alive()
    if killed:p.terminate();p.join(2)
    try:
        while read.poll(0):consume(read.recv())
    except EOFError:pass
    read.close();assert sorted(best)==list(range(g.n)) and length(g.tab,best)==score
    return dict(L=score,tour=best,status=status,observed_improvements=events,work=work,cpu_ns=cpu,
                elapsed_ns=time.monotonic_ns()-start+g.setup_ns,shared_setup_ns=g.setup_ns,
                killed=killed,exitcode=p.exitcode,error=error,owner_receipts=proof,late_receipts=late,
                available_budget_ns=deadline-start)
