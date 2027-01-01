# 不重平滑概率桥：固定 32 调用资格协议 V2
状态：SOURCE_ONLY；本包未导入、未构造 fixture、未调用候选或参考，亦未运行 Python AST。
本文件定义一次完整资格，不授权执行；ROOT 独立审查后，由 Runtime 绑定实际解释器、源与输出根并唯一启动。

## 1. 与原 28 案的关系
父包 a565c7b0623963396d64b96606c27a094a8d1a66 的 36 个原件按字节保存在 parent_source。
其 24 个行案例、4 个多模态点案例、四个 bridge runtime、六个 M9 runtime、P256 三件和两份参考均不改。
本 V2 增加独立 batch_fixtures 中的 4 案；不是在任何旧 28 案实际结果上补跑。原 28 案尚无本资格的执行结果。
原参考注释中的“all28”保留历史原文；本入口要求全部 32 案的 135 件原件封存后才加载参考，条件更强。
ROOT 对父源码的接受是 a659b76f6f24830522555d33db97e4556a5a495d；不把该源码接受当实际资格通过。

## 2. 固定调用与可判别结果
调用顺序为 24 次 quantize_words、4 次最新多模态 evaluate_at、4 次 quantize_rows。
预期 11 次完整返回、21 次指定拒绝；每个调用均只有一次，无重试、无失败后更换输入。
行组 8 正 16 拒，点组 2 正 2 拒，批组 1 正 3 拒。
R14/R15/R32 是真实抛出的预声明回调异常，不是观测到的墙钟超时。
共享资格钟的 QualificationDeadline、原 core 的预算异常及外部 IO 错误都不能冒充上述预声明异常。

新增批案例为：
- P29_full_batch64：同一调用 64 行，每行完整 256 维，全为原 F64 字 3ff0000000000000。
- R30_second_row_domain：首行完整成功，第二行首字为 NaN；原返回不存在，但首行保留在 work。
- R31_batch_budget：两行完整 ones，统一 operation_limit=4398；第二行第二次 decode 的尝试失败。
- R32_batch_final_callback：两行均完成，在 batch_final 回调抛错；保留两行，无成功返回表。
每个批次只创建 core 内一个 Meter；资格逐行工作分解必须与全局累计完全相等。
所有已完成行共 76 行，其中批次 68 行；这个数不是 76 个独立观测或自然数据样本。

## 3. 输入、返回和异常原件
每案先写 INPUT.json 与 ENTERED.json，再调用一次 public API。
INPUT 保留名义类型、字段顺序、tuple/list 差别、F64 字和精确 Fraction；故意非法输入也不经过 Problem.record。
RETURNED.json 保留原返回或原异常 type/message/traceback、异常附属 work/partial、原 P256 前后计数和输入引用。
WORK.json 单独保存完整调用者工作记录，避免把大批量返回与完整保留状态合入一个文件。
读取器用名义字段与独立 wire 解码，不通过调用 core 重新求值来检查原件。
R13 在 Meter 构造前拒绝非空 work：原 prior=1 保留，计量可用性单列未知；不能伪造一个零费用 Meter。
真实 IO/checker 失败即使跟在预期拒绝后，也保存完整局部 Failure.record 至 state 和允许的 OBSERVATION_FAILURE 原件。
首个异常及原 traceback 继续抛出，后续保留/清理错误记 secondary；secondary 记录失败有独立标志。

## 4. 候选封存边界
候选阶段仅加载固定输入工厂和实际候选；不导入 q_checks、q_rows、q_solver、q_numeric 或独立参考。
135 件封存原件为 32×4 案件文件及 7 件顶层身份/工厂/模块/原始计数记录。
每项先按真实字节读回并记录 SHA256，然后写不可覆盖的 CANDIDATE_SEAL.json。
seal 声明 32/11/21 和 row24/point4/batch4；数量、顺序、输入字节、实际模块来源和引用必须一致。
完成 seal 后才导入语义读取器；读取器只解码、比较已保存记录，不再次调用候选。
所有参考结束后，再核 seal 本身和每个封存成员未变；参考期间 P256 原始计数必须完全不变。

