"""Verify audio against the frozen PCM hashes, then test the masked legacy HIA reader."""
from pathlib import Path
import sys,json,hashlib,copy
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from cold import Reader,epc_view,resonance,require,sha
from capsule import START,END,unwrap,pack
from measure import cut,signal,channel,phrase
from delivery import CHUNK


def compare(q,rows):
    n={}
    digest=hashlib.sha256()
    for task,arm,line,expected,extra in rows:
        if arm!='manual' and arm!='reverse':continue
        if task=='cancel':
            digits,stop=extra
            x=q.render(q.bank.indices('hypothesis',digits))
            require(stop%CHUNK==0)
            x=np.concatenate((x[:stop],q.render(q.bank.indices('withdrawn'))))
        else:
            v=q
            if task in ('tight','slow','no_air'):
                v=copy.deepcopy(q)
                if task=='tight':
                    v.speech.pace*=1.18
                    v.speech.gap*=.6
                if task=='slow':
                    v.speech.pace*=.84
                    v.speech.gap*=1.3
                if task=='no_air':
                    v.speech.fric=0.
            x=v(line)
            if task=='isolated':x=cut(x)
            if task=='noise':x=channel(x,n.get(task,0))
            if arm=='reverse':x=x[::-1]
        require(signal(x)==expected)
        digest.update(x.tobytes())
        key='reverse' if arm=='reverse' else task
        n[key]=n.get(key,0)+1
    require(sum(n.values())==283)
    return dict(total=sum(n.values()),counts=n,digest=digest.hexdigest())


def replay(folder,out,signals):
    blocked={'chosen','edits','adjust','last','nasal','embed'}
    require(not blocked.intersection(sys.modules))
    resonance.TIME.clear()
    resonance.SHIFT.clear()
    sys.path.insert(0,str(D.parent/'joint_emit'))
    from tasks import physical,CLOCK,FIELDS
    from consume import Emitter
    pin=json.loads((D/'SAV1.json').read_text())
    page34=physical(folder/'34.f32',34,CLOCK)
    page37=physical(out/'sav1.f32',37,pin)
    require(not blocked.intersection(sys.modules))
    q=Reader(page34,page37,pin,pin)
    raw=signals.read_bytes()
    require(sha(raw)=='c544dd8980f96180fe9cd525614c8436464ce4e2fcbc4a7886b7107ba28d348b')
    data=compare(q,json.loads(raw))
    prior=FIELDS['versions'][1]
    masked=epc_view(page37,pin,prior)
    require(masked==physical(folder/'6.f32',37,prior))
    old={'34':CLOCK['page'],'37':prior['page'],'weight':prior['weight']}
    try:Emitter(page34,page37,old)
    except ValueError:pass
    else:raise RuntimeError('unmasked identity admitted')
    scripts=Emitter(page34,masked,old)
    allowed=json.loads((D.parent/'joint_emit/ALLOW.json').read_text())
    items=0
    for k,i in scripts.dictionary.items():
        code,gap=scripts.generate(k.lstrip(bytes(1)).decode('utf8'))
        require([len(code),sha(code)]==allowed[i][:2] and gap==128)
        items+=1
    bad=0
    for offset in [START,START+1,START+9,pin['stop']-1,pin['stop'],END-1]:
        variant=bytearray(pack(page37));variant[offset]^=1
        try:unwrap(variant)
        except ValueError:bad+=1
    require(bad==6)
    require(not blocked.intersection(sys.modules))
    data.update(epc_source_checks=items,epc_prior_mask_exact=True,
        old_reader_refused=True,damaged_packets_rejected=bad,
        authoring_modules_loaded=[],projection_pages=[sha(page34),sha(page37)])
    return data

if __name__=='__main__':
    print(json.dumps(replay(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
