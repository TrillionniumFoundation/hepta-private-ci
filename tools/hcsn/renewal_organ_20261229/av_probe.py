"""Offline paired evaluation for the programmable pitch / icon circuit."""
from pathlib import Path
from random import Random
from collections import Counter
import sys, os, json, tempfile
from hashlib import sha256
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import pixel_cycle_app as a
import av_bind as b
import tone_cases as g
import numpy as np

check=b.require
SEED=893414507


def audio(rng,keys,mode='aligned'):
    samples=[]
    for k in keys:
        if samples:
            samples.append(g.silence(int(rng.integers(3,8)),rng,False))
        samples.append(g.tone(rng,k,int(rng.integers(4,10)),mode))
    return g.pcm(np.concatenate(samples))


def capsule(w):
    # Send only row coefficients and column indices to the receiving cell.
    raw=json.dumps(w,separators=(',',':')).encode()
    return tuple(tuple(v) for v in json.loads(raw))


def teach(e,bank,panel,table,rng,gen,hidden):
    current=b.BLANK
    versions=[]
    ordinary={}
    for key in rng.sample([k for k in range(7) if k!=hidden],6):
        panel.arrange(a.layout(rng,panel.theme))
        panel.select(table[key],"demo")
        wav=audio(gen,[key])
        pixels=panel.image()
        decoded=b.tones.analyze(wav,bank,e)
        selected,_=a.model.scan(e,pixels)
        check(decoded["accepted"] and selected in range(1,8),"ordinary evidence")
        ordinary[decoded["events"][0][0]]=selected
        current=b.observe(e,bank,current,wav,pixels)
        check(b.observe(e,bank,current,wav,pixels)==current,"idempotence")
        versions.append(b.pin(current))
    check(len(set(versions))==6,"six writes")
    new=b.close(e,current)
    # Fault injections must not modify the candidate.
    mark=b.pin(new)
    try:
        b.write(e,new,0,table[1])
    except ValueError:
        pass
    else:
        raise AssertionError("contradiction accepted")
    check(b.pin(new)==mark,"rollback")
    extra_key,=set(range(7))-ordinary.keys()
    extra_icon,=set(range(1,8))-set(ordinary.values())
    ordinary[extra_key]=extra_icon
    return capsule(current),capsule(new),versions+[mark],ordinary


def execute(panel,plan,trial,name,preview=True):
    if plan is None:
        return 0
    face,point,_=plan
    panel.trial=trial
    # The application controls this preview. It can be queried without a click.
    if preview:
        actual=panel.childAt(a.QPoint(*point))
        if not isinstance(actual,a.Key) or actual.semantics!=face:
            return 0
    panel.act_xy(name,point)
    rows=panel.log.execute("SELECT output FROM clicks WHERE t=? AND role=?",(trial,name)).fetchall()
    check(len(rows)==1,"click count")
    return rows[0][0]


