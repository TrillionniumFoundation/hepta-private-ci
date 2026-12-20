"""Construct an explicit publication queue from immutable delivery and actual bytes."""
from pathlib import Path
import json, hashlib

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
PACKAGE=ROOT/'continuous_policy_ndu_gap_link_v1'
PREFIX='experiments/multimodal_output_portfolio/control/continuation_20261217/'
CANONICAL='experiments/multimodal_output_portfolio/control/CURRENT_STATUS_20261214_ZH.md'

def identity(b):
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),
            'sha':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}

old=(ROOT/'publication_ndu_phase2_v1'/'CURRENT_STATUS_20261214_ZH.md').read_bytes()
assert hashlib.sha256(old).hexdigest()=='67268a886f7c1eda427b0d6ee159b808c9d3cb5f0e56d061716705152c7d57b8'
status=old.decode()
before='| 固定类全局上界 | 0.6489738154286343 | 仍有非零间距，未证明最优 |'
after='| 固定类加强后的全局上界 | 0.6452427158919136 | 最优性差距上限约0.01831156809743848，未证明最优 |'
assert status.count(before)==1
status=status.replace(before,after)
before='v3 后续更强下界的独立联接、Jensen 上界加强不在本批冒充完成。'
after='v3 更强下界与该全局上界的独立联接现已正常完成，并以Jensen不等式将主implicit上界收紧至约0.6452427158919136；原upper文件和原值保持不变。'
assert status.count(before)==1
status=status.replace(before,after)
status+='\n## 后续独立联接与上界加强已完成\n\n原进程 `7d0c4b → 75938 → 2b9c14 exit0`，8件131,131B，264,559项独立检查；CPU2.218379523秒、wall2.151675474秒。原32κ、原费用和原公开信息结构保持不变。新上界与当前implicit候选的严格最优性gap区间为 `[0, 0.01831156809743848...]`；三个原profile与全部候选分别保留。此次无新模型或求解器调用，新增一次80步有理上界逆像。[本次推导与结果](continuation_20261217/publication_gap_link_v1/PROGRESS_ZH.md)、[独立正常记录](continuation_20261217/continuous_policy_ndu_gap_link_v1/ROOT_NORMAL.json)。\n'
(HERE/'CURRENT_STATUS_20261214_ZH.md').write_text(status,encoding='utf-8')

delivery=json.loads((PACKAGE/'DELIVERY.json').read_text())
normal=json.loads((PACKAGE/'ROOT_NORMAL.json').read_text())
assert normal['state']=='NORMAL_TERMINAL_EXIT0_AND_FULL_ARTIFACT_BYTES_VERIFIED'
assert normal['terminal']['exit_code']==0
end=json.loads(normal['terminal']['output'])
assert end['exit_code']==0 and end['files']==8 and end['bytes']==131131
rows=[]
def add(p,path=None,reuse=False):
    p=p.resolve();b=p.read_bytes();b.decode('utf-8')
    rows.append({'path':path or PREFIX+p.relative_to(ROOT).as_posix(),'mode':'100644','type':'blob',
                 'local':str(p),'reuse_existing_blob':reuse,**identity(b)})

files=delivery.get('files',delivery.get('payload_files'))
assert len(files)==7
for f in files:
    p=PACKAGE/f.get('name',f.get('path'));v=identity(p.read_bytes())
    assert v['bytes']==f['bytes'] and v['sha256']==f['sha256'] and v['sha']==f['git_blob']
    add(p)
add(PACKAGE/'DELIVERY.json')
for r in normal['artifacts']:
    p=Path(r['path']);v=identity(p.read_bytes())
    assert p.parent==PACKAGE/'actual_one' and all(v[k]==r[k] for k in ('bytes','sha256')) and v['sha']==r['git_blob']
    add(p)
for n in ('ROOT_LAUNCH_INTENT.json','ROOT_PRE_DISPATCH.json','ROOT_LAUNCH.json','ROOT_TERMINAL.json','ROOT_NORMAL.json'):
    add(PACKAGE/n)
add(HERE/'PROGRESS_ZH.md')
add(HERE/'CURRENT_STATUS_20261214_ZH.md',CANONICAL)
add(Path(__file__))
assert len({r['path'] for r in rows})==len(rows)
queue={'schema':'hepta.ndu-gap-link.publication.queue.v1','state':'PREPARED_NO_BRANCH_UPDATE_CLAIM',
       'expected_parent':'b4ffa0bb04748d7c9166263fe1268a913e026ad3',
       'base_tree':'65043fca4565e65e545f36d9fac4a65d68922e6b',
       'all_blobs_explicitly_create_and_read_back':True,'entries':rows,
       'paths':len(rows),'unique_blobs':len({r['sha'] for r in rows}),
       'total_path_bytes':sum(r['bytes'] for r in rows)}
(HERE/'QUEUE.json').write_text(json.dumps(queue,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in queue.items() if k!='entries'},ensure_ascii=False))
