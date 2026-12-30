"""Secondary sixth-panel aggregate verification. No read of labels or texts
from panel five. Executed only after all test submissions are frozen."""
from pathlib import Path
import os,sys,re,json,mmap
from collections import Counter,defaultdict
from fractions import Fraction
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
for name in ('METAPILOT_HOME','META_THIRD_HOME','META_FOURTH_HOME','META_FIFTH_HOME'):
    if name in os.environ:sys.path.insert(0,os.environ[name])
import sixth_sample as panel
import sixth_source_check as physical
import fourth_verify as independent
import observer_audit as prior
from observer_audit import pin,sha,need,identity
from pilot_relation import path as official
from pilot_condition import graph
PRIMARY='6318170d658b89fadf1dab205542d8a6e08d4e9452992a7ed4726cf73ea01e7c'
RECEIPT='5861ef04136f01e4bbb619e175f332e8d1e61da5423ac829abfd4a5488de1cdb'
CODE='b7ab3c3885476b4847ab8def6e33dd116c44ec63d698c8addaf406e463ef0e8e'
FOUR='1f1dc2f738135b36d6b5cb8e256959cef003e3a7b978692f2c15d42365b18a4a'
FIVE='d92fdf04e7452c5b39b4c0710323b48de37b20a3236686914cdda32ff34eb2d8'
def extract(source,pm,h,old,fresh,points,types):
    output={}
    for key,role in ((f'{h}-hop/vanilla/qa_test.txt','question'),(f'{h}-hop/qa_test_qtype.txt','type')):
        size,digest=pm[key]
        name=source/key;need(not name.is_symlink())
        with name.open('rb')as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)as buf:
            need(len(buf)==size and sha(buf)==digest)
            start=0
            for j,match in enumerate(re.finditer(b'\n',buf)):
                row=(h,j);stop=match.start()
                if role=='question'and row in old:
                    a=buf.find(b'\t',start,stop);need(a>start)
                    points.add(buf[start:a].decode('utf8'))
                if row in fresh:
                    value=buf[start:stop].decode('utf8').rstrip('\r')
                    if role=='question':output[row]=value
                    else:types[row]=official(value,h)
                start=stop+1
            if start<size:
                row=(h,j+1)
                if role=='question'and row in old:
                    a=buf.find(b'\t',start,size);need(a>start);points.add(buf[start:a].decode())
                if row in fresh:
                    if role=='question':output[row]=buf[start:].decode()
                    else:types[row]=official(buf[start:].decode(),h)
    return output
