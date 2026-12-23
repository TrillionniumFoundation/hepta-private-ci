# Stateful 单次联合更新：独立保存原件读者

本读者只读一次完整保全的训练侧原件，不导入 ML 或生产模型，不重跑神经头、策略、ODE、VJP、优化器或旧资格。它是新 schema，不继承旧 b86/a16/fixed-eval 的 PASS。所有规则在首次实际读取前冻结。

## 来源与完整性

八字段请求包含 schema、reader_source_manifest_sha256、archive、configuration、build、execution_source_manifest、native_collection、output。五个原文件分别外部固定完整路径/字节数/SHA；请求和读者清单另由 CLI 固定 SHA。

先核完整 ZIP 所有成员的命名空间、容量、CRC 和 SHA，再读取科学值。实际 ENTRY 逐字等于保存的模板加两个原 literal；其完整嵌入源、四科学组件、继承 core/Carry/DAG、两输入及前后身份均核。实际 Python/四包版本、模块入口身份和资源记录保持明确范围：AS 限制不是 RSS 或 cgroup 配额。

原 collector 负责 native stopped/exit、after-input attestation、30原件与两完整副本。本读者只核冻结回执与原包/ENTRY/config 的对应，**不重新访问 provider、重收副本或冒称完成这些外部动作**。audit 本身真实退出码仍需外层保留。

## 数值范围

完整 1,585 件是 201 soft、1,378 actual、6 integration；全部 78 二进制文件为103,043,248字节。每个数组核完整名称、dtype、shape、offset、大小、SHA和finite，包含 grad_raw_heads、grad_intermediates、grad_feedback_partials。反馈 cotangent 逐字匹配保存 feature cotangent 的 [21:37]；不声称导数重演。

完整 before/after 各22块，两个梯度各18块/825,228坐标；原四flow块1,968坐标保持原字。沿用原 component/block-L2 门，并另以事前固定余量核保存 reduction 元数据。根据保存 step，逐词重算独立 F64乘、加、clamp、原dtype cast，严格匹配一次 after 提议。没有线搜索或择优。

每个实际树核9节点、76payload、73终端、81分支，包含全F64状态、F32读出、缓存、历史、预算、公开key、完整反馈和44features。五动作正count16最大余数法与全部 count/1024 路径质量独立重建。STOP/最后动作没有额外phase。原codec独立解码、raw q、逐叶 mean/min联合G及全路径研究价分别核算。

实际raw-head tensor未保存，只绑定其原layout/SHA元数据；不能据此宣称独立重做头或raw→serializer映射。ODE不重放。held dot/tanh为保存数值一致性门，不是严格libm误差证明。

before/after共640个配对单元和9,344个叶目标组合，D、offdiag B、含对角独立U及差值分别保留，精确核 D−U=7(D−B)/8。费用不混进内容矩阵；E[G]/E[fee]/净奖励/完整率/STOP/深度另列。

κ=1、c0=c1=0、γ=β=1下，实际CE由原count16质量和未Q32量化的Fraction奖励计算，奖励各转一次F64，再中心化exp/log与math.fsum。八条件CE均值与pooled CE分列；**不是Q32严格外向区间**。

原字复用的独立 normalized-proxy 模块来自 ff9e12c4044c7df046f4db26ebfd23e73fdcc1f9，SHA32bab652cf973379fba8b04e56249bd9392bae357f0518431f0bd1c0fcb88613。它核完整 raw_heads→loss/q/corrected→连续floor法则→8V/mean/pooled及唯一after。代理 exp(-loss/b) 与实际codec q/G不同，报告不混用。

全部72结构位置的count差向量、改变动作数、L1直方图及连续F32概率/TV保留。相同occurrence不代表相同物理状态/历史。均匀0.2的count16为[4,3,3,3,3]；极小logit变化可转移额外1count，不能自动解释为条件控制学习。

## 保全和一次运行

普通 Python 禁止-O；计划一次600秒/2GiB/单CPU，输出私有。无新资格套件，无容差调节，无模型执行。CLI：

~~~text
python -I -B audit_stateful.py --request REQUEST.private.json --request-sha256 <SHA> --source-manifest-sha256 <SHA>
~~~

写入前拒绝已有/symlink/侵入源或输入目录的目的地。保存完整请求、读者源、外部身份文件、成员索引、数值报告、异常、输入/源前后身份。大原ZIP由collector双份保全，不重复复制进小reader输出。

原包上限4096件/240MiB raw/96MiB ZIP，producer实际95MiB压缩门仍核。reader输出96件/16MiB/单件4MiB。RESULT保持pending且passed:false；只有完整清单后的TERMINAL、无failure override和真实exit0才可通过。随后 --output-gate <目录> 只核全部原字节，不重算数值，也不自行证明native exit。

详细固定数值门见PROTOCOL.json。旧183871数学草稿原件保留，冻结前仅修 finite parse_float，拒绝1e999；参数模块只增加全22身份返回字段。额外结构/准入模块独立新增。全部逐输入数据私有；公开仅聚合。八个复用训练输入的多路径不当独立样本，不作语义、held-out泛化或全局最优结论。
