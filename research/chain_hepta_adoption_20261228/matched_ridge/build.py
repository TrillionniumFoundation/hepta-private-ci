"""Assemble the matched ablation from the frozen, public-data-only P350 program."""
from pathlib import Path
import hashlib
import sys

SOURCE = '884c43becf5d9f7e596d5087499694099ad7c597b870e29a7e51ec7577f1976c'


def build(raw):
    if hashlib.sha256(raw).hexdigest()!=SOURCE:
        raise ValueError('unexpected minimax baseline')
    program=raw.decode()
    def change(before,after):
        nonlocal program
        if program.count(before)!=1:
            raise ValueError(before)
        program=program.replace(before,after)

    change("ARMS=('F','R','M')","ARMS=('F','R','A')")
    change("initial=float(state[4])","initial=float(state[4])\n    average=state[0].copy()")
    change("return retained,dict(start=", "return (average,retained),dict(start=")
    change("coeff=np.stack([item[0]for item in table],axis=1)",
           "coeff=[np.stack([item[0][z]for item in table],axis=1)for z in range(2)]")
    change("theta,records=robust(G,B)", """(theta,minimax),records=robust(G,B)
    m=minimax[:-1]/sd[:,None]
    shadow=body(m,minimax[-1]+1/19-u@m)""")
    change("return heads,dict(columns=","return shadow,heads,dict(columns=")
    change("bodies,info=train_heads(packets)","shadow,bodies,info=train_heads(packets)")
    change("return (head,bodies),dict(ids=ids,","return (head,bodies,shadow),dict(ids=ids,M_shadow=h(head+shadow),")
    change("head,params=models","head,params,shadow=models")
    change("    for blob in params:","    decisions=[]\n    for blob in params+[shadow]:")
    change("        ok=pred==yy","        decisions.append(pred)\n        ok=pred==yy")
    change("    return records","""    f,_,a,m=decisions
    return records[:3],dict(F_A=int((f!=a).sum()),A_M=int((a!=m).sum()),F_M=int((f!=m).sum()),
                            M_pred=records[3]['pred'])""")
    change("        assessments.append(dict(ids=ids,arms=evaluate(x,y,g,ids,w)))",
           """        need(h(w[0]+w[2])==locked[f]['M_shadow'],'comparison head')
        arms,disagreements=evaluate(x,y,g,ids,w)
        assessments.append(dict(ids=ids,arms=arms,disagreements=disagreements))""")
    change("for f,(header,bodies) in enumerate(models):","for f,(header,bodies,shadow) in enumerate(models):")
    change("f'M{f}.bin'","f'A{f}.bin'")
    change("'P350-v1'","'P354-v1'")
    program=program.replace('select350.b64','select354.b64')
    compile(program,'select354.py','exec')
    return program.encode()


if __name__=='__main__':
    body=build(Path(sys.argv[1]).read_bytes())
    with Path(sys.argv[2]).open('xb')as f:
        f.write(body)
    print(hashlib.sha256(body).hexdigest())
