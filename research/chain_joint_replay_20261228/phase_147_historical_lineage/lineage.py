"""Read-only, optional row identity check for the frozen stage7/prereg/holdout.py engine.
No production decision. Never fill in a producer's key from array position.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import sys

HERE=Path(__file__).resolve().parent
PIN='defde32284afb2afe6a71020270ce76fcb480b8fbfb062ef7ace476ff841534e'
ENGINE='0a82122c5478d3e408e54276f77bd623d5dd7bf0c1cfd830f11ef6b9f7902473'
VERSION='lineage147.1'


def need(test,code):
    if not test:
        raise ValueError(code)


def digest(x):
    need(type(x)==str and re.fullmatch('[0-9a-f]{64}',x) and x!='0'*64,'BAD_HASH')
    return x


def sha(b):
    return sha256(b).hexdigest()


def hashed(x):
    return sha(json.dumps(x,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode())


def history():
    b=(HERE/'sample.json').read_bytes()
    need(sha(b)==PIN,'HISTORY_DRIFT')
    return set(json.loads(b)['already_observed_commits'])


def engine(root):
    path=root/'holdout.py'
    need(sha(path.read_bytes())==ENGINE,'ENGINE_DRIFT')
    # The original module verifies the protocol, lineage and exclusion registry at load time.
    return runpy.run_path(str(path))


def task_id(registration,slot,task):
    """Recompute from the individual task's observed blind metadata at each producer."""
    return hashed([VERSION,'task',digest(registration),slot,task])


def commit(kind,channel,task,value,nonce=None):
    """Per-output receipt, made from the actual row before transport; never use a later sorted label."""
    need(kind in ('runs','labels'),'BAD_KIND')
    need((kind=='runs' and nonce is None) or (kind=='labels' and digest(nonce)),'NONCE_SCOPE')
    return hashed([VERSION,kind,channel,digest(task),value,nonce])


def roster(registration,tasks,seen):
    need(not any(t['commit'] in seen for t in tasks.values()),'PREVIOUSLY_OBSERVED_COMMIT')
    result={k:task_id(registration,k,t) for k,t in tasks.items()}
    need(result and len(set(result.values()))==len(result),'NO_UNIQUE_TASKS')
    return result


def compare(ids,expected,observed,kind,nonce=None):
    """Check both slot keys and upstream task IDs. No dropping, no zipping, no imputing."""
    need(type(observed)==dict and set(observed)==set(expected),'CHANNEL_SET')
    matched=0
    for channel,values in expected.items():
        claims=observed[channel]
        need(type(claims)==dict and set(claims)==set(values) and set(values)<=set(ids),'SLOT_SET')
        for slot,value in values.items():
            rec=claims[slot]
            need(type(rec)==dict and set(rec)=={'id','claim'},'CLAIM_FIELDS')
            need(digest(rec['id'])==ids[slot],'TASK_ALIGNMENT')
            need(digest(rec['claim'])==commit(kind,channel,rec['id'],value,nonce),'OUTPUT_ALIGNMENT')
            matched+=1
    return matched


def witness(h,folder,name,kind,intake_sha,ids,expected,nonce=None):
    """Follow existing digest-named evidence to an envelope, retaining the actual underlying record."""
    b=(folder/digest(name)).read_bytes()
    need(sha(b)==name,'EVIDENCE_DRIFT')
    obj=h['strict'](b)
    h['exact'](obj,['schema','kind','intake','origin','channels'])
    need(obj['schema']==VERSION and obj['kind']==kind and obj['intake']==digest(intake_sha),'WITNESS_CONTEXT')
    origin=folder/digest(obj['origin'])
    need(origin.is_file() and origin.stat().st_size>0,'MISSING_ORIGIN')
    with origin.open('rb') as f:
        import hashlib
        need(hashlib.file_digest(f,'sha256').hexdigest()==obj['origin'],'ORIGIN_DRIFT')
    return compare(ids,expected,obj['channels'],kind,nonce)


