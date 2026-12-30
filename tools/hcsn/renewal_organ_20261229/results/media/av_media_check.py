"""Private-only multimodal extension of av_draft. Aggregate observations only."""
import os,sys,time,resource
BIRTH=time.perf_counter_ns()
def meter():
    parent=resource.getrusage(resource.RUSAGE_SELF)
    children=resource.getrusage(resource.RUSAGE_CHILDREN)
    return (time.perf_counter_ns(),int(1e9*(parent.ru_utime+parent.ru_stime)),int(1e9*(children.ru_utime+children.ru_stime)))
ZERO=meter()
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import tempfile,struct,hashlib,subprocess,fcntl,json,io,wave
from contextlib import contextmanager
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import av_draft_check as draft
import av_media_emit as paint
import av_media_read as read
import numpy as np
from PIL import Image
COST={}
def finish(k,start):
    delta=[v-u for u,v in zip(start,meter())]
    item=COST.setdefault(k,[0]*4)
    for i,v in enumerate(delta):item[i]+=v
    item[-1]+=1
@contextmanager
def track(k):
    start=meter()
    try:yield
    finally:finish(k,start)
finish('imports',ZERO)
def need(v,why='guard'):
    if not v:raise ValueError(why)
def sha(x):return hashlib.sha256(x).digest()
def stamp(x):return hashlib.sha256(x).hexdigest()
def rejected(f):
    try:f()
    except (ValueError,RuntimeError):return 1
    raise RuntimeError('negative probe accepted')
ALLOW='--approve-private-media'
KINDS=('english','chinese','png','voice_en','voice_zh','mp4')
CHANNELS=KINDS[:-1]+('mp4_pixels','mp4_speech')
class Approved:
    """The Rust owner verifies the exact literal matrix. Bind the verified
    byte image under its own exclusive OS lock. Release between rows."""
    def __init__(self,path,rows,g,flag):
        need(flag==ALLOW,'separate host approval required')
        snap=draft.image(path)
        draft.ok(path,rows,g,'verify',state='Draft')
        self.path=path;self.g=g
        self.expected=snap
        self.key=os.urandom(32)
        self.active=False
        self.revoked=False
        with self.hold():
            # Read the verified immutable primary, not an unverified caller row.
            raw=(path/f'g{g}.pair').read_bytes()
            body=raw[44:44+243]
            need(body[:3]==bytes([0xd7,120,2]))
            self.rows=tuple(zip(body[3::2],body[4::2]))
            need(self.rows==tuple(map(tuple,rows)))
    @contextmanager
    def hold(self):
        need(not self.revoked and not self.active)
        with (self.path/'owner').open('rb')as f:
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            need(self.expected==draft.image(self.path),'obsolete approval')
            self.active=True
            try:
                yield
                need(self.expected==draft.image(self.path))
            finally:self.active=False
    def drop(self):
        self.rows=();self.key=None;self.revoked=True
    def binding(self,i,k,n):
        need(self.active and not self.revoked and 0<=i<120 and 0<=k<len(KINDS))
        return b'HPMEDIA1'+self.key+struct.pack('>QHHI',self.g,i,k,n)

class Sealed:
    """Unlinked, fsynced, process-private preview. The verification manifest
    never comes from the media container or any untrusted caller."""
    def __init__(self,lease,i,values):
        need(lease.active and len(values)==len(KINDS))
        self.file=tempfile.TemporaryFile(dir=HERE)
        self.manifest=[]
        for k,data in enumerate(values):
            need(0<len(data)<500000)
            h=lease.binding(i,k,len(data))
            self.manifest.append((h,len(data),sha(h+data)))
            self.file.write(h+data)
        self.file.flush();os.fsync(self.file.fileno())
        self.bytes=self.file.tell()
    def open(self,lease,i):
        need(lease.active)
        self.file.seek(0)
        out=[]
        for k,(h,n,digest)in enumerate(self.manifest):
            need(h==lease.binding(i,k,n) and self.file.read(len(h))==h,'wrong generation or role')
            data=self.file.read(n)
            need(len(data)==n and sha(h+data)==digest,'altered payload')
            out.append(data)
        need(not self.file.read(1),'trailing payload')
        return out
    def close(self):
        self.file.close();self.manifest=[]

def generate(lease,i,icons,voices):
    need(lease.active)
    c,n=lease.rows[i]
    with track('english_and_chinese'):
        a=paint.english(c,n);b=paint.chinese(c,n)
    with track('png_render'):p=paint.png(icons,c,n)
    with track('wave_assembly'):
        en=paint.spoken(voices,'en-us',c,n)
        zh=paint.spoken(voices,'cmn',c,n)
    with track('mp4_synthesis'):v=paint.clip(icons,c,n,en)
    return (a,b,p,en,zh,v)

