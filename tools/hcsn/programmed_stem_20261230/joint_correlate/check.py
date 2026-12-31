"""Small independent verifier of exported counts and semantic collision denominators."""
from pathlib import Path
from collections import Counter
import json,re

D=Path(__file__).resolve().parent
CARDS=('10324','21833','32423','43335','50136','61236','72525','83623')
WORDS=('wait','held','void')


def need(b):
    if not b:
        raise ValueError('bad evidence')


def inspect(stats,rows):
    by_state={stage:[] for stage in WORDS}
    count=0
    need(len(rows)==2 and list(stats['visits'])==['417','693'])
    for session,batch in enumerate(rows):
        expected=list(CARDS)
        if session:
            expected.reverse()
        need([r[0] for r in batch]==expected)
        for card,root,triplet in batch:
            serial,kind,x,d,n=map(int,card)
            terms=[x+i*d if kind<2 else x*d**i for i in range(n)]
            amount=terms[-1] if kind in (1,3) else sum(terms)
            need(len(triplet)==3 and re.fullmatch('[0-9a-f]{64}',root))
            need(triplet[0][:3]==triplet[2][:3] and triplet[0][2]!=triplet[1][2])
            for stage,(cell,ref,frame,old,new) in enumerate(triplet):
                need(ref==stats['visits'][session]+str(serial))
                need(cell==str(serial)+f'{amount if stage==1 else 0:03}')
                need(all(re.fullmatch('[0-9a-f]{64}',v) for v in (frame,old,new)))
                need(old!=new)
                by_state[WORDS[stage]].append((session,serial,amount if stage else 0,old,new))
                count+=1
    need(count==stats['observed_steps'] and 2*count==stats['media'])
    need(stats['wrong_stage_passed']==0 and stats['wrong_stage_attempts']==32)
    need(stats['masked_rejected']==stats['one_pixel_shift_rejected']==stats['media'])
    summary={}
    for word,table in by_state.items():
        counts={k:Counter() for k in ('first','second','between')}
        for a in table:
            for b in table:
                if a[:2]==b[:2]:
                    continue
                k=('first','second')[a[0]] if a[0]==b[0] else 'between'
                c=counts[k]
                c['pairs']+=2
                if a[2]==b[2]:
                    c['body_only']+=2
                    c['visit_only']+=2*int(a[0]==b[0])
                    c['order_only']+=2*int(a[1]==b[1])
                c['marked_content_equal']+=sum(int(x==y) for x,y in zip(a[3:],b[3:]))
        totals=Counter()
        for k,c in counts.items():
            m=stats['groups'][word][k]
            for name in ('pairs','body_only','visit_only','order_only','marked_content_equal'):
                need(m[name]==c[name])
            need(m['visible']==m['marked_content_equal']==0)
            need(m['legacy_content_equal']==m['audio_equal']==m['body_only'])
            need(m['png_after_digit_transplant']==m['png_now_identical']==m['body_only'])
            totals.update(m)
        summary[word]=dict(totals)
    return dict(tasks=count//3,totals=summary)


if __name__=='__main__':
    print(json.dumps(inspect(json.loads((D/'REPORT.json').read_text()),
                             json.loads((D/'TRACES.json').read_text())),sort_keys=True,indent=1))
