"""Independent standard-library audit. No candidate imports and no model execution.

Usage: python check_semantics.py lexicon.py prepared semantic 0.1B [0.5B 1B]
Only aggregate diagnostics are emitted. NPY support is restricted to the frozen outputs.
"""
import ast
import hashlib
import json
import math
import re
import struct
import sys
from array import array
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

N, T = 5500, 61
SOURCE = 'cf632776bbc860cd47a7c5a59ca8b56a170b1fb38891e2d4ac262cfb8c37d91d'


def digest(b):
    return hashlib.sha256(b).hexdigest()


def require(ok, tag):
    if not ok:
        raise ValueError(tag)


def member(z, key, shape, kind, fortran=False):
    data = z.read(key+'.npy')
    require(data.startswith(b'\x93NUMPY\x01\x00'), 'unexpected NPY format')
    end = 10 + int.from_bytes(data[8:10], 'little')
    d = ast.literal_eval(data[10:end].decode('ascii'))
    require(d['shape']==shape and d['fortran_order']==fortran and d['descr']==kind, key)
    raw = data[end:]
    if kind.startswith('<U'):
        size = 4*int(kind[2:])
        require(len(raw)==size*math.prod(shape),'vocabulary bytes')
        return [raw[i:i+size].decode('utf-32-le').rstrip('\x00') for i in range(0,len(raw),size)]
    a = array({'|i1':'b','<f4':'f','<i8':'q'}[kind])
    a.frombytes(raw)
    require(len(a)==math.prod(shape),key)
    return a


def tokens(s):
    return tuple(t for t in re.split('[^a-z0-9]+',s.casefold()) if t)


def load_lexicon(file):
    code = file.read_bytes()
    require(digest(code)==SOURCE, 'lexicon source')
    assignments = {s.targets[0].id:ast.literal_eval(s.value) for s in ast.parse(code).body
                   if isinstance(s,ast.Assign) and isinstance(s.value,(ast.List, ast.Tuple))}
    table = defaultdict(list)
    keys = []
    for c,group in enumerate(('BANK','FOOD','AUTO','TRAVEL')):
        for phrase in assignments['SEED'][c].split('|'):
            table[tokens(phrase)].append((0,c,2))
        for i,(key,strong,weak,negative) in enumerate(assignments[group]):
            step = 4*i+c+1
            keys.append((step,key,c+1))
            for words,weight in [(strong,2),(weak,1),(negative,-6)]:
                for phrase in words.split('|'):
                    if phrase:
                        table[tokens(phrase)].append((step,c,weight))
    require(len(set(k for _,k,_ in keys))==60,'intent order')
    return table, sorted(keys)


def decide(vals, floor, gap):
    best, second = sorted(vals,reverse=True)[:2]
    return vals.index(best)+1 if best>=floor and best-second>=gap else 0


def verify_coefficients(table, out):
    names = sorted(' '.join(t) for t in table)
    fields = len(names)*4
    expected = array('f',[0.])*(T*fields)
    for i,name in enumerate(names):
        for stage,c,w in table[tuple(name.split())]:
            expected[fields*stage+i*4+c] += w/2
    with ZipFile(out/'lexicon.npz') as z:
        require(names==member(z,'vocab',(len(names),),'<U21'), 'vocabulary')
        saved = member(z,'edits',(T,len(names),4),'<f4')
    require(saved==expected, 'per-step weights')
    total = array('f', [sum(expected[j::fields]) for j in range(fields)])
    meta = json.loads((out/'table.json').read_bytes())
    require(meta['coefficient_history']==digest(expected.tobytes()), 'write digest')
    require(digest(total.tobytes())==meta['final'], 'final digest')
    require(digest(expected[:fields].tobytes())==meta['seed']==meta['rollback'], 'base digest')
    require(sum(x!=0 for x in total)==meta['nonzero'],'final nonzeros')
    return meta


