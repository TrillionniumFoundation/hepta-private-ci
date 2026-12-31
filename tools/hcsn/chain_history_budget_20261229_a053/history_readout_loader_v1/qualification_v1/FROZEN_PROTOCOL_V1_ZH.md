# 只读历史字段消费：一次有限资格合同 V1

## 目的与边界

本候选只把已资格化的独立二分类字段 loader 接入一个明确的历史记录消费命令。正式消费器位于 candidate/tools/hcsn/chain_history_budget_20261229_a053/history_readout_loader_v1/consume_saved_history.py。它读取固定原件，重建原 28 维终端特征，产生新的只读报告。输出类别为 −1/+1，不是 Stem 的 family×action、Owner 操作、模型采用或在线状态更新。

原 loader 为 11,371 字节、SHA256 ee52d3dd55e832c33a64249d609e0f2a1596efbcf435a9468551bf96d9bb48c1；BINDING 为 1,958 字节、ce5ba4ceb72839a8f5d4a23d56f3ed9c45bb6e076b3a0a81fbe723c91fda3216，均原样复制。本次不修改旧 model.py、runtime_id、Stem、Owner、缓存、租约、撤销、CAS 或 replay 逻辑。固定字段仍为 e6e645cb60a8d5e6ba899f285800bd3d55cff0a5d60624157c95de4df7ee04b7 对应的 2×28 F32 HCSN 字段，不兼容另一路 2×48 字段，也不把形状相同视为语义相同。

固定语义为旧 24 维 HCSN 坐标后依次接 unknown_bayes、clock_gate、majority、last；majority 是观测符号之和，未按长度归一。这里只消费已存列，不调用它们的观察器，不生成在线历史。数值内核使用原 loader 的两次 F64 点积后相减、零平局归 −1。分数是二分类 margin，不声明为真实后验，不声明总体风险保证。原 130 修复、16 损失的观测不因此次接口验证而消失。

## 固定输入与历史来源

| 输入 | 字节数 | SHA256 |
| --- | ---: | --- |
| TASK_EDIT_RESULTS.zip | 1369222 | 7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9 |
| V32_FIELDS.npz | 1942 | 715d0f2205d4563596202eb7e10667c95bdd277aba9616e67c0e40e00ea138e0 |
| V34_SELECTION.json | 1270 | 4c7b68549d470686cdc6c4c0a9210dd1bace41ddf3206f11a06a8870b3539126 |
| V36_ROWS.json | 2417078 | 9e4c908d02ff4025b078e23309c83935140e870419cf1771de09e52298e4f0b1 |
| V36_ROWS.published.json.gz | 377260 | 983a5fa91e179ef9244f9c80f70d697d27d84216f4558c4b4ee20d7c57a66561 |

前四件来自已成功保存的完整 loader 原始资格包，Library v0 为 libfile_fde3_f-63f310707fe88191b96f03ef36ccaa6e_8da960a3c0b48191a74898256d846263，完整 ZIP 2284080 字节、614a9a81e86579e517542203968e46bde0c72404f7374868a47cf00247876c65。正式 gzip 是 GitHub 固定研究发布 d02b54040e63b9d44792df55f984039093bf2772 中原 artifact，Git blob 7325bb8c14d3395419f1bf3e9edc743ed20c884d；解压后必须逐字等于正式 plain 原件。此发布快照不是最新 main，最新 main 的审阅由另一主线完成。

仅解码 results/HELDOUT_EPISODES.jsonl.gz，原压缩成员 955493 字节、7ffee9fb8b6c34433463f349540976c58af7e8ed6c09539ea59fcdfd41ea0cf4。不解码 TRAIN/CAL。历史 1536 行、768 对、六固定场景、原 seed、pair、mirror、row_id 及顺序全部校验。重建后的 1536×28 F64 小端特征字节必须为 10744d9064dc51590bc06e8a1f371dd3a5f6b077bd9379789fea2750e9c5eeff。

临时执行器重连导致旧 /tmp 目录实际不存在；本包从完整函数存储和已保存 Library 原件恢复，记录恢复过程。恢复不是模型或 loader 重跑。源码未执行检查点先保存为 Library v0 libfile_fde3_f-dcbb62e237c48191862edb0add88aa17_8da960a3c0b48191a74898256d846263。旧检查点明确包含未完成 verifier 和两阶段旧草稿，不将其冒称本合同或已获执行资格。

## 固定三个阶段

