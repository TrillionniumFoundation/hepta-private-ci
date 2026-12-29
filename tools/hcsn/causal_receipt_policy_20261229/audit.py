"""Run audited, pinned path functions only. Never run a collector or top-level source."""
import ast
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from source import (CODE,HERE,OLD,NEW,HELPER,SCRIPT,TEST,REGISTRY,INDEX,
                    from_cli,load_delta,require,sha)
from evidence import (STATUS,SIBLING,FAILURE,STAGE,BASE,CONSUMER,PUBLICATION,
                      history,evidence,original,pair)

RULE='versioned-development-plan'


def functions(code,requested):
    nodes={x.name:x for x in ast.parse(code).body if isinstance(x,ast.FunctionDef)}
    require(set(requested)<=nodes.keys(),'upstream functions')
    return [nodes[k] for k in requested]


def environment(archive,rev,root,system):
    # Every code hash is checked before selecting this short, read-only function set.
    env=dict(json=json,Path=Path,ROOT=root,re=re,FILES={'system':REGISTRY},load=lambda _:system)
    nodes=[]
    if rev==NEW:
        nodes+=functions(archive.read(NEW,HELPER),
                         ['_unique_object','native_terminal_receipt','legacy_path_hits'])
    nodes+=functions(archive.read(rev,SCRIPT),['die','need','inventory','verify_legacy'])
    # Stop a separately named path-only copy immediately after the first legacy-path gate.
    # Keep the entire original for all fixtures, including the reference-check control.
    first=deepcopy(nodes[-1])
    first.name='path_only'
    stop=next(i for i,n in enumerate(first.body) if isinstance(n,ast.Expr)
              and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name)
              and n.value.func.id=='need')
    first.body=first.body[:stop+1]
    nodes.append(first)
    exec(compile(ast.Module(body=nodes,type_ignores=[]),'<pinned-path-classifier>','exec'),env)
    return env


def decision(env,policy,names,*,path_only=False):
    env['tracked']=lambda:names
    env['load']=lambda _:policy
    buf=StringIO()
    with redirect_stdout(buf):
        status=env['inventory']()
    report=json.loads(buf.getvalue())
    matches=report['matches']
    require(len(matches)==report['count'] and status==int(bool(matches)),'inventory status')
    result='pass'
    try:
        env['path_only' if path_only else 'verify_legacy'](policy,names)
    except SystemExit as exc:
        if 'dangling legacy references' in str(exc):result='reference'
        elif 'legacy paths' in str(exc):result='path'
        else:raise
    require((result=='path')==bool(matches),'entry points disagree')
    return dict(inventory=matches,verify=result)


def put(base,name,b):
    f=base/name
    f.parent.mkdir(exist_ok=True,parents=True)
    f.write_bytes(b)


def path_scope(archive,env,rev,policy):
    names=sorted(archive.index[rev])
    expected=[{'path':STATUS,'rule':RULE}] if rev==OLD else []
    inventory=decision(env,policy,names,path_only=True)
    require(inventory['inventory']==expected,'inventory delta')
    return dict(commit=rev,index_sha256=INDEX[rev],blob_paths=len(names),**inventory)


