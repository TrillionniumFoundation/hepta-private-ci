"""Directly compile the stronger independent policy and a small query-priority edit.

Only this driver loads test labels. The field function receives plain text.
The second event contains authored evidence, not corrections from test labels.
"""
from pathlib import Path
from hashlib import sha1,sha256
import argparse
import json
import os
import re
import numpy as np
import hwu_reference
import home_field
import home_eval
import forge
from hia_q38 import CarryNative, Q

HERE=Path(__file__).resolve().parent
# Positive evidence in tenths of the max-rule score. Conjunction of two
# independent pattern banks distinguishes asking about an object from acting.
TERMS=(
    ('takeaway_query',220,r'order|delivery|take ?away|take ?out|food|pizza|lunch|dinner|delivered',
     r'where|status|how (?:much )?long|track|arriv\w*|how soon|when|on (?:its|the) way|has .+ been|did .+ order'),
    ('takeaway_order',60,r'order|deliver|get me|i want|bring|buy',
     r'pizza|take ?away|take ?out|chinese|indian|burger|dinner|sushi|lunch|food|chicken|noodles'),
    ('email_querycontact',128,r'address|number|contact|phone|email|mobile|mail|telephone|call|cell',
     r'whose|tell me|give me|find|get me|show me|what is|what s|whats|have|do you know|look up|how (?:do|can) i reach'),
    ('email_addcontact',150,r'contacts?|address book|email address|phone number|directory',
     r'insert|add|save|store|new contact|update|create'),
    ('general_confirm',105,r'correct|right|sure|confirm|certain|positive|true|exactly|accurate|yes|that',
     r'is it|is that|are you|i said|that s|thats|i mean|indeed|confirm|correct|exactly|that is|it is'),
    ('general_affirm',124,r'yes|yeah|yep|yup|sure|ok|okay|affirmative|absolutely|certainly|please do',
     r'yes|yeah|yep|yup|sure|ok|okay|affirmative|absolutely|certainly|please do'),
    ('general_negate',78,r'no|nope|wrong|negative|don t|not',
     r'no|thanks|nope|negative|wrong|do not|don t|didn t|not that'),
    ('general_repeat',150,r'repeat|again|replay|last|previous|pardon|say|said|hear',
     r'again|last|previous|mean|said|what|please|you|that|it|yourself|repeat|once more|more time'),
    ('datetime_query',160,r'time|day|date|month|year|weekday|clock|week',
     r'right now|today|currently|here|current|now|of the week|local|tomorrow|yesterday'),
    ('play_game',165,r'play|game|games|chess|trivia|quiz|sudoku|cards|lets|let s',
     r'game|games|chess|trivia|quiz|sudoku|cards|bingo|poker|monopoly|solitaire|scrabble|tetris|tic tac toe|hangman|checkers'),
    ('play_music',62,r'play|music|songs?|track|album|artist|band|playlist|listen|shuffle',
     r'rock|pop|jazz|rap|hip hop|soul|country|metal|classical|r and b|dance|folk|electronic|edm'),
    ('music_likeness',115,r'like|love|hate|dislike|nice|bad|awesome|great|favorite|favourite|thumbs|prefer',
     r'songs?|artist|music|band|tunes?|album|track|singer|genre'),
    ('calendar_set',120,r'add|schedule|set|create|make|put|save|book|arrange|remind|reminder',
     r'appointment|meeting|calendar|reminder|remind|event|conference|agenda|schedule a|birthday'),
    ('calendar_remove',166,r'remove|cancel|delete|clear|rescind|forget|erase',
     r'appointment|meeting|calendar|reminder|remind|event|conference|agenda|schedule'),
    ('lists_createoradd',161,r'add|create|put|make|insert|include|start|append',
     r'shopping|grocery|groceries|list|todo|to do|checklist'),
    ('lists_remove',170,r'remove|take .+ off|cross|delete|clear|erase',
     r'shopping|grocery|groceries|list|todo|to do|checklist'),
    ('alarm_query',80,r'alarms?|wake up|wakeup|timers?',
     r'what time|when|how many|do i have|is (?:there|my)|which|have i'),
    ('alarm_remove',140,r'alarms?|wake up|wakeup|timers?',r'cancel|delete|clear|remove|turn off|disable|stop'),
)
PAIRS=[('takeaway_query','takeaway_order'),('calendar_query','calendar_set'),
       ('calendar_query','calendar_remove'),('email_query','email_sendemail'),
       ('email_querycontact','email_addcontact'),('lists_query','lists_remove'),
       ('lists_query','lists_createoradd'),('alarm_query','alarm_remove'),
       ('alarm_query','alarm_set'),('social_query','social_post')]
