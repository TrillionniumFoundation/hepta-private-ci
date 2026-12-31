"""Synthetic parser and holdout isolation, no source archive or network."""
from pathlib import Path
import json,sys
from hashlib import sha256
sys.path.insert(0,str(Path(__file__).resolve().parent))
from abc_source import compact,selected,summarize,need

def record(j):
    return dict(convo_id=j,original=[['agent','X "}{\\"'],['action',{}],['customer','ok'],
        ['customer','thank you'],['agent','done?'],['customer','ok'],['agent','ok'],['customer',str(j%7)]])
def check():
    b=compact(dict(test=[record(7000)],dev=[record(i) for i in range(6500,6513)],train=[record(i) for i in range(5636)]))
    cut=selected(b,'plan')
    need('test' not in cut)
    data=summarize(cut,'plan')
    pin=sha256(compact(data)).hexdigest()
    full=selected(b,'test')
    final=summarize(full,'test',pin)
    need(final['duplicates']==1 and sum(x[0] for x in final['full'])==3)
    need(sum(x[2] for x in final['full'])==1 and sum(x[1] for x in final['full'])==3)
    need(data['train'][-1]['hi']==5632 and sum(x['dialogs'] for x in data['dev'])==13)
    for i in range(3):
        copy=selected(b,'test')
        if i==0:
            copy['test'][0]['convo_id']=6500
        if i==1:
            copy['dev'][0]['original'][0][0]='unknown'
        try:
            summarize(copy,'test',pin if i!=2 else '1'*64)
        except ValueError:
            continue
        raise ValueError('negative')
    return data
if __name__=='__main__':
    sys.stdout.buffer.write(compact(check()))
