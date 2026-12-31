"""Bind temporal evidence to new intent rows. No new input word identifiers from the corpus."""
from slot_score import *
BELL,BOOK=2,9
LAB=('wake','clockcue','wakeclock','explicit','bookclock','bookdate','appointment','loose',
    'remind','attend','miss','booknew','active','move','mypair','scheduled','event','record')
DOSES=(30,18,14,35,21,12,25,10,28,22,18,10,18,18,15,15,13,15)
def target(i):return BELL if i<3 else BOOK
def extra(s,lex,base,spans):
    from mass_lex import normal
    en,zh=normal(s)
    def word(v):return lex.lookup[v]in base
    def hit(a,b):
        return any(' '+f+' 'in en for f in a.split('|'))or any(f in zh for f in b.split('|'))
    wake=hit('get me up|wake me|wake us|wake her|wake him|wake up|wake the|waking me|alarm to|alarm at|wake my|alarms for',
        '叫醒|叫我起|喊我起|叫我醒|把我叫|起床|唤醒|叫早|起个早|起床铃|定闹|设闹')
    clock=any(z[2]==T for z in spans)
    future=clock or bool(spans)
    query=word('query')or word('timeask')or word('stop')
    if query:return []
    new=word('new')
    alarm=word('alarm')
    book=word('calendar')
    remind=hit('remind|reminder|reminders|notify me|alert me|make sure i|don t forget|remember that|remember to|give me a reminder|note that|can you remember|jog my memory|let me know when',
      '提醒|提示我|通知我|叮嘱|别忘了|记得|记住|不要忘|别让我忘|到时叫|请叫我|备忘')
    appointment=hit('dentist|doctor|appointment|meeting|lunch with|conference|dinner with|yoga|party|workout|birthday|interview|anniversary|haircut|an event|class at|go to the gym|date with|reservation for',
      '开会|会议|约会|会面|见面|牙医|诊所|看病|理发|聚会|训练|生日|纪念日|健身|面试|吃饭|去接|开个会|预约')
    active=hit('have a|have an|i have|i need to|i am meeting|i will|i ll|i m going|i must|i should|i want to|i ve got|i ve a|got a|i am going|i m meeting|meet with|meeting with|i am having',
      '我有|我要|我得|我会|我明|我们要|我要去|今天我|我将在|我下午|我需要|我必须|记得去')
    explicit=hit('put on my calendar|in my calendar|on the calendar|into my calendar|add a meeting|create a meeting|set up a meeting|schedule an appointment|set a reminder|schedule a meeting|add an appointment|book a meeting|add this|slot in|make a note|mark the date|mark this|save the date|pencil in',
      '写入日历|加入日程|加个日程|建立日程|记录下|添加到日历|添加到我的日历|加入日历|放入日历|帮我安排|给我安排|安排一个|记在日历|记个提醒|订个提醒|设个提醒|帮我记下|设置提醒|定个提醒|帮我约')
    shift=hit('reschedule|push back|change my appointment|move my|change the time|postpone',
       '推迟|改时间|改期|改到|更改时间|延期')
    if alarm or wake:
        vals=[wake,alarm and future,wake and clock]
    else:
        vals=[False]*3+[explicit,book and clock,book and future and (new or remind),
            future and appointment,future and active,remind,active and appointment,
            appointment and new,book and new,new and future and active,shift and (appointment or book),
            appointment and hit('my|our','我|咱'),book and active,
            (word('event')or word('busy'))and clock,book and hit('put|add|schedule|mark|set up|enter|please add','添加|加入|设定|创建|记下|加个|安排')]
    return [i for i,v in enumerate(vals)if v]
def bank(X,which,weight):
    lex=Extension()
    utt=[s for pair in X for s in pair]
    A=lex.batch(utt).astype('i4')
    spans=[extract(s,which)for s in utt]
    need(sha(weight.read_bytes())==DIGEST,'parent')
    with np.load(weight,allow_pickle=False)as f:
        C=f['after']
    need(not C[199:].any(),'room')
    P=A@C.astype('i4')
    for i,(s,v)in enumerate(zip(utt,spans)):
        A[i,[199+j for j in extra(s,lex,set(np.flatnonzero(A[i])),v)]]=1
    return A,C,P,spans
def adjust(C,values):
    child=C.copy()
    for i,v in enumerate(values):
        child[199+i,target(i)]=v*16
    return child
def approve(d,src,weight):
    need(json.loads((src/'slot_source.json').read_bytes())['part']=='dev','split')
    X=get(src,'x')
    y=get(src,'y')
    Y=np.asarray([row[0]for pair in y for row in pair])
    A,C,P,spans=bank(X,'hcsn',weight)
    valid=np.asarray([row[2]and bool([z for z in row[1]if z[2]in TAGS])and [z for z in row[1]if z[2]in TAGS]==s
        for row,s in zip([row for pair in y for row in pair],spans)])&np.isin(Y,(BELL,BOOK))
    before=P.argmax(1)
    def stat(p):
        prev=before==Y;now=p==Y
        count=lambda v:[int(v[::2].sum()),int(v[1::2].sum())]
        return dict(good=count(now),timed=count(now&valid),gain=count(now&~prev),loss=count(prev&~now),
            unsafe=count(np.isin(p,(BELL,BOOK))&~now),flip=count(before!=p))
    outputs={}
    for name in ('unchanged','all','english','both','loose'):
        Z=P.copy()
        ledger=[];values=[]
        for j,maxw in enumerate(DOSES):
            pre=Z.argmax(1)
            candidates=[]
            for u in (maxw,maxw//2,4,0):
                v=Z.copy()
                v[:,target(j)]+=16*u*A[:,j+199]
                t=v.argmax(1)
                mask=np.arange(len(Y))%2==0 if name=='english'else np.ones(len(Y),bool)
                gain=int((mask&(t==Y)&(pre!=Y)).sum())
                loss=int((mask&(pre==Y)&(t!=Y)).sum())
                extra=int((mask&valid&(t==Y)&(pre!=Y)).sum())
                unsafe=int((mask&~np.isin(pre,(BELL,BOOK))&np.isin(t,(BELL,BOOK))&(t!=Y)).sum())
                if name=='unchanged':passed=u==0
                elif name=='all':passed=u==maxw
                elif name=='loose':passed=gain>=4*loss and extra>=loss
                else:passed=loss==0 and unsafe==0
                if passed:candidates.append((extra,gain,-loss,-u,u))
            chosen=max(candidates)[-1]
            values.append(chosen);Z[:,target(j)]+=16*chosen*A[:,j+199]
            ledger.append([j,chosen,stat(Z.argmax(1))])
        need(np.array_equal(Z,A@adjust(C,values).astype('i4')),'address mapping')
        outputs[name]=dict(values=values,stats=stat(Z.argmax(1)),ledger=ledger)
        print(name,values,outputs[name]['stats'],flush=True)
    save(d,'slot_bind.json',outputs)
