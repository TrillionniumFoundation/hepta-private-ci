"""Map legality via a separate HIA v9 program. Only private inputs, no outcome labels."""
from hashlib import sha256
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from meta_physical import VM, SOURCE

GRAPH = '5620789f263940aa1d3626af5f6b990473a50d2689ab685821034a078f079dd5'
SINK = 512
DXY = ((0,-1),(1,0),(0,1),(-1,0))
CONTROL = '6b0e30e18a50154b7abb6730738f191b566754487c236ba695fdd3d7e3789b9d'


def require(test, msg):
    if not test:
        raise ValueError(msg)


def digest(obj):
    return sha256(json.dumps(obj,separators=(',',':')).encode('ascii')).hexdigest()


def _key(p):
    return str(p[0])+','+str(p[1])


def _decode(cells):
    keys = list(cells)
    loc = {keys[0]:(0,0)}
    queue = [keys[0]]
    for k in queue:
        x,y = loc[k]
        row = cells[k]['edges']
        require(len(row)==4 and any(row), 'empty or malformed node')
        for i,e in enumerate(row):
            if not e:
                continue
            k2 = _key(e['next'])
            back = cells[k2]['edges'][(i+2)%4]
            require(back and _key(back['next'])==k, 'asymmetric edge')
            dx,dy = DXY[i]
            if k2 not in loc:
                loc[k2] = x+dx,y+dy
                queue.append(k2)
            require(loc[k2]==(x+dx,y+dy), 'inconsistent embedding')
    require(len(loc)==len(keys)==len(set(loc.values())), 'missing or aliased node')
    xs,ys = zip(*loc.values())
    w,h = max(xs)-min(xs)+1,max(ys)-min(ys)+1
    require(w*h<=128, 'map capacity')
    order = {k:(x-min(xs))+w*(y-min(ys)) for k,(x,y) in loc.items()}
    digits = [0]*128
    for k,i in order.items():
        digits[i] = sum(1<<d for d,e in enumerate(cells[k]['edges']) if e)
    return w,h,order,[digits[i:i+16] for i in range(0,128,16)]


def payload(blind_path):
    """Private map mask digits, in 8 by 16 layout, for temporary local readback."""
    return _decode(json.loads(Path(blind_path).read_bytes())['cells'])[-1]


def compile_map():
    raw = (HERE/'sail_map_v9.json').read_bytes()
    require(sha256(raw).hexdigest()==GRAPH, 'graph pin')
    program = VM.verify_program(raw)
    require(program.canonical_bytes==raw, 'noncanonical program')
    SOURCE.check()
    log = dict(program=program.sha256, source=GRAPH, bytes=len(raw), good=0, denied=0,
               bounds=0, host=0, steps=0, peak_steps=0)

    def step(s,t,w,h,words):
        if (type(words) not in (tuple,list) or len(words)!=16 or
                not all(type(x) is int and -(1<<63)<=x<1<<63 for x in (s,t,w,h,*words))):
            log['host'] += 1
            log['denied'] += 1
            raise ValueError('host arithmetic')
        try:
            r = VM.execute_program(program,'step',[s,t,w,h,*words],max_steps=512)
        except Exception as e:
            if getattr(e,'code',None)!='bounds':
                raise
            log['bounds'] += 1
            log['denied'] += 1
            raise ValueError('map bounds') from e
        require(r['status']=='returned' and r['word_bits']==64
                and r['program_sha256']==program.sha256 and len(r['values'])==1
                and type(r['values'][0]) is int and 0<=r['values'][0]<=SINK, 'VM receipt')
        log['good'] += 1
        log['steps'] += r['steps']
        log['peak_steps'] = max(log['peak_steps'],r['steps'])
        return r['values'][0]

    return step,log


def _try(step,*args):
    try:
        return step(*args)
    except ValueError as e:
        require(str(e)=='map bounds','unexpected denial')
        return None


