"""Closed-vocabulary receiver. No imports from the cell, sender or task fixture."""
from functools import lru_cache
from io import BytesIO
import itertools
from pathlib import Path
import wave
from xml.etree import ElementTree as ET
import numpy as np
from PIL import Image,ImageFont,ImageDraw
from organ_out_voice import speak

# Separate receiving vocabulary and field grammar. Same public fonts and speech engine.
LABELS=[
 ('离线核对。',('数值求和。','文本行数。'),('核对一致。','结果不符。','回执已撤销。'),'编号 {n}，版本 {v}。'),
 ('Offline check.',('Sum of values.','Line count.'),('Values match.','Mismatch found.','Receipt withdrawn.'),
  'Receipt {n}, version {v}.'),
 ('Comprobación local.',('Suma de valores.','Número de líneas.'),
  ('Valores iguales.','Hay una diferencia.','Recibo anulado.'),'Recibo {n}, versión {v}.')]
STATES=tuple((l,j,i,2 if status==3 else 1,status)
             for l,j,i,status in itertools.product((1,2,3),(1,2),(1,2),(1,2,3)))
PIGMENT={1:(4,102,79),2:(163,56,37),3:(78,69,155)}
INK=(52,69,91)
PAPER=(255,255,255)


def require(ok,message):
    if not ok:
        raise ValueError(message)


def expected(s):
    lang,job,num,version,result=s
    topic,tasks,states,number=LABELS[lang-1]
    return topic,number.format(n=num,v=version),tasks[job-1],states[result-1]


def unique(matches):
    candidates=list(matches)
    require(len(candidates)==1,'no unique interpretation')
    return candidates[0]


def read_text(raw):
    require(len(raw)<=1024 and b'<!' not in raw and b'<?' not in raw and b'&' not in raw,'markup')
    root=ET.fromstring(raw.decode('utf8',errors='strict'))
    require(root.tag=='section' and root.text is None and [x.tag for x in root]==['h2','p','p','p']
            and all(not x.attrib and not len(x) and not x.tail for x in root),'structure')
    lines=tuple(x.text for x in root)
    parsed=unique(s for s in STATES if expected(s)==lines)
    require(root.attrib=={'lang':('zh-CN','en-US','es-ES')[parsed[0]-1],'role':'status',
                          'aria-live':'polite','aria-atomic':'true'},'accessibility')
    return parsed


@lru_cache(maxsize=128)
def glyphs(text,size,bold,background,ink):
    font_path=Path('/usr/share/fonts/opentype/noto/NotoSansCJK-'+('Bold' if bold else 'Regular')+'.ttc')
    typeface=ImageFont.truetype(str(font_path),size,index=2)
    tile=Image.new('RGB',(700,52),background)
    ImageDraw.Draw(tile).text((0,0),text,font=typeface,anchor='lt',fill=ink)
    return tile.tobytes()


def parse_pixels(image,stage):
    require(image.size==(900,368) and image.mode=='RGB','bad image shape')
    def crop(x,y):
        return image.crop((x,y,x+700,y+52)).tobytes()
    topic,identifier,task,status=crop(58,43),crop(58,272),crop(58,94),crop(133,184)
    language=unique(i for i,labels in enumerate(LABELS,1)
                    if topic[:700*45*3]==glyphs(labels[0],24,False,PAPER,INK)[:700*45*3])
    _,jobs,statuses,ref=LABELS[language-1]
    job=unique(k for k,label in enumerate(jobs,1) if task==glyphs(label,38,True,PAPER,(19,38,62)))
    verdict=unique(k for k,label in enumerate(statuses,1) if status==glyphs(label,38,True,PIGMENT[k],PAPER))
    version=2 if verdict==3 else 1
    number=unique(k for k in (1,2) if identifier[:700*45*3]==
                  glyphs(ref.format(n=k,v=version),25,False,PAPER,INK)[:700*45*3])
    require(image.getpixel((58,206))==PIGMENT[verdict],'status strip')
    expected_marks={1:((90,213),(83,205)),2:((93,201),(93,216)),3:((81,205),(103,205))}
    for x,y in expected_marks[verdict]:
        require(image.getpixel((x,y))==PAPER,'decision icon')
    for i in range(3):
        require(image.getpixel((100+266*i,323))==(PIGMENT[verdict] if i<stage else (222,227,235)),
                'stage order')
    return language,job,number,version,verdict


