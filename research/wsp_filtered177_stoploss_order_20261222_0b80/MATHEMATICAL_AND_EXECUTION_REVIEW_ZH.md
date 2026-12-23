# 保存 PMF 的全父阈值止损顺序检查：审阅稿

当前为 source-only 草案，实际 PMF Fraction 解析、12 个夹具、hinge 运算均未执行。此前仅复制/散列既有元数据，并读首世界 JSON 的字段和类型；旧 PMF 生成事件没有重跑。唯一新事件须由 ROOT 审阅精确协议后冻结。

## 1. 独立数学审阅

已完整复读 ROOT 的 `FINITE_PARENT_THRESHOLDS_ZH.md`（6701 字节，SHA256 23456c7e126fb1df27a43a47e51d2147e4dee9eb15ad1887e40c507edd8c31e7）。有限父支点检验的三个区间证明正确；最小父支点同时给出均值损失不增。候选需要归一化且具有有限绝对一阶矩。本输入为有限精确 PMF，满足这一范围。最大父损失支点的检验是实质条件，不能因为父 hinge 为零就跳过。

每世界全部阈值非正，才可推出任意相同场景混合权重、任意 beta 的 CVaR 不增。单个固定混合最优 eta 的保证、逐世界 beta=.05 的历史计数，都不替代这个新检查。全 episode 随机混合合格控制器可保留性质，逐步切换没有自动保证。结果不扩及调用数、完成率、价格、独立 law 或未见世界。

理论允许对任意原子表示先合并重复支点。当前实际 producer 已按精确 loss 排序合并，且仅保留正质量，因此本版采用更窄的格式合同：重复支点、零质量或非归一化均拒绝，不静默清洗输入。不是把理论扩大到未验证格式。

## 2. 精确输入与来源

固定 `development177` 的 177 份原 `POLICY_EVALUATION.json` 共 6,922,514 字节，最大单件 137,600 字节。它们包含 15 个既有角色；本版只解析父 `E6_BASELINE` 与七个 `filtered_*` 的 `payoff`。每项 payoff/mass 是 canonical Fraction 字符串，loss=-payoff；这是完整路径费用的精确根 PMF，不是 pooled Q128 区间。

`FIXED_INPUTS.json` 80,234 字节，SHA256 8800babcd82436fd77fdb1161e2a6ebaa5c977451a59e29219b56f4c8a150328。它逐项固定五轴、177 文件字节和 SHA，并绑定原 manifest、全局动作 seal、原协议、RESULT 和完整 durable H 日志。原全局 seal 保证七个动作表在 PMF 求值之前已封存；本程序不会根据新结果更换教师或挑臂。

身份检查核原事件 succeeded/exit0/durable、stdout 232 字节完整 fsync 记录；原 manifest 再绑定 RESULT、CASE_INDEX、GLOBAL_FILTER_SEAL 和每世界 PMF。PMF 内部 case、law、seal、七臂动作引用也须一致。旧结果的成本浮点只作为来源元数据保留，不参与止损计算。实际 PMF JSON 不允许浮点。

## 3. 算法、计数和拒绝

每个世界只取父 loss 支点为阈值。按阈值从大到小扫候选已排序原子，维护精确尾概率 M 和尾一阶矩 S，计算 S-eta*M。父及每候选各扫一次，避免为每个阈值重扫所有原子。所有阈值差都保存精确字符串和正/零/负关系；遇正差马上保存首个 witness，但仍继续该固定臂剩余阈值。

最多 177×8×54=76,464 个被解析原子、177×7×54=66,906 个候选阈值比较。最多 4,000,000 次有界算术方法调用；计数不是 CPU 指令数。复用原 `exact_math.py` 的 canonical 词法、16,384 位有理数和 32,770 位预运算界。原子归一化用精确求和，禁止容差、浮点替代或重新归一化。独立 12 夹具在读取任何实际 PMF 正文前执行；其直接 Fraction 参考只使用小型合成数，另有明确 16,385 位拒绝夹具。

PASS 仅表示该臂该世界所有父阈值都完整检查且无正差；VIOLATION 必须有 exact 正差 witness；超位数为 UNKNOWN，全局预算/格式/身份失败保留已做计数、正差和未完成状态，退出失败，不换 key 重跑。部分世界紧凑证据在失败余量内保存。七臂固定完整报告；精确同分布比较逐个 canonical 原子，不依据四舍五入摘要。

## 4. 资源与终末

ROG 私有既有资产就地读；没有网络、子进程、模型、优化器、图遍历或新 PMF。草案计划 H 单 CPU、512 MiB、90 秒，Python 50/55 CPU 软/硬限、70 秒 alarm；实际分析预留为全事件 40 CPU/60 秒。六个运行源全部先读 SHA 核准再以固定字节载入，Python3.14.4、no-site、单 affinity、nice≥15。NPROC=0；这不是对任意 native 扩展的通用沙箱声明。

输入预付总帽 12 MiB（包括 bootstrap 源/协议、固定清单、1,144,232 字节来源元数据和实际 PMF），单文件 8 MiB。输出写前总帽 32 MiB，其中 1 MiB 专用于失败/终末；每世界 JSON 序列化 8 MiB、原始序列化累计 128 MiB，再 gzip 存盘。JSON 序列化大小是在生成后检查，受 512 MiB 地址空间和固定计数共同约束，不称逐字符分配硬帽。所有输出 create-only、fsync；目录根自身与父目录都 fsync。terminal 自长计入全输出字节。

`RESULT.analysis_finished` 不能单独充当完成结论：还需要原始 stdout 的 post-fsync resource_pass、flush 后 CPU/wall 检查以及 H durable exit0。正常 interpreter teardown 最终仍由原 H 终态约束。全局有 UNKNOWN 时可以完成检验程序，但不能发出全阈值 PASS；失败路径不保证完整输出，缺失本身保留。

正式云路线当前未新分配。本草案固定原 ROG 资产路径；最终执行前的路线审阅必须说明已有正式云输入/输出合同能否承载本次 12/32 MiB 封套，不能借用原 fee UNKNOWN 会话。当前 source-prep 不调用 provider，不宣称云空闲。