def selftest():
    step,log = compile_map()
    head = [(1,0,2,1,130),(7,0,2,1,130),(0,0,2,1,130),(1,2,2,1,130),(0,1,2,1,130)]
    head.extend((SINK,t,2,1,130) for t in range(3))
    head.extend([(0,2,1,1,(1<<32)-1),(1,0,1,1,2),(0,0,2,1,1),(2,0,2,1,4),
                 (3,0,2,1,8),(1,0,2,1,2),(5,0,2,2,0x820),(11,0,2,2,0x820),
                 (0,2,1,1,0),(SINK,0,15,9,1),(8,1,2,1,130)])
    def rows():
        for t in head:
            yield [*t]+[0]*15
        for j in range(20):
            for v in (-(1<<63),(1<<63)-1,0 if j in (2,3) else -1,
                      ([513,3,129,129]+[1<<32]*16)[j]):
                row = list(head[0])+[0]*15
                row[j] = v
                yield row
        for w,h in ((1,128),(16,8),(128,1)):
            for s in range(512):
                yield [s,0,w,h]+[(1<<32)-1]*16
    answers = []
    for s,t,w,h,*words in rows():
        v = _try(step,s,t,w,h,words)
        answers.append(None if v is None else [v])
    require(len(answers)==1635 and digest(answers)==CONTROL and
            (log['good'],log['bounds'])==(981,654),'cross-runtime controls')
    for bad in ([1]*15,[1]*17,[0]*15+[True],[0]*15+[1<<63]):
        try:
            step(0,0,1,1,bad)
        except ValueError as e:
            require(str(e)=='host arithmetic','wrong host error')
            continue
        raise RuntimeError('bad field accepted')
    SOURCE.check()
    return dict(digest=CONTROL,shared=len(answers),log=log)


def verify(blind_path, pred_path, expected, weights=None):
    """Optional weights must be the exact 8 by 16 nibble array returned by the model."""
    blind = Path(blind_path).read_bytes()
    proposal = Path(pred_path).read_bytes()
    require(sha256(proposal).hexdigest()==expected, 'prediction digest')
    data,pred = json.loads(blind),json.loads(proposal)
    require(blind.endswith(b'\n') and sha256(blind[:-1]).hexdigest()==pred['input'], 'wrong split')
    cells = data['cells']
    w,h,index,reference = _decode(cells)
    if weights is None:
        weights = reference
    require(type(weights) is list and all(type(row) is list for row in weights)
            and all(type(d) is int for row in weights for d in row) and weights==reference,
            'nonmatching payload')
    digits = [v for row in weights for v in row]
    words = [sum(digits[i+j]<<(4*j) for j in range(8)) for i in range(0,128,8)]
    step,log = compile_map()
    def tick(state,t):
        return step(state,t,w,h,words)
    rows = []
    for k in cells:
        for d,e in enumerate(cells[k]['edges']):
            q = 4*index[k]
            wanted = [4*index[_key(e['next'])]+d if e else SINK,q+(d-1)%4,q+(d+1)%4]
            got = [tick(q+d,t) for t in range(3)]
            require(got==wanted, 'map divergence')
            rows.append(got)
    rows.append([tick(SINK,t) for t in range(3)])
    require(rows[-1]==[SINK]*3,'escaping sink')
    holes = 0
    for i in range(128):
        if i not in index.values():
            for t in range(3):
                for d in range(4):
                    require(_try(step,4*i+d,t,w,h,words) is None,'accepted phantom')
                    holes += 1
    require(log['bounds']==holes, 'unexplained denial')
    replay = {}
    for scheme in ('ground','legal'):
        ends = []
        count = 0
        for obs,r in zip(data['routes'],pred['methods'][scheme],strict=True):
            p = obs['start']
            state = 4*index[_key(p)]+p[2]
            for c in ''.join(r['actions']):
                state = tick(state,'FLR'.index(c))
                count += 1
            ends.append(state)
        replay[scheme] = dict(steps=count, blocked=ends.count(SINK), states=digest(ends))
    require(replay['legal']['blocked']==0,'illegal projected route')
    SOURCE.check()
    return dict(input=pred['input'],prediction=expected,dimensions=[w,h],
                transitionCount=len(rows)*3, transitionDigest=digest(rows),
                holeControls=holes, replay=replay, log=log)


if __name__=='__main__':
    require(len(sys.argv) in (1,4),'expected no input or blind.json pred.json seal')
    result = selftest() if len(sys.argv)==1 else verify(*sys.argv[1:])
    print(json.dumps(result,sort_keys=True,separators=(',',':')))
