# English384 真实参考训练与双输出 continuation

## 本包交付的可执行工作

本包在已安装并已观察的 English MiniLM v4 环境中运行一个独立 Python 参考实验：真实 tokenizer/encoder forward → 全384维任务读出训练 → 两维 P 漂移训练 → 重建有限 continuation teacher → 四动作 critic 训练 → 原格式384维头导出 → 三个固定策略的双输出比较。当前没有执行任何候选；权重、数值结果及质量均未知。

原13项 Rust/Cell 资格保持独立、未运行。它们是8个纯 Rust例、4次真实 ORT 比较调用和1个真实双packet Cell协议例，不是13个独立语义训练实验。原材料复制已经完成但12 GiB门失败，本包不改其文件、不重放、不把失败接受为完成。本包无 Cargo、Rust、Cell、HIA、网络、安装或生产启用。

## 可直接物化的输入

新根固定为 /home/qian-qi/.cache/ndu-english384-reference-282018167c22-v1。22个原件加 SOURCE_FREEZE 共23个源文件、222792 B。SOURCE_BUNDLE.json 为241901 B纯UTF8，嵌入全部正文及freeze；SOURCE_TARGET_MAP列出每个绝对路径、blob和完整pin，无需复制大workspace/cache。

Root可以复用已审create-only材料化谱系。全部14个.py必须在首次payload写入前builtin compile-only，随后释放code，不import/exec候选。写入后全量两遍字节/metadata核对；run_v1保持不存在。source_v1之外仅允许新transport_v1里的AUTH及唯一材料化receipt。

AUTH只允许Root填4项：approved=true、真实普通source_publication、精确source_freeze pin、expires_at_ms。每次encode仍检查有效期至少剩余600秒，因此Root应选择覆盖材料化及整轮运行的明确窗口，不能仅留启动瞬间的余量。其他字段逐结构不变。REQUEST含完整args/env/H帽；authority digest在实际批准文件生成前为null，当前不可派发。

## 数据、可见信息与共同条件law

固定16个英文模板族，每族8个world，按整个族8/4/4划分64fit、32cal、32test。两个重复world保留各自原质量。它是公开标签规则的受控合成分布，不是自然语言总体抽样或IID独立认证。可信owner持有未来suffix；策略路径只接收当时选择的文本/packet和当前control，不声称恶意owner隔离或秘密label保护。

teacher在全部64个fit root atoms上，按当前完整左右可见文本、history、P、共享budget、逻辑clock和paid状态条件化；不在隐藏模板族ID内另做归一化。5个Ready history的菜单大小4/3/3/2/2，共320行、896个合法动作标签。子群保留原atom重复质量，先同law条件期望再取合法最大值。这里driver为f=0，是条件期望特例，不是任意非线性recursive psi求解或逐节点pasting的稳健根law。

## 固定目标与分离的P

REFERENCE_OBJECTIVE明确选择
U = -(eL+eR+encoder/32+task_reader/1024+decisions/4096+preference/4096)。
这是训练前冻结的新参考profile，不覆盖production J。两个输出属于同一个Episode，Cell ID不另造主体。

X/H保持全部384个MiniLM坐标。P是独立2维Q32状态，初始0，由32个已声明effort/history/P/budget控制量驱动；dt为逻辑1秒、零diffusion、漂移绝对值≤1/8、状态≤1。它是可由history/effort重建的学习表示，不是新识别到的真实偏好。完整history菜单与J不依赖P，所以代码明确要求P0和重建的learned-P teacher Q完全相同；P只能改变受限近似critic的表示/行为，不能据此宣称oracle信息增益或额外P奖励。

## 三次固定fit与typed导出

任务fit使用256个fit side/level packet及全384个dyadic特征，label为终端±1/16，训练一个共享分类器，导出左右两个原Sequence Reader head。

P-fit使用256个固定refine transition的32控制量及P0 teacher continuation-gain辅助目标，训练两坐标漂移。随后先冻结漂移、重算全部fit history的P，再重建同law teacher，最后训练critic。

Critic fit使用320行 left384+right384+32，共800特征和896个合法Q/64标签。非法动作masked；真标签范围只核验、不截断。执行导出为8个独立384维side/action头加4×32control表，不把800维塞进旧Reader。旧pilot O≤256/P≤64限制不等于可截384；本包没有截断或随机投影。

每个fit恰200次全批量梯度更新，从W/B全零起，步长1/8、ridge1/1024；之后按声明块做径向L2/L1范数缩放及bias clip，内缩系数65535/65536。L1径向缩放不是L1球的欧氏投影。本包不声称经典欧氏PGD全局收敛或实际最优。所有导出再次通过精确dyadic/integer门，浮点缩放本身不充当证明。

