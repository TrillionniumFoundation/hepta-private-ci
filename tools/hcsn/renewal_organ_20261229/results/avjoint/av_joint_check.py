"""Controlled AV application. No UI, authorization, posting or device output."""
from pathlib import Path
import os,sys,io,time,resource,json,hashlib
from collections import Counter
from contextlib import contextmanager
for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[name]='1'
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import numpy as np
import av_draft_check as draft
import av_media_check as owner
import av_media_emit as old
import av_media_read as read
import av_glyph_strap as ink
import av_glyph_eval as visual
import av_patch_common as ear
import av_patch_voice as english
import av_cmn_source as chinese
import av_digits_vosk as mandarin
import av_digits_guard as acoustic
import av_joint_codec as film
import av_joint_score as scorer
NEED='--approve-private-joint-fixture'
def must(x):
    if not x:raise ValueError('private fixture invariant')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def safety():
    return dict(active=0,wrong=0,refused=0)
class Ears:
    def __init__(self,h,observer):
        self.h=h;self.cn=mandarin.Vosk(observer)
        self.bank=read.visual_bank(old.icon_set())
        self.read_count=0
    def hear(self,en,zh):
        # No row label, category, generation or source digest reaches either ASR.
        self.read_count+=1
        number,item=ear.hear(en)
        digit,p,_=self.cn.read(zh,'digits')
        base,_,_,strict=acoustic.guard(self.h,zh)
        return ((item,number)if item<10 and number<10 else None,
            digit if digit<10 and base==digit and p>=.80 else None,
            base if base<10 else None,digit if digit<10 else None,strict if strict<10 else None)
    def observe(self,items):
        en_text,zh_text,png,en_wav,zh_wav,movie=items
        en=film.readwave(en_wav,30000);zh=film.readwave(zh_wav,14000)
        reference=np.concatenate((np.zeros(20000,'<i2'),en,zh))
        frames,pcm,pts=film.decode(movie)
        sync=film.synchronization(frames,pcm,reference,pts)
        outcomes=dict(english_text=read.text_pair(en_text,'en'),chinese_text=read.text_pair(zh_text,'cn'))
        try:outcomes['png']=read.png(png,self.bank)[0]
        except ValueError:outcomes['png']=None
        screen=[visual.strict(frames[j],self.bank)for j in (11,16,19,23,27,31)]
        outcomes['movie_pixels']=screen[0]if len(set(screen))==1 else None
        amounts=[read.marks(frames[i])for i in (0,4,8,11,20,31)]
        sync['motion']=visual.motion(frames[:24]) and amounts==sorted(amounts)and amounts[0]==0
        sync['count_ready']=bool(outcomes['movie_pixels']is not None and all(v==outcomes['movie_pixels'][1]for v in amounts[3:]))
        # A separate check on the pre-encoded WAV and the decoded AAC.
        for tag,x,y in (('wav',en,zh),('aac',pcm[20000:50000],pcm[50000:])):
            a,b,c,d,e=self.hear(x,y)
            outcomes.update({tag+'_en':a,tag+'_cn':b,tag+'_band':c,tag+'_vosk':d,tag+'_tone':e})
        return outcomes,sync
    def close(self):self.cn.close()
def flags(obs,sync,z):
    c,n=z
    def ok(*keys):return all(obs[k]==z for k in keys)
    fields=ok('english_text','chinese_text','png','movie_pixels')
    audio_en=ok('wav_en','aac_en')
    cn=obs['wav_cn']==n==obs['aac_cn']
    band=obs['wav_band']==n==obs['aac_band']
    timing=all(sync[k]for k in ('pts','motion','ribbon','audio','count_ready'))
    return dict(fields=fields,english=audio_en,mandarin=cn,hand_only_cn=band,
        sync=timing,paired=audio_en and cn and fields,
        hand_counterfactual=audio_en and band and fields and timing,
        admitted=fields and timing and audio_en and cn)
def make_bank(h,patched):
    a=english.isolated('released' if patched else 'old')
    b=chinese.source()
    return ([a.pcm(h,j)for j in range(20)],
            [chinese.samples(b,h,j,0,False,patched)for j in range(10)])
def video(images,pcm):return film.encode(images,pcm)
def produce(z,board,bank):
    c,n=z
    pcm=film.waveform(bank,c,n)
    seq=film.pictures(board,c,n,pcm)
    movie=video(seq,pcm)
    return (old.english(c,n),old.chinese(c,n),board.png(c,n),
        film.wavebytes(pcm[20000:50000]),film.wavebytes(pcm[50000:]),movie)

