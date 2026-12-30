"""One frozen run on disjoint synthesis styles. Independent ASR as observer only."""
import os,sys,random,resource,time,json
from pathlib import Path
from hashlib import sha256
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import numpy as np
import av_digits_guard as rule
import av_digits_vosk as cn
import av_cmn_source as generator
import av_cmn_observe as ctl
import av_cmn_plans as plans

# Same five prior synthetic counterexamples and twenty unused outsider syllables.
KNOWN='天猫书山水'
NOVEL='火云春风河雨竹花鱼木犬桥光鸟草车雪手灯牛'
# Near syllables or tones, separate from demonstrably identical signals.
NEAR='令意儿散思吴流骑把救'
TWIN={0:'灵',1:'衣',4:'寺',5:'舞',7:'妻',8:'巴',9:'酒'}
NAMES='open digits digits80 band tone shape strict joint fused'.split()

def sha(f):return sha256(f.read_bytes()).hexdigest()
def load(f):return json.loads(f.read_bytes())
def stats(records):
    mat=np.zeros((11,11),dtype=int)
    for ref,val in records:mat[ref,val]+=1
    correct=int(np.trace(mat[:10,:10]))
    return dict(correct=correct,wrong=int(mat[:,:10].sum()-correct),
        abstain=int(mat[:,10].sum()),matrix=mat.tolist())
def analyze(v,h,pcm):
    start=time.perf_counter()
    base,meter,shape,strict=rule.guard(h,pcm)
    first=time.perf_counter()
    free,_,_=v.read(pcm,'open')
    second=time.perf_counter()
    digit,p,_=v.read(pcm,'digits')
    strong=digit if p>=.80 else 10
    # Additional diagnostics only. No score is fed back to the generator.
    codes=(free,digit,strong,base,meter,shape,strict,
      strong if strong==base else 10,strong if strong==strict else 10)
    return codes,(first-start,second-first,time.perf_counter()-second)

