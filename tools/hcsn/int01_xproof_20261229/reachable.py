"""Pin six incorrect arithmetic relations to actual first visits in the fixed source program."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit import prepare,controls,need,sha,OUT
from semantics import bv


def derive(program,interp,capacity):
    # Two inputs. At the valid call, a negative drive wraps at the offset
    # and the low word of the denominator is zero, exercising the comparison tie.
    source=interp.pack(0,-1,1,(1<<32)-1)
    status,expected,_=interp.specification(source,capacity)
    block='entry'
    buffer=bytearray([165]*capacity)
    args=[source,buffer]
    observed={}
    count=0
    while block is not None:
        env=dict(zip(program.args[block],args,strict=True))
        for row in program.code[block]:
            interp.apply(row,env)
            key=row.dest
            if key in ('v8','v38','v75','v76','v259','v333') and key not in observed:
                observed[key]=dict(arguments=[int(env[k]) for k in row.args],value=int(env[key]),line=row.line)
        cond,edges=program.edges[block]
        target,names=edges[0 if cond is None or env[cond] else 1]
        args=[env[k] for k in names]
        count+=int(block=='divide')
        need(count<=130,'iteration bound')
        block=target
    need(args==[status] and count==(0 if status else 130),'execution')
    need(bytes(buffer)==(bytes([165])*capacity if status else expected),'output')
    return dict(input_hex=source.hex(),capacity=capacity,status=status,out_hex=buffer.hex(),
                iterations=count,first_visits=observed)


def check(repo,elf,export):
    model,solver,profile=prepare(repo,elf)
    tool=repo.resolve()/'tools/hcsn/int01_proof_20261229/execute.py'
    need(sha(tool.read_bytes())=='14a11f83e78e59e0bc2b667fba908cbd1b196c904ba42782382515f26e9fcd9d','interpreter')
    import execute
    need(Path(execute.__file__).resolve()==tool,'interpreter import')
    engine=solver.Z3()
    negative=controls(model,engine)
    audit=json.loads((OUT/'CHECK.json').read_bytes())
    need(negative==audit['negative_controls'] and profile==audit['profile'],'proof profile')
    bad,ok=[derive(model.p,execute,n) for n in (23,24)]
    values={}
    for name,row in negative.items():
        entry=(bad if name=='v8' else ok)['first_visits'][name]
        need(entry['line']==row['line'],'same site')
        x,y=entry['arguments']
        need(name!='v38' or x+y>=1<<64,'checked addition must trap')
        answer={'v8':lambda:x|y,'v38':lambda:'trap','v75':lambda:x>>y,'v76':lambda:x|y,
                'v259':lambda:int(x<=y),'v333':lambda:(x+y)%(1<<64)}[name]()
        need(answer!=entry['value'],'same result')
        # Replay each exported local theorem and alternate under the same concrete operands.
        results=[]
        base='line_%03d'%row['line']
        for stem,pin,want in ((base,audit['vc'][base]['smt2'],'unsat'),
                              ('negative_'+name,row['smt2'],'sat')):
            src=(export/(stem+'.smt2')).read_bytes()
            need(sha(src)==pin,'formula hash')
            equalities=f'(assert (= v0 {bv(x)}))\n(assert (= v1 {bv(y)}))\n'
            fixed=src.decode().replace('(check-sat)',equalities+'(check-sat)',1)
            result=engine.solve(fixed)
            need(result==['sat',want],'concrete replay')
            results.append(dict(premise=result[0],counterexample=result[1],sha256=sha(fixed.encode())))
        values[name]=dict(original=entry['value'],alternate=answer,proof=results[0],mutant=results[1])
    return dict(source=profile['source'],elf=profile['elf'],examples=[bad,ok],values=values)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('elf',type=Path)
    p.add_argument('export',type=Path)
    p.add_argument('--output',type=Path)
    q=p.parse_args()
    data=check(q.repo,q.elf,q.export)
    b=(json.dumps(data,sort_keys=True,indent=2)+'\n').encode()
    if q.output:
        q.output.write_bytes(b)
    else:
        need(b==(OUT/'REACH.json').read_bytes(),'record')
    print(sha(b),len(data['values']),'witnesses')
