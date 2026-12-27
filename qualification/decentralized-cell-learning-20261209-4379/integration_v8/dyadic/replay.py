"""Replay numerical checks from two approved tar archives without running the notebook."""
from pathlib import Path
import io,tarfile,tempfile,json,hashlib
import enclose
D=Path(__file__).resolve().parent
def grab(p,f):
    with tarfile.open(p,'r:xz')as z:
        m=z.getmember(f)
        assert m.isfile() and m.size<=100000
        return z.extractfile(m).read()
def run():
    root=D.parent.parent/'fixed_epoch_aggregation'/'canonical_dyadic_v3'
    arc=root/'INPUTS.tar.xz'
    if not arc.exists():
        import sys
        arc=Path(sys.argv[1])
    assert hashlib.sha256(arc.read_bytes()).hexdigest()=='0a4e9410af0d083d3ccd6349123386c3a3bfadaee7247a6b5f02591221d6ba59'
    expected=(D/'checked.json').read_bytes()
    with tempfile.TemporaryDirectory()as temp:
        tmp=Path(temp)
        for f in ['DATA.json','PROTOCOL.json']:(tmp/f).write_bytes(grab(arc,f))
        job=D.parent/'dyadic_run'/'shape_evidence.tar.xz'
        input_file=tmp/'shape_result.json'
        input_file.write_bytes(grab(job,input_file.name))
        assert hashlib.sha256(input_file.read_bytes()).hexdigest()=='a071db651ff3ea0ca23aa59373ffb59aa1ab8cb514b74d7bf585837db41ed6fe'
        (tmp/'shape.py').write_bytes((D/'shape.py').read_bytes())
        enclose.D=tmp
        enclose.run(input_file,tmp)
        assert (tmp/'checked.json').read_bytes()==expected
        ctrl=json.loads(grab(job,'outputs/RESULT.json'))
        assert ctrl['v3_gate_passed'] and not ctrl['v2_result_unchanged']
        obs=json.loads(input_file.read_bytes())['retained']
        for name in ('pair','reverse'):
            for key,w in obs[name].items():
                base=obs['single'][key]
                assert [i for i,(a,b)in enumerate(zip(w['features'],base['features']))if a!=b]==[3]
                assert w['newrisk']==base['newrisk']
    print('Matched rational enclosures, isolated lower exit, original and control flags')
if __name__=='__main__':run()
