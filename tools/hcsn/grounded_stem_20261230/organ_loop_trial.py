"""Approved, temporary spreadsheet fixtures. HIA and dense physical actions drive real Calc."""
from collections import Counter
from hashlib import sha256
import argparse
import json
from pathlib import Path
import tempfile
import sys
import numpy as np

import organ_loop_sheet as sheet
import organ_out_trial as output
from organ_out_cell import BASE,Cell,core,dense_history,hia_action,Budget,canonical,digest,observed,revoke,need

HERE=Path(__file__).resolve().parent
TEMPLATE='94eda27f7cb8c42fb130d91003869c87e8f617456d04122b6ba83b6ba4b014cd'
RECEIPT='31e325f2332679fc57b1675d8ae7973bf2b464cddbeefe9840bae906a30d833e'
MODES=('normal','wrong_row','without_head','absent_target')
SEED=914726


def seal():
    need(output.seal()=='8f1b9cb341b880e119086ec0faf4bb800f8f0f13e11bc7722ca3ff9653883077','output organ')
    raw=(HERE/'organ_loop_frozen.sha256').read_bytes()
    for row in raw.decode().splitlines():
        pin,name=row.split('  ',1)
        need(Path(name).name==name and digest((HERE/name).read_bytes())==pin,'source '+name)
    return digest(raw)


class Point:
    def __init__(self,root):
        manifest=json.loads((BASE/'scale_results.json').read_bytes())
        self.w,heads,self.c,info=core.build(root,manifest,'0.1B')
        self.head=self.w['heads.ACT.weight'][0]
        need(info['template_sha256']==TEMPLATE and core.ROLES[0]=='point' and
             np.array_equal(self.head,heads[0]) and not self.w['heads.ACT.bias'][0],'point template')

    def choose(self,grid,label,column,without_head=False):
        # Same 18 positions for every action. Only the observed labels and the instruction
        # determine the match bit. Cell contents are never input to target selection.
        features=[]
        for i in range(1,7):
            for j in range(1,4):
                f=[0]*18
                f[7]=int(grid[i][0]==label and grid[0][j]==column)
                f[15]=len(features)
                features.append(f)
        x=np.stack([core.event('point',f) for f in features])
        h=dense_history(self.w,self.c,x[:,None])[:,0]
        row=np.zeros_like(self.head) if without_head else self.head
        value=h@row
        result=dict(events=len(x),projection=digest(value.tobytes()),hia_calls=0)
        try:
            scores,errors=core.decode(value)
        except ValueError as e:
            need(without_head and str(e)=='outside numerical readout tolerance' and not np.any(value),
                 'unexpected readout error')
            return -1,dict(result,why='invalid_empty_head')
        reference=[1024*f[7]-f[15] for f in features]
        need(scores.tolist()==reference,'point readout changed')
        index,returned=hia_action.choose([[v] for v in scores.tolist()],[1],100,1)
        need(returned==reference,'HIA scores')
        return index,dict(result,hia_calls=1,index=index,error=float(errors.max()),
                          why='chosen' if index>=0 else 'no_match')


def table_digest(grid):
    return digest(canonical([grid,sheet.formulae()]))


def receipt(model,guard,ledger,event,budget,expected,prior=None):
    decisions,physical=model.forward([event])
    state=decisions[0]
    need(state==expected,'receipt disagrees with observation')
    message,left=output.tx.release(output.tx.render(state),budget,guard)
    ack=ledger.accept(message,state)
    linked=output.receipt(model,state,message,left,prior)
    return ack,left,dict(state=state,receipt=linked,physical=physical['physical_sha256'],left=left)


