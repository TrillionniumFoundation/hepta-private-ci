"""Closed vocabulary observer. Inputs are output bytes and fixed calibration
templates, never a draft pair, the original rows or a prediction digest."""
import io,subprocess,tempfile,wave
from pathlib import Path
import numpy as np
from PIL import Image,ImageFont,ImageDraw
ROOT=Path(__file__).resolve().parent

def require(ok):
    if not ok:raise ValueError('invalid or ambiguous media')

def text_pair(raw,language):
    s=raw.decode('utf8','strict')
    if language=='en':
        table=['T-shirt/top','Trouser','Pullover','Dress','Coat','Sandal','Shirt','Sneaker','Bag','Ankle boot']
        require(s.startswith('Local draft for ') and s.endswith('.'))
        key,num=s[16:-1].split(' with a quantity of ')
        require(num in list('0123456789'))
        return (table.index(key),int(num))
    table='短袖上衣 长裤 套头衫 连衣裙 外套 凉鞋 衬衫 运动鞋 包 短靴'.split()
    kind,key,qty=s.split('，')
    require(kind=='本地草稿' and qty[:3]=='数量为' and len(qty)==5 and qty[-1]=='。')
    return (table.index(key),'零一二三四五六七八九'.index(qty[3]))

def normalize(mask):
    y,x=np.nonzero(mask);require(len(x)>25)
    crop=mask[y.min():y.max()+1,x.min():x.max()+1]
    # Preserve aspect ratio to distinguish shoes from upper garments.
    ratio=64/max(crop.shape)
    a=Image.fromarray(crop.astype(np.uint8)*255)
    tile=Image.new('L',(64,64))
    w,h=max(1,round(a.width*ratio)),max(1,round(a.height*ratio))
    tile.paste(a.resize((w,h),Image.Resampling.BILINEAR),((64-w)//2,(64-h)//2))
    return np.asarray(tile,dtype=np.float32).ravel()/255

def ink(im):
    z=im[:119,:129].astype('i2')
    return (z[:,:,0]<105)&(z[:,:,2]-z[:,:,0]>34)&(z[:,:,1]<162)

def closest(bank,x):
    a=bank@x/(np.linalg.norm(bank,axis=1)*np.linalg.norm(x)+1.e-7)
    ix=np.argsort(a)
    first,second=float(a[ix[-1]]),float(a[ix[-2]])
    return int(ix[-1]),first,first-second

def visual_bank(refs):
    # Supplied isolated silhouettes are class templates, not stored batches.
    shapes=np.stack([normalize((np.asarray(z)[:,:,3]>120)&ink(np.asarray(z)))for z in refs])
    glyph=[]
    for n in range(10):
        im=Image.new('L',(86,86));pen=ImageDraw.Draw(im)
        pen.text((43,42),str(n),font=ImageFont.truetype('DejaVuSans-Bold.ttf',62),anchor='mm',fill=255)
        glyph.append(normalize(np.asarray(im)>128))
    return shapes,np.stack(glyph)

def marks(a):
    # Count orange connected components without consulting the printed digit.
    z=a[66:,137:].astype('i2')
    mask=(z[:,:,0]>150)&(z[:,:,1]<135)&(z[:,:,2]<92)
    found=0
    for yy,xx in zip(*np.nonzero(mask)):
        if not mask[yy,xx]:continue
        todo=[(int(yy),int(xx))];mask[yy,xx]=False;area=0
        while todo:
            y,x=todo.pop();area+=1
            for i,k in ((y-1,x),(y+1,x),(y,x-1),(y,x+1)):
                if 0<=i<mask.shape[0] and 0<=k<mask.shape[1] and mask[i,k]:
                    mask[i,k]=False;todo.append((i,k))
        if area>=30:
            require(105<=area<=220);found+=1
    return found

def pixels(a,bank):
    require(a.shape==(144,256,3))
    c,s,g=closest(bank[0],normalize(ink(a)))
    n,t,h=closest(bank[1],normalize(np.max(a[:66,137:],axis=2)<123))
    require(s>.87 and t>.87 and min(g,h)>.015 and marks(a)==n)
    return (c,n),min(s,t),min(g,h)

def png(raw,bank):
    require(raw[:8]==b'\x89PNG\r\n\x1a\n' and raw[-8:]==b'IEND\xaeB\x60\x82')
    with Image.open(io.BytesIO(raw)) as im:
        require(im.format=='PNG' and im.mode=='RGB' and im.size==(256,144) and im.n_frames==1)
        return pixels(np.asarray(im),bank)

def acoustic(x):
    x=np.asarray(x,dtype=np.float32)
    require(len(x)>1200 and float(np.max(np.abs(x)))>500)
    w=512;hop=165
    bins=np.fft.rfftfreq(w,1/22050)
    hz=700*(np.exp(np.linspace(np.log(1+65/700),np.log(1+7800/700),34))-1)
    mel=np.stack([np.maximum(0,np.minimum((bins-a)/(b-a),(c-bins)/(c-b)))for a,b,c in zip(hz,hz[1:],hz[2:])])
    frames=np.lib.stride_tricks.sliding_window_view(x,w)[::hop]*np.hanning(w)
    m=np.abs(np.fft.rfft(frames,axis=1))@mel.T
    feat=np.log1p(1300*m/(np.max(m)+1.e-7))
    scaled=np.stack([np.interp(np.linspace(0,len(u)-1,48),np.arange(len(u)),u)for u in feat.T],axis=0)
    scaled-=scaled.mean()
    return scaled.ravel()

def segment(x):
    hop=220
    z=x[:len(x)//hop*hop].reshape(-1,hop).astype(np.float32)
    amp=np.sqrt(np.mean(z*z,axis=1))
    bins=np.flatnonzero(amp>max(70,0.012*amp.max()))
    require(len(bins)>14)
    return bins,hop

def voice_bank(table):
    def single(x):
        hits,hop=segment(x)
        return acoustic(x[hits[0]*hop:(hits[-1]+1)*hop])
    return {k:tuple(np.stack([single(a)for a in group])for group in v)for k,v in table.items()}

def audio(x,bank):
    hits,hop=segment(x)
    split=int(np.argmax(np.diff(hits)))
    require(hits[split+1]-hits[split]>=23)
    a=x[hits[0]*hop:(hits[split]+1)*hop]
    b=x[hits[split+1]*hop:(hits[-1]+1)*hop]
    number,t,h=closest(bank[0],acoustic(a))
    cat,s,g=closest(bank[1],acoustic(b))
    require(s>.59 and t>.59 and min(g,h)>.045)
    return (cat,number),min(s,t),min(g,h)

def wav(raw,bank):
    require(raw[:4]==b'RIFF' and raw[8:12]==b'WAVE' and int.from_bytes(raw[4:8],'little')==len(raw)-8)
    with wave.open(io.BytesIO(raw),'rb')as f:
        require(f.getframerate()==22050 and f.getsampwidth()==2 and f.getnchannels()==1 and f.getcomptype()=='NONE')
        stream=np.frombuffer(f.readframes(f.getnframes()),'<i2')
    return audio(stream,bank)

def decode_video(raw):
    require(raw[4:8]==b'ftyp' and len(raw)<500000)
    with tempfile.TemporaryFile(dir=ROOT)as snd:
        command=['ffmpeg','-nostdin','-v','error','-xerror','-protocol_whitelist','pipe','-threads','1','-filter_threads','1',
            '-f','mov','-i','pipe:0','-map','0:v:0','-fps_mode','passthrough','-pix_fmt','rgb24','-threads','1',
            '-f','rawvideo','pipe:1','-map','0:a:0','-ar','22050','-ac','1','-f','s16le',f'pipe:{snd.fileno()}']
        job=subprocess.run(command,input=raw,capture_output=True,pass_fds=(snd.fileno(),),timeout=30)
        require(not job.returncode and len(job.stdout)==24*144*256*3)
        snd.seek(0)
        return np.frombuffer(job.stdout,'u1').reshape(24,144,256,3),np.frombuffer(snd.read(),'<i2')

def video(raw,vbank,abank):
    frames,speech=decode_video(raw)
    first,final=ink(frames[0]),ink(frames[-1])
    require(np.nonzero(final)[1].mean()-np.nonzero(first)[1].mean()>10 and final.sum()>1.65*first.sum())
    movement=np.mean(np.abs(np.diff(frames.astype('i2'),axis=0)),axis=(1,2,3))
    require(np.sum(movement>0.12)>=9)
    observations=[pixels(frames[i],vbank)for i in (16,19,23)]
    require(len({a[0]for a in observations})==1)
    amounts=[marks(frames[i])for i in (0,5,10,15,22)]
    require(amounts==sorted(amounts) and amounts[0]==0 and amounts[-1]==observations[0][0][1])
    return observations[-1],audio(speech,abank),int(np.sum(movement>0.12))
