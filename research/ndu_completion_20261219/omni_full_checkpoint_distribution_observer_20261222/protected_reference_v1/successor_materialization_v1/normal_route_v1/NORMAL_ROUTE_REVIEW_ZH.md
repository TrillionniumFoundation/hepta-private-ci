# qiqian 正常 research 后继：最小调用合同

本说明只核已有正常入口，不执行云、OAuth、安装或 H process。Root 已实际构建并全读203001 B payload，代码SHA为6ba463177336373732224602ea2599697942917c3aa0dd9b2f06d27cc2b35d78；47成员反构通过，8公共资产10604519 B。源码7bafd1f9a1b1d9b59f2f8a526fb03106d75982bf，payload发表06347934b877fde3d5e0df5b14600614e383b623。

## 固定调用与成功出口

所有调用使用 /home/qian-qi/.local/bin/hepta-colab-account 与账号别名qiqian。
provision key 固定 ndu-omni-protected-reference-282018167c22-v1；submit key 固定 ndu-omni-fulltext-protected-reference-282018167c22-v1。下述原有API只有Root实际调用，结果才成为真实准入；H0本身不等于云业务成功。

| 阶段 | 正常入口 | 进入下一步所需实际字段 |
| --- | --- | --- |
| create | qiqian manage create --key provision-key --kind gpu --accelerator T4 --shape standard --resource-profile research-3600s-128m-v1 | phase=runtime_ready；owned_runtime=true；runtime_submit_attempts=1；requested_spec与actual_spec均严格为variant=GPU、accelerator=T4、shape=STANDARD；没有error_code |
| bind | qiqian --provision-key provision-key manage bind --key provision-key | phase=bound；owned_runtime/owned_kernel=true；runtime_submit_attempts/kernel_submit_attempts均1；jobs_ledger_initialized_before_kernel=true；profile_hash存在；bound_resource_contract_sha256等于该record的resource_contract.sha256；同一create身份 |
| submit | 同一provision-key，run submit --key submit-key --code-file固定payload --wall-seconds3600，三个原artifact | state=queued；submit_attempts=0；code_sha256为上述203001 B代码SHA；endpoint/kernel/session与bind的同一绑定吻合；保存原job_id和payload_sha256 |
| inspect-key | 同一provision-key，run inspect-key --key同一submit-key | found=true；profile_hash同bind；request.code_sha256同代码；runner_sha256=80b94654b31fb659a1468f4ffa634ce31f99f13308275684da6c0ed74fa37171；runner_matches_current=true；wall_seconds=3600；artifacts恰三个原名 |
| run | 同一provision-key，run run --job-id上述实际返回值 | 仅该queued新job唯一dispatch；科学成功另核实际terminal、identity、stopped/group、manifest及三artifact；不能由命令H0推断 |

三个artifact按adapter排序后为ndu_full_bootstrap.json、ndu_full_evidence.tar.xz、ndu_full_summary.json。submit的argv仍按原bootstrap、summary、archive顺序给入，原Ledger负责排序。
create、bind的本地H上限建议180s/512MiB/CPU100；submit、inspect-key为60s/512MiB/CPU100。它们是控制请求的本地界，不更改远端3600s/128MiB文件/8MiB输出合同。run必须先绑定实际新job_id；此包没有伪造可直接派发的job ID。

## 不能误加的字段门

resource_profiles.contract(RESEARCH)返回schema=hepta-colab-resource-v1、name=research-3600s-128m-v1、limits为max_wall_seconds3600/max_artifact_bytes134217728/max_output_bytes8388608及其canonical SHA。
research的Profile.resource_contract按原实现为None，三个limits仍进入Profile并由verify_profile严格比较。不要要求research queued public_job含显式resource_contract。
public_job只提供code_sha256/payload_sha256和原job身份、状态、尝试数等；它不直接提供runner_sha256、profile_hash、wall_seconds或计划artifact列表。因此显式绑定这些原声明时使用上述原inspect-key接口，不能把缺少的公开字段猜为通过。
inspect_submission_key在main里先于Ledger构造，使用mode=ro、query_only并验证原profile/runner。外层正常scoped_profile仍管理自身既存journal，所以不将整个CLI称为完全零写入。该请求只针对新的submit-key，不针对5e。

## 所有失败保留

Manager.create会优先返回匹配existing_assignment，此时owned_runtime=false且runtime_submit_attempts=0；这不是新拥有runtime，停止，不借用、不释放、不换key重试。
新allocation或kernel响应不确定时，原实现先持久登记一次尝试，保留allocation_unknown/kernel_unknown。不能把退出0、空inventory或404改称已停止；不重新create一个不同key消除未知。
bind拒绝另一个同endpoint的kernel_unknown；submit拒绝同endpoint/kernel仍ACTIVE的job（fixed_session_has_unresolved_job）。保持这些原门。
Backend使用non_interactive=True、open_browser=False验证现有授权，授权session不自动重试mutation；没有新增authorize或浏览器步骤。若返回authorization_required/blocked，保留精确error_code，再由Root确定必要输入。
create/bind/public_job原输出含运行身份字段；完整控制回包留私有，仅发布白名单投影，不公开账号地址、session或endpoint值。
本任务不调用旧5e92790d-ceae-4cf4-b47e-47f96a344d76的任何route，不改变allowlist、权限、profile limits或旧账本。

## 固定已审源

入口SHA0046bc9967c8ffa320f22e46bf5627fb139393827dbcfb2b19ffc87285d3175e；dispatcher SHA17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264；release-map SHAa827b61cfd05f32e22048748db6ff47412a7376f530cea4e096fd0d8f43e90fd。
管理release为private-owned-encoder-control-v1，manage_colab.py66542 B/1d7154e7efc6c751945e911ec458d2b972b4291be9280e489b278fe9696a3ae1；normal job release为private-owned-encoder-v1，hepta_colab.py65895 B/88cd82b7cf72fe78644b87246a14e0b123224358f9d6f53a560eb3fef0d9a00c。
account_launcher.py10561 B/6fea463d8a842193823f7629be35a60954f5e7aa847619301e29399e8370726b；resource_profiles.py14926 B/c1ce19614cdf869abb19f77b4bede6c49fb6dffc5a859eb44a6a960065fe97fa。完整两release的声明文件hash见SOURCE_BINDINGS.json，正常dispatcher执行前仍验证这些固定代码。该文件没有声称重新读取SDK全部第三方依赖或已取得GPU。

## 已完成字节装配的范围

stage_v1的54业务文件共11546457 B：23源码、30输入、1freeze。业务原件53件首末版本相同，目标全文件身份相等。详细完整文件/版本/分块SHA见../materialization_v1/BUSINESS_READBACK.json。
物理目录另有9个H工具控制侧件，原样保留，不读取/删除。H将其识别为capability/runtime sidecars并拒绝文件访问。原builder只按freeze列举55角色，故这些侧件不进capsule；Root实际47成员反构也已证明其未被带入。没有建立stage_clean或新增复制H。
