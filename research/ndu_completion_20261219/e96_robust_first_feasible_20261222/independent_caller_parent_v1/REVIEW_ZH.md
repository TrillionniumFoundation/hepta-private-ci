# 鲁棒 first-feasible 后继：caller / parent 与 v2 依赖绑定独立源审

## 结论与范围

在下列固定源码、原父模块及最新依赖元数据的限定审阅中，未发现 caller / parent 新增的确定阻断。原五门、cheap→CE 求值顺序、完整 512 行与 96 维 Armijo、两组 bias 的恢复、九门首次接受及父端独立四门重折叠的接线一致。此结论是 SOURCE ONLY，不是新资格、可派发冻结、模型端点、实际鲁棒可行性或全局 NDU 改进的证明。

caller_review_v1 与 parent_review_v1 的 Python 原件保持；integration_metadata_v2 仅将它们显式绑定到 origin_review_v2。已知 origin v1 成员索引 F1 不因本报告而消失，最终装配须消费 v2 的生效来源映射。origin v2 的修复语义由 repository_audit_v3 独审，本报告只核其最新 manifest / 映射接口与两份绑定；没有替代该范围。

本轮完整首末读取 68 个不同文件，共 454,198 B；每件全文、长度、SHA256 和版本均相同。21 件 caller / parent 候选共 120,076 B；另核五件 integration 元数据及必要原模块。READ_IDENTITIES.json 列出全部路径与 pin。未读取活动科学输出，未重解 HISTORY_INPUTS 大表或旧十槽实际大证据，未运行候选、import、AST、资格、模型、AD、LP、exp/log、H 或 Git。来源真实性在实际运行时仍须由已冻结 History / OriginAudit 和外层 H 闭合。

## 精确补丁

| 来源 | 文件 | hunks | 新增 / 删除 | 结论 |
| --- | --- | ---: | ---: | --- |
| caller | robust_backtrack_prototype | 7 | 45 / 14 | 从原 e96_backtrack_prototype 精确重构 |
| caller | endpoint_pass | 1 | 1 / 1 | 仅更换 StagedAcceptance 导入 |
| caller | run_once | 1 | 1 / 1 | 仅向 execute 传入实际 before 环境 |
| parent | robust_saved_registry | 1 | 6 / 4 | 外部 origin 与全 hit 账务分列 |
| parent | robust_backtrack_saved | 7 | 45 / 23 | 新准入 / 四门 / 收尾接线 |
| parent | robust_saved_outputs | 1 | 4 / 4 | 只接受新 work schema |
| parent | collect_once | 1 | 1 / 1 | 只更换保存值复核路由 |

合计 19 hunks，103 行新增、48 行删除，全部逐行反构后等于冻结目标全文。integration 的两份单行 JSON patch 另有 2 hunks、2 增 / 2 删，精确重构；所列 caller 三个及 parent 八个 Python pin 全与本次完整读取一致。原输入与父模块表保持，旧 manifest 仍描述原版本，没有被更名为 v2。

## 调用层与真实计算

1. execute 仍先载入原 512 输入 / 教师 / IDs、三 STEP600 模型和 24 个已形成的原 96 字槽；全部 21 角色及两组原 bias 与保存来源比较。新源码不产生方向、word、梯度、LP 或 USPS 选择。
2. History 对象先由 __new__ 持有，再初始化和准入，初始 IO 失败可保存 Reads 账。三份完整外部 origin 准入后才创建 Search；没有旧十槽模型重放或 baseline 失败回退。外部原始 forward 是历史费用，不算本轮新 forward。
3. endpoint_pass 的唯一差异是导入已审 robust_staged_root 子类。原 run_trial、十个 witness、逐行 baseline→candidate 次序、原三均值 cheap 门及随后 fresh-pair CE 求值图不改。新增子类在 super.add 后取相同 exact cheap 值，在 super._ce_row 后取同一 moment，并以原次序记录；不新增 exp/log。
4. 原 cheap 失败时 CE 两门及 moment 保持 None；新增鲁棒 root 也为 not_evaluated。原 cheap 真但根区间未定时，新状态为 robust_unresolved，不成为严格接受。鲁棒 Armijo 没有被伪造；原 Armijo 仍只用原均匀目标的实际 96 维 p / 4。
5. 只有 run_trial 完整、两 bias 已恢复、证据关闭之后，才另写 ROBUST_DECISION 并交 Search。原 DECISION / SUMMARY 的五门含义没有追改；新的四门只作为新协议合取。故旧“原五门接受但鲁棒 pixel 失败”的记录在新协议是 retained_rejected，同时保留旧 decision。

## 固定顺序与终止

Search 与 robust_saved_control 各自按原 k-major / seed 升序遍历 24 个位置。十份已闭合历史记录须与同一候选和完整旧决策 / 新诊断绑定，且本协议要求其九门状态均明确 rejected；不能将旧未运行槽伪装成历史拒绝。

新物理尝试只可能来自其余最多 14 个槽。qualified 为假时保持原 word_reference_rejected 或 bounds_unresolved；九门接受后该 seed 的余槽标 not_run_after_first_accept。没有接受而出现区间未定时结论保留未定；零方向、未计算和技术失败均不是通过。父端重建每个 reservation、event、slot、reused 顺序、selected_k、实际 attempt 与 completed 数，并要求十份历史恰各消费一次。

本实际历史的每个 seed 已运行前缀结束于其原首次五门接受点，故全部新槽均在该 seed 的历史前缀之后；一次新接受不会遮蔽本应消费的历史槽。若来源违反这一固定形状，完整十份消费门会拒绝，而不是宣称满足通用任意历史算法。

## 父端独立复核

