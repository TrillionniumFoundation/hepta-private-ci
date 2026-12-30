"""Full-shape tests on independently fabricated symbols. No dataset access."""
from pathlib import Path
import json,sys,os,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
import meta_project as p
import meta_score as s

def test():
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix='meta-dummy-',dir='/tmp')as loc:
        folder=Path(loc);source=folder/'inputs';owner=folder/'private';staged=folder/'out'
        source.mkdir();owner.mkdir()
        pins={}
        def put(path,b):
            f=source/path;f.parent.mkdir(exist_ok=True,parents=True);f.write_bytes(b)
            pins[path]=[len(b),p.identity(b)]
        put('kb.txt',b'unit|synthetic|marker\n')
        for h,n in enumerate(p.TRAIN,1):
            put(f'{h}-hop/vanilla/qa_train.txt',b'hypothetical [item]\tonly-training-side\n'*n)
        for h,n in enumerate(p.TEST,1):
            for style in ('vanilla','ntm'):
                put(f'{h}-hop/{style}/qa_test.txt',
                    ''.join(f'{style} {h} [U{i}]\tleft|right\n'for i in range(n)).encode())
        seed=bytes(range(32));(owner/'ordering.bin').write_bytes(seed)
        (owner/'projection_inputs.json').write_bytes(p.encode(pins))
        receipt=p.build(source,staged,pins,seed)
        (owner/'receipt.json').write_bytes(p.encode(receipt))
        q=staged/'blind_questions.jsonl'
        p.need((staged/'vanilla_train_templates.txt').read_bytes()==b'hypothetical []\n')
        p.need(b'right'not in q.read_bytes()and b'left'not in q.read_bytes())
        predictions=folder/'responses.jsonl'
        predictions.write_bytes(b'["right","left"]\n'*p.TOTAL)
        def score(digest=None):
            return s.validate(source,owner,q,predictions,digest or p.identity(predictions.read_bytes()),'0'*64)
        report=score()
        p.need(report['counts']['all']['exact_set']==p.TOTAL and report['pairs']['both_exact']==p.TOTAL//2)
        def reject(call):
            try:call()
            except ValueError:return
            raise RuntimeError('did not block invalid dummy input')
        reject(lambda:score('1'*64))
        (owner/'ordering.bin').write_bytes(seed[::-1]);reject(score)
        (owner/'ordering.bin').write_bytes(seed)
        a=q.read_bytes();q.write_bytes(a[::-1]);reject(score);q.write_bytes(a)
        predictions.write_bytes(b'[]\n'*(p.TOTAL-1));reject(score)
        predictions.write_bytes(b'["X","X"]\n'*p.TOTAL);reject(score)
        return dict(synthetic_only=True,perfect_multivalue=True,
            changed_projection_denied=True,bad_order_denied=True,digest_mismatch_denied=True,
            short_answer_file_denied=True,duplicate_denied=True)
if __name__=='__main__':print(json.dumps(test(),sort_keys=True))