三fit合计1200次矩阵调用、455475200个逻辑dense乘法项；加法、reduction、norm/sqrt、转换与序列化仍是真实工作。该计数不是物理BLAS FLOPs、能耗或账单。

十个head按原 hepta.sequence-reader.head.v1 导出，全384、query/key=0、value/local=learned w、bias=learned bias。F64LE master保留负零，Q24用精确ties-to-even转换、超界拒绝。相对同一dyadic x上由F64 master表示的精确实线性形式，误差≤(sum|x_i|+2)2^-25≤386·2^-25；这不自动涵盖额外F64求和舍入、原embedding量化、teacher误差或分类margin。后续真实Rust/Cell资格仍为空。

## forward、calibration与live test

成功路径只构造一次原CPU encoder，不warmup。Fit真实forward256次，cal acquisition128次。Calibration的三个策略共96条使用保存特征；catalogue物理工作只计一次，每策略资源账明确是nominal counterfactual。

Test的96条是三策略各32个episode的新真实reference rollout：每策略自行执行prefix及所选continuation forward，不拿保存feature替代。整轮640–768真实forward，batch始终1/full384；重复文本逐word比较不省略或新增forward。实际token必须1..127，意外截断则失败。

Baseline固定left refine→right refine→Emit。Learned取唯一最高合法critic值；并列时显式Abstain。P0仍计算同一个drift并收费，但有效P为0。三个策略在cal前已固定；cal质量为负也完整保留，不据此挑选/重训。技术cal完成后仍执行预注册的一次test诊断。

每个reference Emit先reserve并settle该side task_reader费，再执行head。左paid/readout返回后才进入右paid/readout；左失败不得补右。该费用/顺序不是调用NativeGenerationWorker原paid Emit。

全部cal输出提交后才解析cal outcome；全部test输出提交后才解析test outcome。共同32行uniform root law下用精确有理数比较两侧错误、四格joint error、utility和逐行baseline差。技术成功、有限表质量、生产adoption分别报告。

## 首次真实NumPy/BLAS边界

原已接受observer publication 40511cb32d802a6a75a6e167335cfbb5f6286c4b 只构造1次、forward0。本包原字复制182文件numeric binding，仅把两处旧source-policy root替换为新source_v1；numeric文件/版本/alias不变。新H必须重新全hash、导入固定库、构造原frontend，然后围绕完整实验记录自己的before/after Epoch。

BLAS_EPOCH_SOURCE_CHECK从原315408 B原件投影8项，不重序列化18位ns。OpenBLAS、libgfortran、libquadmath、_multiarray_umath、_umath_linalg原先已映射且首末pin相同，3个linalg Python文件亦已在原模块表中。这说明已有身份依据，不说明本次matmul已执行。未知新懒加载/映射文件拒绝；原observer不是数值通过。

该NumPy/ORT参考可使用自身实际实现，包括内部融合指令；它没有借用另一native FENV资格来承诺跨机器逐word一致。环境声明OpenBLAS/OMP/MKL/NumExpr=1、ORT1/1，但不证明所有实际库线程/CPU周期。导入、库内部OS IO不纳入显式应用meter保证。

## 有界执行与终态

H600/work540/final580，3 GiB内存、CPU200。主读请求≤1 GiB，写≤256 MiB；原Epoch另有2 GiB读请求帽，原constructor直接读上界另记24 MiB。共享每episode账逐维 used+held+remaining=limit；不完整操作保留held，task reader费用在读出前已settle。

此独立reference启动要求2 GiB free加全部剩余256 MiB writer上界；回调机会和收尾保持2 GiB。它不是连续每秒采样；同步NumPy/ORT调用可延迟观测，外部writer不受本源保证。原13的12 GiB门不变。

首次hard failure停止新科学工作，不替换行、不retry、不删除prefix；保留真实encoder计数、资源前缀、首错/晚错。验收同时需要原H0、最终stdout、RESULT、完整OUTPUT_MANIFEST和每个raw、首末source/model/Epoch一致、close/output无错。RESULT单件不足，因为写出RESULT后manifest/fsync/finalfree仍可能失败。

## 后续最小真实接点

本次实际接受后，才可把真实导出head及实际384packet送入原Rust loader/kernel逐word比较，再进入原Cell/currentness/use-grant/完成路径。四个current Q加P辅助drift尚不构成production完整f/g/c、失败law、连续真preference、保守误差界或同lawadoption证据。INTERFACE_BINDINGS列出原入口和独立下一步；不能拿uppercase协议fixture或32行合成有限比较替代整个一般NDU训练闭环。
