"""Offline HIA comparison assistant. Read one JSON request per line from stdin."""
import argparse
from dataclasses import dataclass, replace
from hashlib import sha256
import json
import operator
from pathlib import Path
import sys

from local_hia import Site, Invalid, require, decode, parse, event, exactly_int
from posterior import OPS, MODEL_ID, Posterior

PREDICATES = (operator.eq,operator.ne,operator.lt,operator.ge,operator.gt,operator.le)
LIMIT = 65536
HERE = Path(__file__).resolve().parent


def canonical(obj):
    return json.dumps(obj,ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def digest(obj):
    return sha256(canonical(obj)).hexdigest()


def plan(p,possible,points,budget):
    """Find the root of the depth<=2 tree with greatest expected exact hit mass."""
    fractions = [v.as_integer_ratio() for v in p]
    scale = max(d for n,d in fractions)
    mass = [n*(scale//d) for n,d in fractions]
    def search(candidates,available,depth):
        best,first = max(mass[i] for i in candidates),None
        if not depth:
            return best,first
        for point in available:
            parts = [tuple(i for i in candidates if PREDICATES[i](*point) is b)
                     for b in (False,True)]
            if not all(parts):
                continue
            others = tuple(x for x in available if x!=point)
            score = sum(search(subset,others,depth-1)[0] for subset in parts)
            if score>best:
                best,first = score,point
        return best,first
    return search(possible,points,budget)[1]


@dataclass(frozen=True)
class State:
    site: Site
    p: tuple
    budget: int
    initial: int
    tests: tuple
    case: str


def start(req):
    require(req.keys()<={'op','snippet','event','history','receipts','budget'}
            and ('snippet' in req)!=('event' in req),'open_fields')
    site = parse(req['snippet']) if 'snippet' in req else event(req['event'])
    history,receipts,budget = req.get('history',[]),req.get('receipts',[]),req.get('budget',2)
    require(exactly_int(budget,0,2) and type(receipts) is list and len(receipts)<=3,'test_budget')
    require(type(history) is list and len(history)<=512,'history_size')
    model = Posterior()
    previous = 0
    for row in history:
        require(type(row) is list and len(row)==3 and exactly_int(row[0],previous+1,2**31-1)
                and exactly_int(row[1],0,31) and exactly_int(row[2],0,5),'history_order_or_value')
        previous,j,y = row
        model.observe(j,y)
    # The target is not observed by the posterior. Each open starts from fresh priors.
    p = tuple(model.predict(site.context))
    for r in receipts:
        require(type(r) is list and len(r)==3 and site.contains(*r[:2]) and type(r[2]) is bool,'test_receipt')
    return State(site,p,budget,len(receipts),tuple(tuple(r) for r in receipts),digest([MODEL_ID,req]))


def analyze(state):
    s = state.site
    p = state.p
    points = s.tests()
    order = sorted(range(6),key=lambda i:-p[i])
    viable = []
    refuted = {}
    for i in order:
        for index,(x,y,expected) in enumerate(state.tests,1):
            actual = PREDICATES[i](x,y)
            if actual is not expected:
                refuted[OPS[i]] = dict(receipt=index,candidate_value=actual)
                break
        else:
            viable.append(i)
    used = len(state.tests)-state.initial
    remaining = state.budget-used
    response = dict(schema='hepta.local-compare.assist.v1',model='direct',model_sha256=MODEL_ID,
        context=s.context,type=s.typ,tests=list(map(list,state.tests)),used=used,budget=state.budget,
        ranked=[OPS[i] for i in order],possible=[OPS[i] for i in viable],counterexamples=refuted,
        symbol=None,next=None,action='none',evidence='caller_supplied_unverified')
    if not viable:
        response.update(status='contradiction',reason='no_comparison_fits')
    elif len(viable)==1:
        response.update(status='unique',reason='only_matching_comparison',symbol='compare.'+OPS[viable[0]])
    else:
        point = plan(p,viable,points,max(1,remaining))
        if point is None:
            response.update(status='ambiguous',reason='same_behavior_in_local_domain')
        elif remaining==0:
            response.update(status='ambiguous',reason='query_budget_exhausted')
        else:
            ticket = digest([state.case,state.tests,used+1,point])
            response.update(status='need_test',reason='trusted_reference_needed',
                next=dict(op='answer',ticket=ticket,step=used+1,x=point[0],y=point[1],value=None))
    return response


class Session:
    def __init__(self):
        self.state = None

    def accept(self,req):
        require(type(req) is dict,'request_object')
        if req.get('op')=='open':
            candidate = start(req)
        else:
            require(req.get('op')=='answer' and self.state is not None,'open_required')
            ask = analyze(self.state)['next']
            require(ask is not None,'case_closed')
            require(req.keys()==ask.keys() and type(req['value']) is bool and
                    all(type(req[k]) is type(v) and req[k]==v for k,v in ask.items() if k!='value'),
                    'wrong_test_or_answer')
            candidate = replace(self.state,tests=self.state.tests+((req['x'],req['y'],req['value']),))
        result = analyze(candidate)
        self.state = candidate
        return result


def process(stream,output,replay=False,expected=None):
    session = Session()
    receipt = sha256()
    records = invalid = 0
    while True:
        line = stream.readline(LIMIT+1)
        if not line:
            break
        records += 1
        req = None
        try:
            if len(line)>LIMIT:
                while line and not line.endswith(b'\n'):
                    line = stream.readline(LIMIT+1)
                raise Invalid('line_too_long')
            req = decode(line.decode('utf-8'))
            result = session.accept(req)
        except (Invalid,UnicodeError,RecursionError) as exc:
            invalid += 1
            req = None
            result = dict(status='invalid',reason=str(exc) if isinstance(exc,Invalid) else 'invalid_input',
                          consumed=False,action='none')
        receipt.update(canonical([req,result])+b'\n')
        if not replay:
            output.write(canonical(result)+b'\n')
            output.flush()
    if not records:
        invalid += 1
    matched = expected is None or expected==receipt.hexdigest()
    if replay:
        output.write(canonical(dict(status='verified' if matched and not invalid and expected else
            'complete' if matched and not invalid else 'failed',records=records,invalid=invalid,
            transcript_sha256=receipt.hexdigest(),expected_checked=expected is not None))+b'\n')
    return 0 if matched and not invalid else 1


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument('--demo',action='store_true',help='emit synthetic input requests, then exit')
    modes.add_argument('--replay',action='store_true',help='consume requests, report a transcript digest')
    cli.add_argument('--expect',help='require the given SHA256 when replaying')
    args = cli.parse_args()
    if args.expect is not None and not args.replay:
        cli.error('--expect requires --replay')
    if args.demo:
        sys.stdout.buffer.write((HERE/'demo.jsonl').read_bytes())
        return 0
    return process(sys.stdin.buffer,sys.stdout.buffer,args.replay,args.expect)


if __name__=='__main__':
    raise SystemExit(main())
