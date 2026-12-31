"""Secondary replay of the previous 0/32 failure. This is seen material, not a holdout."""
from tempfile import TemporaryDirectory
from hashlib import sha256
import json
import dual
from cards import HERE,phrase
from tasks import tasks
from assess import heads,signals,metrics,require
from listen import Listener


def run():
    dual.verify()
    pages,_=dual.pages()
    h=heads(pages['parent'])
    known=list(tasks(True))
    rows={k:[] for k in ('old','both','new','instant')}
    signatures={k:sha256() for k in rows}
    with TemporaryDirectory(dir=HERE/'.scratch') as work:
        ear=Listener(work)
        for wire,t in known:
            packet=signals(h,wire)
            for key,logs in rows.items():
                signatures[key].update(packet[key].tobytes())
                logs.append(ear.decode(packet[key],'wide',16000))
    # Only after scoring, check the old published failure transcripts.
    old=json.loads((HERE.parent/'joint_signal/PARENT.json').read_bytes())
    ref=[phrase(t) for w,t in known]
    pairs=old['metrics']['recognition']['wide']['all_errors']
    require(pairs==[list(v) for v in zip(ref,rows['old'],strict=True)])
    return dict(test='previously seen',reference=ref,text=rows,
                pcm={k:v.hexdigest() for k,v in signatures.items()},metrics=metrics(known,rows))


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=1))
