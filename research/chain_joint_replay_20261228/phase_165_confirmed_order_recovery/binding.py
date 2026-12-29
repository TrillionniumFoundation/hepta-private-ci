"""Identity, registry and source links. Does not execute any build or runner."""
from ast import literal_eval
from base64 import b64decode
from hashlib import sha1,sha256
import json
from pathlib import Path
import re
import zlib

from model import policy, require

HERE=Path(__file__).resolve().parent
CURRENT_PATH='trillionnium/crates/trnm-pon-node/src/store/growth/tests/confirmation.rs'
FORMAL='formal/pon-nakamoto-v1/joint_consensus_qualification.py'
BASE='1b238743f323e942efd8ca43aaff8b363bc6d69d'
OLD='f7899417267332a36d06819d3ca637a38e64a39b'
NEW='4cedd332746486be9c26a3b798cb4ce66d5ff461'
PREFIX='store::growth::tests::confirmation::'
MAIN='growth_receivers_converge_after_opposite_admission_orders_and_restart'
REPEAT='growth_confirmation_distinguishes_two_inclusions_of_one_payment'
EXTRA=['growth_confirmation_reaches_independent_native_receiver_and_cold_reopen',
       'growth_clock_batch_tracks_explicit_and_cold_recovery_across_branches',
       REPEAT, 'receiver_wall_clock_and_reopened_history_across_profiles']
H=lambda x:sha256(x).hexdigest()
GIT=lambda b:sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
META=lambda b:dict(blob=GIT(b),sha256=H(b),bytes=len(b))
raw=lambda name:(HERE/name).read_bytes()
doc=lambda name:json.loads(raw(name))
parent=lambda:zlib.decompress(b64decode(raw('prior.zb64').strip(),validate=True))


def registered():
    reg=doc('register.json')
    gate=doc('gate-require-qualified.json')
    check=doc('gate-check.json')
    pair=doc('pair.json')['sources']
    require(H(raw('pair.json'))=='06101a27e0a6e0fa26269ef1792233237b28ad2ede61917dd39f3372c07886dd'
            and len(pair)==2, 'historical register receipts')
    for obj in (gate,check):
        require(obj['contract_sha256']==H(raw('register.json'))
                and obj['source_files_checked']==len(reg['source_sha256'])==23,
                'source binding scope')
        require(all(obj[k]==reg[k] for k in ('source_sha256','parameters','properties','qualification',
                                             'unknown_parameters','native_semantics')), 'register report')
    for history in pair:
        files=history['files']
        require(files['config/pon/joint-consensus-qualification-v1.json']==META(raw('register.json')) and
                files['config/pon/devnet-v1.json']==META(raw('devnet.json')), 'development profile')
        require(all(files[path]['sha256']==sha for path,sha in reg['source_sha256'].items())
                and CURRENT_PATH not in reg['source_sha256'], 'historical map and test-only role')
        for flags in ('-B','-BO'):
            for option,rc,filename in [('--check',0,'gate-check.json'),
                                        ('--require-qualified',3,'gate-require-qualified.json')]:
                require(history['gates'][flags+' '+option] == dict(cmd=['python3',flags,FORMAL,option],
                      rc=rc,stderr_sha256=H(b''),stdout=META(raw(filename))), 'historical checker receipt')
    p=policy(reg,doc('devnet.json'),gate)
    return p,dict(historical_gate_sources=[entry['commit'] for entry in pair], checked_sources=23,
                  checker_exit=0,require_qualified_exit=3,
                  register_sha256=H(raw('register.json')), qualification=gate['qualification'],
                  production_activation=False, finality=False, execution_authority=False,
                  native_to_model=reg['obligations']['native-to-model'],
                  common_prefix=reg['obligations']['common-prefix'],
                  open_obligations=len(gate['open_obligations']),unknown_parameters=gate['unknown_parameter_count'],
                  lifetime_probability=None, production_authorization=False,
                  new_qualification_run=False, full_build_closure=False)


def files():
    baseline=parent()
    delta=raw('only.rs')
    combined=baseline+delta
    require(GIT(baseline)==OLD and GIT(combined)==NEW,'fixed test source')
    original=raw('new.rs')
    require(H(original)=='522751e49b5c57bbdc3ca0b8bdd30e0df3328df650e0ebd52a7b52691215ca0e' and
            H(delta)=='b316e5b0ba5d2b8a0418a5561f651a5e53b07ad8bdedffb940a6ca4917cc26d4',
            'new test before and after rustfmt')
    clean=lambda b: re.sub(rb',([\)\}\]])',rb'\1',re.sub(rb'\s+',b'',b))
    require(clean(original)==clean(delta),'whitespace and trailing commas')
    require(all(baseline.count(('fn '+name+'(').encode())==1 for name in EXTRA)
            and combined.count(('fn '+MAIN+'(').encode())==1,'native selectors')
    for expression in ('let a = branch(11, 2);', 'let b = branch(10, 4);',
            'assert_eq!(row.observed_now, now);','assert_eq!(row.active_generation, generation);',
            'assert_eq!(row.reorged, side != i);','assert_eq!(row.work_delta.is_some(), side == i);',
            'assert!(!row.finalized && !row.execution_authority);',
            'assert_eq!(node.db.total_changes(), writes);','assert_eq!(read(&node, b[8].0, 10, 1), confirmed);',
            'assert_eq!(read(&reopened, a[9].0, 11, 0), restored);',
            'assert_eq!(reopened.active().unwrap().1, end);','assert_eq!(prior, &business);'):
        require(expression.encode() in delta,'native test assertion')
    require(H(raw('model.py'))=='78be94df5493011e02d927f6d1b8b38ea1ad2d4ab2f6be73bf490f8f7359642e'
            and H(raw('test_model.py'))=='844b4130a11418bce58021db6b532c457782b8480a5d6cd6a5979563619f47ae',
            'original finite model and examples')
    return dict(public_source=CURRENT_PATH,base_tree=BASE,original=META(baseline),
                formatted_delta=META(delta),combined=META(combined))


