"""Render literal draft pairs. All clips are private CPU-only outputs."""
import os,io,subprocess,wave,tempfile
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import ctypes as c,ctypes.util, numpy as np
class Synth:
    def __init__(self):
        self.lib=L=c.CDLL(ctypes.util.find_library("espeak-ng"))
        L.espeak_Initialize.argtypes=[c.c_int,c.c_int,c.c_char_p,c.c_int]
        self.rate=L.espeak_Initialize(2,0,None,0)
        self.buf=[]
        @c.CFUNCTYPE(c.c_int,c.POINTER(c.c_short),c.c_int,c.c_void_p)
        def cb(w,n,e):
            if w and n>0:self.buf.append(c.string_at(w,n*2))
            return 0
        self.cb=cb
        L.espeak_SetSynthCallback(cb)
        L.espeak_SetVoiceByName.argtypes=[c.c_char_p]
        L.espeak_Synth.argtypes=[c.c_char_p,c.c_size_t,c.c_uint,c.c_int,c.c_uint,c.c_uint,c.c_void_p,c.c_void_p]
        L.espeak_Info.restype=c.c_char_p
        self.version=L.espeak_Info(None).decode()
    def speak(self,s,lang='en-us',pitch=50,speed=158):
        L=self.lib
        if L.espeak_SetVoiceByName(lang.encode())!=0:raise ValueError("voice unavailable")
        if L.espeak_SetParameter(1,speed,0) or L.espeak_SetParameter(3,pitch,0):raise ValueError('voice parameter')
        b=s.encode('utf-8')+b'\0';self.buf.clear()
        if L.espeak_Synth(b,len(b),0,1,0,1,None,None):raise ValueError('synthesis failed')
        return np.frombuffer(b''.join(self.buf),dtype='<i2').copy()

ROOT=Path(__file__).resolve().parent
W,H,RATE,FPS,FRAMES=256,144,22050,8,24
FONT=ImageFont.truetype('DejaVuSans-Bold.ttf',58)
EN=('T-shirt/top','Trouser','Pullover','Dress','Coat','Sandal','Shirt','Sneaker','Bag','Ankle boot')
CN=('短袖上衣','长裤','套头衫','连衣裙','外套','凉鞋','衬衫','运动鞋','包','短靴')
NAMES={'en-us':('tee shirt top','trousers','pullover','dress','coat','sandal','buttoned shirt','sneaker','bag','ankle boot'),
       'cmn':CN}
NUMS={'en-us':'zero one two three four five six seven eight nine'.split(),'cmn':'零一二三四五六七八九'}
def english(c,n):return f'Local draft for {EN[c]} with a quantity of {n}.'.encode()
def chinese(c,n):return f'本地草稿，{CN[c]}，数量为{NUMS["cmn"][n]}。'.encode()
def trim(x):
    idx=np.flatnonzero(np.abs(x.astype(np.int32))>170)
    if len(idx)<100:raise ValueError('silent voice')
    return x[max(0,int(idx[0])-400):int(idx[-1])+400]

def tokens(s,pitch=51,rate=166):
    return {lang:tuple(tuple(trim(s.speak(t,lang,pitch,rate))for t in words)for words in (NUMS[lang],NAMES[lang]))
        for lang in ('en-us','cmn')}

