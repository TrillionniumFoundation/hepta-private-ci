"""Development-only sanity check on the fixed two styles and the five old impostors."""
import os,sys,json,time
from pathlib import Path
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[key]='1'
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_digits_vosk as speech
import av_cmn_observe as obs
import av_cmn_source as gen
import av_cmn_plans as plans
import av_cmn_rule as band

def probe(root,elf,where):
    start=time.perf_counter()
    h=obs.hia(root,elf)
    s=obs.external.Synth()
    plans.verified(s)
    v=speech.Vosk(where);data={}
    direct=gen.source()
    try:
        for mode in ('parent','edited','verified','old','known_outside'):
            z=[]
            for k,(pitch,speed) in enumerate(((53,167),(61,181))):
                for i,ch in enumerate('天猫书山水' if mode=='known_outside' else speech.DIGITS):
                    if mode in ('parent','edited'):
                        x=gen.samples(direct,h,i,k,False,mode=='edited')
                    else:
                        voice='cmn' if mode=='old' else plans.VALID
                        x=obs.transfer(s.speak(ch,voice,pitch,speed),s.rate)
                    d,c,_=v.read(x,'digits')
                    raw,_,_=v.read(x,'open')
                    b=band.classify(x)
                    z.append((i if mode!='known_outside' else 10,raw,d,d if c>=.8 else 10,d if b==d else 10))
            a=list(zip(*z))
            out={}
            for key,vals in zip(('open','digits','digits80','digits_band'),a[1:]):
                right=sum(x==y and x<10 for x,y in zip(a[0],vals))
                abstain=sum(x==10 for x in vals)
                out[key]=[right,len(z)-right-abstain,abstain]
            data[mode]=out
        return dict(arms=data,word_ids=v.vocab,calls=h.calls,elapsed_s=time.perf_counter()-start)
    finally:v.close()
if __name__=='__main__':print(json.dumps(probe(*map(Path,sys.argv[1:])),sort_keys=True))