def inputs(source,pins,meta,prev,third,four,five,train,owner,public,manual,receipt):
    check=physical.verify(meta,prev,third,four,five,owner,public)
    need(check['rechecked_length_and_crc']==768)
    _,order,blocks,_=panel.table(meta,prev,third,four,five,owner)
    need(physical.commitment(order)==receipt['order_commitment']and physical.commitment(blocks)==receipt['block_commitment'])
    old_schedules=panel.prior_coordinates(meta,prev,third,four,five)
    past=set().union(*map(set,old_schedules[:4]));future=set(order)
    need(len(past)==1824 and len(future)==768 and not past&future)
    need(not(past|future)&set(old_schedules[4]))
    pm=json.loads(pin(pins,prior.PINS))
    questions={};oldq=set();types={}
    for h in (1,2,3):questions.update(extract(source,pm,h,past,future,oldq,types))
    need(set(types)==set(questions)==future)
    names={int(i):v for i,v in (ln.split('\t')for ln in pin(prev/'entity/kb_entity_dict.txt',prior.DICTIONARY).decode().splitlines())}
    k=pm['kb.txt'];db=graph(pin(source/'kb.txt',k[1]).decode().splitlines())
    arrays=[(prior.PILOT/'isolated',prior.OLD,288),(prev/'blind_input',prior.MID,384),
            (third/'third_blind',prior.CURRENT,384),(four/'public',FOUR,768),(five/'public',FIVE,1536)]
    oldx=set()
    for directory,commit,n in arrays:oldx.update(x[0]for x in prior.archive(directory/'test.npz',commit,n))
    numerical=prior.archive(public/'test.npz',receipt['projection'],768)
    training={x[0]for x in prior.archive(train/'train.npz',prior.TRAIN,598)}
    text=[json.loads(x)for x in pin(train/'train_questions.jsonl',prior.TEXT).splitlines()]
    subjects={identity(q)[0]for q in text}
    old={identity(q)[1]for q in text[:288]};allforms={identity(q)[1]for q in text}
    rows=pin(manual,prior.ROUTES).decode().splitlines()
    mapping=dict(zip(sorted(allforms),[v for line in rows for v in line.split()[1:]],strict=True))
    old_programs={mapping[a]for a in old}
    groups=defaultdict(set);seenq=set();seenx=set();truth=[]
    for j,row in enumerate(order):
        q,answer=questions[row].split('\t')
        s,t=identity(q);p=types[row];x=numerical[j][0]
        truth.append((s,p,frozenset(answer.split('|'))))
        keys=['all',f'{row[0]}-hop','old'if t in old else 'additional'if t in mapping else 'unseen',
              'seen_topic'if s in subjects else 'novel_topic','route_old'if p in old_programs else
              'route_additional'if p in mapping.values()else 'route_uncovered']
        if q not in oldq and x not in oldx:keys.append('not_prior')
        if q not in text and x not in training:keys.append('not_train')
        if q not in text and q not in oldq:keys.append('without_text_overlap')
        if x not in oldx and x not in training:keys.append('without_mfcc_overlap')
        if 'not_train'in keys and 'not_prior'in keys:
            keys.append('not_prior_or_train')
            if x not in seenx and q not in seenq:keys.append('deduplicated')
        seenx.add(x);seenq.add(q)
        for g in keys:groups[g].add(j)
    return names,db,truth,groups,blocks
def audit(source,pins,meta,prev,third,four,five,train,owner,public,manual,folder,scores,seal,program,digest):
    pin(Path(independent.__file__),CODE)
    receipt=json.loads(pin(owner/'receipt_sixth.json',RECEIPT))
    primary=json.loads(pin(scores,digest))
    need(primary['score']==PRIMARY and primary['program']==program and primary['seal']==seal)
    actual=independent.inputs(folder,seal,program,receipt['projection'])
    need(actual.keys()==primary['arms'].keys())
    names,db,truth,groups,blocks=inputs(source,pins,meta,prev,third,four,five,train,owner,public,manual,receipt)
    result={k:prior.compare_sets(a,names,db,truth)for k,a in actual.items()}
    arms=pairs=tails=0
    for k,z in result.items():
        stats=primary['arms'][k]
        for g in stats.values():
            if g:
                sub=g['route_summary'];sub['emitted_types']=sub.pop('predicted_types')
        arms+=prior.check_groups(stats,z,truth,groups)
        acceptance=groups['all']-(z[0]['refused_topic']|z[0]['refused_route'])
        need(primary['nonrefusal'][k]==dict(n=768,accepted=len(acceptance),
             accepted_joint=len(acceptance&z[0]['joint']),accepted_exact=len(acceptance&z[0]['exact']),
             accepted_triple=len(acceptance&z[0]['triple'])))
    for pair,v in primary['comparisons'].items():
        a,b=pair.split('_vs_');pairs+=prior.check_pair(v,result[a],result[b],groups)
        tails+=independent.validate_permutations(primary['checks'][pair],result[a],result[b],groups,blocks)
    return dict(sha256=sha(Path(__file__).read_bytes()),rows=768,arms=len(result),compared=len(primary['comparisons']),
            nonempty_arm_groups=arms,nonempty_pair_groups=pairs,block_tails=tails,seal=seal,program=program,evaluation=digest)
if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1:]==['--synthetic-only']:
        result=dict(inherited=independent.controls(),sha256=sha(Path(__file__).read_bytes()),synthetic_only=True)
    else:
        need(len(sys.argv)==17);result=audit(*map(Path,sys.argv[1:14]),*sys.argv[14:])
    print(json.dumps(result,sort_keys=True))
