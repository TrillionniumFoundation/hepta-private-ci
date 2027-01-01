from pathlib import Path
import ast,base64,datetime,hashlib,json,os,pprint,shutil,subprocess,time
root=Path('/home/qian-qi/work/chain-checkpoint-c28-final-ed6d')
ev=root.parent/'chain-checkpoint-c28-final-ed6d-evidence'
candidate=root.parent/'chain-journal-diagnostic-ed6d-evidence/raii_fix'
base='789696240ca79e80c703f76a939fa8a83385c29a'
def git(*args,input=None,env=None): return subprocess.check_output(['git',*args],cwd=root,input=input,env=env)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def blob(raw): return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def save(path,value): path.write_text(json.dumps(value,indent=2,sort_keys=True)+'\n')
assert git('rev-parse','HEAD').decode().strip()==base
assert not (ev/'source-commit.json').exists(), 'Do not duplicate an existing committed-source job'
p=subprocess.run(['bash','scripts/project-preflight.sh','--dev'],cwd=root,capture_output=True)
(ev/'integrate-raii-preflight.log').write_bytes(p.stdout+p.stderr)
assert p.returncode==0,p.stderr
generation=json.loads((ev/'source-generation.json').read_text())
lib='trillionnium/crates/trnm-checkpoint-store/src/lib.rs'
cargo='trillionnium/crates/trnm-checkpoint-store/Cargo.toml'
fork='trillionnium/crates/trnm-checkpoint-store/tests/fork_drop_owner.rs'
expected={lib:'5d0d062a789d2638f348830d0216bc2258a1c043933cf39ea718251bfb9e07ae',
          cargo:'d36a46ef9277535326cd26145d09450552bdf4ce6c106430d5de3a8f5fe1ed24',
          fork:'c8c53a1cca9d405561af87b71204f7504fedc3cd57280774ec02bf4833c6ee93'}
for path,want in expected.items(): assert sha((candidate/'changed'/path).read_bytes())==want,path
assert sha((root/lib).read_bytes())=='0372f30a78d31c8130f49619cf6492c408c9207015ed8accdb174af643c576f9'
for path in (cargo,fork): assert sha((root/path).read_bytes())==expected[path]
assert sha((candidate/'candidate-complete.patch').read_bytes())=='eb95f5cd0ad823145de57e32674f69ceb47ecdf907889340dc6cc562dda8e6e2'
assert sha((candidate/'delta-from-constructed-owner.patch').read_bytes())=='74d2e2e0cc0b29a8c3d808960484f685009118048d89f71e8387b77476b2b312'
(root/lib).write_bytes((candidate/'changed'/lib).read_bytes())
for name in ('candidate-complete.patch','delta-from-constructed-owner.patch','RAII_VERIFICATION.json'):
 shutil.copyfile(candidate/name,ev/('reviewed-raii-'+name))
def assignment(text,name,value):
 n=next(n for n in ast.parse(text).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in n.targets))
 lines=text.splitlines(keepends=True)
 return ''.join(lines[:n.lineno-1])+name+' = '+pprint.pformat(value,sort_dicts=True,width=100)+'\n'+''.join(lines[n.end_lineno:])
paths=set(generation['source_delta_paths'])
check='scripts/ci/check_pq_current_source_successor_v28.py'
boundary='scripts/ci/project_boundary.py'
cyclic={check,boundary,'scripts/ci/test_pq_current_source_successor_v28.py','scripts/ci/test_project_boundary.py'}
assert len(paths)==9 and generation['cumulative_reviewed_entries']==835
donors={p:blob((root/p).read_bytes()) for p in sorted(paths-cyclic)}
assert len(donors)==5
for path,name in [(check,'EXACT_DONOR_CURRENT_BLOBS'),(boundary,'PQ_V28_EXACT_SOURCE_BLOBS')]:
 (root/path).write_text(assignment((root/path).read_text(),name,donors))
for path in cyclic: ast.parse((root/path).read_text())
actual=set(git('diff','--name-only','-z').decode().split('\0'))|set(git('ls-files','--others','--exclude-standard','-z').decode().split('\0'))
actual.discard('')
assert actual==paths,(actual-paths,paths-actual)
generation.update(fixed_donors=donors,reviewed_lock_patch_sha256=sha((candidate/'candidate-complete.patch').read_bytes()),
 final_raii_candidate=True,files={p:{'sha256':sha((root/p).read_bytes()),'git_blob':blob((root/p).read_bytes())} for p in sorted(paths)})
