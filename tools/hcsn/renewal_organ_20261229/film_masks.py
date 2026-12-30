"""Regenerate only distinct, non-identifying timing masks used on the mixed corpus."""
import sys,json,base64,zlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import film_predict as base
from mq_facts import check,digest
def collect(folder):
    body=base.body()[0]
    check(body=='755e84ff50a49a58d370d2e0de679135182941cb1024a0a20aa8f509e541a7c4','body')
    known=set()
    for row in base.read(folder,'kb.txt'):
        a,r,b=row.split('|')
        known.update((a,b))
    model=base.Roles(base.read(folder,'vanilla_train_templates.txt'),
                (base.HERE/'film_routes.txt').read_text(),base.HERE/'weights'/'mq_synapse.json')
    for line in base.read(folder,'blind_questions.jsonl'):
        subject,form=base.project(json.loads(line))
        if subject in known:model.rank(form)
    check(len(model.cache)==19386,'schedule coverage')
    block=b''.join(bytes(x) for x in sorted(model.cache))
    return dict(source=body,program=base.file(Path(__file__)),count=len(model.cache),sha256=digest(block),
                data=base64.b64encode(zlib.compress(block,9)).decode())
if __name__=='__main__':print(json.dumps(collect(Path(sys.argv[1])),sort_keys=True,indent=1))