@lru_cache(maxsize=128)
def read_graphic(raw,animated):
    require(raw.endswith(b'\x00\x00\x00\x00IEND\xaeB\x60\x82'),'incomplete PNG')
    with Image.open(BytesIO(raw),formats=['PNG']) as im:
        count=3 if animated else 1
        require(im.n_frames==count and im.size==(900,368),'frame count')
        decoded=[]
        for i in range(count):
            im.seek(i)
            if animated:
                require(im.info.get('duration')==500 and im.info.get('loop')==1,'cadence')
            decoded.append(parse_pixels(im,i+1 if animated else 3))
    require(len(set(decoded))==1,'different frame contents')
    return decoded[0]


def fingerprint(pcm):
    wave_data=np.frombuffer(pcm,dtype='<i2').astype(np.float64)/32768.
    require(22050<len(wave_data)<330750 and np.mean(wave_data**2)>1e-6,'silent or malformed speech')
    windows=np.lib.stride_tricks.sliding_window_view(wave_data,441)[::220]
    spec=np.abs(np.fft.rfft(windows*np.hanning(441)))[:,:180].reshape(len(windows),30,6).mean(axis=2)
    features=np.log1p(3*spec)
    # Normalize time to 192 frames. Neither byte size nor the WAV header selects a phrase.
    grid=np.linspace(0,len(features)-1,192)
    z=np.column_stack([np.interp(grid,np.arange(len(features)),band) for band in features.T]).ravel()
    return z/np.linalg.norm(z)


@lru_cache(maxsize=1)
def bank():
    references=[]
    for s in STATES:
        words='\n'.join(expected(s))+'\n'
        references.append(fingerprint(speak(('cmn','en-us','es')[s[0]-1],words)))
    return np.array(references)


@lru_cache(maxsize=128)
def read_speech(raw):
    require(raw[:4]==b'RIFF' and int.from_bytes(raw[4:8],'little')+8==len(raw),'bad WAV')
    with wave.open(BytesIO(raw),'rb') as f:
        require((f.getnchannels(),f.getsampwidth(),f.getframerate(),f.getcomptype())==
                (1,2,22050,'NONE'),'unsupported audio')
        pcm=f.readframes(f.getnframes())
        require(len(pcm)==2*f.getnframes(),'incomplete PCM')
    similarity=bank()@fingerprint(pcm)
    best,runner=np.argsort(similarity)[-2:][::-1]
    require(similarity[best]>=.995 and similarity[best]-similarity[runner]>=.002,'uncertain speech')
    return STATES[best]


def decode(bundle):
    require(type(bundle) is dict and set(bundle)=={'text','image','audio','video'},'missing route')
    require(all(type(v) is bytes and 0<len(v)<=1048576 for v in bundle.values()),'bad payload size')
    states=[read_text(bundle['text']),read_graphic(bundle['image'],False),read_graphic(bundle['video'],True),
            read_speech(bundle['audio'])]
    require(len(set(states))==1,'mixed receipts')
    return states[0]


class Ledger:
    """Trusted local expectation binds content. No claim of authentication."""
    def __init__(self):
        self.last={}

    def accept(self,bundle,intent):
        state=decode(bundle)
        require(type(intent) is tuple and all(type(x) is int for x in intent) and state==intent,
                'wrong receipt for the local operation')
        key=state[:3]
        old=self.last.get(key)
        require((old is None and state[3]==1) or (old is not None and old[3]==1 and state[3:]==(2,3)),
                'replay, rollback or orphan withdrawal')
        self.last[key]=state
        return state
