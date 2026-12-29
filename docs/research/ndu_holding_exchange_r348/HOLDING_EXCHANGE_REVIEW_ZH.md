# Holding exchange V2：完整保存数据独立审阅

## 1. 结论

本次独立审计完成了全部 4628 条交换原记录、240 个精确 gain 项、120 个既有资格记录及 20 页固定版本运输原件的核对。共 61,741 项检查全部通过，主错误与清理错误均为空。没有发现这批保存值、两种顺序的合法性、资源/owner 配额、图规模或严格收益门之间的不一致。

这是历史保存数据与冻结源码的审阅。审计器没有导入候选，没有运行原图遍历、线性参考入口、非线性求根、控制求解器、模型、native 或训练，也没有派发 H。原资格实验只有历史的一次运行；本次唯一新执行是有界 stdlib 数据核验，耗时 1.4157317469944246 秒。

接受的范围是：固定成功执行商图中，按 V2 明确新增的 holding 目标，对同一确定轨迹的合法相邻 WAIT→A，可以换成 A→WAIT，并获得超过原生成控制损失门的精确解析下界。这不证明实际模型策略已经没有等待，不证明完整 setup-inclusive NDU 胜出，也不证明自然质量、物理时延或生产执行资格。

两条必须保持的表述边界：

1. 无逆序结论中的“可达路径”应按本实验的确定生成轨迹解释。若另行允许随机策略，只以小概率到达的交换不能不乘到达概率/风险传递因素，就使用这里未加权的整条前缀下界排除 epsilon 近最优。
2. 原 RUN_RECEIPT 直接保存了 8 件源码的 before/after 字典。RUN_FREEZE 共 10 件；freeze 自身由原 runner 在前后作 hash 断言，runner 自身只在最终回执保存 identity。本次 10 件内容全部与冻结字节相同，但不将其描述为原回执含有 10 对独立 before/after 字典。

## 2. 来源与完整性

固定仓库为 TrillionniumFoundation/hepta-private-ci，Git ref 为 28cb55193e2fb9373c293635dd464d9910f3790b。源码前缀：

experiments/multimodal_output_portfolio/holding_exchange_20261229/

该目录的 29 件 Git 文件全部复制到本审计 authority/source，逐件重新计算 Git blob identity，并与固定树接合。4 件新读回原始结果和 4 件完整运输回执复制到 authority/saved。共 37 件、3,027,049 字节，均作同文件描述符读取与前后九字段 metadata/hash 核对。原路径不修改；全部输入在审计后再次核对相同。

| 原件 | 字节 | SHA256 |
| --- | ---: | --- |
| EXCHANGES_1000000.jsonl | 56,522 | f46f9247c808e66e555ae20bb788bfe06666e365e87f1d2c2662ecfb86cad3d4 |
| EXCHANGES_1300000.jsonl | 210,148 | f82627f8845b4ba6daea03b0f816f4a98c10f4b4ee777b2999b0fe6ca131b3dd |
| EXCHANGES_1610000.jsonl | 683,220 | d0ea583d5d80f5a9f4c833077b18f7c122f01ec45fcb75e92a0b3511205acc7c |
| GAIN_TABLE.json | 219,396 | 66e593262b3c59d7d8ad753742cfe68249adf120510e3b7c1bf872efaef2ef85 |
| actual/results/QUALIFICATION.json | 173,675 | d2090a6e0484af682b679c8755e0a386875b7fd25bbbeb05a6f9b891ee8a5bfe |
| actual/RUN_RECEIPT.json | 4,388 | f8508961d480f003874f53414ed167588030fdb2c88bd537178989049b1a046c |
| SOURCE_FREEZE.json | 2,628 | 1900c12bb6b4a0bac626fd3af6afafae91e7563814e1a08ca31d01873219f54b |
| RUN_FREEZE.json | 1,949 | 182ef536e1fd514627dc46d0d5533d2a5a843d53463ddabf0d01a6554b82e60d |
| frozen_contract.py | 7,224 | e54b7f4e8a6ec0642e66e32b5399935c532369eaa83581d8a14b6c65fb20b838 |

