# 当前原路由入口与 cloud v3 接合

当前安装来源是 /home/qian-qi/.local/bin/hepta-compute → v22-colab-release-recovery-7372/bootstrap_fixed.py compute → hepta_compute_adoption.Router / hepta_compute_base.Router。已完整读取九个普通源码/清单，完整 SHA 与首末 version 相同；九份原字节均已保存 immutable blob。此处没有运行 CLI、分配云资源、提交科学任务或修改 refs。bootstrap 的 23 成员门保持原样，本审未把所需九个文件扩大成重新资格全部 23 文件。

## 精确原入口

plan 必须同时指定 provider=colab、account、accelerator=cpu、timeout=600、完整 source/private-input-manifest、colab-resource-profile=private-ml-cpu600-as16g-art96m-v1 和 colab-private-inputs-cpu600-v1。仅向 plan 传 24 STREAM 名与 STORAGE_JOURNAL/STORAGE_MANIFEST 共 26 项；两个保留 attestation 由原 router 自动加入，最终 intent 的 28 名与原科学 ARTIFACTS 相同。当前 parser 无独立 provision 子命令、无 --state-dir。batch-plan 未传 private600 参数，不能替代本接口。

原 Router.execute 在同 request/account 锁和原 effect journal 下检查完整 intent、entry、manifest 和账户身份，按原 protocol 的 router_contract(record) create-only 写 context，再依次 allocate、bind、submit_local、run。task_id 为原 request_id；provider_request_id 与 provision_key 均为 hc- 加 sha256(task_id UTF8) 的前 40 个十六进制字符。实际 run submit 和 inspect-key 都使用该 provider_request_id。未知已启动 effect 不被当作未启动重放；原观察与回收逻辑仍是唯一 owner。execute 不是只分配或只生成 context 的命令。

context 路径严格来自原 Store.job_dir：/home/qian-qi/.local/state/hepta-compute/jobs/sha256(task_id)/colab-private-context.json。其中 task_id、intent_sha256、account_identity_sha256 直接由实际 record 产生；私有 manifest、文件 pins、总字节、archive、process profile 和 protocol SHA 都由原 intent 继承。原 canonical context 没有末尾 LF。新辅助投影只比较，不能写一份替代 context。

## v2 的具体接口遗漏与最小 v3

v2 科学阶段标识被同时用作 run submit key；原 router execute 实际使用派生 hc key。因此直接执行原 router 后，v2 receive 的 key 相等门必拒绝。v2 从未被此报告记为实际云失败或通过；原源码完整保留。

v3 保留全部科学 stage_key，固定 owning_task=stage_key，将 provider_request_id / submit_key 分列并严格相等于原派生规则。AUTH 只是预期身份与批准，不能冒充已观测 record。Root 在 plan 返回后必须给 original_commands 真实原 record；它核原账户、request/provision/provider key、完整 intent digest、entry、manifest、全部私有 file pins/总量、28 个 artifact 及原冻结路径，才返回原 router execute/inspect/collect argv。新代码不提供直接 allocate/submit/run 的替代命令。终态 inspect-key、实际 child、attestation 和 receiver 重复核相同身份。

依赖无循环：先使用已有原账户身份观察确定 account_identity；固定 scientific stage 与 source freeze；产生 approved AUTH，其内容不含未来 intent digest、record、job ID 或 allocation；manifest 包含 AUTH 真 bytes/SHA；原 plan 读这些 bytes 后产生完整 intent digest 和真实 record；匹配全部值后唯一 execute 写 context 并运行。任何 account 变化/旧 key 未决都阻止 execute，不能重新伪造 record 或换 key 掩盖。

科学 core 32 件、40 项资格、全部模型/数值/时间/内存/文件/IO 上限、完整前缀与输出封装保持原值。只增加路由身份字段、原入口 argv 的纯构造/校验、原 context 无 LF 的字节投影以及相应嵌入/pins。没有执行候选 Python、资格或任何科学计算。新云 epoch 仍须由唯一原 Owner 的实际 40 项核定，ROG 的数字库不能代替。

## 时间与接口边界

原 execute 内部分配150 s、绑定150 s、local submit90 s、private600 run1020 s 是原源码各自上限；串行总等待还含其他观察，不是科学 child 的600 s。本后继不改变这些原 Owner 值，也不声称旧 proposed Root support H900 s 可保证完整 execute 结束；若外层到时，状态必须按同原 key 保留未知并观察，不产生第二科学提交。实际 Root 请求由 Root 单独批准。

inspect/collect 必须使用同原 request_id；collect 会完整拉取和校验 artifacts，并沿原 owner 回收逻辑处理已拥有 runtime。receiver 另消费真实原 inspect-key JSON 及 30 份完整原文件，不能把 router 的截断/安全摘要当完整 inspect-key 回执。账户凭据、cookie、token 文件从未读取。
