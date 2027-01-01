# 固定 main 7026：完整身份清单与 Phase Cell 源级核查

## 固定范围与结论

Hepta main 截面为 7026d578211b64b042a3f3f02b930129f1b0693f，root tree 5871dd0426546ca144b74fbdfa27a63c6975fafe；对照 c35d156a427628d229815809c625285c86841741。Chain main 同次仍为660e56ddb933c9a30740599d86ea932d07dc6f5e。

完整元数据实际核得62,436 entries、53,538 blobs、8,899 tree paths（含根）、7,200 unique trees、1,292,231,137逻辑blob字节。全部旧基树及99个新tree均重建Git序列化身份，0缺失/截断/重复路径/hash mismatch。c35→7026有1,208个blob变化：1,190新增、18修改、0删除；含tree路径总delta1,531。此为全量文件身份清单，不是逐行读完1.29GB。未用API compare的300路径上限代替全集。

新增Rust主线实现了固定四相后验的typed owner、真实journal/witness重放及两个同模型shadow子Cell。没有完成参数训练、父代切换、Phase塑性、真实Agentd准入、跨运行时逐位重放或任务收益。本审在这14路径范围未发现需要立即修改的确定性逻辑错误；不据静审声明编译或执行通过。

## 源码、测试与独立审阅

14个变化路径全部位于codex-rs/hepta-neuron。本审全文读取当前14件，保留7个被改文件的c35前像，共21件253,857B原文本。完整包7315e6fc6b93625986bc07f158cfa91d9e592d68，269,320B，SHA256 b594e03d39302ed6ed4e15587e2ce8b67b214b42c763df8d3b361d13d58b83f8，已逐字回读。

范围包括BUILD、numeric fixture、journal/genesis/readback/role/lib、phase_belief_cell/clone、新journal phase-clone入口、三个Phase测试及父测试注册。全部路径/blob/字节见SOURCES.json。第二位审阅者独立全文审了两个数值/clone生产源，回执2bfb0f6b809daac05f1847b32a6bff8d349bc2f6；其范围不包含journal或全仓。本轮均0 AST/编译/测试/模型执行。

三份Phase测试共9个方法：kernel4、journal2、clone3。它们覆盖独立SciPy固定fixture、大整数时钟、非法权重/状态、forecast不推进保存后验、极端发射与身份；真实文件/witness同进程重开、原操作无重新contact、改权重不能重贴旧journal；完整子后验、独立后继演化、不兼容目标/retained来源拒绝且字节不变、仅当前已提交源可clone且pending父拒绝。transport/calibration明确是fixture，不是live AuthBus、真实用户或独立operator。

## 固定数值语义和未继承的资格

PhaseBeliefConfigV1解析最多8KiB的严格JSON，实际保存17个F32权重：一个rate和两个传感器四相发射。rate在[1e-6,1e6]；发射在[2^-24,1−2^-24]，正负严格互补，双相与符号镜像按bits相等。normalization/runtime/clock由host提供，parser不认证其真实性。

相位0→1→2→3→0，0/1正、2/3负；这是Erlang-2符号持续时间。前两输入只接受−Q24/0/+Q24，0为缺失；其余drive、全部prediction为0。同一时刻两传感器似然相乘依赖条件独立前提。

首事件在均匀prior上作零gap Bayes并锚定时间。以后先对u64时间求整数差，严格sequence+1、gap在[1,2^53−1]、forecast加法溢出拒绝。checkpoint保留完整四项F64 bits。forecast从新后验另行传播，保存状态仍处于观测时刻。

传播冻结为Poisson正项n=0..32和循环卷积平方；a≥40返回均匀分布是数值近似，不是有限时间真实分布严格均匀。digest固定算法、运算次序、cutoff和runtime/clock；只声明同binary/platform重放。Q24歧义min(p,1−p)不是任务误差或校准风险。

新Rust validate_frontier仍使用sum tolerance 1e−12，且没有逐分量≤1检查。这是独立Rust模块/算法，不能继承本轮旧Python/native统一64eps修复的资格。仅从其验证谓词看，假设能构造摘要一致的非负状态[1+2^-45,0,0,0]，它的总和误差小于1e−12，会被质量检查接受；但该Checkpoint没有公开构造器或反序列化，正常step从正数归一化生成，已有只读接口不允许外部直接注入该数组。因此本审未建立公开可达触发，不把它报成已复现生产漏洞，也不盲改main。源、runtime和反例前提必须一起说明；若以后开放导入接口，应单独定义严格质量域及对应拒绝控制。

## 原owner与shadow生命周期

prepare_phase_clone_genesis从原live writable owner读取精确operation/request的当前witnessed checkpoint，无公开任意状态构造。恰好两个目标同agent/run/principal，cell/config/bundle各自不同，generation=父+1；numeric/model/runtime/clock/normalization、候选集、schema、资源和角色逐项保持。父为Prediction/Predictor/InferenceOnly。

clone保留父posterior bits、时间和sequence；父+1只验证下一事件，不制造观测。子状态重绑scope/body/config及来源。父仍可写，无fence/cutover。两个相同状态不是两份独立训练样本，更不能据此分配重复训练credit。

