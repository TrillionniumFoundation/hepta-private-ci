"""Read back rendered files. Pixel rules use no access to the controller or renderer geometry."""
from sensors import np,sys,subprocess,Path,json,hashlib
from scipy.spatial import ConvexHull
from scipy.ndimage import label,find_objects
from language import parse
from PIL import Image
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import wave

LEGACY=False
ROOT=Path(__file__).resolve().parent


def pixels(frame):
    h,w,_=frame.shape
    # Ignore the heading, caption and playback bar. Saturated connected components are the objects.
    crop=frame[round(.15*h):round(.77*h)].astype(float)
    mask=(np.ptp(crop,axis=2)>70)&(crop.max(2)>105)
    a,count=label(mask)
    groups=[s for s in find_objects(a) if mask[s].sum()>.001*w*h]
    rgb=crop[mask].mean(0)
    color=(0 if rgb[1]<115 else 3) if rgb.argmax()==0 else (2 if rgb.argmax()==1 else 1)
    ratio=np.median([mask[z].mean() for z in groups])
    # A star is concave. H.264 edge variation makes bounding-box fill alone unreliable.
    shape=1 if ratio>.9 else 0 if ratio>.67 else 2 if ratio>.457 else 3
    if ratio<=.67 and not LEGACY:
        solidity=[]
        for z in groups:
            points=np.argwhere(mask[z])
            hull=ConvexHull(points)
            solidity.append(len(points)/(hull.volume+.5*hull.area+1))
        shape=3 if np.median(solidity)<.85 else 2
    y,x=np.nonzero(mask)
    return [len(groups)-1,color,shape],np.array([x.mean(),y.mean()]),float(ratio)


def audit(path):
    text=(path/"text.txt").read_text().strip()
    parsed=parse(text)
    still,_,ratio=pixels(np.asarray(Image.open(path/"still.png")))
    with wave.open(str(path/"speech.wav")) as f:
        assert f.getframerate()==16000 and f.getsampwidth()==2 and f.getnchannels()==1
        pcm=np.frombuffer(f.readframes(f.getnframes()),"<i2").astype(float)
    video=path/"motion.mp4"
    info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(video)]))
    v,a=info["streams"]
    h,w=v["height"],v["width"]
    fps=float(Fraction(v["avg_frame_rate"]))
    assert v["codec_name"]=="h264" and a["codec_name"]=="aac"
    with TemporaryDirectory() as temp:
        audio=Path(temp)/"raw.pcm"
        frames=subprocess.check_output(["ffmpeg","-v","error","-threads","1","-filter_threads","1","-i",str(video),
                      "-map","0:a","-ar","16000","-ac","1","-f","s16le",str(audio),
                      "-map","0:v","-threads","1","-pix_fmt","rgb24","-f","rawvideo","-"])
        sound=np.fromfile(audio,"<i2").astype(float)
    frames=np.frombuffer(frames,dtype="u1").reshape(-1,h,w,3)
    assert len(frames)==int(v["nb_frames"])
    delta=max(abs(len(frames)/fps-len(pcm)/16000),abs(float(v["duration"])-float(a["duration"])))
    assert delta<=1/fps
    assert len(pcm)<=len(sound)+1024 and len(pcm)+1024>=len(sound)
    n=min(len(pcm),len(sound))
    corr=float(np.corrcoef(pcm[:n],sound[:n])[0,1])
    # Test first, last, quarter, midpoint, three quarters and intermediate frames.
    ids=np.linspace(0,len(frames)-1,9).astype(int)
    if LEGACY:
        views=[pixels(frames[i]) for i in ids]
        every=views
    else:
        every=[pixels(f) for f in frames]
        views=[every[i] for i in ids]
    dif=views[-1][1]-views[0][1]
    k=int(np.argmax(abs(dif)))
    direction=k*2+int(dif[k]>0)
    assert abs(dif[k])>.28*h
    vector=np.diff([s[1][k] for s in views])
    monotone=bool(np.all(vector*np.sign(dif[k])>0))
    valid=bool(parsed and still==parsed[:3] and all(q[0]==still for q in every)
            and parsed[3]==direction and corr>.95 and monotone)
    return dict(index=int(path.name),decoded=still+[direction],delta=delta,corr=corr,monotone=monotone,
            valid=valid,ratio=ratio,frames=len(frames),duration=float(v["duration"]),
            speech_sha=hashlib.sha256((path/"speech.wav").read_bytes()).hexdigest(),
            video_sha=hashlib.sha256(video.read_bytes()).hexdigest())


def run(base):
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(audit,sorted(base.iterdir(),key=lambda p:int(p.name))))
    cases=json.loads((ROOT/"cases.json").read_text())
    stats=dict(n=len(rows),consistent=sum(v["valid"] for v in rows),frames=sum(v["frames"] for v in rows),
        min_correlation=min(v["corr"] for v in rows),max_clock_difference=max(v["delta"] for v in rows),
        inferred=sum(v["decoded"]==cases[v["index"]]["inferred"] for v in rows),
        target=sum(v["decoded"]==cases[v["index"]]["requested"] for v in rows))
    return dict(summary=stats,checks=rows)


if __name__=="__main__":
    LEGACY="--fill-only" in sys.argv
    print(json.dumps(run(Path(sys.argv[1])),allow_nan=False,indent=2))