def spoken(table,lang,category,quantity):
    digits,items=table[lang]
    a=np.concatenate((np.zeros(RATE//10,'<i2'),digits[quantity],np.zeros(RATE*36//100,'<i2'),
                     items[category],np.zeros(RATE//6,'<i2')))
    if len(a)>RATE*FRAMES//FPS:raise ValueError('speech longer than clip')
    buf=io.BytesIO()
    with wave.open(buf,'wb')as w:
        w.setnchannels(1);w.setframerate(RATE);w.setsampwidth(2);w.writeframes(a.astype('<i2').tobytes())
    return buf.getvalue()

def garment(c,tint):
    icon=Image.new('RGBA',(100,100))
    pen=ImageDraw.Draw(icon)
    ink=tint
    light=(211,246,243)
    white=(0,0,0,0)
    def shape(points):pen.polygon(points,fill=ink)
    def seam(points,width=3):pen.line(points,fill=light,width=width,joint='curve')
    if c in (0,2,4,6):
        if c in (0,6):
            shape([(26,11),(38,8),(62,8),(74,11),(98,31),(83,50),(74,43),(75,89),(25,89),(26,43),(17,50),(2,31)])
        else:
            shape([(24,12),(37,7),(63,7),(76,12),(87,24),(98,76),(82,82),(72,45),(75,91),(25,91),(28,45),(18,82),(2,76),(13,24)])
        if c in (0,2):
            pen.pieslice((37,-2,63,24),0,180,fill=white)
            pen.arc((34,-5,66,27),0,180,fill=light,width=3)
            seam([(31,83),(69,83)])
        else:
            pen.polygon([(35,7),(65,7),(50,40 if c==4 else 26)],fill=white)
            seam([(50,30),(50,88)],4)
            seam([(34,10),(28,25),(39,22),(48,33)])
            seam([(66,10),(72,25),(61,22),(52,33)])
            for y in (42,56,70):pen.ellipse((43,y,46,y+3),fill=light)
            if c==6:seam([(55,40),(67,40),(67,51),(61,55),(55,51),(55,40)],2)
            else:seam([(30,52),(70,52)],6);seam([(32,69),(43,64)]);seam([(57,64),(68,69)])
    if c==1:
        shape([(27,5),(73,5),(81,95),(57,95),(50,43),(43,95),(19,95)])
        seam([(29,15),(71,15)]);seam([(50,15),(50,31)])
        seam([(28,28),(39,17)]);seam([(72,28),(61,17)])
    if c==3:
        shape([(32,6),(40,6),(43,17),(57,17),(60,6),(68,6),(68,28),(61,42),(91,91),(9,91),(39,42),(32,28)])
        seam([(39,41),(61,41)],5);seam([(25,85),(75,85)])
    if c==4:seam([(20,76),(12,74)]);seam([(80,76),(89,74)])
    if c==5:
        pen.rounded_rectangle((6,63,94,80),8,fill=ink)
        pen.line([(12,64),(17,30),(32,34),(46,65)],fill=ink,width=10,joint='curve')
        pen.arc((51,39,88,91),180,360,fill=ink,width=11)
        seam([(12,74),(87,74)])
    if c==7:
        shape([(8,36),(21,46),(34,42),(43,32),(66,52),(89,58),(95,67),(95,79),(6,79)])
        seam([(9,69),(91,69)],4);seam([(42,43),(35,51)]);seam([(49,49),(41,56)])
        seam([(55,54),(48,61)])
    if c==8:
        pen.arc((26,8,74,57),180,360,fill=ink,width=10)
        pen.rounded_rectangle((12,31,88,90),9,fill=ink)
        seam([(18,44),(50,63),(82,44)])
        pen.rounded_rectangle((43,55,57,68),3,fill=light)
    if c==9:
        shape([(10,12),(46,12),(48,44),(66,55),(86,57),(94,67),(94,81),(50,81),(34,73),(33,87),(10,87)])
        seam([(14,23),(42,23)]);seam([(18,32),(18,67),(31,67)])
        seam([(48,73),(88,73)])
    return icon

def icon_set(tint=(17,80,102)):
    return [garment(c,tint) for c in range(10)]

def picture(icons,c,n,frame=23):
    # A moving pictogram and a one-at-a-time counter, followed by a stable
    # final view. The classifier sees the rendered pixels, never these IDs.
    t=min(1.0,frame/15)
    travel=1-(1-t)**3
    num=min(n,int(t*(n+1)))
    im=Image.new('RGB',(W,H),(251,249,243))
    pen=ImageDraw.Draw(im)
    pen.rounded_rectangle((5,7,126,136),16,fill=(221,239,238))
    pen.rounded_rectangle((132,7,250,136),16,fill=(250,232,210))
    pen.rounded_rectangle((16,123,114,127),2,fill=(178,207,206))
    pen.rounded_rectangle((16,123,18+round(96*t),127),2,fill=(40,116,129))
    size=round(67+34*travel)
    ico=icons[c].resize((size,size),Image.Resampling.LANCZOS)
    im.paste(ico,(round(47+19*travel)-size//2,round(54+13*travel)-size//2),ico)
    pen.text((191,39),str(num),font=FONT,anchor='mm',fill=(39,39,52))
    for i in range(9):
        x=164+27*(i%3);y=78+19*(i//3)
        pen.ellipse((x-7,y-7,x+7,y+7),fill=(212,88,26) if i<num else (230,208,183))
    return im

def png(icons,c,n):
    out=io.BytesIO();picture(icons,c,n).save(out,'PNG',compress_level=3);return out.getvalue()

def clip(icons,c,n,speech,still=False):
    frames=b''.join(picture(icons,c,n,23 if still else i).tobytes()for i in range(FRAMES))
    with tempfile.TemporaryFile(dir=ROOT) as wav:
        wav.write(speech);wav.seek(0)
        cmd=['ffmpeg','-nostdin','-v','error','-threads','1','-filter_threads','1','-f','rawvideo',
          '-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','pipe:0','-f','wav','-i',f'pipe:{wav.fileno()}',
          '-map','0:v:0','-map','1:a:0','-c:v','libx264','-profile:v','main','-preset','veryfast','-bf','0',
          '-crf','14','-threads','1','-pix_fmt','yuv420p','-g',str(FRAMES),'-c:a','aac','-b:a','64k',
          '-movflags','empty_moov+frag_keyframe+default_base_moof','-f','mp4','pipe:1']
        p=subprocess.run(cmd,pass_fds=(wav.fileno(),),input=frames,capture_output=True,timeout=30)
        if p.returncode:raise RuntimeError('video encoding')
        return p.stdout

def products(icons,voices,c,n):
    english_voice=spoken(voices,'en-us',c,n)
    return (english(c,n),chinese(c,n),png(icons,c,n),english_voice,spoken(voices,'cmn',c,n),
            clip(icons,c,n,english_voice))