FROZEN=('hwu_reference.py','home_field.py','home_eval.py','home_edit.py')


def features(lines,names,vocab,w,default,rules):
    lexical=(home_field.encode(lines,vocab,w,default)*32).sum(2).reshape(-1,64).astype('i8')
    values=np.array([[d[n] for n in names] for d in map(hwu_reference.scores,lines)])
    primary=np.rint(values*10).astype('i8')
    reference=np.array([names.index(k) for k in hwu_reference.predict(lines)])
    if not np.array_equal(primary.argmax(1),reference):
        raise ValueError('quantized program changes rank')
    # Action evidence is bounded. Fixed positive tie breakers are explicit.
    edit=lexical//2
    norm=[' '.join(re.findall('[a-z0-9]+',s.lower())) for s in lines]
    for name,increment,a,b in rules:
        p,q=[re.compile(r'\b(?:'+x+r')\b') for x in (a,b)]
        active=np.array([bool(p.search(s) and q.search(s)) for s in norm])
        edit[:,names.index(name)]+=active*int(increment)
    if max(primary.max(),edit.max())>=512 or min(primary.min(),edit.min())<0:
        raise ValueError('alphabet')
    x=np.stack([primary,edit],axis=2).reshape(-1,2,32,2).transpose(0,1,3,2).astype('<f4')/512
    return x,primary,edit,lexical


