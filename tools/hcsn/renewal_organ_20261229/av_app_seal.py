"""Full local run readback. Run only after both complete. Emit aggregate epochs, no pixels."""
from pathlib import Path
from hashlib import sha256
import os,sys,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_app_cases as env
import av_app_audit as audit


def main():
    src,out=(Path(x).resolve() for x in sys.argv[1:])
    audit.need((out/f'round_{env.N-1:02d}.json').is_file(),'wait for all commitments')
    obj=audit.inspect(src,out,audit.report(src))
    from av_app_rank import copy_test,PosteriorSelector,g
    from av_app_row import run
    engine=g.IntegerCheck()
    words=[]
    for k,mode in env.names():
        initial,_=env.schedule(k,mode)
        s=PosteriorSelector(initial,mode,engine=engine)
        words.append([copy_test(s)[1]])
    for t in range(env.N):
        data=json.loads((out/f'round_{t:02d}.json').read_bytes())
        for i,item in enumerate(data['record']['states']['posterior']):
            s=PosteriorSelector.restore(item['checkpoint'],engine,item['token'])
            restored,w=copy_test(s)
            audit.need(restored.round==t+1,'epoch')
            words[i].append(w)
    obj['checkpoint_digests']=[sha256(b''.join(w.to_bytes(8,'big',signed=True) for w in history)).hexdigest()
                               for history in words]
    obj['native_row_witness']=env.pin(run(g.h.CarryNative()))
    audit.need(obj['native_row_witness']==env.pin(json.loads((ROOT/'av_app_row.json').read_bytes())),'native row')
    return obj


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,separators=(',',':')))
