"""Verified H26 trial to I26 trial, isolated builds and two exact unit suites."""
from hashlib import sha256
from pathlib import Path
import json
import modify
from modify import HERE,KEYS,once,integrate,verify_h

def build(roots):
    sig,src,h,changes,delta,direct=modify.compute(roots)
    assert sig==json.loads((HERE/'I.json').read_bytes())
    job=integrate.runner.driver(roots['latest'],'h',sig,delta,'266_i').decode()
    job=once(job,"OLDTRIAL = '14a67768def33f45685e19254ea33331bcd88757'",
             'OLDTRIAL = '+repr(modify.BASE))
    suite=integrate.HARNESS
    previous_regex=r'(?:ordinary_run|prompt_runtime::registry_read)::int02_ordinary_091_(?:queue|selection|registration)::'
    suite=once(suite,previous_regex,'native_app_server::durable_learning::int02_commit_091::')
    suite=suite.replace('codex-hepta-agentd','codex-hepta-infer-worker-host').replace('20','6')
    suite=once(suite,'test_g.log','test_266_i.log')
    regress=integrate.HARNESS.replace('CASES','REGRESS').replace('def suite(','def regress(')
    regress=once(regress,'test_g.log','regress_266_i.log')
    old_cases=json.loads((HERE.parent/'g/G.json').read_bytes())['test_cases']
    assert old_cases==modify.combined.test_names(roots)
    cases='CASES='+repr(sig['test_cases'])+'\nREGRESS='+repr(old_cases)+'\n'
    job=once(job,'if __name__=="__main__":',cases+suite+'\n'+regress+'\nif __name__=="__main__":')
    job=once(job,'    elif sys.argv[1] in ("check","tests"):', '''    elif sys.argv[1]=="suite":
        record=suite(dst)
    elif sys.argv[1]=="regress":
        record=regress(dst)
    elif sys.argv[1] in ("check","tests"):''')
    job=once(job,'apply NEW or check NEW or tests NEW','apply NEW or check NEW or tests NEW or suite NEW or regress NEW')
    compile(job,'I','exec')
    script=job.encode()
    verify_h.apply_and_reverse(script,src|h,src|h|changes,delta,modify.BASE,sig['candidate_tree'])
    verify_h.apply_and_reverse(script,src,src|h|changes,direct,None,sig['candidate_tree'])
    return script

if __name__=='__main__':
    p=modify.roots_parser()
    p.add_argument('output',type=Path)
    a=p.parse_args()
    script=build({k:getattr(a,k) for k in KEYS})
    with a.output.open('xb') as f:f.write(script)
    print(len(script),sha256(script).hexdigest())
