"""Independent direct-max oracle and bounded qualification accounting."""
from dataclasses import replace
from fractions import Fraction as F
import hashlib
from itertools import combinations
from affine_exact import Budget, Work, Line, evaluate, canonical_envelope, Rejected
from ledger_model import Context, IDENTITY_KEYS, canonical_json, state_wire

TRACES=[]
COUNTS=dict(api_calls_attempted=0,api_calls_completed=0,expected_rejections=0,
            direct_max_point_comparisons=0,oracle_grid_points=0,
            original_state_preservation_checks=0,canonical_normalizations=0,
            cli_invocations=0,cli_completed=0)


def context(domain=(F(1,4),F(1)),columns=1,budget=None):
    identities=tuple((key,hashlib.sha256(('synthetic:'+key).encode()).hexdigest()) for key in sorted(IDENTITY_KEYS))
    return Context(identities,tuple(range(columns)),domain,budget or Budget())


def invoke(fn,*args,expected=None,**kwargs):
    trace={}
    COUNTS['api_calls_attempted']+=1
    try:result=fn(*args,trace=trace,**kwargs)
    except Exception as exc:
        TRACES.append(trace)
        if expected is None:raise
        assert isinstance(exc,expected),(type(exc).__name__,str(exc))
        assert trace['status']=='rejected' and trace['completed'] is False
        COUNTS['expected_rejections']+=1
        return trace
    TRACES.append(trace)
    assert expected is None,'expected rejection was accepted'
    assert trace['status']=='completed' and trace['completed'] is True
    COUNTS['api_calls_completed']+=1
    return result


def normalize(lines,domain,budget=None,segment_cap=None):
    budget=budget or Budget()
    trace={'api':'direct_canonical_envelope','status':'running','completed':False}
    work=Work(budget,trace)
    try:
        result=canonical_envelope(lines,domain,work,budget.max_batch_lines_per_column,
                                  segment_cap or budget.max_batch_segments_per_column)
        trace.update(status='completed',completed=True)
        COUNTS['canonical_normalizations']+=1
        return result
    finally:TRACES.append(trace)


def snapshot(state):
    return canonical_json(state_wire(state))


def expect_unchanged(state,fn,*args,expected=Rejected,**kwargs):
    before=snapshot(state)
    trace=invoke(fn,*args,expected=expected,**kwargs)
    assert snapshot(state)==before
    COUNTS['original_state_preservation_checks']+=1
    return trace


def grid(lines,domain):
    """Every raw-line intersection plus interval interiors; no hull oracle."""
    left,right=domain
    points={left,right}
    pool=list(lines)+[Line(F(0),F(0))]
    for a,b in combinations(pool,2):
        if a.beta!=b.beta:
            x=(a.alpha-b.alpha)/(b.beta-a.beta)
            if left<=x<=right:points.add(x)
    ordered=sorted(points)
    points.update((a+b)/2 for a,b in zip(ordered,ordered[1:]))
    COUNTS['oracle_grid_points']+=len(points)
    return sorted(points)


def check_columns(columns,raw_columns,ctx):
    assert len(columns)==len(raw_columns)==len(ctx.rows)
    trace={'api':'independent_direct_max','status':'running','completed':False}
    work=Work(ctx.budget,trace)
    for envelope,raw in zip(columns,raw_columns):
        assert envelope[0].start==ctx.domain[0] and envelope[-1].end==ctx.domain[1]
        if ctx.domain[0]==ctx.domain[1]:
            assert len(envelope)==1 and envelope[0].beta==0
        else:
            assert all(s.start<s.end for s in envelope)
            assert all(a.end==b.start for a,b in zip(envelope,envelope[1:]))
            assert all((a.alpha,a.beta)!=(b.alpha,b.beta) for a,b in zip(envelope,envelope[1:]))
        for x in grid(raw,ctx.domain):
            expected=max([F(0)]+[line.alpha+line.beta*x for line in raw])
            got=evaluate(envelope,ctx.domain,x,work)
            assert got==expected,(x,got,expected)
            COUNTS['direct_max_point_comparisons']+=1
    trace.update(status='completed',completed=True)
    TRACES.append(trace)


def active_raw(state,batches):
    result=[[] for _ in state.context.rows]
    for addition in state.additions:
        if addition.tag in state.tombstones:continue
        raw=batches[addition.tag]
        for output,lines in zip(result,raw):output.extend(lines)
    return result