1. controls：只运行 guard_controls_v1.py。按已验证源码缓冲区导入消费器定义，不导入 loader。两项正控分别读取并解码正式 plain/gzip 参考。五项负控各自只翻转 task archive、field archive、selection、plain reference、gzip reference 的首字节，保留原长度；每项必须在身份检查处拒绝，且 decode_reference、stored_features、load_fixed_module 的计数均为 0。第六项负控先放置固定 sentinel 输出，必须在任何输入读取前拒绝，完整 sentinel 字节保持。总计八项软件控制、六次预期拒绝、零数值读出。测试替身只用于阻断并记录边界，不改候选文件或 loader；这是软件控制证据，不是机器执行证明。
2. consume：必须在原 controls 正常完成后执行原 CLI，使用正式 gzip 参考，唯一一次调用原 loader 的 field.readout，批量处理原 1536 行。输出新建于 actual-v1/consume/consumption.json，绝不覆盖已有文件。消费器先对每一原输入做长度及完整 SHA 检查，随后才解码；loader 也保留原 NPZ 解码前身份门。成功路径不插入假字段、补零、模拟观察器或替代数值内核。
3. verify：必须在原 controls 与 consume 全部正常完成后执行 verify_consumer_v1.py。只用标准库，不导入候选、不导入 numpy、不调用 loader、不计算新的矩阵读出。独立重建 28 维特征字节，逐行核对三方元数据、原 F64 score 的所有位、预测、原精确 margin 误差证书以及完整输出原始字节。核对八软件控制的具体 fixture、读取次数、拒绝消息、输出闭集、全部输入前后守卫和子进程终态。

成功路径实际数值调用固定为一批；controls 与 verifier 均为零。原 loader 曾完成的两次资格读出不是此次新的调用。plain 的格式解码与身份在正控实际检查；正式完整 CLI 数值消费只使用 gzip。不得把两种格式均做了解码说成执行了两次完整消费。

## 接受条件

所有原字段、原特征、原参考、source、binding、selection 和计划必须保持完整身份；参考 plain/gzip 必须对应同一原文。1536 分数必须与旧 V36 的 F64 字节逐位相同，1536 预测全部相同；不使用容差放宽位一致门。独立核验还检查原 Fraction 精确 margin 对应的已记录误差和边界，不重新求解或重新评估风险。

旧资格的 field_identity、feature_identity、runtime_binding 必须完全保持。loader 的磁盘源码读取只是进程内来源绑定，不是机器执行测量；每次 readout 约 11 KB 的源码重读成本仍包含在消费中。不承诺跨 BLAS、硬件或环境位一致。

三个阶段各自有 create-only 实际目录、完整 argv/cwd/env、stdout/stderr、STARTED、输入后守卫和 TERMINAL。八控制报告与正式消费原件必须保留，独立验算必须通过，所有 direct child 已 reaped、owned process group 空、无 timeout/signals/cleanup errors，才接受这一个接口子项。谓词数量不是实验数、节点数或吞吐量。

## 资源、输出与停止规则

三个阶段分别通过同一 run_phase_v1.py 的显式 controls/consume/verify 参数启动，每阶段最多一个直接子进程。固定解释器完整 SHA 为 ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796；原运行环境 Python 3.12.16、numpy 2.3.5、x86_64 小端。每阶段工作等待 60 秒、CPU soft/hard 40/45 秒、RLIMIT_AS 1 GiB、单 CPU affinity、BLAS/OMP 等线程 1、nice 15、单文件上限 16 MiB、FD 256、core 0。启动前输出卷至少空闲 32 MiB。

60 秒是 child wait 上限，不是整个准备、输入散列和清理的严格端到端上限；清理每次另有最多约 6 秒。RLIMIT_AS 不是 cgroup 聚合内存限制。不声称长期吞吐、并发服务、掉电持久性或新未见样本表现。本机短任务无需 GPU；无远端 Cargo、训练或新计算作业。

任意身份不符、位不符、意外控制接受、输入变化、超时、非零退出或清理异常均保留实际失败并停止后续阶段。不得换目录、换参数、换字段、放松门或自动重试。未知执行只恢复原 session/path。已有输出拒绝仅用于固定控制的 sentinel；不得用覆盖、删除或重建真实 actual 目录来取得再次执行机会。任何失败后的新提案都须保留原失败并另审。

当前正式包冻结前仅做文本与 AST 检查，候选导入、软件控制、readout 和 verifier 执行数均为零；完整输入与脚本先保存 Library，再由主审阅者批准唯一三阶段执行。新源码尚未经过实际 just fmt；旧 V35/V36 formatter 证据不覆盖新代码。仓库发布与格式化另行按原仓库规则完成，不用此次历史数值消费替代。

## 可以与不能闭合的事项

若全部门通过，只闭合固定原 2×28 字段在一个只读历史 CLI 的输入身份、数值输出互操作及入口拒绝子项。它保留已知历史数据上原预测，既不增加科学样本，也不关闭普通在线质量门、实时观察器、分布式训练、Owner adoption、Stem 动作语义、共识或模型可用性问题。它不选择新字段，不宣布已有研究候选已部署。
