"""Bind the earlier Hepta analysis and compare to the original Chain finite checker."""
import csv
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from delayed import F, P, Q, finite, mgf, outcomes, vertices

HERE = Path(__file__).resolve().parent
QUAL = Path(os.getenv('HEPTA_QUALIFICATION', HERE.parents[1])).resolve()
PREV = QUAL/'decentralized-cell-learning-r13-20261212/protocol'
REGISTER = QUAL/'decentralized-cell-learning-r14-20261213/audit/obligations.csv'
REV = 'c8cdaf300e5d690c890e6811e90ad783f03c8763'
LOCK = 'trillionnium/Cargo.lock'
CHECKER = 'formal/pon-nakamoto-v1/joint_production_tail_v1.py'


def hepta():
    for name, digest in {
        'sources.json':'f8a465c91aa5430d290c3dc99ccd7de9ff2ccf5f451da0bf6f3771f2cd03576d',
        'frontier.py':'cf246d2a50f55748f0fc3b77a0937060a7b1426b9ffa07de81a4678f76620663',
        'coupling.py':'320f2449945e77301b69f3a96788cf6a413ae018cd8598c635da67ba03bcab4c',
        'quality.py':'f72224a286161923be67a82ecaceacf4ca9bad738dfa9686b8b5febd74f472b1',
    }.items():
        if sha256((PREV/name).read_bytes()).hexdigest()!=digest:
            raise RuntimeError('different R13 material')
    sys.path.insert(0,str(PREV))
    import coupling, frontier, quality
    manifest = json.loads((PREV/'sources.json').read_bytes())
    with REGISTER.open(encoding='utf-8-sig') as stream:
        obligations = [r for r in csv.DictReader(stream) if 12<=int(r['id'])<=24]
    assert [r['obligation'] for r in obligations]==manifest['obligations']
    assert all(r['status_inherited']=='OPEN_PROTOCOL' for r in obligations)
    return coupling, frontier, quality, manifest


def original(repo, manifest):
    """Use exact Git objects to read either a sparse or an ordinary trusted checkout."""
    expected = dict(manifest['sha256'])
    expected[LOCK]='b255badd8a690bde171450f1a25449085411ffad53c8b72b21b507585431cea8'
    command = ['git','-C',str(repo),'cat-file','--batch']
    request = ''.join(REV+':'+path+'\n' for path in expected)
    response = subprocess.check_output(command,input=request.encode())
    material = {}
    for path,h in expected.items():
        header, response = response.split(b'\n',1)
        _, kind, size = header.split()
        assert kind==b'blob'
        raw = response[:int(size)]
        assert sha256(raw).hexdigest()==h, path
        assert response[int(size):int(size)+1]==b'\n'
        response = response[int(size)+1:]
        material[path]=raw
    assert not response
    cfg = json.loads(material['config/pon/joint-consensus-qualification-v1.json'])
    assert cfg['actual_lifetime_failure_bound'] is None and not cfg['production_activation']
    assert cfg['qualification']=='HOLD_NO_GO'
    assert list(cfg['obligations'])==manifest['obligations']
    assert all(item['status']=='open' for item in cfg['obligations'].values())
    unknown = [value for row in cfg['unknown_parameters'].values() for value in row.values()]
    assert unknown==[None]*18
    drift=[name for name,h in cfg['source_sha256'].items() if expected[name]!=h]
    assert drift==[LOCK] and len(cfg['source_sha256'])==23 and len(material)==37
    cost=json.loads(material['formal/pon-nakamoto-v1/fixed_probability_contract_v1.json'])
    assert [v['status'] for group in cost['cost_envelopes'].values() for v in group]==['unproved']*16
    with TemporaryDirectory() as location:
        file = Path(location)/'joint_production_tail_v1.py'
        file.write_bytes(material[CHECKER])
        spec = importlib.util.spec_from_file_location('r15_chain_tail',file)
        tool = importlib.util.module_from_spec(spec)
        sys.modules[spec.name]=tool
        spec.loader.exec_module(tool)
    return tool


def declared(p,q,delay,z):
    """One slot consists of an exposed adverse step and then a delivery step."""
    def f(x):
        return {'num':x.numerator, 'den':x.denominator}
    m = 1+p*(z-1)
    states = []
    for r in range(delay):
        actions = []
        laws = [[(0,0,1-p),(1,0,p)]] if r else [outcomes(p,q,t) for t in vertices(p,q)]
        for i,law in enumerate(laws):
            branches = [dict(a=x, e=0, j=0, p=f(w), next='mid'+str(r or y*delay))
                        for x,y,w in law if w]
            actions.append(dict(id=str(i), branches=branches))
        states.append(dict(id='s'+str(r),potential=f(m**r if r else z),actions=actions))
    for count in range(delay+1):
        after = 's'+str(max(0,count-1))
        single = dict(a=0,e=0,j=int(count==1),p=f(F(1)),next=after)
        states.append(dict(id='mid'+str(count),potential=f(m**(count-1) if count else z),
                           actions=[dict(id='deliver',branches=[single])]))
    return dict(schema='pon-joint-production-tail-v1',law_scope='declared-finite-model-unconditioned',
                coverage='all-declared-state-actions-only',mode='direct',
                z=f(z),initial_state='s0',states=states)


def compare(repo, manifest):
    tool = original(repo, manifest)
    rows=[]
    for delay,z in enumerate([F(3),F(5,2),F(9,5),F(6,5),F(6,5)],1):
        doc = declared(P,Q,delay,z)
        report = tool.audit_model(doc)
        ok = report['finite_model_certificate_valid']
        assert ok == (mgf(P,Q,delay,z)<=1) == (delay<5)
        assert report['actual_lifetime_failure_bound'] is None
        assert not report['native_to_model_reduction_proved'] and not report['execution_authority']
        if ok:
            assert tool.crossing_bound(doc,7)==z**-6
        else:
            try:
                tool.crossing_bound(doc,7)
            except tool.TailError as e:
                assert str(e)=='INVALID_FINITE_CERTIFICATE'
            else:
                raise AssertionError('invalid certificate unexpectedly accepted')
        for n in (1,2,8,16):
            for gap in (1,2,7):
                assert tool.maximal_crossing_probability(doc,gap,2*n)==finite(P,Q,delay,n,gap)
        rows.append(dict(delay=delay,states=report['checked_states'],z=str(z),
                         actions=report['checked_actions'],accepted=ok,agreements=12))
    return rows
