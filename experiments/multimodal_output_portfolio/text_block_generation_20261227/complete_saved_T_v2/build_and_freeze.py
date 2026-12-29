from pathlib import Path
import ast,hashlib,json,zlib
R=Path('/workspace/scratch/29c21622cfa1/repo_audit_text_block_actual_readonly_v2')
def enc(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def ident(x):return {'bytes':len(x),'sha256':hashlib.sha256(x).hexdigest()}
S=R/'source'
protocol={'schema':'ndu.T.independent-readonly.protocol.v1','original_job':'1a2b61ca61a-d253-3a9f9','original_status':'FAILED','original_error':'readback MemoryError after all1208 calls returned and group closed','new_science':0,'new_target_source_reads':0,'old_owner_words':829287,'T_words_per_owner':6392,'actual_matrix':{'named_calls':1208,'snapshots':647,'captures':3063,'events':2,'frames':3065,'bundles':24,'payloads':96,'native_LINEARIZE':8,'target_payload_reads':8,'target_descriptors':2,'LP':2,'modes':6},'readonly_limits':{'work_seconds':180,'normal_seconds':240,'memory_bytes':2<<30,'CPU_soft_hard':[190,200],'unique_immutable_NPY_bytes':128<<20,'single_NPY_bytes':16<<20,'graph_visits':4000000,'depth':256,'archive_bytes':64<<20},'array_identity_scope':'Original typed graph/object tags remain checked; content-equal immutable NPY words may share read-only storage. No mutable model object restoration.','scope':'Complete original archives/normal/source/typed graphs and saved-return dataflow; exact LP margins/fees/joint score/menu. No LP,codec,Levenshtein,exp,log,native,model replay.','candidate_failure_not_execution_failure':True,'preliminary_summary_explicitly_not_full_acceptance':True}
(S/'PROTOCOL.json').write_bytes(enc(protocol))
(S/'README_ZH.md').write_text('''# T 首次执行的独立只读验收\n\n原 scientific normal 1a2b61ca61a-d253-3a9f9 保持 FAILED。它已完成1208调用和24bundle/96payload，最后原typed数组复制触发MemoryError。这个独立作业不重放任何科学调用，不打开原target源，只读取已经保全的返回。\n\n完整3063图仍逐图展开/验证，4M节点与256深度不放宽；每个NPY先经原reader全文身份检查，再按完整content SHA共享不可变原NPY buffer。不同原对象的标签与引用仍留在描述图，不把共享内存解释为原Python alias相等。缓存最多128MiB，每数组最多16MiB。\n\n首先保全完整原normal、两归档、原源及失败控制；可提前输出明确未完成全审的小型六模式原字摘要。最终独立检查原829287词、3个6392词T、两LP全部已保存稀疏操作数/精确margin、强同容量Direct、完整生成与target释放顺序、所有评分调用原返回、费用与六模式菜单。LP无可用解或动态不优允许作为正常结果，不能改写为科学未执行。\n\n这里只读复核已经返回的codec质量，不调用codec或重新计算文本编辑距离；只验证保存的CE/native操作数、返回及费用，不重算exp/log/C0。精确有理检查是已保存字的局部数学核对，不是IEEE全图误差界或新holdout。独立审计180s/2GiB、normal240s费用另记，不改变原科学180/240/300预算或FAILED身份。\n''')
py=[]
for p in sorted(S.rglob('*.py')):
 ast.parse(p.read_bytes());compile(p.read_bytes(),str(p),'exec');py.append(p.relative_to(S).as_posix())
files={p.relative_to(S).as_posix():ident(p.read_bytes()) for p in sorted(S.rglob('*')) if p.is_file() and p.name!='SOURCE_MANIFEST.json'}
mf=enc({'schema':'ndu.T.independent-readonly.source.v1','files':files});(S/'SOURCE_MANIFEST.json').write_bytes(mf)
inputs={p.name:ident(p.read_bytes()) for p in sorted((R/'inputs').iterdir())}
binding=enc({'schema':'ndu.T.independent-readonly.input.v1','source_manifest_sha256':ident(mf)['sha256'],'original_job':protocol['original_job'],'inputs':inputs})
(R/'INPUT_BINDING.json').write_bytes(binding)
packet={'schema':'ndu.T.independent-readonly.packet.v1','workspace':'/home/qian-qi/work/ndu-text-block-readonly-29c21622-20261227-v2','source_manifest':ident(mf),'binding':ident(binding),'files':{'source/'+p.relative_to(S).as_posix():p.read_text() for p in sorted(S.rglob('*')) if p.is_file()}}
packet['files'].update({'inputs/'+p.name:p.read_text() for p in sorted((R/'inputs').iterdir())});packet['files']['INPUT_BINDING.json']=binding.decode()
raw=enc(packet);(R/'SOURCE_PACKET.json').write_bytes(raw);(R/'SOURCE_PACKET.transport.zlib').write_bytes(zlib.compress(raw,9))
(R/'STATIC_SOURCE_REVIEW.json').write_bytes(enc({'source_manifest':ident(mf),'packet':ident(raw),'Python_AST_compile_only':py,'candidate_imports':0,'new_scientific_calls':0,'new_target_reads':0,'all_source_files':files,'storage_change':'shared immutable content-addressed NPY buffer; actual type/shape/words/graph bound unchanged','actual_not_yet_run':True}))
print(json.dumps({'packet':ident(raw),'source_manifest':ident(mf),'binding':ident(binding),'source_members':len(files)+1,'AST':len(py)},sort_keys=True))