四个新恢复的原结果合计 1,169,286 字节；运输页数依次为 1、4、11、4，合计 20 页。每页均核 base64 解码后的完整字节、chunk SHA、连续 offset/next_offset、文件路径、whole size、同一 version 和准确 EOF；拼接后的字节与完整原文件逐字相等。四份 .transport.json 的原 base64 和所有字段原字保留。

远端原件位于：

/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/holding_exchange_actual_rog_v2/results/

本次没有再次远端读取，也不新增 H 状态观察。历史 job ID 1a2c27a1215-49c7-17ac5 来自已发布 RESULT_SUMMARY；历史 launch/exit/resource 事实以本包完整 RUN_RECEIPT 和 RESOURCE_LIMITS 为准。没有把此前作者的 review 回执当作本次检查结果。

## 3. 源码和历史范围

完整语义阅读当前六个 Python 文件：

- exchange_core.py：负域交换下界与严格 epsilon 判定；
- holding_profile.py：精确 dyadic profile、七个阶段权重与 holding 费用；
- frozen_contract.py：原三服务、四轴、owner、期限与动作合同；
- graph_checks.py：历史图遍历和逐交换输出的定义；
- qualify_holding.py：固定 120 项菜单、线性保存值及拒绝分支；
- RUN_QUALIFICATION.py：唯一历史子进程、资源设定和结果收口。

THEORY_ZH.md、PRE_RUN_PROTOCOL.md、README_ZH.md、两个 freeze、metadata、结果摘要和来源索引也已全文阅读或逐字段核对。包括历史版本在内的 9 个 Python 文件仅做 AST；未导入任何一个。

V1 七件历史原件完整保留，其 freeze SHA256 为 64c9e01ed8976fda3dacf05077e359dd669ad7701ef8ec0fb3093d5e494ec6dc。V1 的 144 项计划不是结果；此次实际是 V2 的 120 项。PUBLICATION_MANIFEST 的 28 件身份全部与固定 Git 字节匹配，第 29 件是 manifest 自身。

## 4. 非线性解析交换式

令 H(u)=(1+Delta*rho)u+Delta*lambda*logcosh(u)，g=H^{-1}，其中 Delta>0、rho>lambda>=0。继续值 V<=0，dispatch、动作和 holding 费用均非负；金额在 H 右端进入一次。当前冻结 Delta=1，所以费用金额与声明单位时间费用没有额外数值差，但通用公式不能漏掉 Delta。

设 A=1+Delta*rho，a_minus=1+Delta*(rho-lambda)。对非正输入，g 的导数满足：

1/A <= g' <= 1/a_minus。

令动作增量费用 c，动作前后 holding 为 h 和 h'，D=h-h'。两条合法路径为：