def fixtures(archive,env,policy):
    base=env['ROOT']
    success=archive.read(OLD,STATUS)
    sibling=archive.read(OLD,SIBLING)
    failure=json.loads(archive.read(OLD,FAILURE))['status']
    value=json.loads(success)
    default='records/QUALIFICATION_STATUS.json'
    report={}
    def probe(tag,data,expect='path',name=default,policy_override=None,rule=RULE):
        current=policy if policy_override is None else policy_override
        raw=data if isinstance(data,bytes) else json.dumps(data,sort_keys=True).encode()
        put(base,name,raw)
        answer=decision(env,current,[name])
        require(answer['verify']==expect and (expect!='path' or
                answer['inventory']==[dict(path=name,rule=rule)]),tag)
        require((base/name).read_bytes()==raw,'fixture mutation')
        report[tag]=expect
    probe('saved_success',success,'pass',STATUS)
    probe('saved_packaging_renamed',sibling,'pass')
    probe('saved_failure_nested_object',failure,'pass')
    probe('saved_failure_other_name',failure,'pass','records/MASTER_PLAN_v3.json')
    probe('timeout_partial',dict(failure,state='timed_out',timed_out=True,exit_code=124,
          output_complete=False,output_durable=False,log_synced={'stdout':False,'stderr':False}),'pass')
    probe('cancelled',dict(failure,state='cancelled',cancelled=True,exit_code=130),'pass')
    probe('plan_with_digest_and_claim',dict(plan=['fixture'],sha256=sha(success),consumer='fixture.py'))
    probe('extra_development_field',dict(value,roadmap=[]))
    probe('nested_extra',dict(value,log_errors={**value['log_errors'],'plan':None}))
    probe('duplicate_nested_field',success.replace(b'"seen":',b'"seen":1, "seen":',1))
    probe('missing_job_id',{k:v for k,v in value.items() if k!='job_id'})
    probe('boolean_is_not_integer',dict(value,exit_code=False))
    probe('unknown_protocol',dict(value,terminal_publication_protocol=2))
    probe('nonterminal_state',dict(value,state='running'))
    probe('invalid_utf8',b'\xff')
    probe('not_json',b'{')
    probe('nonjson_name',success,name='records/QUALIFICATION_STATUS.yaml')
    probe('bad_timestamp',dict(value,at_unix_ms=2**64))
    probe('exit_code_range',dict(value,exit_code=-2**31-1))
    changed=deepcopy(policy)
    changed['preservePolicy']['implementationContractsPreserved']=False
    probe('preserve_disabled',success,policy_override=changed)
    ordered=deepcopy(policy)
    ordered['forbiddenLegacyPathRules'].sort(key=lambda x:x['id']!=RULE)
    retired=policy['knownLegacyDeletion']['copiedSnapshotPath']
    probe('retired_tree_after_naming_rule',success,name=retired+'/QUALIFICATION_STATUS.json',
          policy_override=ordered,rule='hepta-vnext-tree')
    probe('archive_after_naming_rule',success,name='docs/archive/QUALIFICATION_STATUS.json',
          policy_override=ordered,rule='in-tree-archive')
    probe('reference_check_still_runs',dict(value,log_errors={'stdout':retired+'/fixture','stderr':None}),
          'reference')
    missing='records/QUALIFICATION_STATUS_absent.json'
    require(decision(env,policy,[missing])['verify']=='path','absent')
    report['absent']='path'
    # Shape is intentionally independent of the archive's outcome and consumer identity.
    mismatch=dict(value,job_id='independent-fixture')
    probe('shape_only_unrelated_job',mismatch,'pass')
    def read(p):return archive.read(OLD,p)
    denied=[]
    for tag,fn in (
        ('mismatched_pair',lambda:pair(mismatch,json.loads(read(STAGE+'QUALIFICATION_JOB.json')),
          json.loads(read(STAGE+'QUALIFICATION_LOGS.json')),
          json.loads(read(BASE+'results/COLLECTION_VERIFICATION.json')),read(CONSUMER),read)),
        ('manifest_reserialized',lambda:original(read(PUBLICATION)+b' ',read)),
        ('receipt_reserialized',lambda:original(read(PUBLICATION),lambda p:read(p)+(b' ' if p==STATUS else b'')))
    ):
        try:fn()
        except ValueError as e:denied.append([tag,str(e)])
        else:raise ValueError(tag)
    require(denied==[['mismatched_pair','execution identity'],['manifest_reserialized','manifest identity'],
                     ['receipt_reserialized','manifest file']],'integrity controls')
    return dict(checks=report,denied_archive_controls=denied)


def run(archive):
    for rev,path in CODE:archive.read(rev,path)
    policy=json.loads(archive.read(NEW,REGISTRY))
    require(archive.read(OLD,REGISTRY)==archive.read(NEW,REGISTRY),'registry changed')
    old=archive.read(OLD,SCRIPT)
    new=archive.read(NEW,SCRIPT)
    require(ast.dump(functions(old,['verify_cleanup_base'])[0])==
            ast.dump(functions(new,['verify_cleanup_base'])[0]),'retirement control changed')
    result={'saved_evidence':evidence(archive),'retired':history(archive,policy),
            'origin':load_delta()['added_by'],'registry_unchanged':True,
            'upstream_test_blob':archive.index[NEW][TEST],
            'scope':'path control plus selected references, not a full documentation CI run'}
    with TemporaryDirectory() as directory:
        root=Path(directory)
        put(root,STATUS,archive.read(OLD,STATUS))
        put(root,SIBLING,archive.read(OLD,SIBLING))
        envs={rev:environment(archive,rev,root,policy) for rev in (OLD,NEW)}
        for k,rev in [('before',OLD),('after',NEW)]:
            result[k]=path_scope(archive,envs[rev],rev,policy)
        # Same old tree, only the two changed classification call sites.
        fixed=decision(envs[NEW],policy,sorted(archive.index[OLD]),path_only=True)
        require(fixed==dict(inventory=[],verify='pass'),'same-path counterfactual')
        result['old_tree_with_new_classifier']=fixed
        result['fixtures']=fixtures(archive,envs[NEW],policy)
        require((root/STATUS).read_bytes()==archive.read(OLD,STATUS),'original')
    return result


if __name__=='__main__':
    print(json.dumps(run(from_cli()),indent=2,sort_keys=True))
