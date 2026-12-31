# Q4 保存候选包围与改进记录：CE-L01 独立后继 v1r1

本版只修复原 43ac97 冻结源的写前来源隔离时序。旧版保持 SOURCE_ONLY/HOLD，未执行；完整旧源码 ZIP 与精确差分另保留。新 runtime 在任何输出目录创建或文件写入之前，只读核验 binding 的完整 schema、两个 canonical 父目录、source/output 双向隔离、root review 与 binding 原字 pin、全部 source 原字以及本机资源身份。未通过这些门时不创建 out，也不写任何 out 失败文件；只沿同一个 Clock 关闭并保留外部 stderr。准入后的正常/失败原件保全规则与原资源帽不变。

`ce_exact.py`、`ce_bounds.py`、`ce_extract.py` 和 `RUN_CANDIDATE_RECORD.py` 四件完整原字不变；13 点、12 候选、6 段及全部证书完全不变。`ce_origin.py` 只提取写前可调用的路径门并明确 canonical 字符串；`ce_local_origin.py` 只换独立 operation key。`CE_L01_REPAIR_ZH.md` 给出触发路径、控制流证明及尚未执行的验证计划。

本包是一个新的、尚未执行的纯保存算术消费者。它读取两次已经完整准入的父实际：Q4 完整图 own 值／正反向导数，以及独立 Q128 两坐标三阶区间 jet。它不调用父程序，不重建图，不求根，不产生新的前向值，不应用参数更新。

唯一入口为 `RUN_CANDIDATE_RECORD.py`。固定注册为 baseline 加 12 个单坐标候选，三个方向各有步长 1/64 和 1/128 的正负点，以及六个完整对称段。所有候选均启用 VALUE、SEGMENT_D1、TAYLOR_J2_J3 和 CENTERED_FD。CENTERED_FD 用于收紧基点方向导数，另外三个证书直接包围候选增益。任何必需原件缺失、来源不符或证书交集为空都使整个进程拒绝，不能删掉该候选后继续选优。

输出 `CANDIDATE_ENCLOSURES.json` 保留全部 13 点、6 条中心差分关系和 12 个候选；每个候选另有完整单件 JSON。`SELECTION_RECORD.json` 记录 `theta_before` 与 `theta_after`，但 `parameter_update_applied=false`、`new_forward_executed=false`。若至少一项增益下界严格大于零，选取下界最大的候选，同值按原注册顺序；否则保留基点并输出 HOLD。成功运行只表示完整保存算术记录有效，不能把 `passed=true` 当作必有改进。

## 已固定的父身份

| 依赖 | 精确 SHA-256 |
| --- | --- |
| 共同输入，14,846 B | `5c141e42e468e8ddc73dde52c5b51bdeb3cdd79db1d8edcf52cfb3ad09df0901` |
| Q4 v1r1 数学及载体 MF | `b6ba37f08d554553628e75f5891822a171c7938b3ca1d504176773fd7af5676e` |
| Q4 完整 actual admission，3,434 B | `13a8d22e8ee85fb559efb65abe4b73b09e313af35d9c1f868c16956d2d63fdd3` |
| Q128 数学 MF | `72cf520e49bdc6e67238fb0134ab892c9ed3d4070c4dce544ab8a013cb31851a` |
| Q128 local owner | `01376d5b916d430ee3a279d2e3403454514c9264af818353a27eb1ce580a7885` |
| Q128 完整 actual admission，21,410 B | `c28462575cbb234c9342f1bb1985c551e1697e9529a77d2993b3b576b949a1f7` |

这些已通过的父结果是本包的明确依赖，不是本包自己完成的第二次数值资格检验。当前消费者只重新核所消费原件的完整字节、当前稳定身份、manifest／receipt／process／独立 reader／root admission 连接，以及新的区间算术。未读回整个父目录的其他文件不会被声称重新准入。

## 固定目标

目标是原 Q4 own 策略在两个请求、固定外部权重 `(1/2,1/2)` 下的同一 NDU 值。保持 `h=1/4`、`beta=1/2`、`gamma=4/5`、`P=1/2000`、Stop／Flow／Reset 所有原费用，保持同一个 history policy 与整个参数化生成律。Stop 的费用也是 P，不能改作免费 Stop。候选之间只改变已注册的共享 theta。

该目标可能因风险降低、费用路径或折扣变化而改善。因此本包不会把 NDU 增益自动解释成裸质量增益。它不计算最优策略梯度，不改变请求权重，不证明真实 hard codec 或 foundation model 已经训练。下一次真正前向的参数入口和 utility-clock 独立 profile 边界见 `NEXT_FORWARD_CONTRACT_ZH.md`；不能把本次 gamma=4/5 的旧值改标签为 gamma=1 的新值。

## 阅读入口

- `PROOF_ZH.md`：三个增益包围、中心差分截断、交集、有限候选选择的完整证明。
- `IMPLEMENTATION_CONTRACT_ZH.md`：82 份原件的来源链、完整注册和输出语义。
- `RESOURCE_CONTRACT_ZH.md` 与 `PROFILE.json`：一次有限本地进程的绝对时间／CPU／地址空间／文件／输入输出帽。
- `NEGATIVE_TEST_PLAN.json`：未执行的明确否定测试计划，不写 PASS。
- `PAPER_V2.original.md`：先前完整纸面 v2 原文，Git blob `f19e070d4eab6dc73d032e050f8d9b193407e46f`，本包不覆盖该历史文本。

所有新实际字段为 null，作者审批为 false。外部 root 须先完成源码审阅，填写唯一来源绑定和 root review，再执行新的 create-only 输出目录。执行后仍须独立核完整外部 stdout／stderr／退出码、source before/after、结果与原件索引；self PID 和 boot/starttime 只属于被 stdout receipt 绑定的进程自报信息。
