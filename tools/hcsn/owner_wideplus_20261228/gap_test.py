"""Post hoc process separation on reconstructed, digest-equal bytes. Does not commit or authorize."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from whole import check_all
from verify import REPORT
from pack import HERE
from oracle import require,raw_digest


def test_gap(models,supplement):
    record=json.loads((REPORT/'BRIDGE.json').read_bytes())
    data={}
    fact=check_all('BRIDGE',models,supplement,record,capture=data)
    require(fact['passed'],'not digest-equal to research experiment')
    floor=record['committed'][7]
    # Inputs only from the old confirmed floor and the pre-existing pending digest.
    # No ninth-step checkpoint, witness or segment digest from the later response is supplied.
    external=dict(scope='denoland/deno:254549617',window=[1,2,8,9],history=floor['journal'],prior=floor['frame'],
                  floor=floor['anchor'],pending=record['intents'][8],
                  from_id=record['identities'][0],to_id=record['identities'][1])
    sources={'old.journal':data[8][1],'8.frame':data[8][0],'9.intent':data[9][2],'journal':data[9][1]}
    rejected=[]
    probes=[]
    def evaluate(contents,supplied=external,negative=None):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            for name,raw in contents.items():
                (root/name).write_bytes(raw)
            def snapshot():
                return {p.name:(p.stat().st_mtime_ns,raw_digest(p.read_bytes())) for p in root.iterdir()}
            before=snapshot()
            result=subprocess.run([sys.executable,'-I','-B',str(HERE/'gap.py'),td],
                    input=json.dumps(supplied),text=True,capture_output=True,timeout=20)
            require(snapshot()==before,'classifier must not alter bytes')
            if negative:
                require(result.returncode==3 and result.stdout.strip()=='unconfirmed',negative)
                rejected.append(negative)
                return
            require(result.returncode==0 and not result.stderr,'classifier failed')
            answer=json.loads(result.stdout)
            probes.append(answer)
            return answer
    for values,action in [
            ({**sources,'journal':data[9][1][:176]},'pending_without_commit'),
            (sources,'exact_pending_link'),
            ({**sources,'9.frame':data[9][0]},'exact_existing_link')]:
        response=evaluate(values)
        require(response['action']==action,'wrong state')
        if action!='pending_without_commit':
            expected=record['committed'][8]
            require((response['expected_witness'],response['expected_segment'],response['expected_checkpoint'])==
                    (expected['frame'],expected['journal'],expected['anchor']),'restored bytes')
    for key in external:
        altered=dict(external)
        altered[key]=([1,2,7,8] if key=='window' else 'wrong' if key=='scope' else '00'*32)
        evaluate(sources,altered,'wrong '+key)
    def flip(data,pos):
        return data[:pos]+bytes([data[pos]^1])+data[pos+1:]
    for field in sources:
        evaluate({k:v for k,v in sources.items() if k!=field},negative='missing '+field)
        evaluate({**sources,field:flip(sources[field],100)},negative='changed '+field)
    for name,updates in [('old overlap',{'9.frame':data[8][0]}),
                         ('uncommitted link',{'journal':data[9][1][:176],'9.frame':data[9][0]}),
                         ('plausible later intent',{'9.intent':data[10][2]}),
                         ('later segment',{'journal':data[10][1]}),
                         ('incomplete tail',{'journal':data[9][1][:-1]}),
                         ('wrong body',{'journal':flip(data[9][1],200)})]:
        evaluate({**sources,**updates},negative=name)
    return dict(scope='post hoc read-only reconstruction',checks=probes,rejections=rejected,
                accepted_phases=len(probes),rejected_cases=len(rejected),computed_model_calls_in_classifier=0,
                externally_supplied=sorted(external),recorded_generation_switches=1,
                restarted_real_supervisor=False,activated=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('models',type=Path)
    p.add_argument('supplement',type=Path)
    a=p.parse_args()
    print(json.dumps(test_gap(a.models,a.supplement),indent=2))