普通CJ03保存tick/receipt并重演纯kernel；新genesis首帧另外保存完整父态、来源journal/header/anchor与目标定义。新opener委托原open_with_bootstrap，其在取得/写入文件前核max_records≥1+3×分区数及frame容量；不能因Phase方法没重复写该检查就误报缺口。锁、witness/CAS、tail和uncertain仍归原owner。

Phase专用只读genesis/pending readback、fresh OS process恢复、跨平台、Mixed异构枚举、Sparse eligibility/bootstrap、Agentd registry/真实输入tuple/校准、编辑采纳及回退仍需各自接线。泛型能容纳新K不等于实际consumer全可达。

## 上游保存结果及字节边界

本审全文读保存的RESULT/SUMMARY/README并核manifest；未重跑，也未重新下载tar中所有日志。

| 已存结果 | 实际绑定与不能扩大的范围 |
| --- | --- |
| Phase503/503，1默认skip | 基线80601ec0；fixture transport，同进程重开；旧formatter outcome未知 |
| clone targeted3/3；crate506/506，1默认skip、8binaries | 基线e367716b；原日志包含27旧Temporal回归；首次compile101保留 |
| clone just fix/just fmt均exit0 | 新独立clone树；一次test-only多余clone删除和格式变化；格式后未重跑 |
| whole-numeric HIA179数值+33ABI/domain | 单资格212FFI，两次历史共424；0新增独立任务样本；未比较实际Rust binary或证明跨runtime bits |

当前10/10文件逐字对上clone ARCHIVE_MANIFEST的final_source；另4件BUILD/numeric/父测试注册/kernel tests对上较早TESTED_MANIFEST。较早503的其余3件已经变化，不能冒充当前字节。此映射不等于main7026全crate执行，也不覆盖PR8937新组合CI。原默认skip不是Phase测试。

## 与PR8937固定c35的关系

完整delta对64source+20原研究文件比较，唯一重叠是hepta-neuron/BUILD.bazel：main新增phase_belief_numeric_v1.json到compile_data；我们新增cell_test_support.rs到agentd可见exports。不同块应同时保留，不能旧BUILD覆盖新fixture。其余63源和20研究原件无路径交集。

新增sealed实现没有修改CellKernelV1方法签名，也没有在该delta改写原Memory/Objective/native-capture接口。此为源/路径判断，不是新的真实merge/编译。PR8937仍固定c35，head80bcd725e6f63c47dd23ec49f16b568b643adb12；main后继不能改写其资格。

## 其余研究增量的有限阅读

delta分类codex-rs14、docs1、research1015、tools178。大量新增是原输入/源码快照/参考/逐案结果，文件数不能计成样本数。本审另全文读当前mergeable_readout.py、metric_transport.py及README、Phase生产接口/历史报告、R19 entropy理论和两执行范围说明；未全文审1,190新blob。

parameter-field保留固定特征变换下完整二次penalty的factor/RHS/正交残差，区分rank、gauge、stationarity、drift；coordinate_id仅声明，不能证明实际encoder关系；无live采用。F64诊断非向外包围。其v2 41与v3 23方法有19重叠，不能相加成64独立方法。

R19 entropy是已知首达/reset/确定不应期、匹配熵费用、常数终值的可解子族；保存记录34候选+34独立100位参考+24拒绝、3265检查，最大实际事件8，不扩为实现上限64。scheduled clock保存25案/3300检查：17常时钟参考共享底层，7非常数案仅3案实际耗求积节点；48/96阶最大scaled差约1.88005e−8，占2e−8门约94%，并非全参数严格界。各原结果归属和成本不转记本线程。

## 双仓发布与只读CI状态

Chain PR1120 branch feature/chain-native-cluster-review-20261227-f83，head720d318ed183b0fd8cc5da7d19731a9f8021a954，source parent e415a434daf35d42f0e1a63e5c94e6c169b36250，再接f47dd87a23cb8ab9793c5afcb94f21e2d468a70f。当前原API包f0fbb5e80318343dc944488dca4defc6a4d1526c。C30原34/44来源门与57功能组保留确切身份；HOLD_NO_GO。C32 metadata唯一请求仍UNKNOWN、未发布。

PR8937于09:18:29UTC：HIA native owners、blocking-ci、architecture、typed-YAML四run queued；v8-canary已in_progress，无conclusion。原API包918655edf34c5d7707bb7c6586e43438b44df49d。后续快照另存，不改原观察，不猜billing或把queued当失败/通过。

## 保全与实际执行计数

完整metadata ZIP5230422B，SHA256 ea099b1c1d935f2a5d7de80fef80d86abc70a950ebc60fe9f729d2bd415eca90。含完整旧/新JSONL、delta/treechecks、原API和两次metadata终态：首次路径名错误exit1/FileNotFound发生在基树读取前；最小路径修正后exit0、3.0337s。它们不是科学运行。

本审新增项目执行/native/科学/模型/真实用户/网络实验均0；仅已授权源码/记录读取、普通Git身份核对、列树重建、字节比较与归档。无任何ref移动。