def word_sum(x,engine):
    raw=np.rint(x*512).astype('i8')
    rows=raw.transpose(0,1,3,2).reshape(-1,16,2).transpose(0,2,1).reshape(-1,32)
    data=[]
    for v in (rows*(Q//512)).tolist():
        out,carry=engine.step(v,home_eval.ROWS,home_eval.Z)
        if any(carry):
            raise ArithmeticError('lattice')
        data.append(out[:16])
    result=np.array(data).reshape(-1,64)
    if not np.array_equal(result,raw.sum(2).reshape(-1,64)*(Q//1024)):
        raise ArithmeticError('native')
    return result//(Q//1024)


def choose(lines,weights,rules,root=None):
    names,vocab,w,d,decoder=weights
    events,old,edit,lexical=features(lines,names,vocab,w,d,rules)
    eng=CarryNative()
    restored=events
    error=None
    if root is not None:
        restored,error=home_eval.body(root,events,decoder)
        if not np.array_equal(np.rint(restored*512),events*512):
            raise ArithmeticError('changed 512-level symbol')
    full=word_sum(restored,eng)
    if not np.array_equal(full,old+edit):
        raise ArithmeticError('sum')
    arms=dict(original=lexical.argmax(1),reference=old.argmax(1),
              mix=(old+lexical//2).argmax(1),edited=full.argmax(1))
    scores=np.sort(full,axis=1)
    accept=(arms['edited']==arms['reference'])&(scores[:,-1]>=180)&(scores[:,-1]-scores[:,-2]>=60)
    return arms,accept,dict(calls=eng.calls,deep=root is not None,max_error=error,
         field_input_sha256=sha256(events.tobytes()).hexdigest(),half_gap=1/1024)


def fold(root,source,out,index,number,weights,rules,seen):
    names=weights[0]
    items=[]
    labels=[]
    for i,n in enumerate(names):
        path=source/str(number)/(n+'.txt')
        raw=path.read_bytes()
        if sha1(b'blob %d\0'%len(raw)+raw).hexdigest()!=index['files'][path.name]:
            raise ValueError('fixture')
        for row in raw.decode('utf-8-sig').splitlines():
            if row.strip():
                items.append(row.strip())
                labels.append(i)
    order=np.random.default_rng(290642+number).permutation(len(labels))
    lines=[items[i] for i in order]
    y=np.array(labels)[order]
    arms,accept,execution=choose(lines,weights,rules,root if number==2 else None)
    record=out/('sealed-'+str(number)+'.json')
    with record.open('x') as stream:
        json.dump(dict(arms={k:a.tolist() for k,a in arms.items()},
                       accepted=np.flatnonzero(accept).tolist()),stream,separators=(',',':'))
        stream.flush()
        os.fsync(stream.fileno())
    fresh=[]
    for line in lines:
        item=' '.join(line.casefold().split())
        fresh.append(item not in seen)
        seen.add(item)
    fresh=np.array(fresh,dtype=bool)
    obj=dict(fold=number,n=len(lines),fresh=int(fresh.sum()),execution=execution,
             receipt=forge.sha(record),correct={k:int((a==y).sum()) for k,a in arms.items()})
    print(number,obj['n'],obj['fresh'],obj['correct'],execution['max_error'],flush=True)
    return obj,arms,accept,fresh,y


def summarize(names,arms,accept,y):
    idx={k:i for i,k in enumerate(names)}
    m={}
    for k,p in arms.items():
        mat=np.zeros((64,64),dtype='i8')
        np.add.at(mat,(y,p),1)
        m[k]=dict(correct=int((y==p).sum()),macro_f1=float(np.mean(2*mat.diagonal()/np.maximum(1,mat.sum(0)+mat.sum(1)))),
                  inquiry_to_mutation=[int(mat[idx[a],idx[b]]) for a,b in PAIRS])
    p=arms['edited']
    old=arms['reference']
    return dict(n=len(y),arms=m,won=int(((p==y)&(old!=y)).sum()),lost=int(((p!=y)&(old==y)).sum()),
        accepted=int(accept.sum()),wrong_accepted=int((accept&(p!=y)).sum()))


def run(root,first,source,out):
    out.mkdir(parents=True,exist_ok=False)
    base=out/'home.npz'
    home_eval.compile_weights(base)
    weights=home_eval.restore(base)
    names=weights[0]
    ckpt=out/'edit.json'
    ckpt.write_text(json.dumps(dict(parent=forge.sha(base),terms=TERMS,programs={n:forge.sha(HERE/n) for n in FROZEN},
             default_divisor=2,first_scale=10,channel_divisor=512,actions=False),indent=1)+'\n')
    rules=json.loads(ckpt.read_text())['terms']
    old,_=home_eval.load_fixture(first,names)
    seen={' '.join(line.casefold().split()) for line in old}
    index=json.loads((HERE/'home_folds.json').read_text())
    rows=[]
    for i in range(2,11):
        rows.append(fold(root,source,out,index['folds'][str(i)],i,weights,rules,seen))
    arms={k:np.concatenate([r[1][k] for r in rows]) for k in rows[0][1]}
    accept,fresh,y=[np.concatenate([r[j] for r in rows]) for j in (2,3,4)]
    result=dict(index_sha256=forge.sha(HERE/'home_folds.json'),checkpoint_sha256=forge.sha(ckpt),
                rows=[r[0] for r in rows],pairs=PAIRS,all=summarize(names,arms,accept,y),
                distinct=summarize(names,{k:v[fresh] for k,v in arms.items()},accept[fresh],y[fresh]),
                native_calls=sum(r[0]['execution']['calls'] for r in rows),executed_actions=0)
    (out/'result.json').write_text(json.dumps(result,indent=1)+'\n')
    print(result['all'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('root','first','source','out'):
        p.add_argument(k,type=Path)
    run(**vars(p.parse_args()))
