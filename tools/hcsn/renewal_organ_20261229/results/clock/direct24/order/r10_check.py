"""Solver-free replay of four writes, reopen, stale attempts and rollback."""
from pathlib import Path
import tempfile,json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r10_load import receipt,DATA,c,f,sha,need,main as weights
from r10_release import verify
import r9_check as previous
import r7_journal as db
import r10_proof as proof
def certificate():
    fields,rows=previous.verified()
    q=receipt()
    replay=verify(q['changed'],True)
    need(sha((json.dumps(replay,indent=1,sort_keys=True)+'\n').encode())==DATA,'match')
    w=weights()
    need(w==json.loads((HERE/'r10_weights.json').read_bytes()),'field')
    last=bytes.fromhex(w['u8_hex'])
    need(sha(fields[-1])==q['before']and sha(last)==q['after'],'order')
    idx=c.edits(fields[-1],last)
    need(len(idx)==q['physical_flips'],'popcount')
    rows.append(dict(status='candidate',ppm=q['rate'],check=dict(ppm=q['rate'],before=q['before'],after=q['after'],flips=idx)))
    fields.append(last)
    return fields,rows
def test(fields,rows):
    policy=db.Policy(rows)
    checks=[]
    with tempfile.TemporaryDirectory(prefix='r10_')as folder:
        path=Path(folder)/'cycle.db'
        q=db.connect(path)
        db.create(q)
        for kind,order in (('write',range(4)),('undo',range(3,-1,-1))):
            for i in order:
                row=rows[i]['check']
                h,stack=db.check(q)
                token=h[:4]
                ppm,ix=row['ppm'],row['flips']
                new=policy.commit(q,token,kind,ppm,ix)
                q.close()
                q=db.connect(path)
                actual,changes=db.check(q)
                k=i+int(kind=='write')
                need(new==actual[:4]and actual[-1]==fields[k]and k==len(changes),'readback')
                try:policy.commit(q,token,kind,ppm,ix)
                except ValueError:pass
                else:raise ValueError('stale accepted')
                need((actual,changes)==db.check(q),'stale modified')
                checks.append(list(new))
        need(checks[-1][-1]==c.ROOT and checks[-1][0]==8,'rollback')
        q.close()
    return checks
def main():
    rows=test(*certificate())
    e=proof.main()
    need(e==json.loads((HERE/'r10_proof.json').read_bytes()),'proof')
    return dict(data=DATA,transactions=rows,checked_duals=len(e['results']))
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
