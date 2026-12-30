"""Q24 fixture -> pinned Java 8 top-4-template votes -> host association -> alarm drafts."""
from hashlib import sha256
from pathlib import Path
from random import Random
import json
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from mobile_binding.host import collect,tickets,Request
from mobile_digits.frame import KEYS,TEST,frame
from bilingual_slots.strict import strict_parse
from calendar_form.contract import require,validate

DAY='2027-02-01'
NOW='2027-01-31T00:00:00Z'
VERBS={'set':('设置闹钟','set an alarm'),'query':('查询闹钟','show alarms'),'remove':('删除闹钟','delete alarm')}
PINS={'mobile_digits/HeptaDigits.java':'2bacd18c3897ab5915a5c8a9dfd1590471b3f3647540c5ff2c5ed2935cfb1b6f',
      'mobile_digits/frame.py':'33ee3d391e39d8856bf95c970a56cfb1ee7b9cf037d8bfda7cd6c9379d86622a',
      'mobile_binding/host.py':'5c2efbf2c62236b3989015db27b38731bdded1a5f240af23c0f6b6739bf1f53d'}


def digest(b):
    return sha256(b).hexdigest()


def java(work):
    for name,pin in PINS.items():
        require(digest((HERE.parent/name).read_bytes())==pin)
    source=HERE.parent/'mobile_digits/HeptaDigits.java'
    payload=frame()
    subprocess.run(['/usr/bin/javac','-J-XX:-UsePerfData','--release','8','-Xlint:-options','-g:none',
                    '-encoding','US-ASCII','-d',str(work),str(source)],check=True,cwd=work,timeout=25)
    raw=subprocess.run(['/usr/bin/java','-XX:-UsePerfData','-Djava.awt.headless=true','-cp',str(work),
                        'HeptaDigits'],input=payload,stdout=subprocess.PIPE,cwd=work,check=True,timeout=25).stdout
    require(len(raw.splitlines())==1)
    output=json.loads(raw)
    require(output['ok'] and output['key_sha256']==KEYS and output['input_sha256']==TEST)
    require(output['authority']=='DENY_ALL' and output['weights_restored'] and output['external_actions']==0)
    require(len(output['leaders'])==240 and len(output['fused'])==80)
    # Each held-out record is bound to its sensor and exact bytes, not its target label.
    vectors=payload[80+120*1536:]
    def feature(group,mode,index):
        i=(group*30+mode*10+index)*1536
        return vectors[i:i+1536]
    panel=[]
    votes={}
    for index in range(10):
        triple=tuple(feature(1,m,index) for m in range(3))
        for m,signal in enumerate(triple):
            require(signal!=feature(0,m,index))
            key=(m,digest(signal))
            require(key not in votes)
            p=output['leaders'][3*60+30+m*10+index]
            require(type(p) is int and -1<=p<=9)
            votes[key]=p
        p,o,v=(votes[(m,digest(s))] for m,s in enumerate(triple))
        require(output['fused'][70+index]==(p if p==o==v and p>=0 else -1))
        panel.append(triple)
    # The fixture uses aligned triplets. Their source association does not generalize.
    Random(51237).shuffle(panel)
    return panel,votes,dict(bytes=len(payload),frame_sha256=digest(payload),
        java_stdout_sha256=digest(raw),java_scores_sha256=output['scores_sha256'],
        template_count_per_digit=4,reading_count=len(votes))


def bind(panel):
    return list(zip(tickets(len(panel),2221,3),panel))


def prepare(pair,kind):
    ticket,signals=pair
    owner,events=collect(ticket,signals,(1001,1004,1003) if kind=='skew' else (1001,1002,1003))
    for i in (2,0,1):
        if kind=='missing' and i==1:
            continue
        if kind=='late' and i==1:
            require(owner.receive(events[i],1100)=='expired')
        else:
            require(owner.receive(events[i],1010)=='received')
    if kind=='revoked':
        owner.revoke(1011)
    return owner


def decide(owner,votes,registered,consumed):
    if not isinstance(owner,Request):
        return 'unbound',None
    status,events=owner.ready(1012)
    if status!='ready':
        return status,None
    key=(owner.epoch,owner.request,owner.handles)
    if key not in registered:
        return 'unregistered',None
    if key in consumed:
        return 'consumed',None
    values=[]
    for mode,e in enumerate(events):
        if (e.mode!=mode or e.request!=owner.request or e.handle!=owner.handles[mode]
                or e.generation!=owner.epoch or e.seal()!=owner.seals[mode]):
            return 'mismatch',None
        if digest(e.payload)!=registered[key][mode]:
            return 'wrong_signal',None
        value=votes.get((mode,digest(e.payload)))
        if type(value) is not int or not 0<=value<=9:
            return 'no_prediction',None
        values.append(value)
    status,held=owner.release(1013)
    if status!='released' or held!=events:
        return 'not_released',None
    consumed.add(key)
    if len(set(values))!=1:
        return 'conflict',None
    return 'ok',values[0]


def drafts(value):
    require(type(value) is int and 0<=value<=9)
    clock=f'07:{value:02d}'
    start=DAY+'T'+clock+':00Z'
    requests=[]
    for op,verbs in VERBS.items():
        parsed=[]
        for verb in verbs:
            task='alarm_'+op
            r=strict_parse(task,f'{verb} {DAY} {clock}',now=NOW,timezone='UTC')
            require(r['status']=='draft' and r['task']==task and not r['review'] and not r['veto'])
            require(r['draft']==dict(action=op,object='alarm',date=DAY,time=clock,start_utc=start,timezone='UTC'))
            parsed.append(validate({k:r[k] for k in ('task','draft','status','authority','executed')}))
        require(parsed[0]==parsed[1])
        requests.append(parsed[0])
    return start,requests
