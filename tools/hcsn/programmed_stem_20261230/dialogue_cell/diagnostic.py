"""Post-hoc distribution of known SGD replies. Outputs only abstract counts."""
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
import json,re,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from context_transfer import later as L
from context_transfer.model import need,key,params

CUES={
    'name':r'\b(title|name|label|called|call|what event|type|kind)\b',
    'time':r'\b(what time|when|time|start|hour|o.clock)\b',
    'location':r'\b(where|address|location|place|held|venue)\b',
    'calendar':r'\b(schedule|calendar|event|meeting|appointment)\b',
    'alarm':r'\b(alarm|wake)\b',
    'transaction':r'\b(book|reservation|ticket|buy|purchase)\b'
}
WORDS=set('at in around near by named called title name event location place is be for the a an will it starts start this to add have schedule that of time and with on my me meeting appointment set from as about begin begins should would like am pm'.split())


def profile(values):
    sums=defaultdict(Counter)
    for s,f,prior,sys_reply,prev_user in values:
        gold=L.score.tagged(s,f)
        prop=params(4,s)[0]
        roles='+'.join(sorted(k for k,p in CUES.items() if re.search(p,sys_reply,re.I))) or 'other'
        earlier=[L.M.G.classify(v)['index'] for v in prior]
        sums['prompt'][roles]+=1
        sums['parent_history'][(str(earlier[-1]) if earlier else 'first')+'_'+str(4 in earlier)]+=1
        sums['question'][str('?' in sys_reply)]+=1
        sums['user_context'][str(bool(re.search(CUES['calendar'],prev_user,re.I)))]+=1
        sums['kinds']['+'.join(k for k,_,_ in sorted(gold,key=lambda h:h[1]))]+=1
        for k,a,b in gold:
            left=key(s[:a])
            right=key(s[b:])
            pre=left[-1] if left and left[-1] in WORDS else ('other' if left else 'beginning')
            post=right[0] if right and right[0] in WORDS else ('other' if right else 'end')
            sums[k+'_brackets'][pre+'_'+post]+=1
            sums[k+'_form'][' '.join('N' if x.isdigit() else ('am-pm' if x in ('am','pm') else 'word') for x in key(s[a:b])[:6])]+=1
            near=[(abs(i-a)+abs(j-b),i-a,j-b) for label,i,j in prop if k==label]
            sums[k+'_offset'][str(min(near)[1:]) if near else 'none']+=1
    return {k:dict(v.most_common(16)) for k,v in sums.items()}


def run(folder):
    # Reconstruct the exact old cohorts. No new dev dialog is accessed here.
    selected={}
    collect=L.collect
    def scan(dialogues):
        rows=collect(dialogues)
        for i,j,s,f in rows.get('response',()):
            history=dialogues[i]['turns'][:j]
            us=[t['utterance'] for t in history if t['speaker']=='USER']
            if f['service']=='Calendar_1':
                selected[id(f)]=(us,history[-1]['utterance'],us[-1])
        return rows
    L.collect=scan
    try:
        _,later,exclude,parents=L.source_rows(folder)
    finally:
        L.collect=collect
    dg,panels=L.propose(later,exclude,parents)
    L.R.record('SECOND_DECISIONS',dict(lock='e5683b069923422b140d4c0417608211a0fdd25eeee62ce98be34756e31ab965',
                  arms=L.M.NAMES,panels=dg,authority='DENY_ALL',executed=False),'verify')
    rows=[(s,f,*selected[id(f)]) for s,f,_,_ in panels['response_train']]
    need(len(rows)==451)
    return dict(count=len(rows),stats=profile(rows),authority='DENY_ALL',executed=False)


if __name__=='__main__':
    print(L.R.encoded(run(Path(sys.argv[1]))).decode(),end='')
