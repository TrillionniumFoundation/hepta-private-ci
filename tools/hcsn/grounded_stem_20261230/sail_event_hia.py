"""Read a temporary semantic controller, then replay its selected events with the HIA v9 VM."""
from pathlib import Path
from hashlib import sha256
import sys
import json

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compose_cell import compile_ops, SOURCE

PIN = '69fa80dc3ac591ea36e506695015b86e5785f49a9b0272337b7819784a87ae4b'
I = list(range(16))


def require(test, text):
    if not test:
        raise ValueError(text)


def payload():
    """Return 8 rows in event order, each with 16 nibbles in previous-state order."""
    raw = (HERE/'sail_event_weights.json').read_bytes()
    require(sha256(raw).hexdigest()==PIN,'semantic weight digest')
    return json.loads(raw)['weights']


def _rule(state,event):
    if state in (0,14,15):
        return 0
    if state==1:
        return 1
    kind,k = divmod(state-2,4)
    hit = event>=6
    if hit and k==0:
        return (0,14,15)[kind]
    return state-int(hit) if event%2 else 1


def verify(blind_path,proposal_path,expected,weights=None):
    """No references. Host-supplied target/slot flags are not re-inferred from language."""
    raw = Path(proposal_path).read_bytes()
    blind = Path(blind_path).read_bytes()
    require(sha256(raw).hexdigest()==expected,'proposal digest')
    data,trial = json.loads(blind),json.loads(raw)
    require(blind.endswith(b'\n') and sha256(blind[:-1]).hexdigest()==trial['input'],'input digest')
    if weights is None:
        weights = payload()
    require(type(weights) is list and all(type(r) is list for r in weights)
            and all(type(d) is int for r in weights for d in r) and weights==payload(),
            'physical readback')
    compose,log = compile_ops()
    for e,row in enumerate(weights):
        require(compose(I,row)==[_rule(s,e) for s in I], 'control semantics')
    rows = []
    macros = counter = actions = 0
    events = [0]*8
    kinds = dict(event=0,legacy=0,skip=0)
    pairs = set()
    for obs,plan in zip(data['routes'],trial['methods']['full'],strict=True):
        x,y,d = obs['start']
        out = ['']*len(obs['text'])
        last = -1
        for item in plan['notes']:
            j = item['line']
            require(type(j) is int and 0<=j<len(out) and j>=last and item['kind'] in kinds, 'order')
            kinds[item['kind']] += 1
            last = j
            for q,row in item['log']:
                require(type(q) is int and 2<=q<=13 and type(row) is list and row,'entry')
                macros += 1
                counter += int((q-2)%4>0)
                state = I
                for i,e in enumerate(row):
                    require(type(e) is int and 0<=e<=7, 'symbol')
                    edge = data['cells'][str(x)+','+str(y)]['edges'][d]
                    require((e&1)==int(bool(edge)), 'scene availability')
                    old = state[q]
                    pairs.add((old,e))
                    events[e] += 1
                    state = compose(state,weights[e])
                    v = state[q]
                    require(v==_rule(old,e) and v!=1, 'selected transition')
                    if v in (0,14,15):
                        require(i+1==len(row),'trailing event')
                        if v!=0:
                            out[j] += 'L' if v==14 else 'R'
                            d = (d+(-1 if v==14 else 1))%4
                    else:
                        require(edge is not None and i+1<len(row),'incomplete operation')
                        out[j] += 'F'
                        x,y = edge['next']
        require(out==plan['actions'], 'action disagreement')
        actions += sum(len(s) for s in out)
        rows.append([out,[x,y,d]])
    receipt = sha256(json.dumps(rows,separators=(',',':')).encode('ascii')).hexdigest()
    require(log['good']==8+sum(events) and log['denied']==0, 'unexpected VM count')
    SOURCE.check()
    return dict(input=trial['input'],prediction=expected,routes=len(rows),macros=macros,
                counter=counter,kinds=kinds,actions=actions,events=events,activeCells=len(pairs),
                replay=receipt,vm=log)


if __name__=='__main__':
    require(len(sys.argv)==4,'expected blind.json candidate.json sha256')
    print(json.dumps(verify(*sys.argv[1:]),sort_keys=True,separators=(',',':')))
