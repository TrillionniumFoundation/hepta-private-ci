"""Separate process. It cannot write the model, the programs, or the prediction handoff."""
from registry import *
import re,unicodedata
from data import NAME,checked
def norm(s):return ' '.join(re.findall(r'[^\W_]+',unicodedata.normalize('NFKC',s).casefold()))

def score(corpus,tmp):
    locked()
    report=read(tmp/'receipts.json')
    need(report['seal']['score_input']==sha((tmp/'for_score.json').read_bytes()))
    payload=read(tmp/'for_score.json')
    rows=checked((corpus/NAME).read_bytes())
    need(payload['questions']==sig([q for row in rows for q in row['questions']]))
    gold=[]
    cases=[]
    for row in rows:
        targets={norm(v) for v in [row['new_answer'],*row.get('new_answer_alias',[])] if v and norm(v)}
        need(targets)
        cases.append(range(len(gold),len(gold)+len(row['questions'])))
        gold.extend([targets]*len(row['questions']))
    names={int(k):norm(v) for k,v in payload['labels'].items()}
    statuses=['answer','invalid','no_path','no_evidence','conflict','empty','disagreement']
    def vote(i,z):return 'silent' if not z[1] else 'right' if names[z[1]] in gold[i] else 'wrong'
    outputs=payload['outputs']
    first=outputs['merged']
    def evaluate(z,ix,complete=False):
        counts=Counter(vote(i,z[i]) for i in ix)
        result=dict(n=len(ix),right=counts['right'],wrong=counts['wrong'],silent=counts['silent'],
            utility=counts['right']-4*counts['wrong'],reasons=dict(Counter(statuses[z[i][0]] for i in ix)),
            transition=dict(Counter(vote(i,first[i])+'->'+vote(i,z[i]) for i in ix)),
            changed_answer=sum(z[i][1]!=first[i][1] for i in ix))
        if complete:
            hits=[[vote(i,z[i])=='right' for i in case] for case in cases]
            result['case_n']=len(cases)
            result['case_any']=sum(map(any,hits))
            result['case_all']=sum(map(all,hits))
        return result
    ix=payload['positions']
    need(len(ix)==72 and len(gold)==9000)
    metrics={k:dict(all=evaluate(seq,range(len(gold)),True),formal=evaluate(seq,ix),
              blind=evaluate(seq,ix[:24]),conditional=evaluate(seq,ix[24:])) for k,seq in outputs.items()}
    for key in ['all','formal','blind','conditional']:
        prior=read(NV/'RESULTS.json')['metrics']['edited']
        base=prior['numeric']['field'] if key=='all' else prior['formal'][{'formal':'all','blind':'blind','conditional':'routed'}[key]]
        need(all(metrics['merged'][key][k]==base['new'][k] for k in ['right','wrong','silent','utility']))
    need(metrics['complete']==metrics['restored'])
    report['metrics']=metrics
    return report
if __name__=='__main__':
    need(len(sys.argv)==3)
    path=Path(sys.argv[2]).resolve()
    need(path.parent==HERE)
    put(path/'summary.json',score(Path(sys.argv[1]),path))
