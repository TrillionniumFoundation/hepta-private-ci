"""Four synthetic multiword messages. Consumers decode byte streams, never reference labels."""
import io,sys,json,subprocess,wave,itertools
from collections import Counter
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from stream_clock import sources,sha,READERS
from stream_voice import observe,mutate
Q,S=1<<24,1<<38
FOLD=((0,1,S//4,3*S//4,0),)+((0,0,0,0,0),)*19
def bind(ids,engine):
    """Length-qualified state; no class or message lookup."""
    if not 1<=len(ids)<=5 or not all(type(i)is int and 0<=i<4 for i in ids):return None
    z=0;r=(0,)*20
    for i in ids:
        d=(2*i+1)*(Q//8)
        y,r=engine.step([z,d]+[0]*30,FOLD,r)
        assert y[0]*4==z+3*d and r[0]==0
        z=y[0]
    return len(ids),z

def validate_space(engine):
    cases={}
    for n in range(1,6):
        states=[bind(row,engine)[1]for row in itertools.product(range(4),repeat=n)]
        assert len(set(states))==len(states)==4**n
        spacing=int(np.min(np.diff(sorted(states))))
        assert spacing==3*Q//(4**(n+1))
        cases[n]=dict(population=len(states),unique=len(set(states)),minimum_gap=spacing)
    assert bind((0,1,2,3,2,2),engine)is None and bind((1,-1,2),engine)is None
    return cases

def phase_command(frames):
    if len(frames)!=80:raise ValueError('five events required')
    cmd=['ffmpeg','-nostdin','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24',
         '-video_size','320x192','-framerate','20','-i','pipe:0','-an','-map_metadata','-1',
         '-c:v','libx264','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-g','16',
         '-bf','0','-threads','1','-fflags','+bitexact','-flags:v','+bitexact',
         '-movflags','empty_moov+frag_keyframe+default_base_moof','-f','mp4','pipe:1']
    return subprocess.run(cmd,input=frames.tobytes(),capture_output=True,timeout=20,check=True).stdout

def observe_video(data,reader):
    # Decode continuous video before assigning events. No filenames, text or expected IDs.
    def call(args):return subprocess.run(args,input=data,capture_output=True,check=True,timeout=20).stdout
    before=['-v','error','-protocol_whitelist','pipe','-f','mov','-threads','1','-i','pipe:0']
    meta=call(['ffprobe',*before,'-show_entries','frame=best_effort_timestamp_time','-of','json'])
    clock=[float(x['best_effort_timestamp_time'])for x in json.loads(meta)['frames']]
    if len(clock)!=80 or max(abs(a-j*.05)for j,a in enumerate(clock))>.0001:return [-1]*5
    raw=call(['ffmpeg','-nostdin','-xerror',*before,'-frames:v','81','-an','-dn','-sn',
              '-pix_fmt','rgb24','-fps_mode','passthrough','-threads','1','-f','rawvideo','pipe:1'])
    frames=np.frombuffer(raw,'u1').reshape(5,16,192,320,3)
    out=[]
    for group in frames:
        try:
            codes,x,y=map(np.array,zip(*(reader._color(f)for f in group)))
            dx=np.diff(x)
            ok=(np.all(codes==codes[0])and abs(x[0]-52)<=5 and abs(x[-1]-268)<=5
                and dx.min()>9 and dx.max()<21 and abs(y-63-62*((x-160)/108)**2).max()<=5
                and 6<=np.argmin(y)<=9)
            out.append(int(codes[0])if ok else -1)
        except ValueError:out.append(-1)
    return out

def speak(x):
    buf=io.BytesIO()
    with wave.open(buf,'wb')as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000)
        w.writeframes(np.asarray(x,dtype='<i2').tobytes())
    return buf.getvalue()
def listen(raw,linear):
    with wave.open(io.BytesIO(raw))as f:
        if f.getparams()[:4]!=(1,2,16000,64000):raise ValueError('clock')
        signal=np.frombuffer(f.readframes(64000),'<i2').astype(float).reshape(5,12800)
    result={r:[]for r in READERS}
    for frame in signal:
        total=frame@frame
        outside=np.r_[frame[:2560],frame[-2560:]]
        tight=total>0 and outside@outside<total*.0005
        heard=observe(frame[3200:9600],linear)
        for name in READERS:result[name].append(heard[name]if tight or name=='linear'else -1)
    return result

def run(root,visual,code,deps):
    linear,synth,_,files=sources(root)
    sys.path.insert(0,str(visual))
    import grid_visual as art, grid_visual_read as reader
    from grid_visual_check import kernels,Witness
    native,assembly,provenance=kernels(code,deps);witness=Witness(native,assembly)
    prior=validate_space(native)
    word='00102031121322330'
    messages=[tuple(map(int,word[j:j+5]))for j in range(0,16,4)]
    assert len(set((a,b)for m in messages for a,b in zip(m,m[1:])))==16
    expected=[bind(z,witness)for z in messages] # bind BEFORE any output
    out=[art.emit(i,engine=witness)for i in range(4)]
    clips=[synth(i,0,witness)for i in range(4)]
    assert all(np.array_equal(clips[i],synth(i,0))for i in range(4))
    pixels=[reader.decode(v)for t,p,v in out]
    result={};proof=[];video_count=0
    for message,sender in zip(messages,expected):
        def phrase(ids,alteration=None):
            segment=[]
            for j,i in enumerate(ids):
                y=clips[i] if j!=2 or alteration is None else mutate(clips[i],alteration)
                segment.append(np.pad(y,(3200,3200)))
            return np.concatenate(segment)
        def text(ids):
            blob=b''.join(out[i][0]for i in ids)
            return blob,[reader.read_text(x)for x in blob.splitlines(True)]
        def png(ids):
            return [reader.read_png(out[i][1])for i in ids]
        def film(ids):
            nonlocal video_count
            data=phase_command(np.concatenate([pixels[i]for i in ids]))
            video_count+=1
            return data,observe_video(data,reader)
        rev=message[::-1]
        idx=next(j for j in range(4)if message[j]!=message[j+1])
        swap=list(message);swap[idx],swap[idx+1]=swap[idx+1],swap[idx]
        repeat=message[:-1]+(message[-2],)
        original=phrase(message)
        source=speak(original)
        t0,t=text(message);p=png(message);v0,v=film(message)
        proof.append(dict(wave_sha256=sha(source),mp4_sha256=sha(v0),text_sha256=sha(t0),bytes=[len(source),len(v0)]))
        def score(case,tx,img,movie,audio,identical=False):
            spoken=listen(audio,linear)
            for name,ids in spoken.items():
                all_modes=[tx,img,movie,ids]
                states=[bind(row,witness)for row in all_modes]
                valid=None not in states
                agreement=valid and len(set(states))==1
                match=agreement and states[0]==sender
                # Independent direct check for proof only, not used by the consumer.
                assert match==all(tuple(row)==message for row in all_modes)
                d=result.setdefault(case,{}).setdefault(name,Counter())
                d['messages']+=1;d['all_agree']+=int(agreement);d['bound_match']+=int(match)
                d['all_agree_but_wrong']+=int(agreement and not match)
                d['invalid_any_channel']+=int(not valid);d['audio_correct_slots']+=sum(j==k for j,k in zip(message,ids))
                d['unchanged_bytes']+=int(identical)
                d['changed_bytes_bound_accept']+=int(not identical and match)
        score('clean',t,p,v,source,True)
        for tag,ids in [('audio_reverse_words',rev),('audio_swap_words',swap),('audio_duplicate_last',repeat)]:
            wave_bytes=speak(phrase(ids))
            score(tag,t,p,v,wave_bytes,wave_bytes==source)
        for tag in ('reverse','far','near','short','repeat_local','padcut'):
            score('inside_'+tag,t,p,v,speak(phrase(message,tag)))
        score('audio_late_80ms',t,p,v,speak(np.r_[np.zeros(1280,dtype='<i2'),original[:-1280]]))
        score('text_swap',text(swap)[1],p,v,source);score('png_swap',t,png(swap),v,source)
        score('video_swap',t,p,film(swap)[1],source)
        for tag,ids in [('all_reverse',rev),('all_wrong',[(i+1)%4 for i in message]),('all_blue',[0]*5)]:
            score(tag,text(ids)[1],png(ids),film(ids)[1],speak(phrase(ids)))
    def strict_pass(name):
        return bool(result['clean'][name]['bound_match']==4 and all(d[name]['changed_bytes_bound_accept']==0
            for k,d in result.items()if k!='clean'))
    return dict(protocol=sha((HERE/'STREAM_PLAN_ZH.md').read_bytes()),events=20,unique_symbols=4,
        distinct_transitions=16,unique_video_assets=4,continuous_video_runs=video_count,
        duration_seconds=4.,frames_per_message=80,window_samples=12800,
        native=dict(**provenance,checked_calls=witness.calls,total_native_calls=native.calls),
        state_space=prior,proof=proof,by=result,passed={n:strict_pass(n)for n in READERS})
if __name__=='__main__':
    if not __debug__:raise ValueError('assertions required')
    print(json.dumps(run(*(Path(x).resolve()for x in sys.argv[1:])),indent=1,sort_keys=True))