save(ev/'source-generation.json',generation)
(ev/'INDEPENDENT_RAII_REVIEW_ZH.md').write_text(
 '# 最终 RAII 候选独立功能审阅\n\n'
 '已审阅完整三文件补丁及其相对上一候选的增量，核对冻结来源 hash。成功取得 namespace lock 的下一条语句即构造私有 NamespaceLockGuardV2；其后打开 journal、权限与身份校验、写入及同步等可返回错误的路径均由该 guard 覆盖。没有再次等待重试或放宽错误判断。\n\n'
 'Guard 持有 File 与获取时 PID，只有当前 PID 等于获取 PID 才显式 unlock；移入 authority 后保持相同生命周期。实际 fork 子进程析构不会显式解锁活着的父 owner。公开文档明确该 API 不提供 fork 后 serving 或所有权转移。\n\n'
 '保留活 owner 互斥、保留同一 open-file-description alias 不续租、关闭旧 alias 不解锁新 owner 的控制。新增真实 0644 journal 拒绝与同一校验函数的构造前错误早退控制；移除 guard Drop 的负控真实失败。原截断/改字节 InvalidLog 判断保留，仅增加错误诊断。\n\n'
 '原外部计数 checked_mul/checked_add 边界修复与 absent-parent 控制仍在，未改变持久化格式、journal 内容验证、生产资格或激活状态。本轮只核对功能和来源，没有分析密码学算法弱点。\n\n'
 'Linux 是实际执行平台；Solaris alias 控制明确排除，非 Unix fork 入口为 NOT_RUN，不是跨平台通过。Drop 的 unlock 错误不传播，不能据此宣称所有系统调用故障下均有释放延迟上界。原始并行失败已确认锁获取阶段 errno 11，但没有识别具体持有 descriptor 的进程。\n\n'
 '此前 b0/1c4 source/metadata 与 authority-Drop-only 候选及其测试均冻结保留，不能改记为本次最终 source 的测试。正式 source 的完整 crate 与源码门另存真实回执。\n')
subprocess.run(['git','diff','--check'],cwd=root,check=True)
subprocess.run(['git','add','--',*sorted(paths)],cwd=root,check=True)
assert set(git('diff','--cached','--name-only','-z').decode().split('\0'))-{''}==paths
subprocess.run(['git','diff','--cached','--check'],cwd=root,check=True)
tree=git('write-tree').decode().strip()
epoch=int(time.time())
date=datetime.datetime.fromtimestamp(epoch,datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
ident={'name':'HeptaRuntime','email':'102159240+ProfHepta@users.noreply.github.com','date':date,'epoch':epoch}
env=os.environ.copy()
for who in ('AUTHOR','COMMITTER'):
 env['GIT_'+who+'_NAME']=ident['name'];env['GIT_'+who+'_EMAIL']=ident['email'];env['GIT_'+who+'_DATE']='@'+str(epoch)+' +0000'
message=('Fix checkpoint bounds and process-owned lock lifetime\n\n'
 'Reject impossible external checkpoint lengths before filesystem access.\n'
 'Own acquired namespace locks with a private PID-aware RAII guard through\n'
 'constructor failures and normal authority destruction. Retain live-owner\n'
 'exclusion and add deterministic alias and isolated fork controls.\n'
 'Extend the exact C27 source boundary through a finite C28 continuation.\n'
 'This source checkpoint requires its exact two-file metadata child before publication.\n')
source=git('commit-tree',tree,'-p',base,env=env,input=message.encode()).decode().strip()
raw=git('cat-file','commit',source)
headers,body=raw.split(b'\n\n',1)
assert body==message.encode()
assert len(headers.splitlines())==4 and headers.splitlines()[0]==('tree '+tree).encode()
assert headers.splitlines()[1]==('parent '+base).encode()
assert all(line.endswith((str(epoch)+' +0000').encode()) for line in headers.splitlines()[2:])
subprocess.run(['git','update-ref','refs/heads/fix/chain-checkpoint-c28-final-ed6d',source,base],cwd=root,check=True)
assert git('rev-parse','HEAD').decode().strip()==source
assert not git('status','--porcelain'),git('status','--porcelain')
(ev/'source-commit.raw').write_bytes(raw)
(ev/'source-delta.patch').write_bytes(git('diff','--binary','--full-index','--no-ext-diff','--no-renames',base,source))
record={'sha':source,'tree':tree,'parents':[base],'author':ident,'committer':ident,'message':message,'raw_commit_sha256':sha(raw),'paths':sorted(paths)}
save(ev/'source-commit.json',record)
for path in sorted(paths):
 target=ev/'final-source-files'/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(git('show',source+':'+path))
print(json.dumps({'complete':True,'source':source,'tree':tree,'parent':base,'identity':ident,'source_paths':len(paths),'raw_commit_sha256':sha(raw),'lib_sha256':sha((root/lib).read_bytes())}),flush=True)
