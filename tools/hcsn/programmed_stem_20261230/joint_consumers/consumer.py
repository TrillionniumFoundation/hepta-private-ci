"""Cold, isolated consumer of an offline synthetic exercise calendar. No device I/O."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
NPZ = 'tools/hcsn/leased_stem_20261230/hepta_hcsn_leased_stem_v1.npz'
ROWS = (('D20310302','Mira Lake','walk twice after jump'),
        ('D20310303','Silver Mark','jump and run'),
        ('D20310304','Amber Crown','look twice'))
HEADERS = ('day','place','routine')
TYPES = ('text','text','text')
REFERENCE = '2031-03-01T12:00:00Z'


def digest(b):
    return sha256(b).hexdigest()


def preflight():
    # PINS.json is generated from the independently pinned metadata catalog.
    items=json.loads((ROOT/'PINS.json').read_bytes())
    if len(items)!=13:
        raise SystemExit(42)
    for k,h in items.items():
        p=ROOT/k
        if not p.is_file() or digest(p.read_bytes())!=h:
            raise SystemExit(42)


def main():
    preflight()
    import numpy as np
    from tools.hcsn.leased_stem_20261230.hia_kernel import compile_kernel,NativeAffineStep
    from tools.hcsn.leased_stem_20261230.model import Stem,digest_arrays
    from tools.hcsn.leased_stem_20261230.owner import Owner
    from table_where.where import Reader
    from composition.model import Program
    from context_edit.context import classify
    from action_field.field import LABELS
    from bilingual_slots import consume
    from modal_words import Speaker,NAMES_EN
    from modal_voice import Voice
    from modal_spelling import Organ
    from modal_spelling.receiver import receive
    from voice_output import synthesize

    # Only the fixed, locally built binary64 kernel is used by the leased stem.
    assert __debug__ and sys.flags.isolated
    directory=ROOT/'native'
    build=compile_kernel(Path(sys.argv[1]),directory)
    assert build['build']['artifact_sha256']=='b904368062925df70beee2f3d72a45f7308986298a0a6b179fc8948987ed25b1'
    native=NativeAffineStep(directory)
    exact=Stem.loads((ROOT/NPZ).read_bytes())
    host=Owner(':memory:',native=native)
    host.register('local','numerical-comparison',exact)
    host.begin('local','reference')
    rng=np.random.default_rng(8301004)
    x=rng.uniform(-.1,.1,(24,32))
    x[:,0]=0.
    x[0,0],x[12,0]=1.,-1.
    x[-1]=0.
    times=rng.uniform(.05,1.5,len(x))
    result=np.array([host.step('reference',i,z,elapsed=t)['values']
                     for i,(z,t) in enumerate(zip(x,times,strict=True))])
    _,state=host.snapshot('reference')
    original=dict(model=exact.identity,core=exact.core_id,events=len(result),
        outputs_digest=digest_arrays({}, {'outputs':result}),
        final_state_digest=digest_arrays({}, {'b':state.boundary,'a':state.ready,'memory':state.memory}),
        receipt=state.receipt,receipt_cursor=state.receipt_cursor)
    assert native.calls==9024
    host.finish('reference')
    calls=native.calls
    table=Reader()
    compose=Program('hia48')
    spelling,letters,words=Organ(),Voice(),Speaker()

    def observed(aligned):
        nonlocal serial
        serial+=1
        name='trial'+str(serial)
        host.begin('local',name)
        labels=[]
        for j,ack in enumerate((0.,1. if aligned else -1.,0.)):
            x=np.zeros(32)
            x[0]=ack
            v=host.step(name,j,x,elapsed=1.)
            labels.append(('retry','done','abstain')[int(np.argmax(v['values'][20:24]))])
        host.finish(name)
        assert labels==['abstain']+(['done'] if aligned else ['retry'])*2
        return labels

    def rejected(reason):
        return dict(status='unknown',reason=reason,authority='DENY_ALL',external_actions=0)

    def request(text,rows=ROWS,now=REFERENCE,corrupt=False):
        # Only a date-only calendar query is supported. Scope comes before lookup.
        decision=classify(text)
        assert decision['authority']=='DENY_ALL'
        i=decision['index']
        if i<0 or LABELS[i]!='calendar_query' or decision['operation']!='inspect':
            return rejected('intent')
        draft=consume(dict(task=LABELS[i],authority='DENY_ALL',executed=False),
                      text,now=now,timezone='UTC')
        assert draft['authority']=='DENY_ALL' and draft['executed'] is False
        if draft['status']!='draft':
            return rejected('slots_'+draft['status'])
        info=draft['draft']
        if set(info)!={'object','action','date','timezone'} or info['timezone']!='UTC':
            return rejected('date_scope')
        key='D'+info['date'].replace('-','')
        answers=[]
        for j in (1,2):
            op,col,conditions=table.propose('What is the '+HEADERS[j]+' for day '+key+'?',
                                            HEADERS,TYPES,rows)
            if (op,col,conditions)!=(0,j,((0,0,key),)):
                return rejected('filter')
            found=[row[col] for row in rows if row[conditions[0][0]]==conditions[0][2]]
            if len(found)!=1:
                return rejected('cardinality')
            answers.append(found[0])
        place,instructions=answers
        if place not in NAMES_EN:
            return rejected('word_scope')
        seq=compose.predict([instructions])[0]
        if not seq or len(seq)>9:
            return rejected('routine_scope')
        # Symbolic tokens and media stay in memory. No actuator is called.
        record=dict(status='hypothesis',answer=place,authority='DENY_ALL',external_actions=0)
        tracks=spelling.spell(place)
        voice=letters.from_answer(record)
        phrase=words.from_answer(record)
        count=synthesize(len(seq))
        assert count.dtype.str=='<i2' and len(count)>=200 and np.max(abs(count.astype('i4')))>0
        assert voice['bytes']>44 and phrase['spoken']=='Maybe '+place+'.'
        if corrupt:
            tracks['touch']=tracks['touch'][:-1]
        try:
            receipt=receive(tracks,place)==place
        except ValueError:
            receipt=False
        evidence=observed(receipt)
        if not receipt:
            return dict(**rejected('media'),readback=evidence)
        return dict(record,date=info['date'],symbols=list(seq),readback=evidence,
                    tracks={k:digest(v) for k,v in tracks.items()},spoken=phrase['spoken'],
                    words=phrase['digest'],letters=voice['digest'],countPCM=digest(count.tobytes()))

    serial=0
    if len(sys.argv)==3 and sys.argv[2]=='local':
        text=json.loads(sys.stdin.buffer.read().decode('utf8'))
        assert type(text) is str and 1<=len(text)<=1024 and text.isprintable()
        response=request(text)
        host.close()
        print(json.dumps(response,sort_keys=True))
        return
    q='Show my calendar tomorrow'
    show=request(q)
    zh=request('查看明天的日程')
    assert show==zh and show['answer']=='Mira Lake'
    assert show['symbols']==['I_JUMP','I_WALK','I_WALK']
    dated=request('Show my calendar on 2031-03-03')
    relative=request(q,now='2031-03-02T12:00:00Z')
    assert dated==relative and dated['answer']=='Silver Mark'
    assert dated['symbols']==['I_JUMP','I_RUN']
    third=request('What is on my calendar on 2031-03-04?')
    assert third['answer']=='Amber Crown' and third['symbols']==['I_LOOK','I_LOOK']
    assert request(q,ROWS[::-1])==show
    changed=request(q,((ROWS[0][0],'Amber Crown',ROWS[0][2]),)+ROWS[1:])
    assert changed['answer']=='Amber Crown' and changed['readback']==show['readback']
    assert changed['letters']!=show['letters'] and changed['countPCM']==show['countPCM']
    failures={
        'empty_date':request('Show my calendar'),
        'missing_row':request('Show my calendar today'),
        'same_day_twice':request(q,ROWS+(ROWS[0],)),
        'alarm':request('Set alarm at 7 am tomorrow'),
        'remove':request('Cancel my calendar tomorrow'),
        'alternative_zh':request('明天的日历有什么安排'),
        'unsupported_place':request(q,(('D20310302','Maple Lane','walk'),)),
        'unknown_routine':request(q,(('D20310302','Mira Lake','fly'),)),
        'media_loss':request(q,corrupt=True)}
    assert all(v['status']=='unknown' and 'answer' not in v for v in failures.values())
    assert failures['media_loss']['readback']==['abstain','retry','retry']
    host.close()
    # In-memory ablations use the old consumers' own diagnostic switches.
    from modal_voice import parse,score,symbols
    from modal_words import read,scores,text_units
    from modal_spelling import _commands,_score,addresses
    from voice_output.synthesis import _render
    removed={}
    place=show['answer']
    lex=[words._ids[w] for w in text_units(show['spoken'])[0]]
    for key,fn in (
        ('letters',lambda:parse(score(letters._weights,symbols(place),reset=True))),
        ('words',lambda:read(scores(words._weights,lex,reset=True))),
        ('spelling',lambda:tuple(_commands(spelling._theta,
                 _score(spelling._weights,addresses(place),skip_source=True))))):
        try:
            fn()
        except ValueError:
            removed[key]='rejected'
        else:
            removed[key]='accepted'
    altered=Program('ignore_after').predict([ROWS[0][2]])[0]
    assert tuple(show['symbols'])!=altered
    static=table.propose('What is the place for day D20310302?',HEADERS,TYPES,ROWS,mode='static')
    controls=dict(noSource=removed,ignoreAfter=altered,staticTable=static,
                  noEnvelopeChanged=bool(np.any(_render(3,stateful=False)!=synthesize(3))))
    result=dict(controls=controls,reference=original,referenceCalls=calls,taskCalls=native.calls-calls,
                positive=[show,dated,third],equivalent=['bilingual','date_shift','row_order'],
                failures={k:v['reason'] for k,v in failures.items()},
                lostTrack=failures['media_loss']['readback'],
                changedSource=dict(answer=changed['answer'],readback=changed['readback']),
                tableCalls=table.calls+table.base.calls,composition=compose.audit(),
                authority='DENY_ALL',external_actions=0)
    assert result['tableCalls']>0 and result['composition']['hia_lerp_calls']>0
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':
    main()
