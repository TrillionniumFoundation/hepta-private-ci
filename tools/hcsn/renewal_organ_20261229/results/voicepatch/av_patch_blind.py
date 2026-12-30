"""Locked synthetic order/voice trials. Decode only waveform and grammar,
then evaluate once against the private-in-process permutation. No feedback path."""
import sys,time,json,os,resource
from pathlib import Path
from hashlib import sha256
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from av_patch_common import native,organ,opaque,hear,ref,digest,observers,code
import av_voice_video as video
import av_media_emit as motion
import av_media_read as media
import numpy as np

def sha(p):return sha256(p.read_bytes()).hexdigest()
def validate(pin):
    path=HERE/'av_patch_lock.json'
    ref.need(sha(path)==pin)
    gate=json.loads(path.read_text())
    ref.need(all(sha(HERE/n)==want for n,want in gate['files'].items()))
    ref.need(gate['model']==opaque.pins() and gate['chosen']!='old')
    return gate

def test_plan(seed):
    def sample(k,lo,hi):
        d=sha256((seed+'/'+k).encode()).digest()
        return round(lo+(hi-lo)*int.from_bytes(d[:4],'big')/(2**32),5)
    styles=[organ.base.STYLES[0],
        (sample('pitch1',132,145),sample('scale1',.978,1.014),sample('speed1',1.13,1.19)),
        (sample('pitch2',108,117),sample('scale2',1.018,1.048),sample('speed2',.81,.88))]
    gaps={1:round(sample('gap1',.128,.175)*16000),2:round(sample('gap2',.26,.32)*16000)}
    return styles,gaps
def measure(rows):
    # Each row has target, old decoder result and new decoder result.
    x=np.asarray(rows)
    goal=x[:,0];a=x[:,1];b=x[:,2]
    ok=lambda z:np.all(z==goal,axis=1)
    def summary(z):
        dif=z!=goal
        return dict(both=int(ok(z).sum()),number=int((~dif[:,0]).sum()),item=int((~dif[:,1]).sum()),
            no_answer=int(np.any(z==10,axis=1).sum()),two_as_zero=int(((goal[:,0]==2)&(z[:,0]==0)).sum()),
            wrong_num=np.bincount(z[dif[:,0],0],minlength=11).tolist())
    return dict(n=len(rows),old=summary(a),edited=summary(b),
            wins=int((~ok(a)&ok(b)).sum()),losses=int((ok(a)&~ok(b)).sum()),
            number_losses=int(((a[:,0]==goal[:,0])&(b[:,0]!=goal[:,0])).sum()),
            item_losses=int(((a[:,1]==goal[:,1])&(b[:,1]!=goal[:,1])).sum()),
            decoder_changed=int((a!=b).any(axis=1).sum()))