def observe(items,vbank,abank):
    result={}
    failures=0
    def record(k,fn):
        nonlocal failures
        try:result[k]=fn()
        except ValueError:failures+=1
    with track('parse_text'):
        record('english',lambda:(read.text_pair(items[0],'en'),1.,1.))
        record('chinese',lambda:(read.text_pair(items[1],'cn'),1.,1.))
    with track('decode_png'):record('png',lambda:read.png(items[2],vbank))
    with track('decode_wav'):
        record('voice_en',lambda:read.wav(items[3],abank['en-us']))
        record('voice_zh',lambda:read.wav(items[4],abank['cmn']))
    moving=0
    with track('decode_mp4'):
        try:
            pic,snd,moving=read.video(items[5],vbank,abank['en-us'])
            result.update(mp4_pixels=pic,mp4_speech=snd)
        except ValueError:failures+=1
    return result,moving,failures

def rollup():
    return dict(rows=0,bytes={k:0 for k in KINDS},envelope_bytes=0,
        approved_previews=0,abstained=0,min_motion_transitions=24,decode_errors=0,wave_samples=[0,0],
        checks={k:{'parsed':0,'class_exact':0,'number_exact':0,'both_exact':0,'min_similarity':1.,'min_gap':1.}for k in CHANNELS})
def admit(observed,expected):
    return set(observed)==set(CHANNELS) and all(r[0]==expected for r in observed.values())
def tally(out,values,total_bytes,got,expected,motion,failures):
    out['rows']+=1
    out['decode_errors']+=failures
    out['min_motion_transitions']=min(motion,out['min_motion_transitions'])
    out['envelope_bytes']+=total_bytes
    for kind,data in zip(KINDS,values):out['bytes'][kind]+=len(data)
    for j,v in enumerate(values[3:5]):
        with wave.open(io.BytesIO(v),'rb') as stream:
            out['wave_samples'][j]+=stream.getnframes()
    for key,(pair,s,g) in got.items():
        r=out['checks'][key];r['parsed']+=1
        r['both_exact']+=int(pair==expected)
        r['class_exact']+=int(pair[0]==expected[0])
        r['number_exact']+=int(pair[1]==expected[1])
        r['min_similarity']=round(min(r['min_similarity'],s),6)
        r['min_gap']=round(min(r['min_gap'],g),6)
    if admit(got,expected):out['approved_previews']+=1
    else:out['abstained']+=1

def denied_media(path,rows):
    draft.ok(path,rows,1,'stage',draft.STAGE,'Pending')
    draft.ok(path,rows,1,'decline',draft.DECLINE,'Declined')
    draft.no_payload(path,1)
    v=rejected(lambda:Approved(path,rows,1,ALLOW))
    draft.no_payload(path,1)
    return v

@contextmanager
def valid_lease(path,rows,g,out):
    with track('owner_stage_and_approval'):
        draft.ok(path,rows,g,'stage',draft.STAGE,'Pending')
        out['pending_blocked']=rejected(lambda:Approved(path,rows,g,ALLOW))
        draft.no_payload(path,g)
        draft.ok(path,rows,g,'approve',draft.APPROVE,'Approved')
        draft.ok(path,rows,g,'write',draft.COMMIT,'Draft')
        out['no_media_approval']=rejected(lambda:Approved(path,rows,g,''))
        lease=Approved(path,rows,g,ALLOW)
        with lease.hold():
            draft.denied(path,rows,g,'withdraw',draft.WITHDRAW,'writer_busy')
            out['simultaneous_writer_blocked']=1
    try:yield lease
    finally:
        with track('owner_withdrawal'):
            draft.ok(path,rows,g,'withdraw',draft.WITHDRAW,'Withdrawn')
            def attempt():
                with lease.hold():pass
            out['stale_grant_blocked']=rejected(attempt)
            lease.drop()
            out['withdrawn_blocked']=rejected(lambda:Approved(path,rows,g,ALLOW))
            out['visible_after']=draft.ok(path,rows,g,'status',state='Withdrawn')['visible_rows']

def probes(lease,sealed,values,abank,vbank,icons,vox,stale):
    # No private detail is retained or printed. Mutate an unlinked copy.
    n={}
    f=sealed.file
    f.seek(0);h=f.read()
    def fake(name,b):
        f.seek(0);f.write(b);f.truncate();f.flush()
        n[name]=rejected(lambda:sealed.open(lease,0))
        f.seek(0);f.write(h);f.truncate();f.flush()
    fake('appended',h+b'!')
    fake('truncated',h[:-1])
    fake('mutated',h[:-1]+bytes([h[-1]^1]))
    fake('wrong_kind',h[:50]+bytes([h[50]^3])+h[51:])
    if stale:fake('previous_generation',stale+h[len(stale):])
    n['wrong_position']=rejected(lambda:sealed.open(lease,1))
    n['fake_png']=rejected(lambda:read.png(values[3],vbank))
    n['fake_audio']=rejected(lambda:read.wav(values[2],abank['en-us']))
    n['fake_video']=rejected(lambda:read.video(values[2],vbank,abank['en-us']))
    need(tuple(sealed.open(lease,0))==values)
    return n,h[:56]

