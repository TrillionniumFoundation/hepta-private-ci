"""No executable invocations. Verify exact native markers, projected receipts and integer equations."""
from pathlib import Path
import argparse
import json
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from binding import registered, files, H, MAIN, PREFIX, REPEAT, raw, doc, EXTRA, publication
from capture import capture, BASE, TREE, NEW, SINGLE, FULL, statuses
from model import require, audit
from reference import compare


def read_native(data, selector, marker, count, consumers):
    text=data.decode()
    require('\x00' not in text and '/home/' not in text and '/Users/' not in text,'native scope')
    require(text.count('test '+PREFIX+selector+' ... ')==1 and text.count('running 1 test')==1,
            'one native invocation')
    require(statuses(text)==[[1,0,0,0,consumers-1]] and text.count('test result:')==1, 'test terminal')
    observed=[json.loads(line.split(marker,1)[1]) for line in text.splitlines() if marker in line]
    require(len(observed)==count and text.count(marker)==count, 'exact marker count')
    return observed


def evidence(projection,native,binding):
    original=native['initial']
    repeat=native['independent']
    missed,final=native['skipped'],native['resume']
    for group,rc in [(original,1),(missed,1),(repeat,0),(final,0)]:
        require(group['state']==('succeeded' if rc==0 else 'failed') and group['exit']==rc and
                all(c['rc']==0 for c in group['commands'].values()),'job and contained exits')
    require((original['assertion_line'],missed['assertion_line'])==(88,71) and 'lint' not in original['commands'],
            'original failure boundary')
    for key,record in (('order',original), ('more',missed)):
        filename='failed-'+key+'.json'
        require(H(raw(filename))==record['receipt_sha256'] and
                doc(filename)['state']=='failed' and doc(filename)['exit']==1 and
                statuses(doc(filename)['output'])==record['tests'],'archived first attempts')
    materialized=original['trees'][0][1]
    require(materialized in (5693,5694,5695) and
            original['trees']==[[t,materialized,36222] for t in [BASE,TREE]] and
            missed['trees']==[[TREE,materialized,36222]] and
            final['trees']==repeat['trees']==[[TREE,materialized,36222]]*2 and final['complete']==TREE,'same tree')
    after=binding['formatted_delta']
    require(original['staged']==[TREE,NEW,binding['combined']['sha256'],str(after['bytes']),after['sha256']],
            'staged object')
    require(original['proof']==dict(sha256=H(raw('order.json')),size=len(raw('order.json')),
            generations=[e['generations'] for e in projection]),'original projection')
    require(original['source_sha256']=='212393ab5f5b8f59c885151a49a95bcdf0091456f3d4a1c8fe3a0a4e6e1cde47',
            'runner identity')
    count=original['tests'][0][-1]+1
    require(count==1710 and original['tests']==[[1,0,0,0,count-1],[4,0,1,0,count-5]] and
            repeat['tests']==[[1,0,0,0,count-1]]*2 and missed['tests']==[[0,0,1,0,count-1]]
            and final['tests']==[[5,0,0,0,count-5]],'native totals')
    for record,label in ((missed,'twice'),(repeat,'twice_selected'),(repeat,'order2')):
        source=raw(label+'.log')
        require(record['commands'][label]==dict(size=len(source),sha256=H(source),rc=0),'raw test output')
    for label,expected in [('all',original['tests'][1:]),('selected',final['tests'])]:
        text=raw(label+'.log').decode()
        require(statuses(text)==expected and '<BUILD>/'+repeat['executable'] in text,'suite terminal')
        cases=re.findall(r'^test (.+?) \.\.\. (ok|ignored)(?:, .*)?$',text,re.M)
        roster={PREFIX+name:'ok' for name in [MAIN]+EXTRA}
        if label=='all':
            roster[PREFIX+REPEAT]='ignored'
        require(len(cases)==5 and dict(cases)==roster,'all five named selectors')
    skipped=raw('twice.log').decode()
    require(PREFIX+REPEAT+' ... ignored' in skipped and statuses(skipped)==missed['tests']
            and FULL not in skipped,'skipped has no observations')
    require(repeat['repeat_match']=='True','runner repeat')
    reread=read_native(raw('order2.log'), MAIN, SINGLE, 4, count)
    require(reread==projection and json.dumps(reread,sort_keys=True).encode()==raw('order.json'),
            'same four projected objects')
    control,=read_native(raw('twice_selected.log'), REPEAT, FULL, 1, count)
    return control,dict(tree=TREE, listed=count, single=1, initial_set_passed=4,initial_set_ignored=1,
             second_attempt_ignored=1, first_two_wrapper_exits=[1,1], last_two_wrapper_exits=[0,0],
             set_including_single=5, repeat_order=1,
             original_one_receiver_repeat=1, independent_selector_count=5,
             original_and_second_order_equal=True, exe_sha256=repeat['executable_sha256'])


def verify(root=None):
    p, qualification=registered()
    binding=files()
    data=doc('order.json')
    receipts=doc('native.json')
    if root is not None:
        require(capture(root)==receipts,'original stage96')
    control,activity=evidence(data,receipts,binding)
    model=audit(data,p)
    reference=compare(control,data,p)
    return dict(registry=qualification,scope='fixed growth development histories, one process per test invocation',
                source=binding, publication=publication(TREE,receipts), native=activity, finite_observation=model, separate_reference=reference)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--stage96',type=Path)
    args=parser.parse_args()
    encoded=json.dumps(verify(args.stage96),indent=2,sort_keys=True)+'\n'
    if args.check:
        require(encoded==(HERE/'verified.json').read_text(),'summary')
        print('OK four local order projections, retained generation differences, HOLD_NO_GO')
    else:
        print(encoded,end='')
