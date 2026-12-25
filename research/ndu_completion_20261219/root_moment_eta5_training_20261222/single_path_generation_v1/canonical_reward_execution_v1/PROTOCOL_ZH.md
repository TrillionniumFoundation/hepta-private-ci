# 六份真实单路径 law 的保存值奖励折叠：最小执行合同

本包只增加两次独立、有限的保存值计算请求。第一次运行冻结的 12 项算术资格；第二次在同一源码树中消费该真实资格，读取六份已验收 canonical law 及原始训练目标。作者没有执行任一请求、导入候选或运行模型。Root 独占发布、物化与 H 调度。

## 1. 固定来源与没有转移的结论

新入口父件是实际 saved-law v2 的 `run_saved_law.py`，blob `95b64da29dfe387fca6602700b066cf0073200bd`，来源 commit `cf6059c14b3329f1429afac8b0a3f68d412ef814`。新入口的 `checked`、`put` 与父件逐字相同；8 hunks、+106/−80 的精确差分保存在 ENTRY_FROM_SAVED_V2.patch。没有新 Owner、Reader、数值运行库或一般加载框架。

六份 law 来自 Root 已全文接受并独立重建质量的 H `1a2ae97c497-d253-28eae`，正常 ref `1ac022ecdca68406eda78507c3304ae528070405`。每组 320 个正质量叶、141 个节点、460 条正边；总 1920 次已支付网络调用、24,178,560 linear MAC。此轮只消费保存输出，不再次生成叶。

三策略固定为 initial_baseline、mean600、full_root600；两个 context 固定为原训练行 0 / ID 1059 与行 1 / ID 205。它们是此前已观察训练输入，不是留出集。原完整批量树的严格比较仍为 8/30，canonical 对保存 selected-path 的 30/30 不改写这一负结果。旧 3234 行的门、约 2e−13 像素余量及约 45 linear-MAC 余量都不移用于本次六组折叠。

## 2. 真 target、label 与图像的闭合

原 train.npz 是 211074 B，SHA256 `912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5`。原 cohort_data.npz 是 101091 B，SHA256 `1acfc1baaf0c969c411521ea559f0c4526ea7c4b30f273c40efb4dbaec986c47`。两份原字节均由 Root 从固定原路径版本锁定读出，并发布于 ref `5377be93c43e6286c769e603854ed9fc462349c6` 的 canonical_reward_v1/input_transport。作者完整获取 base64、恢复原字节并核 SHA；没有运行 NPZ decoder，没有预填 label 或 target 值。

实际 fold 使用原 `rescore_arrays.decode/data_gate`。它完整读取两个 archive 的八个成员，核 ZIP CRC、NPY 版本、严格 header 类型、shape、显式小端 dtype、有限值及 C/F 布局；全部 P1078/C512 的四字段按真实 ID 逐字接合，并要求 C 是原 P 的 512 行前缀。完整 archive SHA 绑定原 header 字节；decoder 保存的是 header 的语义投影，不另宣称产生了 raw-header SHA。

只有这一完整数据门通过后，才从训练行 0/1 取原 target:<f4>[64]、label:<i8>、id:<i8>，并按原 tensor_data 的精确 F32→F64 转换得到打分目标。每行公开 x:<f4>[128] 同样转 F64，其 pin 必须等于 canonical law 的原 public pin。每个 score binding 同时包含 law、canonical freeze、训练 archive、public、target、label 的 SHA，以及 index/identity。叶图像只能来自对应已保存正质量叶的 64 个 binary64 words。

实际 target、label 与反解 header 的具体值在未来 RESULT 中保存；本源码没有用合成值替换它们。资格阶段的 synthetic fixtures 不认证任何真实目标。

## 3. 奖励与成本的精确范围

冻结核心逐叶计算原数学定义：pixel 为 target 加权平方差，权重为 1+3t；quality 为 token 正确指示乘以 1−pixel；reward 为 quality−fee×linear_MAC。fee 是原 binary64 字面量 5e−6 的精确有理值 5902958103587057 / 2^70，不偷偷替换为精确 1/200000。

所有图像/target words 作为精确二进有理数展开。因此这是“原定义作用于保存数值”的结果，不是旧 Torch 中间舍入或 torch.exp 的逐位复刻。每个正叶只新增一次原 interval_math 的认证 exp(−5 reward)，使用原 160-bit 外包；无 host exp/log、无新的 CE log。零质量叶不得虚构已计算图像。

linear_MAC 的 input-common 部分为 6080；分支追加量按 STOP/T/TI/I/IT 分别为 0、3488、8416、5216、8416。其最大已观察路径 linear_MAC 为 14496；常数费用与分支费用都进入每叶 reward 和预算。原 17 项操作统计按真实 Q52 物理概率求期望，不用指数倾斜概率计资源。网络 softmax/sigmoid/tanh 等原操作不是零成本。

