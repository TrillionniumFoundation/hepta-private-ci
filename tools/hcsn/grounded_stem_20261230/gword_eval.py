"""No words or metadata from Speech Commands are opened here."""
from pathlib import Path
from hashlib import sha256
import sys,json
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from gword_input import corpus,training_pcm,down
from openmic_filter import Gate
from meta_source import SourceSet,need
HERE=Path(__file__).resolve().parent
def sha(b):
    return sha256(b).hexdigest()
def run(vm,mini,audio,out):
    need(sha(mini.read_bytes())=='b77dc8abe5ddea0be6faf149291d4e701162fed78c7da05521e9ca7174f79265','source')
    proof=json.loads((HERE/'openmic_seal.json').read_bytes())
    source=SourceSet(vm)
    source.bind()
    import vowel_cell
    x=list(training_pcm(audio))
    order=sorted(range(len(x)),key=lambda i:sha(x[i]))
    need(len(set(map(sha,x)))==len(order)==600,'train order')
    held,cal=order[::5],order[1::5]
    support=[i for i in order if i not in held and i not in cal]
    gate=Gate([x[i] for i in support],[x[i] for i in cal])
    bank=sha(gate.bank.astype('<f8').tobytes())
    need(bank==proof['bank'][0] and list(gate.cut)==proof['cut'][0],'frozen')
    pairs=[]
    for b,w,fields in corpus(mini):
        need(not fields,'blind')
        pairs.append((sha(b),sha(w),b,w))
    need(len(pairs)==1755,'all')
    rows=[]
    vm_log=dict(calls=0,ticks=0,program=proof['vm']['program'])
    trace=sha256()
    previous={}
    for h,j,b,w in sorted(pairs,key=lambda p:p[:2]):
        z=down(b)
        q,keep,r=gate.vote(w)
        valid=(z.ndim==1 and 240<=len(z)<=64000 and np.isfinite(z).all() and np.max(abs(z-z.mean()))>=1e-8)
        pred=int(vowel_cell.classify_edited(z)[0]['edited']) if valid else -1
        need(r['program_sha256']==vm_log['program'] and -1<=pred<=9,'binding')
        vm_log['calls']+=1
        vm_log['ticks']+=r['steps']
        trace.update(bytes.fromhex(r['input_sha256']))
        row=[h,j,pred,list(map(int,q)),list(map(bool,keep))]
        need(previous.setdefault(h,row)==row,'same PCM')
        rows.append(row)
    vm_log.update(loaded=len(source.check()),inputs=trace.hexdigest())
    data=(json.dumps(dict(rows=rows),separators=(',',':'))+'\n').encode()
    with out.open('xb') as f:f.write(data)
    return dict(sha256=sha(data),bank=bank,cut=gate.cut,vm=vm_log)
if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True))
