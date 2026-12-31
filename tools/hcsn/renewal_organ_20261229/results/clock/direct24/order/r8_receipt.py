"""Frozen field lineage. Use run(receipt) for a full, solver-free acceptance replay."""
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r8_flow as flow
import r7_core as c
from r7_core import need,sha
LOCK='c83814efb8fd3a24ca3da0a8302c6354edabefe2f64925ff8a58f61717ea2e99'
def source():
    pins={'r4_affine.json':'a78ff7693da4dcf8b56f2425035b9b59e6659a018deb4eb220525d8e23fd1856',
          'r6_delta.json':'83d301e799476ea171fbbc4e37199760ac3c0fd472dcf8343c6bcfba7e8119d4',
          'r6_grid.json':'60ca539feb1438846f96435e7978080958a5a084f1b23d5b07ecf48c4985c455'}
    for f,h in pins.items():need(sha((HERE/f).read_bytes())==h,'identity')
    raw=(HERE/'r8_field.json').read_bytes()
    need(sha(raw)==LOCK,'fixed plan')
    return json.loads(raw)
def installed(info):
    rows=[r for r in info['events']if r['status']=='candidate']
    policy=flow.db.Policy(rows)
    fields=[]
    with flow.tempfile.TemporaryDirectory(prefix='r8_replay_')as folder:
        q=flow.db.connect(Path(folder)/'replay.db')
        flow.db.create(q)
        fields=[c.initial()]
        for row in rows:
            token=flow.db.check(q)[0][:4]
            policy.commit(q,token,'write',row['ppm'],row['check']['flips'])
            fields.append(flow.db.check(q)[0][4])
        for w in fields[-2::-1]:
            flow.fault.write(policy,q,'undo')
            need(flow.db.check(q)[0][4]==w,'undo')
        q.close()
    return fields,policy
def run():
    info=flow.run(source())
    fields,policy=installed(info)
    return dict(fields=list(map(sha,fields)),faults=flow.fault.test(policy),restored=info['restored'])
if __name__=='__main__':print(json.dumps(run(),indent=1,sort_keys=True))
