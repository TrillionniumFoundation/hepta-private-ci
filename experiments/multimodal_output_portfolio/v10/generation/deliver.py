"""Render the actual selected cases. The language is frozen model output. Audio and visuals are deterministic renderers."""
from sensors import np,sys,Path,json,hashlib,flite,subprocess
from language import parse
from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache
from concurrent.futures import ThreadPoolExecutor
import math,wave
ROOT=Path(__file__).resolve().parent
COLORS=[(252,87,78),(61,147,255),(64,214,154),(255,185,36)]
FONTS=Path("/usr/share/fonts/truetype/dejavu")


def cases():
    phrases=[json.loads(r) for name in ("captions.jsonl","expanded.jsonl")
             for r in (ROOT/name).read_text().splitlines()]
    bank={tuple(row["scene"]):row["text"] for row in phrases if "scene" in row}
    for row in json.loads((ROOT/"cases.json").read_text()):
        code=tuple(row["inferred"])
        text=bank[code]
        assert parse(text)==list(code)
        yield row["case"],code,text


def utterance(sentence,voice="slt"):
    return np.r_[np.zeros(4800,dtype="<i2"),flite(sentence,voice),np.zeros(8800,dtype="<i2")]


def wav(path,audio):
    with wave.open(str(path),"wb") as f:
        f.setparams((1,2,16000,0,"NONE","NONE"))
        f.writeframes(audio.astype("<i2").tobytes())


@lru_cache(maxsize=64)
def sprite(k,color,size):
    # Draw a fourfold supersampled vector silhouette with a soft inner rim.
    m=6*size
    mask=Image.new("L",(m,m))
    d=ImageDraw.Draw(mask)
    mid=m/2
    if k==0:
        d.ellipse((.04*m,.04*m,.96*m,.96*m),255)
    elif k==1:
        d.rounded_rectangle((.075*m,.075*m,.925*m,.925*m),.09*m,255)
    elif k==2:
        d.polygon([(.5*m,.025*m),(.985*m,.88*m),(.015*m,.88*m)],255)
    else:
        th=np.arange(10)*np.pi/5-np.pi/2
        rad=np.where(np.arange(10)%2,.238,.5)*m
        d.polygon(list(zip(mid+np.cos(th)*rad,mid+np.sin(th)*rad)),255)
    mask=mask.resize((size,size),Image.Resampling.LANCZOS)
    v,u=np.mgrid[0:size,0:size]/size
    base=np.asarray(COLORS[color])
    colors=(base*(1.-.17*v[:,:,None])+(255-base)*(.32*(1.-u)*(1.-v))[:,:,None]).clip(0,255)
    im=Image.fromarray(colors.astype("u1"))
    im.putalpha(mask)
    return im


def stage(case,code,text,width):
    h=width*9//16
    sx=width/960
    def pt(x):
        return round(sx*x)
    def face(n,bold=False,mono=False):
        name="DejaVuSans"+("Mono" if mono else "")+("-Bold" if bold else "")+".ttf"
        return ImageFont.truetype(str(FONTS/name),pt(n))
    y,x=np.mgrid[0:h,0:width]
    g=np.exp(-((x/width-.5)**2*4+(y/h-.43)**2*6))
    col=np.array([10.,17.,32.])+g[:,:,None]*np.array([14.,22.,31.])
    back=Image.fromarray(col.astype("u1"))
    draw=ImageDraw.Draw(back)
    for yy in range(92,409,24):
        for xx in range(48,918,24):
            draw.point((pt(xx),pt(yy)),fill=(65,83,108))
    def label(pos,msg,font,color,anchor="lm"):
        draw.text(tuple(map(pt,pos)),msg,font=font,fill=color,anchor=anchor)
    for j in range(7):
        t=j*2*np.pi/7
        ax=55+math.cos(t)*11
        ay=46+math.sin(t)*11
        draw.ellipse(tuple(map(pt,(ax-2,ay-2,ax+2,ay+2))),fill=(153,196,221))
    label((86,46),"H E P T A",face(16,True),(226,239,247))
    label((914,46),f"MOTION    /    {case:03d}",face(15,False,True),(155,181,203),"rm")
    point=30
    while face(point).getlength(text)>width*.916:
        point-=1
    label((480,455),text,face(point),(245,248,252),"mm")
    n,c,k,way=code
    tile=sprite(k,c,pt(104))
    def frame(t):
        im=back.copy()
        pen=ImageDraw.Draw(im)
        x,y=[(-1,0),(1,0),(0,-1),(0,1)][way]
        u=(t*t*(3-2*t)-.5)*(330 if x else 202)
        for j in range(n+1):
            tx=pt(480+(j-n/2)*136+x*u)-tile.width//2
            ty=pt(245+y*u)-tile.height//2
            im.paste(tile,(tx,ty),tile)
        pen.line((pt(49),pt(507),pt(911),pt(507)),fill=(63,79,102),width=max(1,pt(2)))
        pen.line((pt(49),pt(507),pt(49+862*t),pt(507)),fill=(157,198,215),width=max(1,pt(2)))
        return im
    return frame


def render(row,directory,width=480,fps=12,voice="slt"):
    case,code,text=row
    out=directory/str(case)
    out.mkdir(parents=True,exist_ok=False)
    (out/"text.txt").write_text(text+"\n")
    wave_data=utterance(text,voice)
    steps=math.ceil(len(wave_data)*fps/16000)
    wave_data=np.pad(wave_data,(0,round(steps*16000/fps)-len(wave_data)))
    wav(out/"speech.wav",wave_data)
    frame=stage(case,code,text,width)
    frame(.5).save(out/"still.png")
    args=["ffmpeg","-hide_banner","-v","error","-threads","1","-filter_threads","1","-f","rawvideo",
          "-pix_fmt","rgb24","-video_size",f"{width}x{width*9//16}","-framerate",str(fps),"-i","-",
          "-i",str(out/"speech.wav"),"-map","0:v","-map","1:a","-c:v","libx264","-preset","veryfast",
          "-threads","1","-crf","17","-pix_fmt","yuv420p","-c:a","aac","-b:a","64k",
          "-movflags","+faststart",str(out/"motion.mp4")]
    with subprocess.Popen(args,stdin=subprocess.PIPE) as proc:
        for j in range(steps):
            proc.stdin.write(frame(j/(steps-1)).tobytes())
        proc.stdin.close()
        if proc.wait()!=0:
            raise RuntimeError("failed to deliver video")
    return [case,steps,len(wave_data),{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(out.iterdir())}]


if __name__=="__main__":
    target=Path(sys.argv[1])
    target.mkdir(parents=True,exist_ok=False)
    if len(sys.argv)>2:
        print(json.dumps(render(list(cases())[int(sys.argv[2])],target,960,24)))
    else:
        with ThreadPoolExecutor(max_workers=2) as pool:
            records=list(pool.map(lambda r:render(r,target),cases()))
        print(json.dumps(records,indent=1))
