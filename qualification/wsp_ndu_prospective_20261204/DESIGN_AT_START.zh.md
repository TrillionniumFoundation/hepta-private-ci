# v2 新 seed 前瞻挑战：只读可行性判断与拟冻结计划

状态：**设计，尚未冻结执行计划，尚未生成新 entropy/world，尚未启动模型调用**。本文件对应 root 的设计任务，不是一次已经完成的泛化实验。

## 判断

可行：在不改 v2、B49、joint 或 derived-original 的任何模型字节、不改原 domain、费用、deadline、action schema、decoder 和两种评价 law 的情况下，可以做 **2 个新生成的 public world（1 IID、1 OOD）**。原 generator 有 seed 参数路径，已构建 native reader 接受任意经 SHA 绑定、满足合同的 public JSON；reader 每个请求恰好要求两个 world，因此不需要修改或重新构建 reader。

它应称为“v2 冻结后的新随机 schedule 前瞻挑战”。它不是原 2026-11 formal 40-world confirmation 的重跑，也不能称为已证明此前所有历史都没见过的 hidden holdout。已有历史清点明确缺失 512 份原始 schedules。

## 已读源码与身份

原训练来源 commit：`36e9ddd099e09688593bccf2c32d1dfabc39ac99`，目录 `tools/hcsn/digital_joint_20261102`。本地回收路径为 `/workspace/scratch/119312d02645/neuron_audit/fit53_generator_recovery_20261204/original_training_source/`。

| 文件 | SHA-256 | 相关行为 |
| --- | --- | --- |
| joint_data.py | 53292842debef33b6c54992b7b0dba80262ba2ee836bfc6fba14ca5c9b5e6e68 | `cohort` 第 23–76 行；protocol 选择域、seed base 和 split 偏移；每个 world 的公开 schedule、latent chain、packet seed 与 failure 共用一个 RNG |
| joint_protocol.json | 1c6ffc51d8d9df8f57bb350dd9d80a264b889a14882da553c63e60c547a18606 | fit53 是原 fit；IID 使用 train_domain，OOD 使用 ood_domain；confirmation_seed_base 为 202611130000 |
| joint_task.py | 51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5 | 固定 deadline6、budget3、33-state 上游 law；public validation、因果 completion/history、费用与合法动作 |
| joint_law.py | 2e7f19a2534567e31370eea24dec096a309e4db4aa42770efbf544bed84bcf65 | 独立 SciPy finite CTMC；不是 Brownian 连续真值 |
| decoder_task.py | 24534f0460c4e02faa21e47fc31d2c8afbe97c9725e3e2f335b7976444404cfc | 原 `packet`/`save`/`sha` 定义；不需要构造 ContentAdapter 或拟合 confusion |

现有 native：

`/home/qian-qi/work/decentralized-audit-764c-ndu-retention-20261204-v1/native-v2/target/release/fit53-b49-native-reader`

binary SHA：`449a86b3614b6222f75219370a46efe484af1134a1ec22516a10ca333eb1e751`。

已只读该目录源文件；main SHA `830187e60374e955c7594cf096f4152030759de052ed5658e860c380e78ce60f`。main 第 45 行要求 `worlds.len()==2`，只验证 supplied public hash/大小，再调用原 core。`core/policy.rs:823–849` 的 qualification reader 在原生端自行生成节点、特征与 scores；不接收外部 scores/graph。`core/lib.rs:564–605` 验证 public schema、费用/延迟等界与所需 transition table。固定模型已拥有原域所有 `(dt,drive)` 的 12 张表：dt∈{.25,.5,.75,1.5}、drive∈{−1,0,1}。

## 候选与对照冻结

| 角色 | SHA-256 |
| --- | --- |
| v2 | ea8b040ff293ed1894f569ceb7f272c3771c2506782d19ece91e35f7027516fd |
| joint 起点 | 1ef287f2a0bbe286116d85167541371377b3e17a6e18846c4447d5e9d9d109f7 |
| B49 对照 | be7bdcc10f14e755ec68b3223bdd78fe5774c375ae2d1cc9f38f96075fc42fae |
| derived-original | d64fe724e54a73aed5ae4bb638e8b2f0ffd2168668016b038cfd57d5b72b8f0c |