原 e96_saved_rows、saved_hard_mac_arrays、e96_saved_roles、e96_saved_reference 继续使用原字节。父端按完整 ID 顺序核全部 512 对、16 个数组卷、全部节点计数 / 320 叶 MAC、26 个 baseline 物理数组、实际 CE payload 与对应 CE_TRACE，并重建所有负项。physical TRACE 内的 CE 空字段不会冒充已求值；CE_TRACE 仅在原 cheap 全真时消费。

两角色 checker 独立核 64 + 32 原 / 新 F64 字、候选 NPZ、21 角色身份与逐 copy 次序；全 hit 每个 trial 为 1045 次角色赋值和 2090 次参数 copy。参考 checker 用原 32768 位 Book 重新读取完整 p，要求 p > 0 且保存阈值精确等于 p / 4。旧原子事务、整数 q+ 梯度、全局 / holdout 成功等未证明能力仍不作声明。

robust_saved_rows 仅在原 row action 成功后收集同一 cheap / moment；finish_trial 先按 child 次序做 512×3 signed 差，再取同一正下端 160-bit moments，调用原 saved_error_math.robust。它比较完整四门证书、ROBUST_DECISION、全局算术 before / after，而非相信 child 的四个布尔。相同污染权重始终用于 baseline 与 candidate；不以两个单独最大 moment 或平均条件 CE 替换 root 比值。

原五门由原 rows / reference 独立核，新增四门另折叠，控制层再作九门合取。collect_once 仍要求 child 实际 exit0、源 / runtime / input 首末一致、ECHILD、输出完整与原截止 / 容量；新增 schema 路由只接受 hepta.e96.robust-first-feasible.work.v1，不兼容放行旧 schema。

## 外部 origin 接口与费用

closed_baseline_saved 独立执行 History、相同 22 依赖来源比较及三 origin 审核；历史 key / 全 RNG 状态原样保留，当前状态另绑定。只有明确许可的三个 RNG 字段可跨运行不同，当前每次复用前后状态仍完整检查。旧 34 件 / seed 位于固定只读历史根，新输出不得与其名字重叠。具体非干扰证明及 origin F1 修订留给该包的独审和资格，不由这些相等布尔单独推出。

closed_saved_io 用父端实读 prefix / suffix、全部原 pin、每个新 hit 的 16 卷重建 child read 事件、28 个 selected NPY / 卷、真实返回字节与 extent+1 预约 / 释放。原 read 900 次 / 8 GiB、NPZ 336、NPY 9408、解压 3 GiB 帽不增；当前协议正常最大序列为 894 次 whole read、272 NPZ、7616 selected NPY。失败仍由实际 Reads 账表示，不以预约上界冒充返回费用。integration v2 没有新增事件调用；最终装配仍须固定实际 v2 源映射。

父端自身的 History / origin 读取、37-member 当前数组复核、两成员 bias archive 与新增有理算术是新工作，各自有账；它们不计为 physical forward，也不冒称免费。原父数组帽 384 NPZ / 14208 NPY / 3 GiB、4 GiB 读量保持。原流 parser / 保存算术的过程 CPU 不等于新增 Work 的登记标量计数。

| 固定最大范围（T=14） | 上界 |
| --- | ---: |
| 新 endpoint 行 / witness 评估 | 7168 / 140 |
| 新完整物理评估 | 7308 |
| 新 forward MAC | 4,635,190,784 |
| 新 Dense / q+ 节点 | 2,753,660 / 1,011,164 |
| 角色赋值 / 参数 copy | 14,630 / 29,260 |
| child 新 Fraction / 整数操作 / 整数检查 | 57,638 / 114,688 / 172,144 |
| parent 额外保存 Fraction 解析 | 43,008 次 attempt 与 return 上界 |

这张表是静态成功上界，不是实际消费，也不包括已有 forward / CE 的过程时间、来源 IO、parent 原复核或外层工作。保留旧 2400s child / 3000s outer、2 GiB、CPU200、4 GiB 输出帽；源码不能保证在帽内完成。

## 失败、库存与未覆盖项

child 在异常时锁首错和 Search.failure，保留当前 reservation / Work / model cleanup；HISTORY_RESULT 在 SEARCH_RESULT 前保存，来源结果写失败也不能留下“完整全拒绝”。History 构造未完成的读取账单独保留。模型 / observer / gradient 恢复及输出失败继续影响最终 passed。

parent 将新来源准入、控制序列与全部 trial 核查放在同一 try/finally；Array 在初始化前由 __new__ 持有，已有 base / stream 按原 close_preserving 清理。PARENT_BASELINE_RESULT、PARENT_ROBUST_RESULT、角色与参考记录保存部分计数 / 原首错；cleanup 不替换已存在的 primary。Array close 自身记录其实际部分读取。父端反折物理账只核已发生的 child 工作，不能把它另算一次模型运行。

对 T 个新 trial、C 个实际 CE trial，inner 库存为 12+42T+16C，流数为 1+17T+16C，总行数为 1+524T+512C；最大为 824 件 / 463 流 / 14505 行。父附件 11 件，原 collector 最后完整库存、实际字节和截止门仍在。末端失败即便早先 JSON 存 passed=true，也须按真实非零 H 保留，不能只读布尔升级结果。

最终 contract / 新 freeze / 模块来源与 origin v2 机械装配、新增有限资格及真实 H 均不在本次已完成范围；旧 115 / 10 / 15 等资格只支持对应原字节，不能覆盖新增九门或跨运行 origin 接线。本报告没有运行或补造任何案例。结论仅为所审调用与保存值闭包未见新的确定源码阻断，原 origin 独审与最终实际完整性要求仍必须闭合。
