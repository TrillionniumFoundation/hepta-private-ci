# R7r2 独立耐久复现 v3：派发前固定差量

状态：源码包已构建并核验，待根代理最小差量静审；v3 科学尚未派发。源准备本身不等于科学执行。

## 历史身份

原 v1 科学执行 32d50de2-c99b-478d-9025-05d1c25299fa 的大节点原件及 ZIP 丢失事实永久保留。v2 原 ROG job 1a2cce7d20f-13a23-5096 的历史执行/业务影响仍 UNKNOWN，取消没有得到停止确认。

专用 retire_unobserved 管理接口已用完整原 request digest 和原 remote launch lock 发布不可变未来围栏；launch.json 原件 1115B，SHA256 01c537c9cb43a35c5271c6a87b165b1d746c9dfa4639e5b74865400f50b2dca2，已经读回。future_original_launch_fenced=true；historical_execution_outcome=unknown、current_process_quiescence_verified=false、business_effects_reverted=false 同时保留。原 v2 请求键永不重放。围栏不能用来宣称恢复 v2 科学终态或原件。

本次是另一次明确授权的独立复制，不能冒充 v1/v2 历史恢复；其新成本另计。逻辑 request 为 hcsn-ctmc-uniform-r7r2-20261231-v3-durable，实际执行 UUID 只能由真正运行产生。

## 精确差量

相对 cc2f254059d63f50c1f23bb4eac5491ebf08c5b0 的 replication_v2：

- child.py 只把 request 中 v2 改为 v3。
- controller.py 只把本次独占输出目录后缀 _replica_v2 改为 _replica_v3。
- build_payload.py 只改 request 和上述两组件的 SHA256。
- 完整 payload 已在 ROG 实际构建，逐字符验证仅有上述 request、目录及 child 哈希替换。
- 九份原科学源合计 62174B，全部固定 fbbbf511ddacd43750ce9a0f9e725f3c6130258a，逐 SHA 恢复；q、Omega、精度、网格、六配置、两通道、原门及预算全部不变。

payload 为 110568B，SHA256 ee7734b66632cf58af0db607ef558d7fda6ad6fecb5adfc475637c181c9652f2。
组件和完整 unified diff 见 PREPARATION.json。

## 准入、资源与保存

根静审通过后才允许唯一科学执行。fresh HeptaRuntime Colab/Kaggle 正式计划优先；任何新的 UNKNOWN 只能沿原身份恢复。只有明确 pre-submit 不可用且 v3 云科学提交为 0 时，才采用已授权的正常 ROG 回退。不得因旧计划回执或新的库存 ready 推断本次已经获准。

ROG 预备持久目录为 /home/qian-qi/work/hcsn-audit-3c210f35677b/ctmc_uniform_r7r2_replica_v3，入口 cloud_payload.py，工作目录 run。源准备已验证 canonical 父路径、真实非 RAM 挂载、空新目录及至少 256MiB 可用空间；执行前仍应保留当时容量/身份检查。禁止只把原件保存在 /tmp。

原科学 180 秒、包装 240 秒含归档、真实单 CPU affinity、child 硬 AS 1GiB、动态父 AS B、PDEATHSIG 读回/竞态检查、父 SIGTERM 清理、创建 UNKNOWN 语义及所有失败路径保持原冻结包装。B+1GiB 仅指父包装与科学 child，不包含额外 HeptaRuntime/外部监督进程；实际值必须由回执给出。服务侧超时/内存是另外的监督，不能代替原内部限制。

保存完整 nodes/roots/children/tails、实际结果、source/资源/回收原件及 ZIP；尽快在第二持久位置或 Git 校验完整字节。不能以 compact 终值替代节点。任何 coarse 拒绝、预算失败或 partial prefix 均按真实结果保留，不改门补考。

OWNER.json 与 PREPARATION_TERMINAL.json 是源准备阶段的记录；它们的 scientific_started=false 不代表未来已启动请求的权威终态。运行后只依据实际同身份执行与输出回执。

## 已付准备成本

源准备 job 1a2cd04353e-13a23-516a 在 ROG Python3.14.4 实际完成并获 succeeded/exit0 权威终态。构建器主体 0.01658890099497512 秒，含恢复/哈希/AST/输出的源准备总计 0.08623022900428623 秒；单 CPU、256MiB，科学导入和科学求值均为 0。此成本不并入“0科学”而抹除，也不计作新的数值通过结果。