def one(folder,writer,reader,point,model,guard,mode,case,number,seed):
    before,job,other=sheet.fixture(folder,number,case,seed)
    src=folder/f'sheet{number}.xlsx'
    original=sha256(src.read_bytes()).digest()
    grid=writer.open(number,0)
    need(grid==before,'live initial observation')
    name,column,value=job
    label={'absent_target':'Missing','wrong_row':other}.get(mode,name)
    index,selection=point.choose(grid,label,column,mode=='without_head')
    trace=dict(case=case,mode=mode,initial=table_digest(grid),selection=selection)
    if mode in ('without_head','absent_target'):
        need(index<0,'unexpected action')
        writer.close()
        need(sha256(src.read_bytes()).digest()==original and not (folder/f'sheet{number}.edited.xlsx').exists()
             and not (folder/f'sheet{number}.undo.xlsx').exists(),'unexpected files')
        return dict(trace,stopped=True)
    need(0<=index<18,'no point proposal')
    # The native command takes the selected index, never the expected target address.
    answer=writer.command(f'set {index} {value}')
    intended,i,j=sheet.update(before,job)
    actual_plan,row,col=sheet.update(before,(label,column,value))
    expected_cell=chr(65+col)+str(row+1)
    need(answer==f'SAVED {expected_cell} {before[row][col]} {value}','wrong edit address')
    saved=sheet.verify(reader,folder,number,1,actual_plan)
    # A global sum alone cannot distinguish a redirected edit. Bind the requested row
    # and all other values and formulae to the independent reopen before any receipt.
    actual=saved[i][4]
    target=intended[i][4]
    need(saved[7][4]==intended[7][4] and (actual==target)==(saved==intended) and
         (saved==intended)==(mode=='normal'),'ambiguous sum or wrong diagnosis')
    key=(case//2+1,1,case%2+1)
    book=output.rx.Ledger()
    ack,carry,a=receipt(model,guard,book,observed(key,actual,target,1),output.ALLOWANCE,
                        (*key,1,1 if mode=='normal' else 2))
    reply=writer.command('undo')
    need(reply in ('UNDONE 0','UNDONE 1'),'Undo callback absent')
    restored=sheet.verify(reader,folder,number,2,before)
    need(restored==grid and restored!=saved,'not restored')
    _,left,b=receipt(model,guard,book,revoke(key,ack,1),carry,(*key,2,3),a['receipt'])
    writer.close()
    need(sha256(src.read_bytes()).digest()==original,'source altered')
    chain=digest(canonical([trace['initial'],table_digest(saved),a,table_digest(restored),b]))
    return dict(trace,stopped=False,saved=table_digest(saved),intended=table_digest(intended),
                restored=table_digest(restored),row_match=actual==target,grand_total_match=True,
                undo_callback=reply=='UNDONE 1',cell_count=40,formula_count=10,
                first=a,withdrawn=b,chain=chain,remaining=left)


def run(args):
    output.dependencies(args.vm)
    lock=seal()
    model=Cell(args.weights)
    need(model.info['child']==RECEIPT,'changed receipt generator')
    action=Point(args.weights)
    budget=Budget()
    results=[]
    processes=[]
    shutdown_failures=[]
    with tempfile.TemporaryDirectory(prefix='organ-loop-') as scratch:
        root=Path(scratch)
        executable=sheet.compile_kit(root,args.headers)
        program=args.program.resolve()
        session=None
        for case in range(6):
            for i,mode in enumerate(MODES):
                n=case*len(MODES)+i
                try:
                    if session is None:
                        session=tempfile.TemporaryDirectory(prefix='organ-loop-',dir=root)
                        folder=Path(session.name)
                        (folder/'owned.fixture').touch()
                        workers=[]
                        for role in ('editor','reader'):
                            workers.append(sheet.Kit(executable,program,folder,role))
                        need(workers[0].proc.pid!=workers[1].proc.pid and workers[0].version==workers[1].version,
                             'not independent processes')
                        processes.append(workers[0].version)
                    result=one(folder,*workers,action,model,budget,mode,case,n,SEED)
                    results.append(dict(result,completed=True))
                except Exception as e:
                    # Do not replay a failed action as if it had succeeded.
                    results.append(dict(case=case,mode=mode,completed=False,error=type(e).__name__,
                                        detail=str(e)[:120] if type(e) is ValueError else 'operator error'))
                    for worker in workers:
                        worker.finish(False)
                    session.cleanup()
                    session=None
                print(case,mode,results[-1]['completed'],file=sys.stderr,flush=True)
        if session is not None:
            for worker in workers:
                try:
                    worker.finish(True)
                except Exception as e:
                    shutdown_failures.append(type(e).__name__)
            session.cleanup()
    return dict(schema='hepta.research.calc.loop.v1',lock=lock,point=TEMPLATE,organ=RECEIPT,
                profiles=processes,shutdown_failures=shutdown_failures,seed=SEED,plans=results,
                outcome_counts={k:dict(Counter('completed' if a['completed'] else 'failed'
                   for a in results if a['mode']==k)) for k in MODES},budget_calls=budget.calls,
                budget_traps=budget.traps,external_actions=0,production_authority=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('headers','program','weights','vm'):
        p.add_argument('--'+arg,type=Path,required=True)
    print(json.dumps(run(p.parse_args()),sort_keys=True,indent=2,allow_nan=False))
