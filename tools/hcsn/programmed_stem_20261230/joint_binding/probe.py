"""Readback can certify a wrong answer. Local deterministic experiments only."""
from dataclasses import replace
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from consumer import preflight,ROOT,NPZ,ROWS,HEADERS,TYPES,REFERENCE
from binding import Schedule,Order,Proposal,Gate,TRACKS,MODES,fingerprint,interpret
preflight()
assert __debug__ and sys.flags.isolated
import numpy as np
from tools.hcsn.leased_stem_20261230.hia_kernel import compile_kernel,NativeAffineStep
from tools.hcsn.leased_stem_20261230.model import Stem
from tools.hcsn.leased_stem_20261230.owner import Owner
from table_where.where import Reader
from composition.model import Program
from context_edit.context import classify
from action_field.field import LABELS
from bilingual_slots import consume
from modal_words import Speaker,NAMES_EN
from modal_spelling import Organ
from modal_spelling.receiver import receive
from modal_voice import Voice
from voice_output import synthesize


def digest(b):
    return sha256(b).hexdigest()


class Render:
    def __init__(self):
        self.machine,self.letter,self.word=Organ(),Voice(),Speaker()
        self.calls=0

    @lru_cache(maxsize=32)
    def __call__(self,place,count):
        if place not in NAMES_EN or not 1<=count<=9:
            raise ValueError('outside media scope')
        self.calls+=1
        tracks=self.machine.spell(place)
        return tuple(tracks[k] for k in TRACKS[:4])+(
            self.letter.spell(place),self.word.say('Maybe '+place+'.'),synthesize(count).tobytes())


class Producer:
    def __init__(self):
        self.table=Reader()
        self.model=Program('hia48')
        self.render=Render()
        self.attempts=0

    def make(self,serial,text,source,program=None):
        self.attempts+=1
        decision=classify(text)
        assert decision['authority']=='DENY_ALL'
        i=decision['index']
        if i<0 or LABELS[i]!='calendar_query' or decision['operation']!='inspect':
            raise ValueError('intent')
        draft=consume(dict(task=LABELS[i],authority='DENY_ALL',executed=False),
                      text,now=REFERENCE,timezone='UTC')
        assert draft['authority']=='DENY_ALL' and draft['executed'] is False
        if draft['status']!='draft':
            raise ValueError('draft')
        info=draft['draft']
        if set(info)!={'object','action','date','timezone'} or info['timezone']!='UTC':
            raise ValueError('date scope')
        key='D'+info['date'].replace('-','')
        rows=source.rows
        cells=[]
        for j in (1,2):
            op,col,where=self.table.propose('What is the '+HEADERS[j]+' for day '+key+'?',
                                            HEADERS,TYPES,rows)
            if (op,col,where)!=(0,j,((0,0,key),)):
                raise ValueError('filter')
            values=[row[col] for row in rows if row[where[0][0]]==where[0][2]]
            if len(values)!=1:
                raise ValueError('cardinality')
            cells.append(values[0])
        place,instructions=cells
        symbols=(program or self.model).predict([instructions])[0]
        if not symbols or len(symbols)>9:
            raise ValueError('routine')
        return Proposal(serial,text,info['date'],source.origin,source.revision,fingerprint(rows),
                        LABELS[i],place,tuple(symbols),self.render(place,len(symbols)))


def number(row):
    return sum(int(v)<<i for i,v in enumerate(row))


