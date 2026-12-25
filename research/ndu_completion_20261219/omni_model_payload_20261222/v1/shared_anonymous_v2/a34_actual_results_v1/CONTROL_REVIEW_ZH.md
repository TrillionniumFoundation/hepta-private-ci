# a34 同一资源释放控制链：限定只读审阅
结论：原释放失败保持为失败；本轮没有执行第二次 release、create、bind、云端代码或新的 provider 观测。

## 真实记录
原释放控制 H 1a2a5ba4852-d253-1741c：exit 2，stdout 60 B，stderr 0 B，双 EOF，complete/durable/terminal_confirmed 均 true；正文是 FIXED_RUNTIME_NOT_FOUND / blocked。
本轮同 key 的本地 provisioning JSON 只读快照：phase=bound，owned_runtime=true，owned_kernel=true，runtime_submit_attempts=1，kernel_submit_attempts=1；release_submit_attempts 字段不存在。快照 1835 B，SHA256 a9036af372dda8739fe0e21eb58f205b88d62d5e76eeb54653aafe2f4df78957；读取前后相同。
本地只读审阅 H 1a2a5c534cc-d253-174c9：exit 0，376/0 B，双 EOF，三终态均 true。只读取一个固定 key，不构造 Journal/Ledger、不访问凭据文件、不写控制账本、不调用 provider。

## 实际分派与错误顺序
1. /home/qian-qi/.local/bin/hepta-colab-account，SHA 0046bc9967c8ffa320f22e46bf5627fb139393827dbcfb2b19ffc87285d3175e，通过固定 dispatcher。
2. dispatcher SHA 17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264；当前 schema 3 保留 original_routing，其 manage 动作选择 private-owned-encoder-control-v1，不按 provider 科学 runner 替换。
3. 实际 control manage_colab.py：/home/qian-qi/.hepta-colab-releases/private-owned-encoder-control-v1/manage_colab.py，66542 B，SHA 1d7154e7efc6c751945e911ec458d2b972b4291be9280e489b278fe9696a3ae1。不能用旁边旧 private-owned-encoder-v1 的 manage 原文冒充。
4. Manager._record 先核 key、账户身份和 resource profile。_release 在第 1035 行调用 _assignment，然后才打开 jobs Ledger、检查 busy/kernel、写 release_submit_attempts=1 / release_unknown（1085–1087）、调用 backend.unassign（1089）。
5. _assignment（706–709）先取得同一账户的 assignment 列表，按保存 endpoint 取匹配；len(found)!=1 就抛 FIXED_RUNTIME_NOT_FOUND。因此本次错误发生在 unassign 和 release 提交日志之前，也早于本次 jobs Ledger 事务。
6. 不将整个 CLI 描述为零副作用：启动会有本地 Journal 锁/目录初始化和正常认证、网络读取。这里确定的是没有到达这次释放提交。异常码不区分 0 项与多项匹配，不能单凭它宣布资源已被外部回收。
7. 现无证据指向“选错 fixed profile”。manage release 本就使用账户 bootstrap 的同 key 记录；给 manage release 加 --provision-key 反会触发 PROVISION_KEY_REQUIRES_BIND_OR_RUN。不能以更换上下文或重写 phase 修复。

## 已核实的正常只读对账路线（仅给根执行）
可执行文件：/home/qian-qi/.local/bin/hepta-colab-account。
- argv = ["qiqian","manage","inventory"]：账户自身资源清单/资格/消耗读取。Backend.inventory 只使用 list_assignments、consumption 与 GET 资源端点；不调用 assign/unassign。输出含账户及 runtime 标识，应留 private，并只报告本任务是否恰有一个匹配。
- argv = ["qiqian","manage","reconcile","--key","ndu-omni-fulltext-282018167c22-qiqian-shared-anon-v2"]：同 key 对账，不重新分配/释放。它会更新本地 journal，不能称为本地无写；目前 bound 分支仍先 _assignment，若无唯一匹配会同样失败。
本次没有执行这两条命令。没有调用仅适用于其他冻结 key 的 inspect-unstarted-absent / retire 路径。

## 对后继只读来源取证的影响
现存 CLI 的 job status/read/fetch 只能刷新或取得原 job 已登记产物；它们不能取得原包未保存的 CUDA 文件字节。
若根的正常 inventory 证明原同 key 仍有唯一 owned runtime，且原 profile/内核可用，才可审阅一个独立的短 metadata 程序和新 metadata job key，沿该原 provisioning key 提交；不重放 a34、不创建新 runtime。本文件不给该程序执行授权。
若清单缺失、歧义或 unavailable，则保留未确认状态。不能假设资源存在，也不能把缺失自动记为本次 release 成功。
