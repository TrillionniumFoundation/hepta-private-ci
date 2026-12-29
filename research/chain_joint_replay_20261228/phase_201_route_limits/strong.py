from pathlib import Path
import sys,json,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from profile201 import *
def verify_cloud():
    rec=obj('rog-s201receipt-succeeded.json')
    src=obj('rog-s201route-succeeded.json')
    a=obj('colab.json')
    need(rec['exit']==src['exit']==0 and 'NO_READY_ACCOUNT' in src['output'] and 'COLLECTED succeeded' in rec['output'],'provider')
    for k in ['route201.py','colab.json']:
        need(hashlib.sha256(raw(k)).hexdigest() in rec['output'],'cloud id')
    need(a.pop('python')=='3.13.18','python')
    need(pack(a)==pack(material()),'enumeration')
    return a['digest']
def run():
    d=checked()
    need(pack(d)==raw('result.json'),'profiles')
    a=obj('sample.json')['first']
    totals=[sum(int(row[1][i]) for row in a['rows'])for i in range(8)]
    need(totals==[100,119,116,125,120,123,132,164],'arms')
    extra={}
    for k,base,choices in [('lexical',7,list(range(7))),('lexical_original',7,[1]),('lexical_expert1',7,[3]),('balanced',6,[1,2,3,4,5])]:
        for level in ['row','file']:
            extra[k+'_'+level]=summarize(a,level,base,choices)
    need(extra['lexical_file']['opportunities']==[(5,1)]and extra['lexical_original_file']['opportunities']==[],'strong profile')
    cases={**d['profiles'],**extra}
    return dict(groups=len(cases),curves=3*len(cases),budget_entries=3*sum(x['n']+1 for x in cases.values()),first_totals=dict(zip(a['arms'],totals)),extra=extra,production=False,decision='NO_UPDATE',registered_replaced=False,prospective_batches=0)
if __name__=='__main__':
    digest=verify_cloud()
    y=run()
    if (ROOT/'extra.json').exists():need(raw('extra.json')==pack(y),'extra')
    else:
        with (ROOT/'extra.json').open('xb')as f:f.write(pack(y))
    print(digest,y['groups'],y['curves'],y['budget_entries'])
