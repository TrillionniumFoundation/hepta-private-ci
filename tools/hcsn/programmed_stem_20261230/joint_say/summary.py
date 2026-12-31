"""Build aggregate measurements directly from the blind PCM rows and the locked answer sheet."""
from collections import Counter,defaultdict
from pathlib import Path
from hashlib import sha256
import sys,json,statistics
sys.path.insert(0,str(Path(__file__).resolve().parent))
from measure import TEST,DIGITS,ISOLATED,phrase,metrics
from projection import require

HERE=Path(__file__).resolve().parent
MODES=('vosk','full','wide')
VOICES=('manual','page','flow_sum','stock')


def emit(obj):
    return (json.dumps(obj,sort_keys=True,separators=(',',':'))+'\n').encode()


def sheet(signal):
    require(sha256(signal).hexdigest()=='c544dd8980f96180fe9cd525614c8436464ce4e2fcbc4a7886b7107ba28d348b')
    seq=json.loads(signal)
    require(len(seq)==538)
    return seq


def sync(data,seq):
    lines=data.splitlines()
    require(len(lines)==len(seq))
    out=[]
    for row,b in zip(seq,lines,strict=True):
        h,text=json.loads(b)
        require(row[3][-1]==h and type(text) is str)
        out.append(text)
    return out


def summarize(seq,hyps):
    counts=defaultdict(Counter)
    crossed=defaultdict(Counter)
    clean=defaultdict(list)
    errors=[]
    statuses={}
    for (task,arm,ref,meta,extra),hyp in zip(seq,hyps,strict=True):
        r,h=ref.split(),hyp.split()
        stats=metrics(ref,hyp)
        if task=='status':
            name='digit' if r[0]=='wait' else 'non_digit'
            if name=='non_digit':statuses[arm+'/'+ref]=hyp
        elif task=='clean':
            clean[arm].append((ref,hyp))
            name='clean'
            if arm=='manual' and not stats['exact']:errors.append([ref,hyp])
        else:name=task
        if task=='cancel':
            digits,stop=extra
            original=[DIGITS[int(k)] for k in digits]
            spoken=[w for w in h if w in DIGITS]
            stats.update(any_digit=int(bool(spoken)),contains_old_digit=int(bool(set(original)&set(spoken))),
                same_digits=int(spoken==original),void_token=int('void' in h))
            index=counts['cancel/manual']['n']%3
            crossed[str(index+1)].update(stats)
        counts[name+'/'+arm].update(stats)
    require(all([r for r,h in pairs]==phrase(TEST) for pairs in clean.values()))
    require(list(clean)==['manual','silence','reverse','page','flow_sum','stock','compact'])
    actual=clean['manual']
    paired={}
    for arm in ('page','compact','flow_sum','stock'):
        table=dict(both=0,manual_only=0,other_only=0,neither=0)
        for (r,a),(_,b) in zip(actual,clean[arm],strict=True):
            table[['neither','other_only','manual_only','both'][2*int(a==r)+int(b==r)]]+=1
        paired[arm]=table
    return dict(summary=counts,cancel_by_quarter=crossed,pairs=paired,
                clean_misses=errors,states=statuses)


def durations(seq):
    table=defaultdict(list)
    for task,arm,ref,meta,extra in seq:
        size,a,b,n,rms,digest=meta
        if task in ('isolated','clean','tight','slow','noise','no_air'):
            table[task+'/'+arm].append((size,b-a,n,rms))
    result={}
    for name,values in table.items():
        array=list(zip(*values))
        result[name]=dict(n=len(values),mean_ms=[round(statistics.mean(z)/16,3) for z in array[:3]],
                          mean_rms=round(statistics.mean(array[3]),3))
    return result


def package(folder,dest):
    raw=(folder/'signals.json').read_bytes()
    seq=sheet(raw)
    outputs={}
    data={}
    for mode in MODES:
        log=(folder/(mode+'.jsonl')).read_bytes()
        texts=sync(log,seq)
        outputs[mode]=texts
        data[mode]=summarize(seq,texts)
        data[mode]['log']=sha256(log).hexdigest()
    out={'SIGNALS.json':raw,'TEXTS.json':emit(outputs),'MEASURED.json':emit(data),
         'TIME.json':emit(durations(seq)),'TRANSPORT.json':(folder/'protocol.json').read_bytes()}
    dest.mkdir()
    for k,v in out.items():(dest/k).write_bytes(v)


if __name__=='__main__':package(*map(Path,sys.argv[1:]))
