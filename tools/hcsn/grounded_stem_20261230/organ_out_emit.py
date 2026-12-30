"""Offline UTF-8, spoken WAV, visible PNG and animated PNG receipt renderer."""
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import wave
from PIL import Image,ImageDraw,ImageFont
from organ_out_voice import RATE,speak
from organ_out_cell import KEYS,need

# Input is exactly the one decoded physical state. There are no per-channel decision inputs.
WORDS={
  1:('cmn','离线核对。','编号 {}，版本 {}。',('数值求和。','文本行数。'),
     ('核对一致。','结果不符。','回执已撤销。')),
  2:('en-us','Offline check.','Receipt {}, version {}.',('Sum of values.','Line count.'),
     ('Values match.','Mismatch found.','Receipt withdrawn.')),
  3:('es','Comprobación local.','Recibo {}, versión {}.',('Suma de valores.','Número de líneas.'),
     ('Valores iguales.','Hay una diferencia.','Recibo anulado.'))}
COLORS={1:'#04664f',2:'#a33825',3:'#4e459b'}
FONTS=Path('/usr/share/fonts/opentype/noto')


@lru_cache(maxsize=8)
def font(size,weight):
    return ImageFont.truetype(str(FONTS/('NotoSansCJK-'+weight+'.ttc')),size,index=2)


def lines(state):
    lang,task,number,version,result=state
    need(all(type(v) is int for v in state) and state[:3] in KEYS and
         (version,result) in ((1,1),(1,2),(2,3)),'not a receipt state')
    voice,topic,tag,task_words,states=WORDS[lang]
    return voice,(topic,tag.format(number,version),task_words[task-1],states[result-1])


def audio(voice,utterance):
    pcm=speak(voice,utterance)
    out=BytesIO()
    with wave.open(out,'wb') as f:
        f.setparams((1,2,RATE,0,'NONE',''))
        f.writeframes(pcm)
    return out.getvalue()


def frame(parts,result,stage):
    canvas=Image.new('RGB',(900,368),'#e9eef3')
    pen=ImageDraw.Draw(canvas)
    pen.rounded_rectangle((18,16,881,351),radius=22,fill='#ffffff')
    pen.rounded_rectangle((50,161,848,248),radius=13,fill=COLORS[result])
    topic,identifier,job,decision=parts
    for x,y,s,size,weight,color in (
        (58,43,topic,24,'Regular','#34455b'),(58,94,job,38,'Bold','#13263e'),
        (133,184,decision,38,'Bold','#ffffff'),(58,272,identifier,25,'Regular','#34455b')):
        pen.text((x,y),s,anchor='lt',font=font(size,weight),fill=color)
    pen.ellipse((71,183,115,227),outline='white',width=3)
    if result==1:
        pen.line([(81,205),(90,214),(105,195)],fill='white',width=4)
    elif result==2:
        pen.line((93,193,93,208),fill='white',width=4)
        pen.ellipse((90,212,96,218),fill='white')
    else:
        pen.line((80,205,106,205),fill='white',width=4)
    for k in range(3):
        x=59+266*k
        pen.rounded_rectangle((x,321,x+251,326),radius=2,fill=COLORS[result] if k<stage else '#dee3eb')
    return canvas


def image_bytes(picture):
    out=BytesIO()
    picture.save(out,format='PNG')
    return out.getvalue()


def video_bytes(frames):
    out=BytesIO()
    frames[0].save(out,format='PNG',save_all=True,append_images=frames[1:],loop=1,
                   duration=[500]*len(frames),disposal=0,blend=0)
    return out.getvalue()


def accessible(language,parts):
    locale=('zh-CN','en-US','es-ES')[language-1]
    heading,*body=parts
    html=(f'<section lang="{locale}" role="status" aria-live="polite" aria-atomic="true">'
          f'<h2>{heading}</h2>'+''.join(f'<p>{line}</p>' for line in body)+'</section>')
    return html.encode('utf8')


def render(state):
    voice,parts=lines(state)
    text='\n'.join(parts)+'\n'
    frames=[frame(parts,state[-1],i) for i in (1,2,3)]
    return dict(text=accessible(state[0],parts),audio=audio(voice,text),image=image_bytes(frames[-1]),
                video=video_bytes(frames))


def release(bundle,budget,guard):
    need(set(bundle)=={'text','audio','image','video'} and
         all(type(v) is bytes and v for v in bundle.values()),'incomplete bundle')
    sizes=[len(bundle[k]) for k in ('text','audio','image','video')]
    balance=guard.remaining(budget,sizes)
    return dict(bundle),balance
