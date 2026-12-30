"""Post-score checks. No model fitting or benchmark text written out."""
import sys,json
from collections import Counter
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from evaluate import *


def controls():
    # Synthetic, independent event traces at the typed interface.
    lex=A.Lexicon()
    index=A.WORDS.index
    actor,peer,other=map(index,['julie','fred','julius'])
    a,b,c=map(index,['park','school','bathroom'])
    red,blue=map(index,['yellow','gray'])
    k,l,h=map(index,['rhino','sheep','lion'])
    x,y,z=map(index,['apple','football','chest'])
    hot,cold=map(index,['bored','hungry'])
    def add(r,i,j):
        return ('add',r,i,j)
    trials={}
    def probe(name,q,seq,expected,mode='full'):
        m=A.Relations(lex.spec)
        d=Direct()
        fields=[]
        for event in seq:
            if event:
                m.update(event)
                d.update(event)
                continue
            value,code=answer(m.query,q,mode)
            if mode=='full':
                need((value,code)==answer(d.query,q),'control discrepancy')
            fields.append(value if value is not None else '!'+code)
        expected=[A.WORDS[e] if isinstance(e,int) else e for e in expected]
        need(fields==expected,name)
        trials[name]=dict(reads=len(fields),accepted=sum(not s.startswith('!') for s in fields),
            changed=sum(i!=j for i,j in zip(fields,fields[1:])),status=Counter(
                s[1:] if s.startswith('!') else 'ok' for s in fields))
    probe('inverse',('direction',b,0,False),[None,add('south',a,b),None,
        add('north',b,c),None],['!missing',a,'!ambiguous'])
    probe('modality_replacement',('possible',actor,b),[None,('either',actor,a,b),None,
        ('move',actor,b),None,('move',actor,c),None],['!missing','maybe','yes','no'])
    probe('inherit_auto',('fear',actor),[add('kind',actor,k),None,add('fears',k,l),None,
        add('fears',k,h),None],['!missing',l,'!ambiguous'])
    evidence=[add('kind',actor,k),add('kind',peer,k),add('color',peer,red),None]
    probe('analogy_exception',('shade',actor),evidence+[add('kind',other,k),
        add('color',other,blue),None,add('color',actor,blue),None],[red,'!ambiguous',blue])
    probe('analogy_requires_assumption',('shade',actor),evidence,['!not_entailed'],'logic')
    probe('size_path_cycle',('size',x,z),[add('greater',x,y),None,add('greater',y,z),None,
        add('greater',z,x),None],['!missing','yes','!ambiguous'])
    probe('record_then_overwrite',('why',actor,a),[('mood',actor,hot),('move',actor,a),None,
        ('mood',actor,cold),None,('move',actor,a),None],[hot,hot,cold])
    probe('peer_overrides_prior',('future',actor),[('mood',actor,hot),None,
        ('mood',peer,hot),('move',peer,b),None,('move',peer,c),None],
        [index('garden'),b,'!ambiguous'])
    probe('future_no_entailed',('future',actor),[('mood',actor,hot),None],
        ['!not_entailed'],'logic')
    probe('missing_motive',('why',actor,x),[('acquire',actor,x),None],['!missing'])
    # Invented out-of-scope constructs. No corpus statements or questions.
    fake=[(True,'Julie repaired a valve.'),(False,'WHAT  IS  JULIUS AFRAID OF?'),
          (True,'Which valve cools the moon?'),(True,'What is merlin afraid of?'),
          (True,'WHAT  IS  JULIUS AFRAID OF?')]
    fails=live(fake,lex,False)
    need([p['full'][1] for p in fails]==['context_syntax','syntax','unknown','missing'],'oos')
    # Mutated path proves matrix use. Neither the source nor frozen weights is overwritten.
    altered=json.loads(json.dumps(lex.spec))
    altered['rules']['inherit']=[1+A.REL.index('kind')]
    orig=A.Relations(lex.spec)
    edit=A.Relations(altered)
    for e in [add('kind',actor,k),add('fears',k,h)]:
        orig.update(e)
        edit.update(e)
    need(orig.query(('fear',actor),'full')==A.WORDS[h] and
         edit.query(('fear',actor),'full')==A.WORDS[k],'path intervention')
    return dict(trials=trials,unsupported=Counter(p['full'][1] for p in fails),
       path_changed=True)


def diagnose(buf):
    lex=A.Lexicon()
    stats=Counter()
    y=iter(T.gold(buf))
    for reset,message in T.view(buf):
        if reset:
            machine=A.Relations(lex.spec)
            statements={}
            lost=False
        ask=message.endswith('?')
        truth=next(y) if ask else None
        if lost:
            if ask:stats['malformed_context']+=1
            continue
        try:
            record=A.parse(message,lex)
        except Reject:
            lost=not ask
            if ask:stats['malformed_query']+=1
            continue
        if not ask:
            if record[0] in ('move','either'):
                statements[record[1]]=record
            machine.update(record)
            continue
        g,s=answer(machine.query,record,'full')
        if g==truth:
            continue
        if record[0]=='possible':
            event=statements.get(record[1])
            if (event is not None and event[0]=='either' and event[2]==event[3]==record[2]
                 and g=='yes' and truth=='maybe'):
                stats['same_alternative_yes_vs_maybe']+=1
                continue
        if record[0]=='shade' and s=='ambiguous':
            options=machine.apply(record[1],'analogy')
            if options.sum()>1:
                stats['conflict_'+str(int(options.sum()))]+=1
                stats['reference_in_conflict_set']+=int(truth in A.WORDS and options[A.WORDS.index(truth)]>0)
                continue
        stats['other']+=1
    return stats


def summarize(rows,subset):
    group=[r[subset] for r in rows]
    return dict(n=sum(r['n'] for r in group),
      disagreement=sum(r['disagreement'] for r in group),
      overlap=sum(r.get('overlap',0) for r in group),
      repeated=sum(r.get('repeated',0) for r in group),
      arms={a:{k:sum(r['arms'][a][k] for r in group)
                for k in ('correct','wrong','refused')} for a in ARMS})


def audit(raw,records):
    pin=verify_frozen()
    result=dict(lock=pin,controls=controls())
    for split,name in [('train','DEV.json'),('test','TEST.json')]:
        report=json.loads((records/name).read_bytes())
        need(report==json.loads(json.dumps(run(raw,split))),'independent replay')
        groups=report['tasks'].values()
        totals={s:summarize(groups,s) for s in ('full','text','shape')}
        changes={}
        for step in ('old_full','literal_logic','logic_context','context_full'):
            changes[step]={k:sum(t['full']['change'][step].get(k,0) for t in groups)
                for k in ('changed','gain','loss')}
        examples={}
        mask=0
        for task,buf in panels(raw,split):
            altered=re.sub(rb'\t[^\n]+',b'\t__ANSWER__\t__SUPPORT__',buf)
            need(list(T.view(buf))==list(T.view(altered)),'hidden columns')
            mask+=len(T.gold(buf))
            problems=diagnose(buf)
            if problems:
                examples[task]=problems
        result[split]=dict(totals=totals,masked=mask,changes=changes,diagnosis=examples)
    return result


if __name__=='__main__':
    out=Path(sys.argv[2])
    result=audit(S.obtain(sys.argv[1]),out)
    with (out/'AUDIT.json').open('x') as target:
        target.write(json.dumps(result,sort_keys=True,indent=1)+'\n')
    print(result['test'])
    print(result['train']['diagnosis'])