完整物理价格仍未知：root ticket 来源/选择、Q52 sampler 定价、非线性与标量操作定价、输出 decoder 和交付开销保持 null。本次已知 linear-MAC 预算通过不等于完整资源预算通过。输入共同费用只允许在确实相同的逐输入条件效用中平移；跨输入根聚合的风险重加权不能擅自抵消。

## 4. 两个严格分开的请求

| 阶段 | 新计算 | 原件消费 | 输出 |
|---|---|---|---|
| qualification | 固定 12 例，7 返回、5 指定拒绝；6 次认证 reward exp | 同一 23 payload + freeze/MF；没有真实 law 或目标输入 | RESULT、MANIFEST |
| fold | 固定六组共 1920 正叶；两次同 context 比较 | 原 train/cohort、六 LAW、原 canonical RESULT/MF、新资格 RESULT/MF，共 12 件 | 完整 REWARD_RESULT、摘要 RESULT、MANIFEST |

fold 必须消费 Root 实际验收的新 12 例 H/RESULT/MF；它核 exact case names、所有成功与失败 Work、同一 23 源首末 pin、同一 freeze/MF/plan 和完整 Epoch。新资格既不在 fold 中重跑，也不能用旧 16/18/8 例代替。未来 qualification H/结果全部留空，只有 Root 实测后填写 AUTH。

canonical 准入完整重读原 RESULT/MF，核原 45 源首末、15 输入、六组状态、public/model 绑定、原总费用及 Root 完整原件审阅。此合同不把本作者尚未读取的大 law 原文声称为已读；实际 fold 负责按固定原件 pin 完整消费。

## 5. 同一 μ 的比较

比较仅覆盖两个明确 ID。对 mean600 与 full_root600，各用同一 baseline、同一 target/label/input 绑定，计算均匀与 ε=1/512 的两个 simplex 顶点。moment、−quality、pixel、归一化 linear_MAC 与 raw linear_MAC 的增量均保留；moment ratio 使用两端同一 μ。只给认证 ratio 与零 log 的 CE 下/上界，不把 inf(J1−J0) 换成 inf J1−inf J0。

两个输入的比较结果无论正、负或 unresolved 都保存。正常完成的含义是固定计算与审计门完成，不要求科学结果有利，也不宣称 P1078/C512 完整约束或物理 decoder 已闭合。

## 6. 费用、数值 epoch 与失败

每个阶段独立采用 H300 / work240 / final280 秒、2GiB、CPU200。原 current18 preflight、全部 loaded files/modules/maps 首末核与原 Reader 分片/2GiB 总运行库读取账不改。所有 helper、NumPy/Torch 与 NPZ 准备在 numeric before-snapshot 前加载；数值后快照完成后才 JSON 序列化与完整输出读回。后续序列化 lazy imports 不冒称属于此前数值 epoch。

源共 23 payload / 297177 B；含 freeze/MF 的 25 个 native 文件共 304907 B。完整源与 AUTH 两遍读取：资格正常 52 次、至多 740938 B；fold 正常 76 次、至多 36169658 B（含未来资格 RESULT 6MiB / MF64KiB 上界）。原 named IO 192 次 / 192MiB 帽不变。运行库、输出读回与内存 NPZ 解码独立分账。

六 fold 的核心预留为 23,470,080 整数表达式单位，两比较为 57,344，总 23,527,424；每个 block 在操作前预扣，不宣称这些单位是 CPU 指令数。1920 次认证 exp 的全部 ratio/divide/multiply/add/Taylor/squaring 计数在 finally 差分保留。准备另记真实目标复制 3072 B、行哈希 3616 B、128 个 hex 导出，以及完整 archive/NPY/ID 检查的固定来源上界。详细公式在 BUDGET.json。

资格最多 RESULT6MiB+MF64KiB；fold 最多 REWARD_RESULT16MiB+RESULT6MiB+MF64KiB。总写/完整回读 32MiB，正常写保留64KiB紧急尾部。late failure 另写 FINALIZATION_FAILED；不能因报告失败而把先前 passed:true 当完整成功。源、输入、Epoch、部分 case/leaf 工作、首错和未运行余项保留；没有自动重试、换目标、续跑或隐去不利结果。

## 7. 部署与执行顺序

Root 完整审阅并正常发布本包后，按 MATERIALIZATION_MAP create-only 物化 25 文件。AUTH 模板的 source_review_complete、source_publication 和结果槽现在均不可直接用于执行。Root 为 qualification 填实际授权，使用 REQUEST_qualification 的完整 -I -S -B -X 参数单次派发。完整核收资格 RESULT/MF/终态后，再填独立 fold AUTH 的三项实际资格对象与两项 prior-result review，单次派发 REQUEST_fold。

任何失败都保留原请求和原件。实际源码、byte preparation 或结果均不能通过本 source-only 交付提前宣称已运行。本包不会重新训练、选候选、抽样或修改此前 evidence。