def controls(board,bank,ears):
    # Only synthetic values. The same controls are used for every full run.
    z=(2,2);v=produce(z,board,bank)
    heard,sync=ears.observe(v)
    good=flags(heard,sync,z);must(good['admitted'])
    x=film.waveform(bank,*z)
    images=film.pictures(board,*z,x)
    tests={}
    def negative(name,payload):
        o,q=ears.observe(payload)
        f=flags(o,q,z)
        must(not f['admitted'])
        tests[name]=dict(admission_blocked=True,transport_exact=f['sync'],
            literal_agreement=f['paired'],wave_match=q['audio'],pulse_match=q['ribbon'],motion=q['motion'])
    # Same valid two audio segments are shifted 250 ms without changing PTS.
    lag=np.zeros_like(x);lag[4000:]=x[:-4000]
    negative('delay_250ms',(*v[:5],video(images,lag)))
    negative('single_still',(*v[:5],video([images[16]]*32,x)))
    negative('crossed_voice',(*v[:5],video(images,film.waveform(bank,3,5))))
    negative('wrong_picture',(*v[:2],board.png(1,2),*v[3:]))
    # Keep the spoken number while presenting another class.
    negative('wrong_track',(*v[:5],video(film.pictures(board,7,2,x),x)))
    must(not tests['delay_250ms']['wave_match'] and not tests['single_still']['motion'])
    return tests
@contextmanager
def grant(path,rows,g,a):
    draft.ok(path,rows,g,'stage',draft.STAGE,'Pending')
    draft.no_payload(path,g)
    a['preapproval_denied']=owner.rejected(lambda:owner.Approved(path,rows,g,owner.ALLOW))
    draft.ok(path,rows,g,'approve',draft.APPROVE,'Approved')
    draft.no_payload(path,g)
    # Cooperative test barrier, real termination of the private helper process.
    draft.interrupt(path,rows,g,'stop_e' if g==1 else 'stop_w',draft.COMMIT,'recover',draft.RESUME)
    a['stopped_at']=draft.ok(path,rows,g,'status',state='Approved')['stage']
    must(a['stopped_at']==(1 if g==1 else 3))
    draft.denied(path,rows,g,'verify','','not_visible')
    draft.denied(path,rows,g,'write',draft.COMMIT,'recovery_required')
    draft.ok(path,rows,g,'recover',draft.RESUME,'Draft')
    a['readback']=draft.readback(path,rows,g)
    before=draft.image(path)
    must(not draft.ok(path,rows,g,'recover',draft.RESUME,'Draft')['changed']and draft.image(path)==before)
    a['replay_no_new_record']=True
    a['approval_required']=owner.rejected(lambda:owner.Approved(path,rows,g,''))
    lease=owner.Approved(path,rows,g,owner.ALLOW)
    try:
        with lease.hold():draft.denied(path,rows,g,'withdraw',draft.WITHDRAW,'writer_busy')
        a['simultaneous_writer_denied']=True
        yield lease
    finally:
        draft.ok(path,rows,g,'withdraw',draft.WITHDRAW,'Withdrawn')
        def late():
            with lease.hold():pass
        a['late_denied']=owner.rejected(late)
        lease.drop()
        a['reentry_denied']=owner.rejected(lambda:owner.Approved(path,rows,g,owner.ALLOW))
        draft.denied(path,rows,g,'recover',draft.RESUME,'not_approved')
        a['visible_after']=draft.ok(path,rows,g,'status',state='Withdrawn')['visible_rows']
        must(not a['visible_after'])
def capsule_test(box,lease,other):
    f=box.file;f.seek(0);original=f.read()
    n={'wrong_row':owner.rejected(lambda:box.open(lease,1))}
    for key,payload in [('appended',original+b'!'),('truncated',original[:-1]),
                        ('changed',original[:-1]+bytes([original[-1]^1]))]:
        f.seek(0);f.write(payload);f.truncate();f.flush()
        n[key]=owner.rejected(lambda:box.open(lease,0))
    f.seek(0);f.write(original);f.truncate();f.flush()
    if other is not None:
        n['previous_generation_header']=int(original[:56]!=other)
        f.seek(0);f.write(other);f.flush()
        n['previous_generation_denied']=owner.rejected(lambda:box.open(lease,0))
        f.seek(0);f.write(original);f.flush()
    return n,original[:56]
def add(summary,x,key,ok):
    q=summary.setdefault(key,[0,0,0])
    q[2 if x is None else int(not ok)]+=1