def run(root,elf,pin,seed):
    t0=time.perf_counter();cpu=time.process_time()
    gate=validate(pin)
    if seed=='new':
        # No seed is queried until all code, policy and selected weights
        # match the external precommitment. One draw, no search.
        seed=os.urandom(32).hex()
    ref.need(len(seed)==64)
    styles,gaps=test_plan(seed)
    old=organ.isolated('old',styles)
    child=organ.isolated(gate['chosen'],styles)
    engine,g,lib=native(root,elf)
    banks=[]
    render_start=time.perf_counter()
    rolls=[]
    for obj in (old,child,organ.isolated('old',styles)):
        tic=time.perf_counter()
        banks.append([[obj.pcm(engine,i,s)for i in range(20)]for s in (1,2)])
        rolls.append(time.perf_counter()-tic)
    original,edited,back=banks
    for s in range(2):
        for i in range(20):
            ref.need(np.array_equal(original[s][i],back[s][i]))
            ref.need((i==2) != np.array_equal(original[s][i],edited[s][i]))
    # Prebuild stimuli, deduplicating exact equal PCM inputs with the same
    # grammar. No recording, label, hint or score is used for synthesis.
    keys={}
    trial=[]
    independent=sha256()
    def add(x,order):
        raw,pcm=ref.wav_readback(x)
        name=order+'-'+sha256(raw).hexdigest()
        keys[name]=(order,pcm)
        return name
    for s in (1,2):
        for order in ('pair','reordered'):
            for n in range(10):
                for c in range(10):
                    arms=[]
                    for bank in (original,edited,back):
                        u,v=bank[s-1][n],bank[s-1][10+c]
                        if order=='reordered':u,v=v,u
                        arms.append(add(organ.stream(u,v,gaps[s]),order))
                    a,b,r=arms
                    ref.need(a==r and (n==2)!=(a==b))
                    trial.append((s,order,(n,c),a,b))
                    independent.update((a+b+r).encode())
    ref.need(len(trial)==400)
    clips={}
    icons=motion.icon_set()
    vb=media.visual_bank(motion.icon_set((15,67,102)))
    heads=sha256()
    for s,order,(n,c),a,b in trial:
        if n!=2:continue
        for k in (a,b):
            wav,_=ref.wav_readback(keys[k][1])
            movie=motion.clip(icons,c,n,wav)
            frames,pcm=media.decode_video(movie)
            visible=[media.pixels(frames[q],vb)[0]for q in (16,19,23)]
            movement=int(np.sum(np.mean(np.abs(np.diff(frames.astype('i2'),axis=0)),axis=(1,2,3))>.12))
            ref.need(movement>=9 and all(p==(c,n)for p in visible))
            w=add(video.downsample(pcm),order)
            clips[k]=w
            heads.update(w.encode())
    isolated=[[[add(x,'all')for x in row]for row in bank]for bank in (original,edited)]
    before=time.perf_counter()
    def priority(k):return sha256((seed+k).encode()).digest()
    answers={};blind=sha256()
    for k in sorted(keys,key=priority):
        grammar,pcm=keys[k]
        result=hear(pcm,grammar)
        answers[k]=result
        blind.update((k+str(result)).encode())
    pred=blind.hexdigest()
    pregrade=time.perf_counter()
    # Evaluate after every waveform has received an immutable vote.
    numbers={}
    for i,bank in enumerate((original,edited)):
        ids=isolated[i]
        numbers[('old','edited')[i]]=dict(
            correct_all=sum(answers[h]==j for row in ids for j,h in enumerate(row)),
            two=[answers[row[2]]for row in ids],
            frozen=observers(g,lib,root,[row[:10]for row in bank]))
    def split(selection,parts=False):
        return measure([(goal,answers[clips[a] if parts else a],answers[clips[b]if parts else b])
                        for s,order,goal,a,b in trial if selection(s,order,goal[0])])
    summary=split(lambda *args:True)
    target=split(lambda s,o,n:n==2)
    stable=split(lambda s,o,n:n!=2)
    coded=split(lambda s,o,n:n==2,True)
    by={order:split(lambda s,o,n:o==order and n==2)for order in ('pair','reordered')}
    style={s:split(lambda i,o,n:s==i and n==2)for s in (1,2)}
    ref.need(stable['decoder_changed']==0)
    better=summary['wins']>summary['losses'] and target['edited']['two_as_zero']<target['old']['two_as_zero']
    auto=better and all(z['losses']==z['item_losses']==z['number_losses']==0 for z in (target,coded))
    return dict(source_pin=pin,pick=gate['chosen'],seed=seed,styles=styles[1:],pause_samples=gaps,
      isolated=numbers,overall=summary,two=target,unchanged=stable,by_order=by,by_style=style,two_aac=coded,
      rollback={'words_matched':40,'pairs_matched':len(trial),'invariant_word_count':38,'changed_words':2},
      observed_improvement=better,eligible_under_pair_rule=auto,
      recognition_calls=len(answers),q38_calls=engine.calls,word_synthesis_seconds=rolls,
      timings=dict(stimulus_s=before-render_start,recognition_s=pregrade-before,wall_s=time.perf_counter()-t0,
        cpu_s=time.process_time()-cpu,children_cpu_s=sum(resource.getrusage(resource.RUSAGE_CHILDREN)[:2]),
        peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
      pcm_digest=independent.hexdigest(),coded_digest=heads.hexdigest(),blind_votes=pred,
      order='first synthesize both arms and all controls, then decode in blinded order, then score')
if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],sys.argv[4]),indent=2,sort_keys=True))