class Local:
    def __init__(self,compiler):
        directory=ROOT/'native'
        build=compile_kernel(compiler,directory)
        self.kernel=build['build']['artifact_sha256']
        assert self.kernel=='b904368062925df70beee2f3d72a45f7308986298a0a6b179fc8948987ed25b1'
        self.native=NativeAffineStep(directory)
        self.model=Stem.loads((ROOT/NPZ).read_bytes())
        assert not self.model.readout[20:24,:-3].any()
        self.owner=Owner(':memory:',native=self.native)
        self.owner.register('local','numerical-comparison',self.model)
        self.sessions=0
        self.reference=Render()
        self.buffer=(ROOT/'controller.bin').read_bytes()
        self.table=np.frombuffer(self.buffer,'u1').reshape(8,128,28)
        assert not self.table[:,:,27].any()
        self.observation=True
        self.cell='local'

    def episode(self,acks):
        self.sessions+=1
        name='attempt'+str(self.sessions)
        self.owner.begin(self.cell,name)
        labels=[]
        for i,value in enumerate(acks):
            x=np.zeros(32)
            x[0]=value
            read=self.owner.step(name,i,x,elapsed=1.)
            labels.append(('retry','done','abstain','other')[int(np.argmax(read['values'][20:24]))])
        self.owner.finish(name)
        return labels

    def readback(self,p):
        try:
            ok=receive(dict(zip(TRACKS[:4],p.media[:4],strict=True)),p.place)==p.place
        except ValueError:
            ok=False
        signal=(1 if ok else -1) if self.observation else 0
        return self.episode((0,signal,0))[-1]

    def control(self,event):
        # Each new gate submission starts from idle. Never transmit a command.
        row=self.table[0,event]
        state=number(row[:3])
        assert number(row[17:20])==0 and number(row[20:27])==event
        assert state in (1,5,7) and number(row[3:10])==number(row[10:17])==1<<(state-1)
        return state


def switch(program):
    # Equivalent to the connector-only edit of ignore_after, retaining HIA48.
    changed=abs(program.w['connector'])
    diff=int(np.count_nonzero(changed!=program.w['connector']))
    changed.flags.writeable=False
    program.w['connector']=changed
    return diff