def bind(h,receipt,folder,step):
    need(receipt['step']==step and step in ('intake','seal','score'),'STAGE_MISMATCH')
    stages=receipt['stages']
    need(len(stages)=={'intake':2,'seal':3,'score':4}[step],'STAGE_LENGTH')
    spec=stages[0]['payload']
    need(spec['mode']=='prospective','NOT_PROSPECTIVE')
    # Replay the original chain and original accounting. This is not a substitute for its gates.
    rebuilt=h['chain'](stages)
    need(h['packed'](rebuilt)==h['packed'](receipt),'RECEIPT_DRIFT')
    intake=stages[1]['payload']
    ids=roster(stages[1]['prior'],intake['tasks'],history())
    h['evidence'](stages,folder)
    arms=h['ARMS']
    n=len(ids)
    result=dict(stage=step,scheduled=n,scheduled_returns=len(arms)*n,roster_sha256=hashed(ids),
                stage7_blocking=receipt['result']['blocking'],external_authentication_verified=False)
    if step=='intake':
        return result
    intake_digest=h['chain'](stages[:2])['sha256']
    runs=stages[2]['payload']
    reported={arm:{slot:observed[arm] for slot,observed in runs['returns'].items() if arm in observed}
              for arm in arms}
    count=witness(h,folder,runs['execution_receipt_sha256'],'runs',intake_digest,ids,reported)
    # The engine keeps every scheduled missing return in its denominator; no replacement results.
    audit,pred=h['account'](spec,intake,runs)
    missing=sum(a['states'].get('missing',0) for a in audit['arms'].values())
    need(count+missing==len(arms)*n,'RETURN_DENOMINATOR')
    result.update(bound_returns=count,missing_returns=missing,
                  incomplete_or_ineligible=sum(v is None for row in pred.values() for v in row.values()))
    if step=='score':
        reveal=stages[3]['payload']
        result['bound_labels']=witness(h,folder,reveal['source_audit_sha256'],'labels',intake_digest,
                                        ids,{'label':reveal['labels']},reveal['nonce'])
        need(result['bound_labels']==n,'LABEL_DENOMINATOR')
        result['stage7_conditions_met']=receipt['result']['statistical_conditions_met']
    return result


def status():
    return dict(schema=VERSION,known_prior_commits=len(history()),qualified_new_batches=0,
                status='HOLD',decision='NO_UPDATE',production=False,
                needed=['PROSPECTIVE_INTAKE','PRODUCER_ROW_IDS','INDEPENDENT_LABEL_BINDINGS',
                        'EXTERNAL_CUSTODY_AND_LATER_HISTORY_REVIEW'])


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('step',choices=['status','intake','seal','score'])
    ap.add_argument('--engine',type=Path)
    ap.add_argument('--receipt',type=Path)
    ap.add_argument('--evidence',type=Path)
    a=ap.parse_args()
    if a.step=='status':
        need(not any([a.engine,a.receipt,a.evidence]),'NO_EXTRA_INPUT')
        out=status()
    else:
        need(all([a.engine,a.receipt,a.evidence]),'MISSING_INPUT')
        h=engine(a.engine)
        result=bind(h,h['strict'](a.receipt.read_bytes()),a.evidence,a.step)
        out=dict(schema=VERSION,status='HOLD',decision='NO_UPDATE',production=False,
                 metadata_checked=True,result=result)
    print(json.dumps(out,indent=2,sort_keys=True))


if __name__=='__main__':
    try:
        main()
    except (ValueError,TypeError,KeyError,IndexError,OSError,OverflowError,AttributeError) as exc:
        code=str(exc)
        if not re.fullmatch('[A-Z_]{1,64}',code):
            code='MISSING_OR_INCONSISTENT_INPUT'
        print(json.dumps(dict(decision='NO_UPDATE',production=False,status='HOLD',error=code)))
        sys.exit(2)
