"""Constructed controls only. No dataset path, prediction cache, or scores."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from random import Random
import json
import subprocess
import sys
import woz_cell as ref
import woz_pin
import woz_system as api
import woz_system_core as c

check=c.need
HOME=Path(__file__).resolve().parent
ROOT=Path(ref.__file__).resolve().parent
CASES=(
 'Please continue.','For two people.','A restaurant on Monday.','Hotel Friday.',
 'Tuesday.','zero','yes, two please.','NO, 8.','Nine.','10!','eleven','12','13','14','15',
 'yes, 4!','For three nights.','Two rooms.','A hotel for eight people and seven nights.',
 'Please book a restaurant on Thursday for 3 people at 12:00 am.',
 'Book the table at 23:59 for one person.','Train on Sunday for fifteen passengers.',
 'Book a train for twelve people.','Hotel for nine people on Thursday.',
 'Monday and Friday for the same party.','Train on the same date for the same group.',
 'Hotel for the same group and the same day.','Same day please.','Same group, thank you.',
 'A restaurant at 10pm for the same number of people.',
 'Please cancel my train ticket for 6 people.','Taxi for seven at 9 pm.',
 'A bus for three on Thursday.','The hotel, the train and the restaurant for six people.',
 'Book us for 2 nights on Monday for the same number of people.',
 'Do not book the hotel for two.','We are four.','Just myself.',
 'What about the train after the hotel?','No longer a table for five.',
 'The same day and the same group.','A hotel for 4 nights for 3 adults.',
 'Guesthouse for 2 people for 4 nights.','Monday at 9:15 pm.','Hotel and train for 2 nights.',
 'Train at 12 am for 15 people.','the hotel and the cinema on Tuesday',
 'hotel, train, table for five','same date for 11 people',
 'a restaurant for 9 people or for 2 people on Friday',
 'We want the same number of guests on the same date.','A train for 11 people and the same group.',
 'A restaurant at 14:30 for four persons.','We need a room on Monday.',
 'for 2','for 8','for 9','for 10','for 11','for 12','for 13','for 14','for 15')
PROMPTS=(
 '', 'Hello!', 'How many guests?', 'How many nights?', 'What day for the train?',
 'How many people for the hotel and then the restaurant? What day?',
 'Which day and how long?','How many will attend?','How many passengers?',
 'How many guests and how long will you stay? What day for the restaurant?',
 'Are you going by train or would you like a room?', 'Tell me the size of your party.',
 'You asked for a table near the train station. Which day? How many guests?',
 'I found some parking close to a hotel. Which day?',
 'We have a train. How many tickets? What day?','How long for the train? Which day?')
STATES=((0,)*8,(7,8,1440,7,8,8,7,15),(4,5,0,4,5,0,0,0),
        (0,0,0,7,7,8,0,0),(0,0,0,0,0,0,6,15),
        (1,1,1,7,8,2,2,10),(0,0,0,2,5,1,2,6),(1,0,0,0,0,0,1,0))


def codec_checks():
    rng=Random(101601)
    attempts=0
    for mode,n in enumerate((c.STABLE,c.READY,c.STREAM)):
        boundary={0,1,2,3,4,5,21,22,n-1,n-2}
        for stride,off in ((c.P,1),(c.P+c.E,4),(c.P+c.E,22)):
            for k in range(28):
                for j in (-1,0,1,c.P-1,c.P,c.P+1):
                    v=stride*k+off+j
                    if 0<=v<n:
                        boundary.add(v)
        for v in sorted(boundary)+[rng.randrange(n) for _ in range(8192)]:
            raw=v.to_bytes(5,'big')
            if mode==0:
                out=c.pack(*c.unpack(raw))
            elif mode==1:
                f,domain,ask,d=c.unprepare(raw)
                out=c.prepare(c.pack(f,domain),2*ask+d)
            else:
                out=c.suspend(*c.resume(raw))
            check(out==raw,'noncanonical codec')
            attempts+=1
    bad=0
    for decode,n in ((c.unpack,c.STABLE),(c.unprepare,c.READY),(c.resume,c.STREAM)):
        for raw in (b'',bytes(4),bytes(6),n.to_bytes(5,'big'),bytes([255])*5):
            try:
                decode(raw)
            except ValueError:
                bad+=1
    check(bad==15,'noncanonical frame accepted')
    return {'canonical':attempts,'invalid_rejected':bad}


def prompt_distinction(engine):
    observations=set()
    for hint in range(24):
        p=api.exemplar(hint)
        check(api.hint(p)==hint,'exemplar')
        probes=[]
        for ctx in (0,1):
            for text in ('For two people.','Two.','A restaurant on Monday.'):
                baseline=ref.Circuit(engine)
                baseline.context=ctx-1 if ctx else None
                r=baseline.turn(text,p)['system']
                probes.append(tuple(sorted(r.items())))
        observations.add(tuple(probes))
    check(len(observations)==24,'insufficient detectors')
    return len(observations)


def all_arm_check(engine):
    # Check exact replacement of an arbitrary prompt by its canonical exemplar.
    rng=Random(72019)
    n=0
    for build in (ref.Circuit,woz_pin.paired):
        a,b=build(engine),build(engine)
        for _ in range(100):
            text=rng.choice(CASES)
            prev=rng.choice(PROMPTS)
            other=api.exemplar(api.hint(prev))
            check(a.turn(text,prev)==b.turn(text,other),'reference prompt')
            check((a.owner,a.context)==(b.owner,b.context),'owner')
            for name in a.clock:
                x,y=a.clock[name],b.clock[name]
                check(getattr(x,'overrides',0)==getattr(y,'overrides',0),'counter')
                x,y=getattr(x,'inner',x),getattr(y,'inner',y)
                check((x.value,x.residual)==(y.value,y.residual),'clock')
            n+=1
    return n


def trial(engine):
    rng=Random(1550)
    baseline=ref.Circuit(engine)
    packets=bytearray()
    digest=bytearray()
    phases=Counter()
    probe_count=0
    def one(raw,line,prev,tag):
        f,ctx=c.unpack(raw)
        baseline.context=ctx-1 if ctx else None
        baseline.fields['system']=f
        expected=baseline.turn(line,prev)['system']
        addr=0 if baseline.context is None else baseline.context+1
        answer=c.pack(baseline.fields['system'],addr)
        h=api.hint(prev)
        ready=c.prepare(raw,h)
        event=api.event(line)
        packets.extend(ready+event)
        digest.extend(answer)
        phases[tag]+=1
        check(api.visible(answer)==expected,'materialize')
        return answer
    for hint in range(24):
        for i,line in enumerate(CASES):
            fields=STATES[(hint+i)%len(STATES)]
            one(c.pack(fields,1+(i+hint)%3),line,api.exemplar(hint),'prompt_cross')
        for j in range(16):
            one(c.EMPTY,ref.NUM[j],api.exemplar(hint),'cold_short_answer')
    for i in range(480):
        raw=rng.randrange(c.STABLE).to_bytes(5,'big')
        one(raw,rng.choice(CASES),rng.choice(PROMPTS),'seeded_state')
    # Every minute label is lexically valid. Keep each independently supplied.
    for t in range(1440):
        one(c.EMPTY,f'A restaurant at {t//60:02d}:{t%60:02d}.','','minute_table')
    child=(
        'import sys,json;sys.path[:0]='+repr([str(HOME),str(ROOT)])+
        ';import woz_system_worker as w;'
        'a=w.consume_stream(w.h.CarryNative(),sys.stdin.buffer,sys.stdout.buffer);'
        'print(json.dumps(a),file=sys.stderr)')
    proc=subprocess.run([sys.executable,'-I','-B','-c',child],input=bytes(packets),
                        capture_output=True,check=True,timeout=240,cwd=HOME)
    proof=json.loads(proc.stderr)
    check(not proof['text_adapter_loaded'] and not proof['source_model_loaded'],'worker separation')
    check(proof['input_sha256']==sha256(packets).hexdigest(),'request stream')
    check(proof['output_sha256']==sha256(digest).hexdigest() and proc.stdout==digest,'full replay')
    check(proof['h_calls']==proof['n']*len(c.PROGRAM),'step count')
    check(proof['n']==sum(phases.values()),'response count')
    # Independently interpret a deterministic sample and compare to the same bytes.
    assembly=ref.h.CarryAssembly()
    for i in range(0,len(digest)//5,151):
        actual=c.consume(assembly,bytes(packets[9*i:9*i+5]),bytes(packets[9*i+5:9*i+9]))
        check(actual==digest[5*i:5*i+5],'interpreted comparison')
        probe_count+=1
    return dict(worker=proof,phases=phases,assembly_rows=probe_count,assembly_calls=assembly.calls)


def timeline(engine):
    # Two consecutive SYSTEM entries replace each other, including after restore.
    rng=Random(180)
    a=ref.Circuit(engine)
    b=api.System(engine)
    overwritten=0
    for i in range(192):
        if i%23==0:
            b.reset()
            a=ref.Circuit(engine)
        p=rng.choice(PROMPTS)
        s=rng.choice(CASES)
        if i%2:
            b.system(rng.choice(PROMPTS))
            b=b.split()
            overwritten+=1
        b.system(p)
        other=b.split()
        need_cold=b.split(True)
        check(need_cold.checkpoint()==c.EMPTY,'cold state')
        want=a.turn(s,p)['system']
        check(b.user(s)==want and other.user(s)==want,'history')
        check(b.raw==other.raw,'hot resume')
    # Document inherited cancellation semantics, without redefining the task.
    a=api.System(engine)
    x=a.turn('A hotel for two people.','')
    y=a.turn('Cancel the hotel reservation.','')
    z=a.turn('For four people.','How many people?')
    check(x==y=={'hotel-bookpeople':'2'} and z=={'hotel-bookpeople':'4'},'inherited behavior')
    return dict(turns=192,overwrites=overwritten,cancel_does_not_clear=True)


def main():
    native=ref.h.CarryNative()
    report=dict(synthetic_only=True,weight_sha256=c.WEIGHT_SHA256,
        graph=dict(input_bits=c.INPUTS-1,output_bits=len(c.OUTPUTS),batches=len(c.PROGRAM),
                   q38_rows=sum(len(group[3]) for group in c.PROGRAM)),
        sizes=dict(committed=c.STABLE,ready=c.READY,stream=c.STREAM),
        codecs=codec_checks(),distinct_prompts=prompt_distinction(native),
        reference_turns_with_replaced_prompt=all_arm_check(native),
        offline=trial(native),stream=timeline(native))
    report['parent_h_calls']=native.calls
    report['pins']={k.name:sha256(k.read_bytes()).hexdigest() for k in
                    [HOME/n for n in ('woz_system.py','woz_system_core.py','woz_system_worker.py',
                                      'woz_system_check.py')]+[ROOT/'woz_cell.py',ROOT/'woz_pin.py',ROOT/'hia_q38.py']}
    print(json.dumps(report,indent=2,sort_keys=True))


if __name__=='__main__':
    main()
