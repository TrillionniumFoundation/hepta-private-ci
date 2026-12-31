"""Aggregate-only CLI smoke and identity tests with constant train controls."""
import json,subprocess,sys,tempfile
from pathlib import Path
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base))
import review_score as t

def check(data):
    data=Path(data).resolve()
    with tempfile.TemporaryDirectory(prefix='sqa-check-',dir=base)as d:
        tmp=Path(d)
        a=tmp/'a';b=tmp/'b'
        x=(data/'input.jsonl').read_bytes()
        t.need(t.sha(x)==t.TRAIN_SHA[0],'expected train only')
        with a.open('xb')as w,b.open('xb')as u:
            for table,questions in t.lines(x):
                w.write(t.encoded([[[0,0]]for _ in questions]))
                u.write(t.encoded([[]for _ in questions]))
        files=dict(fixed=str(a),empty=str(b))
        h={k:t.sha(Path(v).read_bytes())for k,v in files.items()}
        spec=dict(split='train',data=str(data),arms=files,sha256=h,input_sha256=t.sha(x))
        plan=dict(final='fixed',initial='empty',generations=['empty','fixed'])
        conf=dict(train=str(data),panels=[spec],plan=plan)
        c=tmp/'config';c.write_bytes(t.encoded(conf))
        s=subprocess.run([sys.executable,'-B','-I',str(base/'review_score.py'),str(c)],
                         capture_output=True,check=True,timeout=60)
        result=json.loads(s.stdout)
        r=result['panels']['train']
        t.need(r['arms']['fixed']['turn_exact']==283 and r['arms']['empty']['turn_exact']==0,
               'unexpected fixed control')
        t.need(r['pairs']['fixed/empty']['slices']['turns']['gain']==283,'count')
        t.need(result['primary']is None and result['prediction_sha256']['train']==h,'training gate')
        def rejects(items,error):
            try:t.score(str(data),items,plan)
            except ValueError as e:
                t.need(str(e)==error,'wrong rejection')
                return
            raise ValueError('expected rejection')
        # Empty non-existent dirs cannot supply any keys. Arm identity must fail earlier.
        a.write_bytes(a.read_bytes()+b'\n')
        bad=[dict(spec,split=split,data=str(tmp/'absent'))for split in ('dev','test')]
        rejects([spec],'prediction bytes')
        rejects(bad,'unsealed prediction bytes')
        rejects(bad[:1],'train control or sealed dev/test pair required')
        rejects([dict(spec,input_sha256='0'*64)],'sealed input')
    return dict(train_counts=r['denominators'],byte_mutation_refused=True,
                unbound_input_refused=True,rejected_before_absent_data=True,
                single_blind_panel_refused=True,train_has_no_primary=True)

if __name__=='__main__':
    print(json.dumps(check(sys.argv[1]),sort_keys=True,separators=(',',':')))