def counterexamples(lease,values,abank,vbank,icons,vox):
    c,n=lease.rows[0]
    out={}
    x=list(values)
    x[3]=paint.spoken(vox,'en-us',(c+1)%10,(n+1)%10)
    mixed,_,_=observe(x,vbank,abank)
    need('voice_en' in mixed and mixed['voice_en'][0]!=(c,n) and not admit(mixed,(c,n)))
    out['well_formed_wrong_speech']=1
    x=list(values)
    x[2]=paint.png(icons,(c+2)%10,(n+1)%10)
    mixed,_,_=observe(x,vbank,abank)
    need('png' in mixed and mixed['png'][0]!=(c,n) and not admit(mixed,(c,n)))
    out['well_formed_wrong_picture']=1
    still=paint.clip(icons,c,n,values[3],still=True)
    out['repeated_still']=rejected(lambda:read.video(still,vbank,abank['en-us']))
    wrong_av=paint.clip(icons,c,n,paint.spoken(vox,'en-us',c,(n+1)%10))
    p,s,_=read.video(wrong_av,vbank,abank['en-us'])
    need(p[0]!=s[0])
    out['crossed_clip_tracks']=1
    return out

def summarize_cost():
    end=meter()
    total=[a-b for a,b in zip(end,ZERO)]
    idle=[v-sum(slot[i]for slot in COST.values())for i,v in enumerate(total)]
    need(min(idle)>-1_000_000,'overlapping counters')
    return dict(labels=['wall_ns','python_cpu_ns','waited_child_cpu_ns','calls'],
        stages=COST,total_ns=total,unattributed_ns=idle,
        process_maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        max_child_maxrss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)

def test(files):
    with track('source_verification'):
        if files:
            need(len(files)==2)
            batches=draft.supplied(files)
        else:
            # Standalone calibration controls. No source batch involved.
            batches=[[[i%10,9-i%10] for i in range(120)], [[(9-i)%10,(3*i)%10] for i in range(120)]]
    with track('fixed_render_resources'):
        synth=paint.Synth();need(synth.rate==22050)
        vox=paint.tokens(synth)
        icons=paint.icon_set()
        ver=subprocess.run(['ffmpeg','-version'],capture_output=True,check=True,text=True).stdout.split()[2]
    with track('closed_set_templates'):
        abank=read.voice_bank(paint.tokens(synth,pitch=48,rate=162))
        vbank=read.visual_bank(paint.icon_set((15,67,102)))
    summary={'source':'two_pinned_predictions' if files else 'synthetic_fixed',
        'tools':{'Pillow':Image.__version__,'numpy':np.__version__,'ffmpeg':ver,'eSpeak_NG':synth.version,
            'rust_sha256':stamp(draft.BIN.read_bytes())},
        'host_approval_only':True,'external_actions':0,'fps':8,'frames_per_clip':24,'speech_hz':22050,
        'batches':[],'persistent_media_files':0}
    with track('explicit_decline'):
        with draft.temporary()as path:summary['declined_blocked']=denied_media(path,batches[0])
    prev=None
    with draft.temporary()as path:
        for g,rows in enumerate(batches,1):
            out=rollup()
            summary['batches'].append(out)
            with valid_lease(path,rows,g,out) as lease:
                for i in range(120 if files else 10):
                    with lease.hold():
                        items=generate(lease,i,icons,vox)
                        with track('seal_sync_read'):
                            container=Sealed(lease,i,items)
                        try:
                            with track('integrity_readback'):actual=container.open(lease,i)
                            obs,motion,bad=observe(actual,vbank,abank)
                            tally(out,actual,container.bytes,obs,lease.rows[i],motion,bad)
                            if not i:
                                with track('negative_integrity_probes'):
                                    out['invalid_media_rejected'],head=probes(lease,container,items,abank,vbank,icons,vox,prev)
                                    prev=head
                                if not files and g==1:
                                    out['semantic_probes']=counterexamples(lease,items,abank,vbank,icons,vox)
                        finally:container.close()
                        del items,actual,container,obs
    summary['analyzed_rows']=sum(r['rows']for r in summary['batches'])
    summary['approved_previews']=sum(r['approved_previews']for r in summary['batches'])
    summary['temporary_directories_removed']=True
    summary['cost']=summarize_cost()
    return summary
if __name__=='__main__':
    try:print(json.dumps(test(sys.argv[1:]),sort_keys=True,indent=2))
    except Exception as e:
        if len(sys.argv)==1:raise
        raise SystemExit('private media check failed: '+type(e).__name__)from None
