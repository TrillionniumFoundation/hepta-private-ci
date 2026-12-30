"""No fitting. Evaluate frozen numeric and symbolic programs on pinned test files only."""
from hashlib import sha1,sha256
import json
from pathlib import Path
import sys

from model import HERE,ARMS,Program
from reference import generated,invalid,reference,phrases

ARM_ORDER=('interpreter',)+ARMS
SOURCE=json.loads((HERE/'SOURCE.json').read_bytes())
CACHE=HERE/'.cache'


def require(x):
    if not x:
        raise ValueError('failed SCAN verification')


def git_blob(payload):
    return sha1(b'blob '+str(len(payload)).encode()+b'\0'+payload).hexdigest()


def decode(path,identity):
    data=path.read_bytes()
    require(len(data)==identity['bytes'] and git_blob(data)==identity['blob'])
    commands=[]
    answers=[]
    for line in data.decode('ascii').splitlines():
        if not line.strip():
            continue
        question,marker,target=line.partition(' OUT: ')
        require(marker and question.startswith('IN: ') and target.strip())
        commands.append(question[4:])
        answers.append(tuple(target.split()))
    require(len(commands)>0)
    return commands,answers,sha256(data).hexdigest()


def fingerprint(rows):
    h=sha256()
    for row in rows:
        text=' '.join(row) if row is not None else '<reject>'
        h.update(text.encode('ascii')+b'\n')
    return h.hexdigest()


def panel(commands,gold,bank,commitments):
    require(len(commands)==len(gold)>0)
    results=[]
    for arm in ARM_ORDER:
        pred=list(map(reference,commands)) if arm=='interpreter' else bank[arm].predict(commands)
        require(len(pred)==len(commands))
        wrong=[i+1 for i,(p,y) in enumerate(zip(pred,gold)) if p!=y]
        reject=sum(p is None for p in pred)
        results.append([len(gold)-len(wrong),reject,wrong[0] if wrong else None])
        commitments[arm].update(bytes.fromhex(fingerprint(pred)))
    return dict(n=len(commands),unique=len(set(commands)),max_actions=max(len(y or ()) for y in gold),
                target_sha256=fingerprint(gold),metrics=results)


def swaps(program):
    clauses=list(phrases())
    first=[a+' and '+b for a in clauses for b in clauses]
    other=[b+' and '+a for a in clauses for b in clauses]
    inferred1=program.predict(first)
    inferred2=program.predict(other)
    collision=0
    wrong=0
    for a,b,p,q in zip(first,other,inferred1,inferred2):
        x,y=reference(a),reference(b)
        collision+=x==y
        wrong+=(x!=y and p==q)
    return dict(ordered_pairs=len(first),same_target=collision,different_target_merged=wrong)


def test(allow_missing=False):
    for file,pin in json.loads((HERE/'FREEZE.json').read_bytes()).items():
        require(sha256((HERE/file).read_bytes()).hexdigest()==pin)
    bank={arm:Program(arm) for arm in ARMS}
    commitments={arm:sha256() for arm in ARM_ORDER}
    missing=[]
    splits={}
    union={}
    conflicts=0
    for name,identity in SOURCE['files'].items():
        path=CACHE/name
        if not path.is_file():
            missing.append(name)
            continue
        commands,gold,sha=decode(path,identity)
        report=panel(commands,gold,bank,commitments)
        report['file_sha256']=sha
        report['distinct_actions']=len(set(gold))
        splits[name]=report
        for x,y in zip(commands,gold):
            conflicts+=union.setdefault(x,y)!=y
    require(allow_missing or not missing)
    unique=panel(list(union),list(union.values()),bank,commitments) if union else None
    synthetic={}
    local=set()
    for title,rows in generated():
        gold=list(map(reference,rows))
        require(all(gold))
        synthetic[title]=panel(rows,gold,bank,commitments)
        if title in ('one','two'):
            local.update(rows)
    require(len(local)==20910)
    synthetic['invalid']=panel(invalid(),[None]*len(invalid()),bank,commitments)
    a=bank['hia48']
    order=swaps(a)
    states={f'{n},{delay}':[round(lo,12),round(hi,12)] for (n,delay),(lo,hi) in a.levels.items()}
    audits={k:p.audit() for k,p in bank.items()}
    hashes={k:h.hexdigest() for k,h in commitments.items()}
    return dict(schema='hepta.composition.scan.v1',authority='DENY_ALL',external_actions=0,
        training_files=0,source_commit=SOURCE['commit'],freeze_sha256=sha256((HERE/'FREEZE.json').read_bytes()).hexdigest(),
        order=ARM_ORDER,columns=['exact','rejected','first_error_1_based'],official=splits,
        missing=missing,official_distinct_inputs=unique,official_conflicting_rows=conflicts,
        official_outside_local_grammar=len(set(union)-local),constructed=synthetic,swaps=order,
        audits=audits,terminal_levels=states,ordered_prediction_sha256=hashes)


if __name__=='__main__':
    require(sys.argv[1:] in ([],['--allow-missing']))
    print(json.dumps(test(len(sys.argv)>1),sort_keys=True,separators=(',',':')))