def run(root,elf,where):
    tic=time.perf_counter();cpu=time.process_time()
    lock=ROOT/'av_digits_lock.json'
    doc=load(lock)
    if not all(sha(ROOT/n)==p for n,p in doc['pins'].items()):raise ValueError('source')
    if sha(elf)!=doc['elf'] or sha(root/'hia_q38.py')!=doc['hia']:raise ValueError('engine')
    h=ctl.hia(root,elf)
    s=ctl.external.Synth()
    audit=plans.verified(s)
    if audit['version']!=doc['espeak']:raise ValueError('speech provider changed')
    # Lock determines random styles and order. Do not search for a passing seed.
    old_styles,old_external=doc['used_styles'],doc['used_external']
    r=random.Random(int(sha(lock),16))
    styles=[];pairs=[]
    while len(styles)<6:
        style=[r.randint(115,175),r.randint(940,1090)/1000,r.randint(840,1150)/1000]
        if style not in old_styles+styles:styles.append(style)
    while len(pairs)<6:
        pair=[r.randint(35,65),r.randint(140,187)]
        if pair not in old_external+pairs:pairs.append(pair)
    # A semantic collision cannot be removed by an acoustic threshold.
    single={k:plans.plans(s,plans.VALID,words)for k,words in
       [('known',KNOWN),('novel',NOVEL),('near',NEAR),('twins',''.join(TWIN.values()))]}
    for key in ('known','novel','near'):
        if not set(single[key]).isdisjoint(plans.EXPECTED):raise ValueError('overlap '+key)
    twins={i:p==plans.EXPECTED[i]for i,p in zip(TWIN,single['twins'])}
    if not any(twins.values()):raise ValueError('no valid control')
    source=generator.source(styles);prior=ctl.parent(styles)
    v=cn.Vosk(where);ready=time.perf_counter()
    data={};calls={};costs={};collisions={}
    workloads=[]
    for mode,keys,k in [('parent',cn.DIGITS,6),('edited',cn.DIGITS,6),('external_old',cn.DIGITS,6),
                        ('external_verified',cn.DIGITS,6),('known',KNOWN,6),('novel',NOVEL,4),
                        ('near',NEAR,4),('silence','-',6),('white','-',6),('pure','-',6)]:
        for i in range(k):
            for d,ch in enumerate(keys):
                workloads.append((mode,i,d,ch))
    r.shuffle(workloads)
    pair_results={}
    try:
        for mode,i,d,ch in workloads:
            sound_only=mode not in ('parent','edited','external_old','external_verified')
            target=10 if sound_only else d
            t0=time.perf_counter();before=h.calls
            if mode in ('parent','edited'):
                pcm=generator.samples(source,h,d,i,False,mode=='edited')
                if mode=='parent':
                    if not np.array_equal(ctl.old.samples(prior,h,d,i),pcm):raise ArithmeticError('rollback')
            elif mode=='silence':pcm=np.zeros(6400,'<i2')
            elif mode=='white':
                pcm=np.clip(np.random.default_rng(390+i).normal(0,3200,6400),-32000,32000).astype('<i2')
            elif mode=='pure':
                pcm=np.rint(9600*np.sin(2*np.pi*(101+i*17)*np.arange(6400)/16000)).astype('<i2')
            else:
                dialect='cmn' if mode=='external_old' else plans.VALID
                pcm=ctl.transfer(s.speak(ch,dialect,*pairs[i]),s.rate)
            mark=h.calls
            gen=time.perf_counter()-t0
            results,delta=analyze(v,h,pcm)
            costs.setdefault(mode,np.zeros(4))[:]+=(gen,*delta)
            calls.setdefault(mode,np.zeros(2,dtype=int))[:]+=(mark-before,h.calls-mark)
            data.setdefault(mode,[]).append((target,results))
            if mode=='external_verified' and twins.get(d,False):
                # Same exact observation, relabelled as a homophone. No recomputation
                # or extra sample credit. This is an impossibility witness only.
                collisions[(i,d)]=results
            if mode in ('parent','edited'):pair_results.setdefault((i,d),{})[mode]=results
    finally:v.close()
    output={}
    for mode,rows in data.items():
        output[mode]=dict(n=len(rows),readers={key:stats([(d,out[j])for d,out in rows])for j,key in enumerate(NAMES)},
             q38=calls[mode].tolist(),seconds=costs[mode].tolist())
    paired={};tied={}
    for j,key in enumerate(NAMES):
        counts=np.zeros((3,3),int)
        for (i,d),both in pair_results.items():
            def quality(mode):
                x=both[mode][j]
                return 0 if x==d else 2 if x==10 else 1
            counts[quality('parent'),quality('edited')]+=1
        paired[key]=counts.tolist()
        truths=sum(d==out[j]for (_,d),out in collisions.items())
        false=sum(out[j]!=10 for out in collisions.values())
        if truths>false:raise ArithmeticError('collision lemma')
        tied[key]=dict(n=len(collisions),correct_if_numeral=truths,false_if_homophone=false)
    verified=output['external_verified']['readers']
    controls={k:verified[k]['correct']>=42 for k in ('open','digits','digits80','shape','joint','strict')}
    def triple(arm,reader):
        a=output[arm]['readers'][reader]
        return tuple(a[k]for k in ('correct','wrong','abstain'))
    # Separate goals for arithmetic-only morphology and hybrid observation.
    def checks(key):
        c,w,abstain=triple('edited',key)
        return [triple('external_verified',key)[0]>=42,c>=42,w<=3,
            triple('known',key)[1]<=3,triple('novel',key)[1]<=8,
            sum(triple(n,key)[1]for n in ('silence','white','pure'))==0]
    return dict(lock=sha(lock),controls=controls,goals={k:checks(k)for k in ('shape','strict','joint','fused')},
        exact_rollback=len(pair_results),plans=single,equal_phoneme_plans=twins,arms=output,paired=paired,
        collisions=tied,total_seconds=time.perf_counter()-tic,total_process_cpu_s=time.process_time()-cpu,
        maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,setup_seconds=ready-tic,
        calls=h.calls,styles=styles,controls_styles=pairs,observer_vocab=v.vocab)
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