## 5. 独立参考与比较
恰好 8 次 exact-row rebuild，以及 2 次独立 Decimal110 多模态点参考。
行参考使用 struct 对给定 F64 字的精确解码、as_integer_ratio、Fraction 与标准排序；不导入候选 merge 或 Meter。
候选原始字、精确源和、完整 counts/probabilities、增量数、误差界均须与独立结果吻合。
对批次 68 个已完成行，只有先核其源字与 P01 完全相同并核原输入索引，才复用该一次参考结果；没有额外 68 次参考。
R15 未完成行的 counts_partial 与既有 P07 独立结果相连；不将该部分值称为成功输出。
两点参考使用原 280 步二分、Decimal110、FloatOperation trap、独立成对方差和方向导数。
固定 1e-40 仅为参考比较容差，不是向外舍入证明；正式区间含义仍来自原 P256 的数学合同。
4 个节点值、8 个节点梯度坐标全部比较；P26 的零质量分支、两个叶和实际 1/32 费用均保留。
P25 同点精确梯度 (1,(1-floor)/floor) 须被包围；两点均实际使用大于 4096 且不超过 8192 的梯度域。
不运行优化循环、有限差分、旧 quantizer、directional_moments、训练或任何模型。

## 6. 工作和时钟
桥每行 5418、64 行批 346754 的原算法组上限不变，1099 位上限不变；R31 只作明确更小的固定预算。
四点每次原 80000000 单位上限、同一绝对 deadline 不变；异种工作单位不强行相加成 CPU 成本。
外层记录全部 public 进入、完整返回、拒绝、各实际分组计数、库计数和参考计数。
资格持有一份 240 秒科学钟，正常或失败后仅进入最多 30 秒证据清理，总上界 270 秒；最终外层树帽 300 秒。
结束记录、stdout flush、disarm 后均检查持久到期状态和实际 cleanup_deadline，不以单次信号是否送达作唯一判断。
批次 Meter checkpoint 复用同一资格钟；不会每行或每案重置总钟。
未来 Runtime 必须 1 CPU affinity、AS≤512 MiB、FSIZE≤8 MiB；具体解释器版本和环境原件另绑定。
本包不启动 child，末端必须 ECHILD。270/300 外层监督仍是 Runtime 的运输职责，不能从入口源码声称已实施。

## 7. 容量与完整收取
正常科学输出 207 件；允许文件名全集 250 件，实际总帽 256 件。
单文件 8 MiB、全目录 64 MiB；包含部分已写文件、SECONDARY、FAILURE 和 manifest 本身。
正常文件列表由 q_contract.normal_names 唯一定义；每个失败诊断名也显式列入，不能只按扩展名收取。
source/map/freeze 是输入原件，不计入科学输出目录；运行输出根须与源码根互不包含。
只有完整正常名单、所有关系通过、最终进程 exit0、外层实际读回完整原字节共同成立，才可称资格通过。
QUALIFICATION 或 manifest 中的 passed_before_final_exit 不是外层终态的替代品。
若容量或保留本身失败，保留已经写成的原件和首错；不能承诺在失去存储能力时仍保存所有未来诊断。

## 8. 限定
输出相对于“给定 F64 字精确归一化的分布”，没有添加 uniform smoothing。
producer_error、ideal_head_error、自然校准误差、真实 host 费用仍为 None；source_word 身份不认证实际生产器。
点案例是明确合成的合法预测矩阵，不连接真实 head 运行、不取得缺失模态预测、不证明物理配对 law。
模型/模态/context/label 的真实轴与实际调用集合费用仍由原任务和后续接线负责。
所有 execution_permission 保持 DENY_ALL。SOURCE_ONLY 不能转写成原 28 案、原 32 案或自然任务实际成功。
