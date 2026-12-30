"""Frozen projection-only test. No playback, actual bookings or release tokens."""
from functools import lru_cache
from pathlib import Path
import subprocess, re, sys, json, hashlib
from receipt_pixel import COLS,read_page
HERE=Path(__file__).resolve().parent
VOICES=('awb','kal','kal16')
DIGITS=('zero','one','two','three','four','five','six','seven','eight','nine')
NEG=('reject','hold','cancel','draft','done','send','previous','no')
OTHER=('stop','deny','delete','undo','never','revise','unknown','wait')
SHAPE=(3,4,5,3,3,3)
def group(row):
    return [row[c] for c in COLS]

def word(i,v):
    if i==0 and re.fullmatch('D[0-9]{3}',v):
        return v[1:]
    if i==1 and re.fullmatch('[0-9]{2}-[0-9]{2}',v):
        return v.replace('-','')
    if i>=2 and v=='-':
        return '0'*SHAPE[i]
    if i==2 and re.fullmatch('[0-9]{2}:[0-9]{2}',v):
        return '1'+v.replace(':','')
    if i>=3 and re.fullmatch('[1-9][0-9]?',v):
        return '1'+v.zfill(2)
    raise ValueError('outside projection alphabet')

def encode(rows):
    return [[word(i,s) for i,s in enumerate(row)] for row in rows]

def summary(truth,out):
    def count(x,y):
        return 'correct' if x==y else 'reject' if '?' in y else 'wrong'
    if len(truth)!=len(out):
        raise ValueError('dropped records')
    ans={}
    for unit in ['field','row']:
        a=[(x,y) for u,v in zip(truth,out,strict=True)
           for x,y in (zip(u,v,strict=True) if unit=='field' else [(' '.join(u),' '.join(v))])]
        ans[unit]={key:sum(count(x,y)==key for x,y in a) for key in ('correct','reject','wrong')}
    ans['wrong_symbols_including_partial']=sum(
        len(a)!=len(b) or any(y!='?' and x!=y for x,y in zip(a,b))
        for u,v in zip(truth,out,strict=True) for a,b in zip(u,v,strict=True))
    return ans

@lru_cache(None)
def speak(text,voice):
    if voice not in VOICES or text not in DIGITS+NEG+OTHER:
        raise ValueError('unsupported')
    return subprocess.check_output(['ffmpeg','-nostdin','-hide_banner','-loglevel','error',
       '-filter_threads','1','-f','lavfi','-i',f'flite=text={text}:voice={voice}',
       '-ac','1','-ar','16000','-f','s16le','pipe:1'],stdin=subprocess.DEVNULL,timeout=15)

def hear(bank,inputs):
    # Cache by PCM equality, including across voices only when byte-identical.
    from receipt_audio import recognize
    values=[]
    for x in inputs:
        if x not in bank:
            d,_=recognize(x)
            bank[x]='?' if d is None else str(d)
        values.append(bank[x])
    return ''.join(values)

def acoustics(encoded):
    ret={}
    for voice in VOICES:
        bank={}
        inp=[speak(w,voice) for w in DIGITS+NEG+OTHER]
        words=hear(bank,inp)
        records=[[hear(bank,[speak(DIGITS[int(d)],voice) for d in block])
                  for block in row] for row in encoded]
        ret[voice]=dict(pcm_sha256=[hashlib.sha256(b).hexdigest() for b in inp],
          symbols=words,digit_hits=sum(str(i)==s for i,s in enumerate(words[:10])),
          digit_omits=words[:10].count('?'),negative_accepts=8-words[10:18].count('?'),
          unrelated_accepts=8-words[18:].count('?'),records=records,summary=summary(encoded,records))
    return ret

def optics(case):
    import fitz
    from visible_calc import export_case,visible_rows
    values={}
    with export_case(case,HERE) as (path,layout),fitz.open(path) as doc:
        if len(doc)!=1:
            raise ValueError('geometry')
        for zoom in (4,2,6):
            y,o=read_page(doc[0],layout['cells'],zoom,zoom==4)
            values['ink'+str(zoom)]=y
            if o:
                values['ocr4']=o
    truth=[group(r) for r in visible_rows(case,HERE)[1:]]
    return dict(records=values,summary={k:summary(truth,v) for k,v in values.items()},
                expected=truth)

def run():
    import fitz, numpy as np
    out={'fitz':fitz.__version__,'numpy':np.__version__}
    for exe,flag in [('ffmpeg','-version'),('tesseract','--version')]:
        out[exe]=subprocess.check_output([exe,flag]).decode().splitlines()[0]
    for case in ('synthetic','next'):
        out[case]=optics(case)
    truth=encode(out['next']['expected'])
    out.update(packets=truth,audio=acoustics(truth))
    return out

if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,separators=(',',':')))