def rebuild(requests, table):
    # Integer half-units. Enumerate all spans by start, storing a set per third.
    longest = max(map(len,table))
    hard = bytearray(N*T)
    soft = bytearray(N*T)
    raw_index = array('I',[0])*(N*T)
    states = {}
    for row,text in enumerate(requests):
        words = tokens(text)
        n = len(words)
        groups = [set(),set(),set()]
        for start in range(n):
            section = int(3*start/n)
            for stop in range(start+1,min(start+longest,n)+1):
                phrase = words[start:stop]
                if phrase in table:
                    groups[section].add(phrase)
        updates = defaultdict(list)
        for b,group in enumerate(groups):
            for item in group:
                for step,c,units in table[item]:
                    updates[step].append((4*b+c,units))
        evidence = [0]*16
        total = [0]*4
        for step in range(T):
            if step in updates or not step:
                for index,change in updates[step]:
                    evidence[index] += change
                    total[index%4] += change
                vector = tuple(max(-2,min(2,v)) for v in evidence)
                code = states.setdefault(vector,len(states))
                a,b = decide(total,2,1),decide(total,1,1)
            j = step*N+row
            raw_index[j],hard[j],soft[j] = code,a,b
    patterns = sorted(states)
    rank = [0]*len(patterns)
    for order,pat in enumerate(patterns):
        rank[states[pat]] = order
    positions = array('q',(rank[j] for j in raw_index))
    return patterns, positions, hard, soft


def signal_sha(patterns):
    data = array('f')
    for pat in patterns:
        for i in range(0,16,4):
            v = [n/2 for n in pat[i:i+4]]
            inputs = v+[float(b!=0) for b in v]+[0.]*4+[1.]*4
            data.extend(inputs + [math.sqrt(1-x*x) for x in inputs])
    return digest(data.tobytes())


def reduced(pattern):
    # Independent floating-point oracle for the fixed two-timescale control.
    def state(index, direction, dt):
        a = b = .5
        for u in pattern[index::4]:
            y = .825-.2*direction*u
            z = math.exp(-y)
            f = (.625+.5*y)*z*z
            c = (469/2474*(2-3*z+z**3) + 2944/11133*(3-4*z+z**4)
                 +640/3711*(y*z**4+z-1))
            p = (1+3*y)*z**3
            delta = dt if u else .05+.95/(1+math.exp(4)*(1-dt)/(dt-.05))
            r = .5+f
            a0 = .5/r
            b0 = (3*c+9*p+4*f*a0)/16
            db,da = math.exp(-.75*delta),math.exp(-r*delta)
            g = .1875*f*(db-da)/(r-.75)
            b,a = b0+(b-b0)*db+g*(a-a0),a0+(a-a0)*da
        return b
    return [sum(m*(state(i,1,dt)-state(i,-1,dt))*3/.7285917876150405
                for m,dt in ((.36,.91),(.64,.135))) for i in range(4)]


def metrics(pred, gold, group):
    matrix = [[0]*5 for _ in range(5)]
    correct = Counter()
    totals = Counter(group)
    for action,y,k in zip(pred,gold,group,strict=True):
        require(action in range(5),'action outside menu')
        matrix[y][action]+=1
        correct[k]+=int(action==y)
    return dict(confusion=matrix,
                macro_recall=sum(row[i]/sum(row) for i,row in enumerate(matrix))/5,
                supported=correct['known']/totals['known'],
                other_rejection=correct['other']/totals['other'],
                oos_rejection=correct['oos']/totals['oos'])


def history(pred, gold, introduced):
    # Count per example, then summarize. Exclude the last installed cohort from exposure.
    counts = [[0]*6 for _ in range(T)]
    for row,step in enumerate(introduced):
        if step==0:
            continue
        target = gold[row]
        initial = pred[step*N+row]==target
        intact = initial
        previous = initial
        for k in range(step+1,T):
            ok = pred[k*N+row]==target
            intact = intact and ok
            c = counts[k]
            c[0]+=initial
            c[1]+=initial and ok
            c[2]+=intact
            c[3]+=previous
            c[4]+=previous and ok
            c[5]+=ok
            previous=ok
    n,k,intact,_,_,_=counts[-1]
    return dict(exposed_initially_correct=n,retained=k,uninterrupted=intact,
                retention=k/n if n else None,
                counts_sha256=digest(json.dumps(counts,separators=(',',':')).encode()))