不纳入新拟合、不修改 v2、不再解 LP、不做梯度或选超参数。若发现新反例，报告它，结束本次冻结挑战；不能在同一挑战内修好再记 PASS。

## 顺序与 seed 来源

1. 先完成一个新扩展协议 `PROSPECTIVE_PLAN.json`，固定所有模型/source/law hashes、两个 split、每 split count=1、fit=53、严格评价规则、成本上限、失败记录方式和 generation runner 的字节；发布或至少写入不可覆盖的本轮 evidence 目录后记录 SHA。原历史 protocol 原件完全保留。
2. 此后仅调用一次 OS entropy 取得 32 字节 nonce，原样记录 seed receipt、时间、plan SHA 和 v2 SHA。用计划中预先指定的映射形成新的 `confirmation_seed_base`，再由原 `cohort` 计算 `base + 53*1000000 + split_id*100000`。不试多个 seed、不按结果选 seed、不对失败重抽。
3. 原 protocol 的副本只覆盖 `confirmation_seed_base`；逐键断言其它字段完全相同。分别 `cohort(..., 'iid', 53, 1, ...)` 与 `cohort(..., 'ood', 53, 1, ...)`。每个 split 都从新 RNG 开始，public13 字段的离散分布和原 sampling 顺序保持相同。若复用完整 `cohort`，要保留新 packets/evaluator 以及所有 source imports 的字节身份；不得调用 prepare_fit、behavior 或 calibrate。
4. 只为防止旧 `iid_fit53_0000`/`ood_fit53_0000` 名称混淆，可以在公开输入中加入新 challenge 前缀到 id；这项纯 metadata 派生规则须在生成前固定，保存原新生成 public 和派生 public 的 SHA/差异，断言只有 id 变化。不是将旧 world 改名。模型特征不使用 id。
5. generation 完成后、任何模型请求前，冻结全部新 public bytes、包元数据、nonce/plan source 和完整 manifest。相同 bytes 供所有策略使用。

可替代的最低依赖实现是只抽取原 13 个 public fields 的第一轮 RNG choices，并明确标为“原 generator 的公开 schedule 边际分布”，不冒称完整 packet episode。若采用此路径，须在计划中先决定，不能执行后换口径。优先完整 source cohort，以减少生成语义差异。

### 未使用与历史重合的准确界限

已知历史 schedule13 union SHA：`69afe89f4e2106ef4418d7dfbb8ecadcdcdf412fb99e514947e753d4965b1ecc`，共 17,076 个唯一 schedule。还需将本轮旧两个 world、original train64/validation16 和已公开确认记录列入同一核验（这些应已在 union，保留显式检查）。比较必须忽略 id、packet 名称和随机 payload hash，只比较有语义的 13 fields。

若新两个 world 与已知历史或彼此重合，**记录碰撞并结束，不重抽另一个**。`LOST_512_EVIDENCE_AVAILABILITY.json` SHA 为 `e09800259aa3426a7a704ed543f1cecfc7642ed1b128c409b764c121f5bdfc6f`；历史完备排除仍无法成立。这是报告必需限制。

seed receipt 可以支持“新随机抽样在 v2 固定后进行、未用来选择本轮候选”的过程声明，不能仅凭日志证明独立硬件可信随机性或过去从未存在相同 schedule。若要量化碰撞，只能给出条件性概率界：在原独立均匀选择假设下，IID schedule13 空间为 36,691,771,392，OOD 为 417,942,208,512；这不能补回丢失的历史证据。

## 冻结执行与评价