E = g(g(V-d-h')-d-c-h)；

L = g(g(V-d-c-h)-d-h)。

当 D>=Delta*rho*c 时，内层输入差不小于 (D-Delta*rho*c)/A，因此：

E-L >= (D-Delta*rho*c)/A^2。

再穿过 k 个具有相同费用、相同核的确定公共前缀，获得：

root_gain >= (D-Delta*rho*c)/A^(k+2)。

原实现对负的输入差采用 a_minus 而非 A 传递下界，符号与负域导数界一致。当前所有资格 gain 都在严格正余量分支，未使用负下界来声称延后更优。

这些公式要求双方成功、没有等待后才出现的新信息、同一后继/continuation、相同结束时刻以及相同资源/RNG/缓存/未确认输出商状态。图中的整数元信息可以核清合法性与余额，不能单凭声明布尔字段证明现实系统满足所有商状态前提。

## 5. 七阶段权重、费用域与实际 binary64

审计从原 frozen_contract 的 AST 常量读取 metadata，并逐字对应现有 metadata 文件。PROFILE 中的 rho、lambda、beta、epsilon 按真实 binary64 转成精确 Fraction；没有把 0.02 当作十进制有理数 1/50。

实际 rho−1/50 = 3/7205759403792793600，且每个正增量费为 50 的倍数，所以对应 ceil 比十进制简化值多 1 tick。固定 margin=256 后：

| 动作 | 增量 ticks | holding 权重 ticks | 完整声明次数 |
| --- | ---: | ---: | ---: |
| text.initialize | 112,257,600 | 2,245,409 | 1 |
| text.advance | 2,738,400 | 55,025 | 15 |
| text.readout | 100 | 259 | 16 |
| image.initialize | 29,246,400 | 585,185 | 1 |
| image.readout | 7,150,400 | 143,265 | 1 |
| speech.initialize | 72,936,000 | 1,458,977 | 1 |
| speech.readout | 29,672,000 | 593,697 | 1 |

七种权重均重新核了 ceil 最小性、严格余量、次数和保存的 Fraction。完整声明为 36 个阶段、292,340,000 增量 ticks，初始 holding 为 5,856,052 ticks；最大声明单步费用为 119,113,652 ticks，即 0.0119113652 CU，严格小于原实际 binary64 reward_bound=0.02。

完整声明阶段需要 2,532,864 MAC、20 次 root neural call、171 events、19,536 output bytes。MAC 超过全部三个预算；不能把声明阶段总表当作一条准入的实际轨迹。holding 仍为当前预算下无法完成的声明阶段收费，这是 V2 明确采用的时序目标选择。

严格余量门使用 S=10^10、H=36 与真实 epsilon。精确验证了：

S*epsilon*(1+rho)^36 < 505/2 < 256。

该门属于生成阶段，不自动成为含额外 setup 前缀的完整值损失门。

## 6. 全部 4628 行与图计数

本次没有调用原 legal_actions 或 graph_checks。采用独立的阶段次数闭式：

text 在进度 t 时，初始化次数为 1{t>0}，advance 为 max(0,(t−1)//2)，readout 为 t//2；image 和 speech 的初始化/readout 次数分别由进度达到 1 和 2 决定。

在 33×3×3=297 个声明进度中，以四轴非负余额筛选可行向量。由于所有阶段资源非负，任意保持各服务内部顺序的前缀消耗不超过终点；P+C<=37，而 owner 的保留门为 P+C<=43，所以这些可行向量可在任意 slot>=P 到达。于是状态/边数可由整数闭式直接得出：

states = sum_p(37−sum(p))；

edges = sum_p((36−sum(p))*(1+可行下一服务动作数))。

结果完整匹配保存记录：

| MAC 预算 | 可行进度向量 | 状态 | 边 | 保存交换行 | 逐行核对 |
| --- | ---: | ---: | ---: | ---: | --- |
| 1,000,000 | 7 | 248 | 521 | 272 | 全部通过 |
| 1,300,000 | 41 | 971 | 2,000 | 1,026 | 全部通过 |
| 1,610,000 | 105 | 2,187 | 5,584 | 3,330 | 全部通过 |
| 合计 | — | — | — | 4,628 | 无缺行、无重复 |

每行检查了字段的确切 int/list/string 类型、排序、唯一 key、slot 与 progress、服务推进、共同结束 slot、四轴差额、owner 的服务 −2/WAIT −1/两步 −3、两种顺序各自的 cleanup 保留门、holding 的阶段下降、费用域和完整前缀 gain。

两种顺序结束时的 owner 配额都为 79−slot−sum(progress)−3，四轴余额相同；服务先行和 WAIT 先行均实际满足各自的元信息准入门。这里的“实际”指保存整数合同的两种顺序，未执行任何新的真实模型调用。

三个预算最大可达单步费分别为 79,792,052、119,113,652、119,113,652 ticks，全部与保存的图报告一致。

## 7. 全部 240 个严格 gain

所有交换行引用的 gain key 的并集恰好等于 GAIN_TABLE 的 240 项，没有未引用项、缺项或重复覆盖遗漏。

每项重新用实际 dyadic 参数核：

(w_action−Delta*rho*c_ticks) /
    (S*(1+Delta*rho)^(slot+2))。

全部保存分子、正分母及最简性经过检查，完整精确值保存在本次 AUDIT_RESULT 的 gain_records，不只保留显示小数。所有 240 项都严格超过原 epsilon：

epsilon = 3022314549036573 / 302231454903657293676544。

三个图最小下界的原显示值依次约为 1.2598734964051391e−8、1.2598734964050589e−8、1.2598734964050589e−8 CU。结论依据精确 Fraction 比较，显示值不参与接纳。

## 8. 96 个线性保存值与其他 24 个记录

原固定菜单恰好是 Delta∈{1/2,1}、rho∈{1/2,1}、ticks∈{1,100,10001}、margin∈{1,256}、V∈{−2,−1}、dispatch∈{0,1/8} 的 96 项，公共前缀按原序号奇偶取 0/3。没有重跑 linear_paths 或 inverse。

对每个原 early_value、late_value，核了两条线性方程残差及独立闭式差：

A^(k+2)E = V−d−h_after−A(d+c+h_before)；

A^(k+2)L = V−d−c−h_before−A(d+h_before)。

96 对残差全为精确零，E−L、保存 gain、完整 bound 字段和闭式结果完全相同且严格为正。这里检验的是 lambda=0 的线性成员；一般非线性 lambda 的结论由上文解析证明承担。

其他 24 条包括 7 个阶段权重、1 个目标 profile、3 个完整图、11 个预期拒绝记录和 2 个弱余量记录。所有名称、顺序、passed 状态和字段均与固定菜单相同。11 个拒绝只核原回执及源代码对应的 guard，没有再次调用。

两个弱余量记录保留：

- 零余量时两顺序值精确相等，不能排除含 WAIT 的精确最优；
- 旧 3-tick holding 对 100-tick readout 的线性反例有正但小于 epsilon 的增益，延后的策略仍可 epsilon 近最优。保存记录明确它不是实际非线性 completion 的新结果。

## 9. 历史资源与来源边界

完整 RUN_RECEIPT 记载 launch_count=1、exit_code=0、timed_out=false、error=null、scientific_result=true。历史科学时间为 0.18019383900536923 秒，supervisor 时间为 0.2681984650043887 秒。原 stdout 为 47 字节，stderr 为 0；两个完整日志和 hash 相符。

子进程实际资源读回为 affinity=[0]、RLIMIT_AS=[134217728,134217728]、child_deadline_seconds=10。RUN_FREEZE 的外层计划为 CPU100、256 MiB、20 秒。本次未重新读取 H/cgroup，因此外层计划值不扩写成新的现场资源观测。

8 件候选/证明输入的 before 与 after 字典完整一致，并与冻结内容和本次固定 Git 原件相同。freeze 自身的前后断言与 runner 最终 identity 也按源码/回执接合。正如开头所述，不能把 8 项字典换写成 10 项字典。

原正常结果 error=null，完整 120 条和全部交换/gain 均已落盘。本审阅没有验证任意输出写入失败下的持久化保证；qualify_holding 最后写 GAIN_TABLE/QUALIFICATION 的 I/O 本身仍可能失败，正常完成记录不能证明任意双故障首因都被持久化。

## 10. 与既有负结果的关系

该阶段证明“加怎样的 holding 时序偏好可以压过 epsilon 控制误差”，没有证明新增费用会使规划者整体胜出。现有自然输入审计中，holding 实际三预算在完整 planning 费下均输给最佳基线；那些原件和数值保留于前一份完整自然输入审计 cc4e60f9ae57a308dd09d26866332fab2aaae127。本次没有重新求这些策略或改写其结果。

也不能由交换增益推导文本、图像或声音质量改善。合同的三服务输入互相独立、条件失败律未识别、终端质量是声明的 completion 损失。视频、四模态同输入、真实随机反馈、连续联合控制和外部效用标定均不在本次结果中。

## 11. 本次审计原件

AUDIT_SAVED.py：38,888 字节，SHA256 7dd07f49469d8a59a8774c54ce253316ad75c275ab5e3b8cd8ae21cd8c176d22。

AUDIT_RESULT.json：6,116,746 字节，SHA256 5e694e488f2147d1f26d6f5954c4a2037c7e93ce7e3a927be4773bfc9ed14e79。完整保存 61,741 项检查、96 对线性值复核、240 个精确 gain、4628 个逐行结构复核、20 个运输页身份、37 个输入前后身份及全部错误字段。1,420 个原 rational 标签逐一核了十进制整数/正分母/最简性。

本次独立 auditor 只执行一次；一次更早的组合工具调用 aborted before dispatch，随后确认当时 AUDIT_RESULT 不存在，才执行最终脚本。该未派发记录、源 AST、snapshot 和实际 exec 原回执均保留。所有现存原件保持原字。

完整包同时保留本报告、方法、审计源、输入快照和所有原件。压缩仅用于运输，解包逐成员字节/hash 回读核对，不把摘要替代原记录。

