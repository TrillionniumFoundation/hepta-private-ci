#!/usr/bin/env python3
"""Independent revision: exact NPU Notes terminal bound, original transport unchanged."""
import difflib
import hashlib
import json
from pathlib import Path

D=Path(__file__).resolve().parent
EXPECTED={'assemble_controller020.py':'1896a15229f469037c2baabc71fa38863e26e538fc76717ffa8ad7c9c8ffb69b',
          'stage_sources.py':'2b23e5a685e89683f2db9b93b6ba02915c80e540ce8ea42d71ef219d56799b04',
          'qualify_preparation.py':'c0bbd04dd2554ea3531d460e08094332ab2eed664e0eb36e7907fb1b20cd2b4c'}


def change(text,old,new):
    assert text.count(old)==1,old[:90]
    return text.replace(old,new)


def main():
    before={n:(D/n).read_bytes() for n in EXPECTED}
    assert all(hashlib.sha256(b).hexdigest()==EXPECTED[n] for n,b in before.items())
    a=before['assemble_controller020.py'].decode().replace("FINAL/'controller020-integration-r1'","FINAL/'controller020-integration-r2'")
    addition='''def terminal_limit_patch(text):
 marker='def hcsn_terminal_read_limit(state):\\n'
 need(text.count(marker)==1,'original terminal bound entry differs')
 branch="""    if (type(state) is dict and state.get('selection_mode') == 'general'
            and state.get('expected_profile') == 'hepta-hcsn-razr-edit1-qnn237-htp-fp16-retire-drain-business'
            and state.get('expected_compute') == 'npu'
            and type(state.get('target_user')) is int and state['target_user'] == 10
            and state.get('target_package') == 'com.philkes.notallyx'):
        return 4194304
"""
 return text.replace(marker,marker+branch)

'''
    a=change(a,'def create_wrapper_patch(text):',addition+'def create_wrapper_patch(text):')
    a=change(a,"  if name=='CREATE_AND_REVIEW.py':text=create_wrapper_patch(text)",
        "  if name=='CREATE_AND_REVIEW.py':text=create_wrapper_patch(text)\n  if name=='source/ordinary_task_driver.py':text=terminal_limit_patch(text)")
    q=before['qualify_preparation.py'].decode()
    q=change(q,"            elif name=='CREATE_AND_REVIEW.py' and symbol=='main':",'''            elif name=='source/ordinary_task_driver.py' and symbol=='hcsn_terminal_read_limit':
                candidate=copy.deepcopy(after[symbol]);branch=candidate.body.pop(0)
                ok('NPU Notes bound only prepends explicit domain',isinstance(branch,ast.If) and dump(candidate)==dump(node))
            elif name=='CREATE_AND_REVIEW.py' and symbol=='main':''')
    q=change(q,"    ok('all frozen NPU driver functions unchanged',{k:dump(v) for k,v in defs(frozen).items()}==\n       {k:dump(v) for k,v in defs(sources['source/ordinary_task_driver.py']).items()})",'''    olddefs=defs(frozen);newdefs=defs(sources['source/ordinary_task_driver.py'])
    ok('all other frozen NPU driver functions unchanged',
       {k:dump(v) for k,v in olddefs.items() if k!='hcsn_terminal_read_limit'}==
       {k:dump(v) for k,v in newdefs.items() if k!='hcsn_terminal_read_limit'})
    functions=('hcsn_jd_selected','hcsn_flight_selected','hcsn_terminal_read_limit')
    def terminal_env(nodes):
        env={'hcsn_jd_api':lambda:SimpleNamespace(MAX_RECORD_BYTES=4194304),
             'hcsn_flight_api':lambda:SimpleNamespace(MAX_RECORD_BYTES=4194304)}
        code=ast.Module(body=[copy.deepcopy(nodes[n]) for n in functions],type_ignores=[])
        exec(compile(ast.fix_missing_locations(code),'<actual-terminal-bound>','exec'),env)
        return env['hcsn_terminal_read_limit']
    oldlimit,newlimit=terminal_env(olddefs),terminal_env(newdefs)
    npu=dict(selection_mode='general',expected_profile=a.NPU_PROFILE,expected_compute='npu',
             target_user=10,target_package='com.philkes.notallyx')
    ok('old NPU terminal bound rejects a 329411-byte Notes result',oldlimit(npu)<329411)
    ok('new exact NPU Notes bound shares original 4MiB transport ceiling',newlimit(npu)==4194304)
    for key,value in [('selection_mode','automatic'),('expected_profile','legacy-model'),
        ('expected_compute','gpu'),('target_user',0),('target_user','10'),
        ('target_package','com.jingdong.app.mall'),('target_package','ctrip.android.view')]:
        changed=dict(npu);changed[key]=value
        ok('NPU terminal domain excludes '+key+':'+str(value),newlimit(changed)==oldlimit(changed)==262144)
    for package in ('com.philkes.notallyx','com.jingdong.app.mall','ctrip.android.view','unrelated.package'):
        gpu=dict(npu,expected_profile=a.GPU_PROFILE,expected_compute='gpu',target_package=package)
        ok('old GPU terminal bound preserved '+package,newlimit(gpu)==oldlimit(gpu))
    ok('NPU upper bound remains finite',4194305>newlimit(npu))''')
    s=before['stage_sources.py'].decode().replace("R/'controller020-integration-r1'","R/'controller020-integration-r2'")
    s=s.replace(EXPECTED['assemble_controller020.py'],hashlib.sha256(a.encode()).hexdigest())
    after={'assemble_controller020.py':a.encode(),'qualify_preparation.py':q.encode(),'stage_sources.py':s.encode()}
    rows=[]
    for name,raw in after.items():
        compile(raw,name,'exec');(D/name).write_bytes(raw)
        diff=''.join(difflib.unified_diff(before[name].decode().splitlines(True),raw.decode().splitlines(True),
            fromfile='r1/'+name,tofile='r2/'+name))
        with (D/(name+'.diff')).open('x') as f:f.write(diff)
        rows.append(dict(name=name,parent_sha256=EXPECTED[name],bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()))
    with (D/'REVISION-R2.json').open('x') as f:json.dump({'schema':'hepta020.controller-integration-r2.v1',
        'files':rows,'frozen_consumer_sources_modified':False,'phone_operations':0},f,indent=2);f.write('\n')
    print(json.dumps(rows,indent=2))


if __name__=='__main__':main()