1. 原 native binary、所有输入、source identity 先 readback hash；不触发编译。新隔离目录只存这次输出。每次都用同一 derived-original 当 `original_json`，分别以 B49、joint、v2 当 candidate，共 **3 次 native process 请求，每次同两个新 world**。不因第一个策略失败而丢弃其它策略或 world。
2. 保留全部原始 response/stderr/退出状态/完整父子 CPU 和 wall。native 自带的 additive-utility cohort verdict 只作为原结果保留，不当作下述 NDU 验收；即使 native 的质量 verdict 为 false，也继续读取完整 rows（若结构和身份合法）用于预先固定的 NDU 比较。
3. 先核对三 response 的 public/state/graph/law/baseline 字段完全对应、每一策略的 native scores/argmax 自洽；不借旧 442/350 长度或旧状态下标。沿用原 NDU 的反事实域：从每个 native state 的累计成本 0 开始，对所有合法 continuation 边的 Q32 费用作闭包，显式列出全部 `(state,cost)` 上下文；不是只评价固定 policy 或 root 实际轨迹。
4. 固定原 NDU：fee nearest/ties-even Q32，discount1、终端 payoff∈{−1,0,1}，utility=max(−1,payoff−累计fee)。对 stored normalized law 与原 exact-row-normalized CTMC + TRAIN-fitted decoder reference，使用有理数 simplex-vertex DP。参考 law 资产与语义完全沿用，不重新拟合 confusion、不改 policy encoder 内的 tables。
5. 主要检查：v2−joint、v2−B49、v2−derived-original，在各 world、各 law 的全部成本上下文及零成本状态；保留严格负、严格正、精确零、不确定计数，最坏差值、完整 witness、root 值。附带保存 joint−B49，以判断失败是继承或新增；不给单纯平均值覆盖局部失败。
6. PASS 只表示两次新 public draw 上所有预声明局部非退化检查完成且无负/不确定。任何负值=FAIL；预算/结构/精度/可达域不完整=INCOMPLETE。两 world 不能建立高置信总体泛化、scaling 或多用户能力。

### 需要新写的有限 evaluator

research agent 已确认：原各 `main` 硬 pin 旧 public/candidate/response SHA、442/350/5219 数量和 46/67/89/136/167 interventions，不能直接换文件跑，不能修改旧脚本覆盖历史。

可复用的数学内核：

- `/tmp/ndu-independent-environment-764c/evaluate_environment.py` 的 `Environment(ref, public)`、80 位有向概率边界及 legal/due/successor。
- `/workspace/scratch/764c601b28c4/analysis/ndu-policy-proof/independent_audit.py` 的 IEEE words→Fraction、质量归一化、simplex 极点、差值递推。
- `/tmp/ndu-independent-environment-764c/audit_environment.py` 的 100 位 full-forward 概率算法可作独立核对。

新 evaluator 应只去掉“旧输入已知数量/下标”的假设，改用实际 n/domain 和新 plan pins，沿用数学约束。它的源码与检测规则必须在取新 nonce 之前冻结、独立 review。若此小改无法在资源预算内可靠完成，保留“挑战未执行”的设计结果，不能用旧两个 world 冒充。

## 预算与停止规则

- 0 GPU、0 训练步骤、0 optimizer/LP、0 编译、1 CPU、1 native 进程同时运行、4 GiB 内存上限；线程环境在 import 之前设为 1，并记录 affinity/pools/版本。
- 总测得 parent+children CPU 上限 **55 秒**，硬停止不超过 56 秒，留出少量收据写入裕量，仍小于 root 的 60 CPU 秒预算；每项费用进入总账，重叠的监控账不重复相加。
- 计划分配：source/generation/身份检查≤4 CPU 秒；三次 native 合计≤15 CPU 秒；两-law DP 与结构核验≤30 CPU 秒；收据≤3 CPU 秒。超限就 INCOMPLETE，不延长、不减少失败 world、不修改算法/阈值重新跑。
- 所有阶段产物独立目录、不可覆盖；任何超限/失败保留已有字节和原因。这个上限是保险，不是要消耗完的时间。

## 最多能得出的结论

成功：在 v2 字节冻结后、同 declared finite domain、两个一次性新随机 public draws 上，实际 native 策略在两种指定 law 下满足预声明 NDU 保留条件。失败：得到当前 v2 在新的公开条件上可复查的真实 counterexample。

无论结果如何，不能改写既有两个 exposed world 的双-law资格，不能声称原历史 holdout 恢复、真实 agent 在线学习、未知 decoder population、生产采用或 foundation-model 泛化已经闭合。