def run():
    app=a.QApplication(["local"])
    check(app.platformName()=="offscreen","private Qt")
    conn=a.sqlite3.connect(':memory:')
    a.configure_db(conn)
    e=a.h.CarryNative()
    bank=b.tones.Weights()
    check(b.tones.ROOT==ROOT/"results"/"tone" and Path(g.__file__).parent==b.tones.ROOT,"released audio modules")
    results=Counter()
    flows=sha256()
    examples=[]
    for block in range(4):
        base=Random(SEED+100*block).sample(range(1,8),7)
        hidden=(block*5+1)%7
        common={}
        for shift in range(7):
            table=tuple(1+(v-1+shift)%7 for v in base)
            teach_rng=Random(SEED+block+11*shift)
            teach_audio=np.random.default_rng(SEED+block+17*shift)
            source=a.Panel(1-block%2,212,conn)
            partial,new,history,ordinary=teach(e,bank,source,table,teach_rng,teach_audio,hidden)
            source.close()
            check(all(b.projection(e,new,k)==table[k] for k in range(7)),"reconstruction")
            check(all(b.projection(e,b.BLANK,k)==0 for k in range(7)),"intact parent")
            results["children"]+=1
            if block==0 and shift==0:
                examples.append(dict(direct_row_patch=new,partial=partial,versions=history))
            # Identical test inputs for each of the seven candidate dictionaries.
            rng=Random(SEED+817+block)
            gen=np.random.default_rng(SEED+541+block)
            panel=a.Panel(block%2,(23,147,307,259)[block],conn)
            for first in range(7):
                seq=(first,(first+2)%7,(first+4)%7)
                wav=audio(gen,seq)
                boxes=a.layout(rng,panel.theme)
                for cue in (1,2,3):
                    panel.arrange(boxes)
                    trial=results["queries"]+1
                    panel.trial=trial
                    panel.select(cue,"cue")
                    pixels=panel.image()
                    witness=sha256(wav+pixels.tobytes()).hexdigest()
                    check(common.setdefault((first,cue),witness)==witness,"paired obs")
                    key=seq[cue-1]
                    expected=table[key]
                    chosen=b.plan(e,bank,new,wav,pixels)
                    check(chosen is not None,"unexpected rejection")
                    early=b.resume(e,partial,chosen[2],pixels)
                    check(early==b.plan(e,bank,partial,wav,pixels),"resume")
                    check(b.resume(e,b.BLANK,chosen[2],pixels) is None,"rollback")
                    results["queries"]+=1
                    results["without_demonstrations_correct"]+=int(key+1==expected)
                    results["without_visual_selector_correct"]+=int(table[first]==expected)
                    results["missing_key_queries"]+=int(key==hidden)
                    results["partial_deferred"]+=int(early is None)
                    results["partial_exact"]+=int(early is not None and early[0]==expected)
                    face,_,packet=chosen
                    actual=execute(panel,chosen,trial,'joint')
                    results["button_exact"]+=int(actual==expected)
                    results["withheld_exact"]+=int(key==hidden and actual==expected)
                    decoded=b.tones.unpack(packet)
                    observed_selector,_=a.model.scan(e,pixels,True)
                    plain=ordinary[decoded[observed_selector-1][0]]
                    results["ordinary_table_exact"]+=int(plain==expected)
                    results["receipt_audio_roundtrip"]+=int(
                        b.tones.analyze(b.tones.render(packet),bank,e).get('packet_q24')==packet)
                    # Replace the physical controls with equal-looking ones wired to other callbacks.
                    if first==0:
                        for j,box in boxes.items():
                            other=j%7+1
                            panel.keys[other].setGeometry(*box)
                            panel.keys[other].face=j
                            panel.keys[other].update()
                        panel.select(cue%7+1,'cue')
                        twin=panel.image()
                        check(np.array_equal(twin,pixels),"twin")
                        fault=b.resume(e,new,packet,twin)
                        check(fault==chosen,"same plan")
                        bad=execute(panel,fault,trial,"blind_twin",False)
                        good=execute(panel,fault,trial,"preview_twin")
                        results["twins"]+=1
                        results["blind_fault_wrong"]+=int(bad!=expected)
                        results["guarded_fault_deferred"]+=int(good==0)
                    flows.update(json.dumps([witness,b.pin(new),actual,face,packet]).encode())
            panel.close()
    check(results["queries"]==588 and results["twins"]==84,"size")
    check(results['without_demonstrations_correct']==84 and
          results["without_visual_selector_correct"]==196,"balanced")
    conn.close()
    return dict(seed=SEED,backend=e.backend,h_calls=e.calls,summary=results,
        receipt=flows.hexdigest(),example=examples[0],tone=bank.sha256,vision=a.model.PIN,
        external_actions=0,enable_default=False,
        sources={k:sha256((ROOT/k).read_bytes()).hexdigest() for k in
              ('av_bind.py','av_probe.py','results/tone/tone_cases.py','results/tone/tone_stem.py','pixel_cycle.py','pixel_cycle_app.py')})


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as td:
        os.environ["XDG_RUNTIME_DIR"]=td
        print(json.dumps(run(),sort_keys=True,indent=2))