def main(lex, folder, out, sizes):
    require(sys.byteorder=='little','use a little-endian host')
    manifest=json.loads((folder/'manifest.json').read_bytes())
    def read(name):
        data=(folder/(name+'.json')).read_bytes()
        require(digest(data)==manifest['outputs_sha256'][name+'.json'],'input digest')
        return json.loads(data)
    table,keys=load_lexicon(lex)
    meta=verify_coefficients(table,out)
    texts=read('requests')
    require(len(texts)==N,'wrong corpus')
    patterns,pos,hard,soft=rebuild(texts,table)
    require(len(patterns)==meta['patterns'] and len(set(pos[-N:]))==meta['final_patterns'],'vocabulary patterns')
    reduced_scores=[reduced(p) for p in patterns]
    compact=[decide(row,.143,.032) for row in reduced_scores]
    expected={'sum':hard,'sum_weak':soft,'reject':bytearray(T*N),
              'compact':bytearray(compact[i] for i in pos)}
    with ZipFile(out/'controls.npz') as z:
        for k,v in expected.items():
            require(member(z,k,(T,N),'|i1').tobytes()==v,'control '+k)
    # Gold and original labels enter only after generating all reference values.
    gold,group,intents=read('gold'),read('source'),read('intents')
    stages={k:t for t,k,_ in keys}
    domain={k:c for _,k,c in keys}
    born=[stages.get(x,0) for x in intents]
    require([domain.get(k,0) for k in intents]==gold and all(born.count(t)==30 for t in range(1,T)), 'mapping')
    result=dict(freeze='6db4b2ff4202a78b87b4d40409c0e9dd2633bce3',script_sha256=digest(Path(__file__).read_bytes()),
                lexicon_sha256=SOURCE, scope='Independent Python reference. No dense forward. Labels excluded until after feature reconstruction.',
                patterns=len(patterns), unique_inputs_f32_sha256=signal_sha(patterns), indices_i64_sha256=digest(pos.tobytes()),
                queries=N*T, terms=len(table),controls={}, models={})
    for k,v in expected.items():
        result['controls'][k]=dict(metrics(v[-N:],gold,group),**history(v,gold,born))
    for size in sizes:
        info=json.loads((out/(size+'.json')).read_bytes())
        with ZipFile(out/(size+'.npz')) as z:
            width = {'0.1B':1024,'0.5B':2048,'1B':2560}[size]
            # Frozen projection was saved with interleaved output channels.
            w = member(z,'readout',(4,width),'<f4',True)
            c = array('f',[w[j*4+i] for i in range(4) for j in range(width)])
            require(digest(c.tobytes())==info['readout'],'readout digest')
            expected_row = [(8*math.sqrt(2)/width)*(
                .36*math.cos(math.pi*(j+.5)*(i+32)/width)+
                .64*math.cos(math.pi*(j+.5)*(i+36)/width))
                for i in range(4) for j in range(width)]
            readout_error=max(abs(x-y) for x,y in zip(c,expected_row,strict=True))
            require(readout_error < 1e-8,'readout error')
            score=member(z,'scores',(len(patterns),4),'<f4')
            pred=member(z,'predictions',(T,N),'|i1')
            require(member(z,'indices',(T,N),'<i8')==pos,'all-step index mismatch')
            require(digest(score.tobytes())==info['score_hash'],'saved score hash')
            choices=[decide(score[i:i+4],.143,.032) for i in range(0,len(score),4)]
            require(pred.tobytes()==bytes(choices[i] for i in pos),'all-step score decisions')
            require(set(member(z,'reset',(T,N),'<i8'))=={decide(info['reset_score'][0],.143,.032)},'reset decision')
            require(all(math.isfinite(a) for a in score),'nonfinite score')
            delta=sum(a!=b for a,b in zip(pred,expected['compact'],strict=True))
            summary=metrics(pred[-N:],gold,group)
            result['models'][size]=dict(summary, **history(pred,gold,born),
                all_prefix_compact_differences=delta, readout_error=readout_error, all_prefix_score_disagreements=0,
                all_prefix_index_disagreements=0, npz_sha256=digest((out/(size+'.npz')).read_bytes()))
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__':
    main(*map(Path,sys.argv[1:4]),sys.argv[4:])
