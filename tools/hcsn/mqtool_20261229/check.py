"""Physical self-test in a private temporary folder. No benchmark data required."""
from contextlib import closing
import gc
import json
import os
from pathlib import Path
import sqlite3
import tempfile

for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[key]='1'

from tools.hcsn.mqtool_20261229.engine import CAPACITY,check,lexicon,patch,sha,unpack
from tools.hcsn.mqtool_20261229.session import initialize,Session

HERE=Path(__file__).resolve().parent
RS=['P50','P26','P27','P30']


def reject(function,*args):
    try:
        function(*args)
    except ValueError:
        return
    raise ValueError('negative test unexpectedly passed')


def inspect(folder):
    path=folder/'session.db'
    def read(name):
        return json.loads((HERE/name).read_bytes())
    original=initialize(path,read('demo.json'))
    digest=original['model_sha256']
    reject(initialize,path,[['Q0','P1','Q1']])
    reject(initialize,path)
    parser=lexicon(read('labels.json'))
    with Session(path) as cell:
        check(cell.status()=={k:v for k,v in original.items() if k!='last_writes'},'initial open')
        def answer(count=4):
            return cell.query('Q1',RS[:count])['answer']
        check([answer(n) for n in [2,3,4]]==['Q3','Q4','Q5'],'all lengths')
        check(cell.query('Q1',RS)['trace']==['Q2','Q3','Q4','Q5'],'trace')
        text='Which continent contains the country of citizenship of the spouse of the author of River Elm?'
        check(cell.ask(parser,text)['answer']=='Q5','grammar')
        check(cell.ask(parser,'Who wrote NoSuchThing?')['status']=='declined','unknown name')
        check(cell.ask(parser,'Who is the spouse of the spouse of the spouse of the spouse of '
                              'the author of River Elm?')['reason']=='over_limit','length gate')
        reject(cell.query,'Q1',RS+['P26'])
        reject(cell.query,'Q1',[])
        reject(cell.query,'Q012',['P1'])
        reject(cell.query,'Q4294967296',['P1'])
        reject(cell.query,'Q1',['P65536'])
        reject(cell.apply,[['add','Q1','P50','Q3']],0)
        reject(cell.apply,[['replace','Q1','P50','Q5'],['delete','Q1','P50']],0)
        reject(cell.apply,[['replace','Q1','P50','Q5'],['delete','Q30','P51']],0)
        reject(cell.apply,[['replace','Q1','P50','Q2']],0)
        reject(cell.undo,0)
        check(cell.status()['model_sha256']==digest and answer()=='Q5','rejected edit')
        initial=cell.m.frame()
        reject(unpack,initial[:-1])
        reject(unpack,initial[:8]+bytes(128)+initial[136:])
        # Remove the four physical stage outputs with no change to local slot metadata.
        empty=cell.m.model.overwrite(range(len(cell.m.slots)),[0]*len(cell.m.slots))[0]
        check(answer() is None,'weight intervention had no effect')
        cell.m.model.undo(empty)
        check(cell.m.model.digest()==digest and answer()=='Q5','physical reversal')
        changed=cell.apply([['replace','Q2','P26','Q8']],0)
        check(changed['last_writes']['key_fields_written']==0 and
              changed['last_writes']['output_fields_written']==128,'value locality')
        check(answer()=='Q10' and cell.ask(parser,text)['answer']=='Q10','propagation')
        check(cell.query('Q20',['P26','P27'])['answer']=='Q22','preserved')
        reject(cell.apply,[['delete','Q2','P26']],0)
        remove=cell.apply([['delete','Q8','P27']],1)
        partial=cell.query('Q1',RS)
        check(partial['trace']==['Q2','Q8'] and partial['answer'] is None,'deleted link')
        new=cell.apply([['add','Q8','P27','Q4']],2)
        check(answer()=='Q5','added link')
        check(new['last_writes']['key_fields_written']==196,'new key locality')
    del cell
    gc.collect()
    with Session(path) as reopened:
        check(reopened.status()['model_sha256']==new['model_sha256'],'restart')
        check(reopened.query('Q1',RS)['answer']=='Q5','restart query')
        for idx,expected in enumerate([remove['model_sha256'],changed['model_sha256'],digest],3):
            check(reopened.undo(idx)['model_sha256']==expected,'checkpoint rollback')
        check(reopened.m.frame()==initial,'frame identity')
        batch=reopened.apply(read('batch.json'),6)
        check(reopened.query('Q1',RS)['answer']=='Q10' and
              reopened.query('Q20',['P26','P27'])['answer'] is None and
              reopened.query('Q20',['P26','P30'])['answer']=='Q23','batch')
        check(reopened.undo(7)['model_sha256']==digest,'batch rollback')
        # Database failure after the real in-memory writes. The next call must reload.
        reopened.db.execute("CREATE TEMP TRIGGER test_failure BEFORE INSERT ON snapshots "
                            "BEGIN SELECT RAISE(ABORT,'interrupted'); END")
        try:
            reopened.apply(read('batch.json'),8)
        except sqlite3.IntegrityError:
            pass
        else:
            raise ValueError('expected database failure')
        check(reopened.status()['model_sha256']==digest and
              reopened.query('Q1',RS)['answer']=='Q5','failed commit leaked')
        # All slots use identical target signs, including the maximum unsigned IDs.
        high=2**32-1
        dense={i:(high-CAPACITY+1+i,65535,high) for i in range(CAPACITY)}
        reject(patch,dense,[['add','Q1','P1','Q2']])
        m=reopened.m
        m.install(dense)
        saturated=m.model.digest()
        check(unpack(m.frame())==dense,'saturated readback')
        qs=[('Q'+str(s),['P65535']*4) for s,_,_ in dense.values()]
        qs.extend([('Q1',['P65535']*4),('Q'+str(high),['P65534']*4)])
        observed,_=m.query_many(qs)
        correct=sum(u['trace']==['Q'+str(high)]*4 for u in observed[:-2])
        check(correct==CAPACITY and all(r['status']=='unresolved' for r in observed[-2:]),
              f'capacity stress {correct}/{CAPACITY}')
        boundary=patch(dense,[['add','Q1','P65535','Q4294967295'],
                              ['delete','Q4294967294','P65535']])
        m.install(boundary)
        observed,_=m.query_many([('Q1',['P65535']*4),('Q4294967294',['P65535']*4)])
        check(observed[0]['answer']=='Q4294967295' and not observed[1]['trace'],'full reuse')
        m.install({})
        check(not m.query_many([('Q1',['P65535']*4)])[0][0]['trace'],'cleared model')
        m.install(unpack(initial))
        check(m.model.digest()==digest,'full restore')
        with closing(sqlite3.connect(path)) as peer,peer:
            peer.execute('UPDATE snapshots SET body=zeroblob(length(body)) WHERE id=0')
        reject(reopened.status)
    return dict(status='ok',initial=original,replace=changed,delete=remove,add=new,
                batch=batch,verified_active_slots=correct,saturated_sha256=saturated,
                full_recovery=True,rollback_exact=True,weight_intervention=True,
                failed_commit_recovered=True,corruption_rejected=True,frame_sha256=sha(initial))


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(inspect(Path(tmp)),sort_keys=True,indent=2))
