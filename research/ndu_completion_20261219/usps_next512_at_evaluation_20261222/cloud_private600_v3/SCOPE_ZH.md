# USPS 512：原 private600 router 接合后继 v3

本包只修复科学阶段标识与原路由提交键的接合。完整 v2 索引 eb570377fca0ab54859e6e8c37223e58b5a09289 原字保留，未把其静态接口遗漏称为一次已经发生的云失败。当前包仍是 SOURCE_ONLY，所有 plan、分配、云资格、64 组和最终 fold 实际槽均为空。

## 一个原 Owner

保留科学 series 和 66 个既定 stage_key；每个 owning_task 精确等于相应 stage_key。provider_request_id 与 submit_key 是原 hepta-compute 对该 task 的 hc- 前缀和 SHA256 前 40 hex 派生值。AUTH 提前记录的是预期值，不是已观测的路由回执。Root 必须使用原 plan 返回的完整 record，核 provider/account/身份摘要、三个 key、完整 intent、source、manifest、全部私有文件和最终 28 artifact，再授权唯一原 execute。

原 execute 自己生成 private context 并管理 allocate、bind、submit_local、run；新辅助源不建立第二 owner，也不提供直接 submit/run。context 投影只验证原数据结构和无末尾 LF 的 canonical bytes。原 inspect、collect、账户隔离、effect journal、未知状态处理与回收全部保持。collect 有原资源回收动作，不能当作单纯读取；由 Root 单独授权。

## AUTH 到 plan 无循环

先从原账户接口已验证观察得到身份摘要，冻结当前 source 和 scientific stage，再填写 approved AUTH；AUTH 不含未来 intent digest、job ID、allocation 或假造 record。Root 将 AUTH 的完整 bytes/SHA 放入 private manifest，原 plan 随后产生真实 intent digest。比较真实 record 通过后才执行。plan 只显式请求 26 普通 artifact，原 router 自动加两份保留 attestation。固定 DATA_INPUTS.zip 的 13 原成员与 1,880,780 字节不重包、不替换，已发表原件 1910699f2e7bc16b74f6cd2344e0a10bdd3de243 继续使用。

## 科学与费用范围

32 科学模块、全部原输入、40 新云资格（8 byte、16 numeric、16 science）、64×8 顺序上下文及完整 saved-only fold 保持。模型、梯度、exp/log、时间、CPU、address-space、单文件、8 MiB 输入、应用 IO、97,714,176 字节逻辑输出等原帽均不变。新增源文本和身份 JSON 消耗原额度，不能作为零物理成本宣称。每组完整压缩前缀必须真的装入原私有输入帽，不能假设压缩比或丢弃历史。START 未 COMPLETE 仍拒绝自动恢复为完成上下文。

新的云库身份、真实 40 资格与数值行为尚未验证；ROG 成功不可转作云身份。实际 Owner 仍是 RLIMIT/affinity 的原 private600 模型，不改写为总 cgroup RSS/CPU 隔离证明。原客户端多个阶段的时限与科学 child 600 秒分列；外层 H 提案不能保证其必然完成，任何未知都保留原 key。

## 验收与未执行边界

receiver 要完整原 inspect-key JSON、其同 key/单次 claim/终态、全部 30 原文件、原 manifest 哈希、两份真实 attestation、全部输入/源/epoch 首末一致、完整 journal 和 40 资格。新的 child 与 accepted receipt 另存 scientific stage、owning task、provider_request_id/submit_key；不得把 stage ID 当提交键或把其他任务结果套入。

本次仅执行已授权非凭据源码读取、纯 JS 文本/JSON/哈希及精确差分核对、immutable blob 保存和全文回读。未运行候选 Python、模型、H、云 submit/allocate、宿主写入或 ref。当前安装九文件实读清单与原 Owner 调用位置见 INSTALLED_ROUTER_READS.json 和 ROUTER_INTERFACE_REVIEW_ZH.md；未把九文件审阅冒充 23 文件安装闭包的新资格。
