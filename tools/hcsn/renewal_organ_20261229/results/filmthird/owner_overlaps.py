"""Owner-only overlap checks. No outcome values or content enter selection.
Report only aggregate measurements after the corresponding output seal."""
from pathlib import Path
import sys,os,json,io,zipfile,hashlib
from collections import Counter
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
for k in ('METAPILOT_HOME','META_SECOND_HOME'):
    if os.environ.get(k):sys.path.insert(0,os.environ[k])
from third_audio import schedule,THIRD,project
from cover521 import pin,PLAN,numeric,need,form,sha
import pilot_source as data
from pilot_project import order as first_order,load_index
PILOT=Path(data.__file__).resolve().parent
SOURCE='b6decd3ce96cdcc7aaccfb93dabfda82165c9a42673a4f1ef3af57b9256fc57f'
TRAIN_LOCK='e72443a9ddd1246a2bbce8d007d24790d899d7dc36877f1c34c3ea2a01a32da0'
THIRD_LOCK='140c7a03f039aa703e054ae459424c2a797e1eca00dfc8402064945e87547d4a'
def source_rows(root,pins,h):
    k=f'{h}-hop/vanilla/qa_test.txt'
    raw=pin(root/k,pins[k][1]);need(len(raw)==pins[k][0])
    rows=[]
    for line in raw.splitlines():
        pos=line.index(b'\t');need(pos>0)
        rows.append(line[:pos])
    need(len(rows)==data.TEST[h-1])
    return rows
def items(public,identity,questions):
    rows=[]
    with zipfile.ZipFile(io.BytesIO(pin(public,identity)))as z:
        keys=[f'row_{i:06d}.npy'for i in range(len(questions))]
        need(z.namelist()==keys)
        for k,q in zip(keys,questions,strict=True):
            raw=z.read(k);numeric(raw)
            a=np.load(io.BytesIO(raw),allow_pickle=False)
            rows.append((q,raw,a.tobytes()))
    return rows
def groups(root,pins,catalogue,prior,training,third_public,owner):
    trial=json.loads(pin(HERE/'cover521_status.json',TRAIN_LOCK))
    third=json.loads(pin(owner/'receipt_third.json',THIRD_LOCK))
    need(project(catalogue,owner,prior/'blind_owner',third_public,'check')==third)
    config=json.loads(pin(HERE/'cover_protocol.json',PLAN))
    pinmeta=json.loads(pin(pins,SOURCE))
    held=json.loads(pin(HERE/'third_protocol.json',THIRD))
    samples,_,_,first,second=schedule(catalogue,owner,prior/'blind_owner')
    ordering=first_order((PILOT/'mix.bin').read_bytes(),'test')
    orig=[(h,load_index(h,'test')[j])for h,j in ordering]
    need(set(first)==set(orig) and len(set(orig+second+samples))==1056)
    corpus={h:source_rows(root,pinmeta,h)for h in (1,2,3)}
    def q(order):return [corpus[h][j]for h,j in order]
    old=items(PILOT/'isolated/test.npz',held['earlier_1'],q(orig))
    mid=items(prior/'blind_input/test.npz',held['earlier_2'],q(second))
    fresh=items(third_public/'test.npz',third['projection'],q(samples))
    trial_files=trial['files']
    text=pin(training/'train_questions.jsonl',trial_files['train_questions.jsonl']['sha256']).splitlines()
    rows=items(training/'train.npz',trial_files['train.npz']['sha256'],[json.loads(s).encode('utf8')for s in text])
    old_train=items(PILOT/'isolated/train.npz',config['prior_npz'],[json.loads(s).encode('utf8')for s in
                    pin(PILOT/'isolated/train_questions.jsonl',config['prior_text']).splitlines()])
    need(len(rows)==598 and len(old_train)==288 and rows[:288]==old_train)
    return dict(first288=old,second384=mid,third384=fresh,old_train=rows[:288],
                add_train=rows[288:],full_train=rows)
def metrics(x,y):
    out={}
    for k,key in enumerate(('text_utf8','npy_raw','numeric','joint_text_and_numeric')):
        a=Counter(r[k]if k<3 else(r[0],r[2])for r in x)
        b=Counter(r[k]if k<3 else(r[0],r[2])for r in y)
        shared=a.keys()&b.keys()
        out[key]=dict(shared_values=len(shared),left_rows=sum(a[t]for t in shared),
            right_rows=sum(b[t]for t in shared),pair_count=sum(a[t]*b[t]for t in shared))
    return out
def contaminated(rows,bank):
    q={t[0]for t in bank};v={t[2]for t in bank}
    return [a in q or b in v for a,_,b in rows]
def review(parts):
    tests=['first288','second384','third384']
    summaries={};counts={}
    for i,k in enumerate(tests):
        probe=parts[k]
        for j in tests[:i]+['old_train','add_train','full_train']:
            summaries[k+'_vs_'+j]=metrics(probe,parts[j])
        old=sum([parts[t]for t in tests[:i]],[])
        counts[k]=dict(n=len(probe),exact_prior=sum(contaminated(probe,old)),
            exact_train=sum(contaminated(probe,parts['full_train'])),
            independent_of_prior_and_expanded_train=len(probe)-sum(contaminated(probe,old+parts['full_train'])))
    return dict(program=sha(Path(__file__).read_bytes()),exact_physical_indices_across_official_tests=1056,
                folds=counts,comparisons=summaries)
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==8)
    print(json.dumps(review(groups(*map(Path,sys.argv[1:]))),sort_keys=True,indent=2))