def main():
    host=Local(Path(sys.argv[1]))
    source=Schedule('synthetic.calendar',3,ROWS)
    sender=Producer()
    gate=Gate(host)
    ask=Order('Show my calendar tomorrow','2031-03-02',source)
    alternate=Order('Show my calendar on 2031-03-03','2031-03-03',source)
    last=Order('What is on my calendar on 2031-03-04?','2031-03-04',source)
    zh=replace(ask,utterance='查看明天的日程')
    trials={}
    def record(name,serial,packet,group='challenge'):
        item=gate.submit(serial,packet)
        assert name not in trials
        assert (item['execution'],item['completed'],item['authority'],item['external_actions'])==(
            'unobserved',False,'DENY_ALL',0)
        ok=group in ('match','limit')
        assert item['status']==('hypothesis' if ok else 'unknown'),(name,item)
        assert item['answer']==(packet.place if ok else None)
        assert item['state']==(1 if ok else 7 if item['reason'] in ('fresh','expired') else 5)
        trials[name]=dict(group=group,readback=item['localReadback'],status=item['status'],
                          state=item['state'],failed=([k for k,v in item['checks'].items() if not v]
                                                     if item['checks'] else [item['reason']]))
        return packet

    def produce(name,order=ask,group='match',*,text=None,schedule=None,program=None):
        serial=gate.open(order)
        packet=sender.make(serial,text or order.utterance,schedule or order.source,program)
        return record(name,serial,packet,group)

    def edit(name,p,order=ask,group='challenge',**attrs):
        serial=gate.open(order)
        return record(name,serial,replace(p,request=serial,**attrs),group)

    a=produce('tomorrow')
    b=produce('absolute',alternate)
    c=produce('absolute_question',last)
    z=produce('chinese',zh)
    rev=produce('permuted_rows',schedule=replace(source,rows=ROWS[::-1]))
    assert a.symbols==('I_JUMP','I_WALK','I_WALK') and b.symbols==('I_JUMP','I_RUN')
    assert c.symbols==('I_LOOK','I_LOOK') and a.media==rev.media==z.media
    # Alter declared source, its unselected row, the selected row and its table coverage.
    newplace=replace(source,rows=((ROWS[0][0],c.place,ROWS[0][2]),)+ROWS[1:])
    oldtail=replace(source,rows=ROWS[:2]+((ROWS[2][0],b.place,ROWS[2][2]),))
    for name,other in (('foreign_source',replace(source,origin='other.calendar')),
                       ('old_revision',replace(source,revision=2)),
                       ('unrelated_row',oldtail),('selected_place',newplace),
                       ('source_truncated',replace(source,rows=ROWS[:2]))):
        produce(name,group='challenge',schedule=other)
    # Sender and receiver see different tasks. All seven tracks can still agree.
    produce('different_day',group='challenge',text=alternate.utterance)
    produce('different_text_same_date',group='challenge',text=zh.utterance)
    edit('different_task',a,task='alarm_set')
    edit('false_date',a,day=b.day)
    edit('wrong_place_rerendered',a,place=c.place,media=sender.render(c.place,len(a.symbols)))
    alt=Program('hia48')
    diff=switch(alt)
    wrong=produce('connector_weight_edit',group='challenge',program=alt)
    assert diff>0 and wrong.media==a.media and wrong.symbols==('I_WALK','I_WALK','I_JUMP')
    assert trials['connector_weight_edit']['failed']==['meaning']
    # Host semantics deliberately cover only a narrow independent grammar.
    wider=replace(source,rows=((ROWS[0][0],a.place,'walk after jump and run'),)+ROWS[1:])
    produce('unverified_grammar',replace(ask,source=wider),'coverage')
    dup=replace(source,rows=ROWS+(ROWS[0],))
    edit('ambiguous_local_row',a,replace(ask,source=dup),snapshot=fingerprint(dup.rows))

    for i,k in enumerate(TRACKS):
        assert a.media[i]!=b.media[i]
        for tag,blob in (('cut',a.media[i][:-1]),('replace',b.media[i])):
            edit(tag+'_'+k,a,media=a.media[:i]+(blob,)+a.media[i+1:])
    # Strict byte matching also costs coverage for tolerated acoustic changes.
    tiny=bytearray(a.media[2])
    tiny[44]^=1
    edit('wav_one_lsb',a,group='coverage',media=a.media[:2]+(bytes(tiny),)+a.media[3:])
    assert trials['wav_one_lsb']['readback']=='done'

    record('repeat_serial',a.request,a)
    record('wrong_serial',gate.open(ask),a)
    serial=gate.open(ask)
    record('missing_track',serial,replace(a,request=serial,media=a.media[:-1]))
    record('retry_consumed',serial,replace(a,request=serial))
    edit('claim_execution',a,claims_completion=True)
    edit('claim_action',a,external_actions=1)
    edit('claim_authority',a,authority='ALLOW')
    host.observation=False
    edit('readback_lost',a)
    host.observation=True
    assert trials['readback_lost']['failed']==['receipt']

    # Swap only the two readout rows for done and retry. The task and all media are unchanged.
    read=host.model.readout.copy()
    read[[20,21]]=read[[21,20]]
    fault=host.model.replace_readout(read)
    host.owner.register('swapped','numerical-comparison',fault)
    host.cell='swapped'
    edit('act_readout_edit',a)
    host.cell='local'
    assert trials['act_readout_edit']['failed']==['receipt']
    assert trials['act_readout_edit']['readback']=='retry'
    # Explicit counterexamples. A trusted input can be wrong; the local gate
    # cannot authenticate new serials or tell who computed identical bytes.
    produce('same_wrong_source_both_sides',replace(ask,source=newplace),'limit')
    edit('old_packet_new_serial',a,group='limit')
    restart=Gate(host)
    assert restart.open(ask)==a.request
    stale=restart.submit(a.request,a)
    assert stale['status']=='hypothesis' and stale['completed'] is False
    # Controller response substitution is a downstream fault injection on a
    # scratch copy, not a claim that a damaged physical image would load.
    original=host.table
    altered=host.table.copy()
    altered[0,1,:17]=altered[0,16,:17]
    host.table=altered
    serial=gate.open(ask)
    veto=gate.submit(serial,replace(a,request=serial))
    assert veto['reason']=='controller' and veto['answer'] is None and veto['state']==5
    host.table=original
    serial=gate.open(ask)
    reset=gate.submit(serial,replace(a,request=serial))
    assert reset['status']=='hypothesis' and reset['state']==1
    # One table coefficient changed on a second object. No edit to the pinned file.
    table=Reader()
    question='What is the place for day D20310302?'
    def lookup():
        return table.propose(question,HEADERS,TYPES,ROWS)
    good=lookup()
    old=table.u['cell']
    table.u['cell']=-old
    bad=lookup()
    table.u['cell']=old
    assert good==(0,1,((0,0,'D20310302'),)) and bad!=good and lookup()==good
    diagnostics=dict(control=dict(substituted=veto['status'],restored=reset['status']),
        table=dict(cell=old,changedCell=-old,original=good,substituted=bad,restored=True,
                   calls=table.calls+table.base.calls))
    history={key:host.episode(seq) for key,seq in
             [('missing',(0,0,0)),('agree',(0,1,0)),('disagree',(0,-1,0))]}
    assert history=={'missing':['abstain']*3,'agree':['abstain','done','done'],
                     'disagree':['abstain','retry','retry']}
    assert host.native.calls==host.sessions*3*376
    host.owner.close()
    groups={}
    for group in ('match','challenge','coverage','limit'):
        items=[x for x in trials.values() if x['group']==group]
        groups[group]=dict(total=len(items),unread=sum(x['readback'] is None for x in items),
                           done=sum(x['readback']=='done' for x in items),
                           hypothesis=sum(x['status']=='hypothesis' for x in items))
    challenges=[x for x in trials.values() if x['group']=='challenge']
    relaxed={mode:sum(item['failed']==[mode] for item in challenges) for mode in MODES}
    assert sender.table.calls+sender.table.base.calls>0 and sender.model.calls>0 and alt.calls>0
    assert all(v['readback']=='done' for v in trials.values() if v['group']=='match')
    # Full finite two-part grammar check on the very same two weight variants.
    # Separate from the seven-track challenge counts.
    units=[v+n for v in ('walk','jump','run','look') for n in ('',' twice',' thrice')]
    suite={op:[x+' '+op+' '+y for x in units for y in units] for op in ('and','after')}
    diagnostic={}
    for op,commands in suite.items():
        first=sender.model.predict(commands)
        changed=alt.predict(commands)
        wanted=[interpret(command) for command in commands]
        diagnostic[op]=dict(total=len(commands),original=sum(x==z for x,z in zip(first,wanted)),
                             edited=sum(x==z for x,z in zip(changed,wanted)),
                             bothValid=sum(bool(x and y) for x,y in zip(first,changed)),
                             orderChangedSameCount=sum(bool(x and y and len(x)==len(y) and x!=y)
                                                       for x,y in zip(first,changed)))
    summary=dict(controller=digest(host.buffer),controllerRows=1024,execution='unobserved',
        authority='DENY_ALL',external_actions=0,completed=0,cases=trials,groups=groups,
        challengesAcceptedWhenOmittingOneCheck=relaxed,otherControls=diagnostics,
        restartReplay=dict(status=stale['status'],completed=stale['completed']),
        lease=dict(identity=host.model.identity,changedReadout=fault.identity,kernel=host.kernel,
                   sessions=host.sessions,nativeCalls=host.native.calls,history=history,
                   actHiddenAndMemoryWeights=int(np.count_nonzero(host.model.readout[20:24,:-3]))),
        generation=dict(proposals=sender.attempts,tableCalls=sender.table.calls+sender.table.base.calls,
                        senderRenders=sender.render.calls,receiverRenders=host.reference.calls,
                        media={k:digest(raw) for k,raw in zip(TRACKS,a.media,strict=True)}),
        composition=dict(base=sender.model.audit(),altered=alt.audit(),weightsChanged=diff,
                         before=a.symbols,after=wrong.symbols,sameMedia=wrong.media==a.media,
                         twoParts=diagnostic))
    print(json.dumps(summary,sort_keys=True))


if __name__=='__main__':
    main()