def original_sources(root):
    require((root/'clockproof131/candidate.rs').read_bytes()==parent() and
            (root/'order165/combined.rs').read_bytes()==parent()+raw('only.rs'), 'original Rust')
    for file in ['new.rs','only.rs']:
        require((root/'order165'/file).read_bytes()==raw(file), 'test original')
    for file in ['register.json','pair.json','gate-check.json','gate-require-qualified.json','devnet.json']:
        require((root/'clockproof131'/file).read_bytes()==raw(file), 'earlier register')
    require((root/'clock-affine562/register.json').read_bytes()==raw('register.json'),'later local copy')
    dispatched=(root/'runs/rog-s165order.py').read_bytes()
    run=(root/'order165/run.py').read_bytes()
    require(H(run)=='11f9bd5eb195589c9c6232a62b6c4f89462e6953b48a1d8b15569623c76e925c'
            and dispatched.endswith(run),'actual runner')
    s=run.decode()
    expr,=re.findall(r'^with f\.open\(.+\)as fd:fd.write\((.+)\)$',s,re.M)
    require(literal_eval(expr).encode()==raw('new.rs') and OLD in s and BASE in s and CURRENT_PATH in s,
            'embedded append')
    require("assert f.read_bytes().startswith(before)" in s and "assert identity()==tree" in s
            and "args=['--locked','--offline','--all-features','--manifest-path','trillionnium/Cargo.toml','-p','trnm-pon-node','--lib']" in s
            and "case,'--','--exact','--nocapture','--test-threads=1'" in s
            and "assert one.count(b'PON_RECEIVER_ORDER ')==4" in s
            and 'raw=json.dumps(data,sort_keys=True).encode()' in s and
            doc('register.json')['source_sha256']['trillionnium/Cargo.lock'] in s,'runner constraints')
    return H(dispatched)

def publication(tree,receipt):
    old=doc('batch157-published.json')
    new=doc('order165-published.json')
    review=doc('order165-review.json')
    branch='feature/chain-cell-transition-evidence-20261227-ce49'
    require(old['tree']==new['ancestor']==BASE and old['dest']==old['after']==new['parent']
            and old['branch']==new['branch']==branch and new['tree']==tree and
            new['dest']==new['after']=='da71c6c86b853fae7dd2bf0fcce020b9ca704e67'
            and new['files']==[[CURRENT_PATH,NEW]], 'published candidate')
    require(review['exit']==0 and review['state']=='succeeded' and review['tag']=='s165review',
            'publication review')
    text=review['output']
    require(one_line(text,'verified ')==new['dest']+' '+tree and one_line(text,CURRENT_PATH+' ')==NEW,
            'reviewed candidate identity')
    expected=lambda flag:dict(result='PASS',mode=flag,project='trillionnium-chain',
                              packages=26,branch=branch,remote_policy_mutated=False)
    require([json.loads(line) for line in text.splitlines() if line.startswith('{')]==
            [expected('--dev'),expected('--push')],'publication preflight')
    original=doc('failed-order.json')['output']
    for name,mode in [('dev','--dev'),('staged','--staged')]:
        raw_line=one_line(original,name+' ').split(' ',3)[3]
        status=receipt['initial']['commands'][name]
        require(json.loads(raw_line)==expected(mode) and H((raw_line+'\n').encode())==status['sha256']
                and len(raw_line)+1==status['size'],'preflight evidence')
    require(H(raw('direct.json'))==receipt['independent']['receipt_sha256']
            and doc('direct.json')['exit']==0,'repeat H receipt')
    return dict(commit=new['dest'],parent=new['parent'],tree=tree,branch=branch,
                changed_files=len(new['files']),preflight=['--dev','--staged','--push'],
                clippy_exit=receipt['resume']['commands']['lint']['rc'],
                changed_production_sources=0,mainline_merge_proved=False)


def one_line(text,prefix):
    items=[line[len(prefix):] for line in text.splitlines() if line.startswith(prefix)]
    require(len(items)==1,'one controlled line')
    return items[0]
