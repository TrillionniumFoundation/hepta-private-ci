"""Only swap or omit one private calculator key at a fixed stage. No output oracle."""
from reader import Controller,LCD,Executor,session,check
from cases import CASES

GOALS=[CASES[0][0],"Add 2 and 3, if the result is at least 6, add 7 otherwise subtract 2"]
# name, request index, substitution, verify pointer, retry on operand mismatch
SPEC=(
 ("clean",0,None,False,True),
 ("clean_ack",0,None,True,True),
 ("digit_open",0,("once",3,"4"),False,False),
 ("digit_repair",0,("once",3,"4"),False,True),
 ("digit_omitted",0,("once",3,""),False,True),
 ("digit_persistent",0,("persistent",3,"4"),False,True),
 ("op_hidden",0,("once",2,"*"),False,True),
 ("op_ack",0,("once",2,"*"),True,True),
 ("op_persistent",0,("persistent",2,"*"),True,True),
 ("conditional_clean",1,None,False,True),
 ("conditional_hidden",1,("once",2,"*"),False,True),
 ("conditional_ack",1,("once",2,"*"),True,True),
)


def exercise():
    with session() as p:
        lcd=LCD(p)
        ex=Executor(p,lcd)
        calibration=p.presses
        policies={a:Controller(a) for a in ("hia","direct")}
        trials={a:{} for a in policies}
        for i,(name,request,swap,ack,recover) in enumerate(SPEC):
            for arm in list(policies)[::1 if i%2==0 else -1]:
                trials[arm][name]=ex.run(policies[arm],GOALS[request],inject=swap,ack=ack,recover=recover)
        check(sum(t["presses"] for a in trials.values() for t in a.values())+calibration==p.presses,"fault ledger")
        return dict(reads=lcd.n,code=lcd.fingerprint,calibration=calibration,
                    calls={a:c.calls for a,c in policies.items()},trials=trials,presses=p.presses)