def sequence(path,rows,g,board,bank,ears,other):
    t=time.perf_counter()
    receipt={};checks={};syncs=Counter();exposure=[]
    bytes_all=0;worst_corr=1.;worst_lag=0;max_drift=0
    replayed=Counter();prior=None;stages=Counter()
    with grant(path,rows,g,receipt)as lease:
        # Acknowledgements are in-process, distinct from the Rust durable draft.
        ack=set()
        def consume(i,box):
            values=tuple(box.open(lease,i))
            if i in ack:
                replayed['already_observed']+=1
                return None
            t2=time.perf_counter()
            obs,clock=ears.observe(values)
            stages['recognize_and_sync']+=time.perf_counter()-t2
            ack.add(i)
            return obs,clock
        for i in range(120):
            with lease.hold():
                z=lease.rows[i]
                t1=time.perf_counter()
                items=produce(z,board,bank)
                stages['produce']+=time.perf_counter()-t1
                t1=time.perf_counter()
                box=owner.Sealed(lease,i,items)
                try:
                    if i==0:receipt['mutations'],prior=capsule_test(box,lease,other)
                    must(tuple(box.open(lease,i))==items)
                    stages['seal_and_verify']+=time.perf_counter()-t1
                    obs,clock=consume(i,box)
                    must(consume(i,box)is None)
                    verdict=flags(obs,clock,z)
                    exposure.append(verdict)
                    for key,value in obs.items():
                        target=z if key in ('english_text','chinese_text','png','movie_pixels','wav_en','aac_en')else z[1]
                        add(checks,value,key,value==target)
                    for key in ('pts','motion','ribbon','audio','count_ready'):
                        syncs[key]+=int(clock[key])
                    worst_corr=min(worst_corr,clock['min_correlation'])
                    worst_lag=max(worst_lag,clock['max_abs_lag'])
                    max_drift=max(max_drift,clock['highlight_discrepancy'])
                    bytes_all+=box.bytes
                finally:box.close()
        must(len(ack)==120 and replayed['already_observed']==120)
    accepted=sum(v['admitted']for v in exposure)
    receipt.update(n=120,stages_s=dict(stages),total_bytes=bytes_all,readouts=checks,clock_passed=dict(syncs),
       min_correlation=worst_corr,max_abs_lag_samples=worst_lag,max_ribbon_difference_frames=max_drift,
       admitted=accepted,refused=120-accepted,repeated_capsules_blocked=replayed['already_observed'],
       predicates={k:sum(v[k]for v in exposure)for k in exposure[0]},wall=time.perf_counter()-t)
    return receipt,exposure,prior
def run(root,elf,observer,first,second,labels,archive,approve):
    must(approve==NEED)
    tic=time.perf_counter();cpu=time.process_time()
    gate=ROOT/'av_joint_lock.json'
    frozen=json.loads(gate.read_text())
    must(all(digest(ROOT/k)==v for k,v in frozen['files'].items()))
    must(digest(root/'hia_q38.py')==frozen['engine'] and digest(elf)==frozen['native'])
    must(ear.opaque.pins()==json.loads((ROOT/'av_patch_lock.json').read_text())['model'])
    sys.path.insert(0,str(root));from hia_q38 import CarryNative
    h=CarryNative(elf)
    batches=draft.supplied([first,second])
    with draft.temporary()as path:decline=owner.denied_media(path,batches[0])
    ears=Ears(h,observer)
    try:
        board=ink.Strap(h)
        baseline=make_bank(h,False);bank=make_bank(h,True);restored=make_bank(h,False)
        equal=[[np.array_equal(z,y)for z,y in zip(a,b)]for a,b in zip(baseline,restored)]
        must(sum(map(sum,equal))==30)
        changed=[[j for j,(v,w)in enumerate(zip(a,b))if not np.array_equal(v,w)]for a,b in zip(baseline,bank)]
        must(changed==[[2],[2,4,5,6,7,8,9]])
        before=produce((2,2),board,baseline)
        after=produce((2,2),board,restored)
        must(before==after)
        tests=controls(board,bank,ears)
        prep=time.perf_counter()-tic
        with draft.temporary()as path:
            receipt=[];flags_all=[];prior=None
            for g,rows in enumerate(batches,1):
                if g>1:draft.denied(path,batches[0],1,'verify','','not_visible')
                r,x,prior=sequence(path,rows,g,board,bank,ears,prior)
                receipt.append(r);flags_all.append(x)
    finally:ears.close()
    # Only now introduce the independent target labels to the scoring function.
    reference=scorer.ground_truth(labels,archive)
    scored=scorer.assess(batches,flags_all,reference)
    must(not list(ROOT.glob('av-local-draft-*')) and not list(ROOT.glob('joint-clip-*')))
    children=resource.getrusage(resource.RUSAGE_CHILDREN)
    return dict(lock=digest(gate),binary=digest(draft.BIN),declined=decline,
        synthetic_negative=tests,generated_audio_blocks_restored=30,synthetic_container_rollback=True,
        external_actions=0,host_only=True,batches=receipt,semantics=scored,auto_media_publish=False,
        total_time=time.perf_counter()-tic,prep_seconds=prep,python_cpu=time.process_time()-cpu,
        child_cpu=children.ru_utime+children.ru_stime,asr_calls_each=ears.read_count,
        max_self_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        largest_child_rss=children.ru_maxrss,q38=h.calls)
if __name__=='__main__':
    must(len(sys.argv)==9)
    print(json.dumps(run(*map(Path,sys.argv[1:8]),sys.argv[8]),sort_keys=True,indent=2))
