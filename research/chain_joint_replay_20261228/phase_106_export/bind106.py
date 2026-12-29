"""Freeze public test expectations, prepare a separate private patch without applying."""
from pathlib import Path
import hashlib,os,difflib,runpy,json,subprocess

HERE=Path(__file__).resolve().parent
OLD='660e56ddb933c9a30740599d86ea932d07dc6f5e'
NEW='878b8f9bbdd03b642ff9745283126232fa83210e'
PARENT='4d5713289010f588d1bd5bdbb463b8416384958c'
TREE='02572ded0b3735ffd178161932c83fe4c7ed6b5d'
SUPPORT='codex-rs/hepta-agentd/tests/support/'
PATHS=[SUPPORT+n+'.rs' for n in ('b04_local_task_tests','b04_pon_stage_tests')]
BLOBS=['ca92691bdee58d7ffbc7da75765f6992d153c992','cd34f11a0f4995e24f64555c76896cb82e0b6e89']
OLD_REF='38afba218685f3641feb64c8e50e1819876de1a1971134993514fa2991189422'
OLD_BLOCK='1db59e0f4ad4cebbbad427ddad9474b840a112b227d0bc2bb13b041c8dddd1ef'
OLD_STATUS=['a5322b71679bfde94cd6dad0433904db17e2ef832376a4857137a6abcbc11c20',
            '803d319037077f9cd420313a592fdaaee4715410441bfaa7ca0390bebdfa05c2',
            'b2822a442f6eb705c444cd959d939933687f2f6c8e4d237f29a653742ac6f8f6']


def need(x,reason):
    if not x:
        raise ValueError(reason)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def wire(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':')).encode()


def generate(root):
    b=(root/'baseline.json').read_bytes()
    need(sha(b)=='c9a43ea0ad040f10b15c3c753b03c8468c490a02592583076393fa80d231e883','frozen calibration')
    cal=json.loads(b)
    raw=(root/'manifest.json').read_bytes() if (root/'manifest.json').exists() else (root/'native/manifest.json').read_bytes()
    diff=cal['changed']
    doc=json.loads(raw)
    need(sha(raw)==diff['manifest.json']['actual']['sha256'] and doc['chain_source']==NEW and
         doc['target_admitted'] is doc['production_activation'] is False and doc['public_test_material'] is True,'export')
    packet=doc['cases'][0]
    ref=dict(schema='hepta-pon-local-reference-v1',chain_source=NEW,manifest_sha256=sha(raw),role='task',
             packet_sha256=packet['packet_sha256'],packet_bytes=57412,target_block=packet['target_block'],
             configuration_sha256=doc['configuration_sha256'])
    need(len(wire(ref))==474 and packet['name']=='task' and diff['task/packet.bin']['actual']==
         dict(bytes=57412,sha256=packet['packet_sha256']),'reference')
    common={OLD_REF:sha(wire(ref)),OLD_BLOCK:packet['target_block']}
    stage=dict(common)
    stage[OLD]=NEW
    for n in ('manifest.json','application.json','task/packet.bin'):
        stage[diff[n]['prior']['sha256']]=diff[n]['actual']['sha256']
    local=dict(common)
    for i,d in enumerate(OLD_STATUS):
        supplied=(root/'baseline'/('task-'+str(i)+'.json')).read_bytes()
        row=cal['calibration'][4+i]
        need(row['exit']==0 and row['output']==dict(bytes=len(supplied),sha256=sha(supplied)),'actual CLI receipt')
        local[d]=sha(supplied)
    return {'reference':ref,'reference_sha256':sha(wire(ref)),'updates':dict(zip(PATHS,[local,stage],strict=True))}


def main():
    os.umask(0o077)
    os.environ.update(GIT_OPTIONAL_LOCKS='0',GIT_ALLOW_PROTOCOL='file',GIT_TERMINAL_PROMPT='0',
                      GIT_NO_LAZY_FETCH='1',GIT_NO_REPLACE_OBJECTS='1')
    r4=HERE.parent.parent
    root=r4/'step20/strict/pair57/joint86'
    script=r4/'step87/audit/sources87.py'
    need(sha(script.read_bytes())=='5400f8e0d6a1295c268e4244fbd0de70edcb23329577cc0b25e206ed72a2e946','source pin')
    api=runpy.run_path(str(script))
    records=api['listing'](root)
    need(api['digest'](records)==TREE,'source tree')
    plan=generate(HERE)
    patch=b''
    summaries=[]
    for name,before in zip(PATHS,BLOBS,strict=True):
        current=(root/name).read_bytes()
        need(records[name.encode()]==(b'100644',before) and api['object_id'](b'blob',current)==before,'test source')
        updates=plan['updates'][name]
        change=current
        for a,b in updates.items():
            need(len(a)==len(b) and len(a) in (40,64) and change.count(a.encode())==1 and b.encode() not in change,
                 'unique fixed test field')
            change=change.replace(a.encode(),b.encode())
        after=api['object_id'](b'blob',change)
        records[name.encode()]=(b'100644',after)
        summaries.append(dict(path=name,before=before,after=after,bytes=len(change),sha256=sha(change),updates=len(updates)))
        patch+=('diff --git a/'+name+' b/'+name+'\nindex '+before+'..'+after+' 100644\n').encode()
        patch+=''.join(difflib.unified_diff(current.decode().splitlines(True),change.decode().splitlines(True),
                                         fromfile='a/'+name,tofile='b/'+name)).encode()
    need([s['updates'] for s in summaries]==[5,6],'only eleven fixed literals')
    proc=subprocess.run(['git','apply','--check','-'],input=patch,cwd=root,capture_output=True,timeout=20)
    need(proc.returncode==0 and api['digest'](api['listing'](root))==TREE,'check only')
    plan.update(hepta=PARENT,before=TREE,after=api['digest'](records),files=summaries,applied=False,
                patch=dict(bytes=len(patch),sha256=sha(patch)),check_exit=proc.returncode,production=False)
    (HERE/'test-only.patch').open('xb').write(patch)
    (HERE/'binding.json').open('xb').write((json.dumps(plan,sort_keys=True,indent=2)+'\n').encode())
    print(plan['after'],plan['patch'],plan['reference_sha256'],flush=True)


if __name__=='__main__':
    main()
