"""Read only the sealed action proposal and blind scene. Never receive a labelled split."""
from hashlib import sha256
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compose_cell import compile_ops, prefix, SOURCE

WEIGHT_SHA = '1a43ff991b996af6e7368ca5f9224b619d15e9c42d874e988adc62b4970d9c68'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load_weights():
    raw = (HERE/'sail_weights.json').read_bytes()
    require(sha256(raw).hexdigest()==WEIGHT_SHA, 'weight pin')
    return json.loads(raw)['weights']


def trace(cells, start, grouped, weights, compose):
    """Return generated actions, final pose, and symbol count. No answers are arguments."""
    require(type(grouped) is list and grouped, 'route')
    for code in grouped:
        require(type(code) is list and code and code[-1]==7 and 7 not in code[:-1], 'boundary')
    word = [t for seq in grouped for t in seq]
    x,y,d = start
    require(type(d) is int and 0<=d<4, 'heading')
    # Leading boundary acts as identity on the initial unmodified orientation.
    # It forces even a single-token route to exercise the VM.
    states = [row[d] for row in prefix(weights, [7]+word, compose)]
    require(states[0]==d, 'prefix identity')
    lines = []
    seq = ''
    for i,t in enumerate(word):
        count = 1+(states[i]>>2)
        require(states[i]%4==d, 'prior heading')
        if t==7:
            lines.append(seq)
            seq = ''
        elif t<3 or t==6:
            motion = 'LL' if t==6 else 'FLR'[t]*count
            seq += motion
            for ch in motion:
                if ch=='F':
                    e = cells[str(x)+','+str(y)]['edges'][d]
                    require(e is not None, 'blocked action')
                    x,y = e['next']
                else:
                    d = (d+(-1 if ch=='L' else 1))%4
        wanted = 4*(t-2) if 3<=t<=5 else 0
        require(states[i+1]==d+wanted, 'decoded pose or count')
    require(len(lines)==len(grouped) and seq=='', 'line count')
    return lines,[x,y,d],len(word)


def verify(blind_path, pred_path, expected, weights=None):
    """Optional weights are the 8 by 16 nibbles read back by a physical runner."""
    blind = Path(blind_path).read_bytes()
    raw = Path(pred_path).read_bytes()
    require(sha256(raw).hexdigest()==expected, 'sealed prediction')
    data, pred = json.loads(blind), json.loads(raw)
    require(blind.endswith(b'\n') and sha256(blind[:-1]).hexdigest()==pred['input'], 'blind pin')
    fixed = load_weights()
    if weights is None:
        weights = fixed
    require(weights==fixed, 'transition payload')
    compose,log = compile_ops()
    rows = []
    tokens = length = sentences = 0
    for source,result in zip(data['routes'],pred['methods']['legal'],strict=True):
        actions,pose,n = trace(data['cells'],source['start'],result['commands'],weights,compose)
        require(actions==result['actions'] and len(actions)==len(source['text']), 'direct disagreement')
        rows.append([actions,pose])
        tokens += n
        sentences += len(actions)
        length += sum(len(s) for s in actions)
    digest = sha256(json.dumps(rows,separators=(',',':')).encode('ascii')).hexdigest()
    SOURCE.check()
    return dict(input=pred['input'], prediction=expected, weights=WEIGHT_SHA,
                replay=digest, routes=len(rows), symbols=tokens, lines=sentences,
                actions=length, hia=log)


if __name__=='__main__':
    require(len(sys.argv)==4, 'expected blind.json pred.json sha256')
    print(json.dumps(verify(*sys.argv[1:]),sort_keys=True,separators=(',',':')))
