"""Synthetic sensor panel, protocol metadata and a post-decision answer key."""
from calendar_form.contract import validate,envelope,require

OPS=('alarm_set','alarm_query','alarm_remove','calendar_set','calendar_query','calendar_remove','undo')
# Session, verb code, address, deliberate intervention. These are not passed to Rust.
SPEC=(
 (1,0,0,''),(2,3,2,''),(1,1,0,''),(2,4,2,''),
 (1,2,0,''),(2,5,2,''),(1,6,0,''),(2,6,2,''),
 (1,3,1,''),(2,0,3,''),(1,4,1,''),(2,1,3,''),
 (1,3,1,''),(2,0,3,''),
 (1,2,0,'late'),(2,5,2,'foreign_lane'),(1,5,1,'target'),(2,2,3,'device'),
 (1,2,0,'withdrawn'),(2,5,2,'future'),(1,3,1,'check'),(2,0,3,'mixed_epoch'),
 (1,0,0,'wrong_owner'),(2,5,2,'ambiguous'),(1,5,1,'short_signal'),(2,2,3,'old_reply'),
 (1,5,1,''),(2,2,3,''),(1,4,1,''),(2,1,3,''),
 (1,6,1,''),(2,6,3,''))
METHODS=('weighted','direct','untrimmed','idle','invert')


def parity(op,slot,session,seq):
    return (7*op+3*slot+seq+session)%10


def panel(i,lane,phase,word,fault):
    # Striped reference illumination with bounded spatial texture.
    out=bytearray()
    for t in range(12):
        for y in range(8):
            for x in range(8):
                k=2*(y//4)+x//4
                high=bool((word>>k)&1)
                value=64 if high else -64
                if phase==2 and lane==0 and fault=='ambiguous':
                    value=0
                if phase==2 and lane==0 and fault=='short_signal' and t>=3:
                    value=0
                texture=((17*i+13*x+7*y+11*t+5*lane+phase)%17)-8
                if fault in ('ambiguous','short_signal') and value==0:
                    texture=0
                out.append(128+value+(8 if (x+y+t)%2==0 else -8)+texture)
    return bytes(out)


def packets():
    frames=[]
    current={1:0,2:0}
    meta=[]
    labels=[]
    for i,(session,op,slot,fault) in enumerate(SPEC):
        current[session]+=1
        seq=current[session]
        now=1000*(i+1)
        reported=seq-1 if fault=='old_reply' else seq
        address=slot^1 if fault=='target' else slot^2 if fault=='wrong_owner' else slot
        check=(parity(op,address,session,reported)+int(fault=='check'))%10
        labels.append((op,address,check))
        generation=2
        sources=[]
        for lane,word in enumerate(labels[-1]):
            sources.append((3-session if lane==1 and fault=='foreign_lane' else session,
                            generation-1 if lane==2 and fault=='mixed_epoch' else generation,
                            reported,now-2-lane+(-10 if lane==0 and fault=='late' else 6 if lane==1 and fault=='future' else 0)))
            for phase,code in enumerate(((5*i+lane+11)%16,(11*i+7*lane+9)%16,word)):
                frames.append(panel(i,lane,phase,code,fault))
        # The consumer receives a session-scoped target and envelope, never the reference operation.
        meta.append(dict(session=session,device=3-session if fault=='device' else session,
                         epoch=generation,clock=now,serial=seq,source=sources,target=slot,withdrawn=fault=='withdrawn'))
    return b''.join(frames),meta,labels


def readback(raw):
    # Independent direct control on the visible last 12 frames.
    result=[]
    for i in range(0,len(raw),36*64):
        charge=[0]*4
        for k,v in enumerate(raw[i+24*64:i+36*64]):
            region=2*((k//8)%8//4)+(k%8)//4
            charge[region]+=v-128
        value=sum(int(s>0)<<j for j,s in enumerate(charge))
        result.append(value if value<10 and all(charge) else -1)
    return result


def proposal(m,row):
    s=m['session']
    if s not in (1,2) or m['device']!=s:
        return 'device'
    if m['withdrawn']:
        return 'withdrawn'
    for role,generation,nonce,last in m['source']:
        if role!=s:
            return 'foreign_lane'
        if generation!=m['epoch']:
            return 'mixed_epoch'
        if nonce!=m['serial']:
            return 'old_reply'
        age=m['clock']-last
        if age<0:
            return 'future'
        if age>7:
            return 'late'
    op,slot,check=row
    if not (0<=op<len(OPS) and 0<=slot<4 and 0<=check<10):
        return 'unknown'
    if slot//2+1!=s:
        return 'wrong_owner'
    if slot!=m['target']:
        return 'target'
    if check!=parity(op,slot,s,m['serial']):
        return 'check'
    return 'draft'


def level(raw,i):
    # Reject unreadable pressure. This gate sees absolute energy only.
    frame=36*64
    for lane in range(3):
        start=frame*(3*i+lane)+24*64
        if any(sum(abs(v-128) for v in raw[j:j+64])<32*64 for j in range(start,start+12*64,64)):
            return False
    return True


def decisions(meta,classes,index,raw):
    seen=set()
    output=[]
    for i,(m,lanes) in enumerate(zip(meta,classes,strict=True)):
        tag=(m['session'],m['epoch'],m['serial'])
        value=tuple(l[index] for l in lanes)
        status='duplicate' if tag in seen else 'low_energy' if not level(raw,i) else proposal(m,value)
        seen.add(tag)
        output.append(dict(index=i,session=m['session'],status=status,
                            operation=OPS[value[0]] if status=='draft' else None,
                            slot=value[1] if status=='draft' else None))
    return output


def materialize(item,known):
    require(item['status']=='draft' and item['session'] in (1,2))
    slot=item['slot']
    require(slot//2+1==item['session'])
    if item['operation']=='undo':
        return 'undo'
    obj,action=item['operation'].split('_')
    title='Sandbox '+str(slot)
    draft=dict(object=obj,action=action,title=title)
    if action=='set':
        hour=9+slot
        day='2035-02-11'
        draft.update(date=day,time=f'{hour:02}:00',timezone='UTC',start_utc=f'{day}T{hour:02}:00:00Z')
        if obj=='calendar':
            draft.update(duration_minutes=15,end_utc=f'{day}T{hour:02}:15:00Z')
    elif action=='remove':
        one=[r for r in known if r['title']==title and r['object']==obj]
        require(len(one)==1)
        draft['id']=one[0]['id']
    return validate(envelope(status='draft',task=item['operation'],draft=draft))
