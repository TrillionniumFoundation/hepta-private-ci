# Lazy N1 单分支入口独立源码审阅

## 结论和所审身份

**ADMIT_CONDITIONAL_SOURCE_ONLY。** 对冻结包 `runtime_hia/lazy_selected_branch_v1` 的九个新 Python 文件、安装器、完整 normal 请求、BUILD_BINDING、三份说明和所列原接口，未发现必须修改冻结源码才能进行声明内首次调用的确定阻断。原包不改。本结论不是安装、数值资格、独立原档 reader、速度或质量成功。

| 对象 | 字节数 | SHA256 |
|---|---:|---|
| SOURCE_MANIFEST.json | 7109 | `df047137ef0af5d1256d7a8f0438b3e5983f155e101f059f4d5e21b137f8db91` |
| SOURCE_ORIGINALS.zip | 150228 | `3485932bd9919d78db0bf28446e34573d4445af8255c682e2689f1d0e86a5d50` |
| 完整交付 ZIP | 459172 | `af65414b0ea1db87277835f5aa87a53ae25b4f4abf8f6b8d6e3e1f836c9b3879` |
| INSTALL_SOURCE.py | 7525 | `0560edf59110c5f798cbe82c004f0802eda1afdc1c94a9955ca58c9df0f75eb1` |
| NORMAL_INSTALL_REQUEST.json | 208608 | `1eaa321ddee28ff0281e7e9b04dbb2057c75681ba2ca3c88ebbb7667d82279ec` |

独立实际完成的只有 stdlib 元数据检查：330 项，完整 43 payload/44 source ZIP 成员及 9 delivery ZIP 成员逐字、CRC、EOF 核对；32 包内 Python 加 1 安装器 AST/compile-only。没有导入候选，没有调用 BUILD_BINDING、sampler、encoder、NDU、codec、typed reader 或任何科学函数；没有 H 或 Git ref 操作。完整逐文件读取范围和 SHA 在 `READ_SCOPE.json`，检查原件在 `METADATA_CHECKS.json`。

## 1. 实际调用顺序和 Stop

`ld_origin.admit_one` 先消费原 V5 F 的完整 `completed_unit` 输入，再重读其 42 captures/44 frames、12 个原边界调用的 typed 链。仅此之后重新 admission 原四媒体、从同一 ticket 的 F32 unit 原词提升到 F64，并恢复固定 NPZ 的四个 owner。没有重跑 encoder，也没有复用旧 GC 子节点。

`ld_step.run_once` 每次真实执行 `prepare_root` 和 common 四块，得到新 root/common frame、raw 和 parent。原 critic 仍用 head16、missing4、budget2 共 22 个输入，不能把它称为完整状态的充分统计量。随后才准备五 action 的机器分布并抽一次 action。

**Stop 的执行分支直接采用 common parent 的 state/raw/output。** actor15 特征、kernel、event-law preparation/draw、drive、16 个 q.step、后继 readout/head 和 ActiveStep 均只位于非 Stop 分支，没有提前生成其他动作或符号的 child。Stop 仍支付已实际执行的 common4、critic、所选节点文本采样和四模态 codec；它不是零工作立即返回。

对于 paid，原 `physical_child` 的 actor/kernel 前缀在同一 parent 上运行一次，再由其实际 p 和 RN64(1−p) 词生成事件 law。只有所抽 sign 进入 `physics_after_event`。我对照了原 `gc_forward.physical_child`/`validate_physics`：drive、初态副本、16 个 q.step、完整 Rollout、末态 readout/head、参数和顺序保持；插入的是 law/draw/保全，不是另一条数值轨迹。随后原 `carried_parent` 保留原 raw/output、替换 physical/cache，ActiveStep 只以 `mask=1<<mode` 计算一个 conditional candidate。

ActiveStep 的原 guard 核 active indices、owner/cache/parent 身份、完整形状、非 active 数组对象 alias、未选坐标原词，以及 state carry。这里 `keep_live=False`，不发出反向 context，最终 `release()` 不触发 VJP。新 caller 对 physics/carrier 只要求正确的原字状态关系，没有错误地把独立 cache State 对象要求成同一 Python 对象。

## 2. 文本采样与 target 边界

action 选定且该节点真实生成之后，才读取该节点一个位置的 94 个 logits，准备 ASCII94 law 并 draw。独立 text 副本仅将该位置的 33..126 窗口清零、所抽字符设 1；其余 text 位置和三个数值输出保持。完整 original_outputs、codec_outputs、node identity、law、draw 和相应 ACK 全部保留；raw 和 physical state 没有被这个输出适配器改写。

我额外读了原 `natural400_media.compose` 全文、`modal_actuators.selected_positions` 和 `validate_return`。这里文稿“input-visible/可见文本槽”的准确含义是**其位置由观察包的 missing mask 已知的待补槽**，不是原已观测字符；原 T 使用前四个 missing bytes，本包选择其中第一个。compose 只填缺失位置并调用 `memory.assert_visible`，不会覆盖可见原输入。最终 gate 另核真实 decoder 返回该位置就是抽出的字符。这个术语说明不构成数值修补要求。

新路径不接受目标正文、hard quality/table、未来 child 或 C0/native 返回。restore checkpoint 虽导入原模块，其实际被调用函数仅恢复固定数组/owner；原 `modal_finite_table` 的表生成/score 路径未调用。完整源闭包中包含已暴露开发目标的路径/SHA 元数据及目标函数源码，但不据这些 descriptor 打开目标 payload。不能将“本次 target 调用为零”误写成这些两条开发输入从未见过目标，或把已有 checkpoint 宣称为未训练权重。

## 3. 调用账、预算和费用

下表是原 Recorder/ActiveStep 命名调用的源级推导，不是运行观测，也不是 CPU 指令数：

| 调用组 | Stop | paid |
|---|---:|---:|
| 原 packet admission（内部四 decode） | 5 | 5 |
| 固定 checkpoint 恢复 | 63 | 63 |
| prepare_root6 + common8 + raw/parent2 + critic/policy2 | 18 | 18 |
| 所选 actor/kernel/drive +16 ticks +Rollout +compose2 | 0 | 22 |
| 四模态 compose/serialize/decode/visible check | 13 | 13 |
| Recorder 合计 | 99 | 121 |
| ActiveStep candidate/exp/expm1 | 0 | 3 |
| 全部上述命名调用 | 99 | 124 |

prefix reservation 在抽样前必须精确等于原 `gc_budget.prefix()`。view 的数值预算保持旧 N2 root 定义，但新 scope 不再声称枚举了八 child。五动作在这个固定首版预算全部可行；代码不支持通过任意缩小预算自动重新定义允许动作集合。实际成功时 core、active、codec 的返回账合计必须与所选计划完全相等，计划本身不会冒充完成花费。

固定词 sampler 计数也能逐调用闭合：action 为 `1+2×5+2+1+2=16`，text 为 `1+2×94+2+1+2=194`，paid event 另 `2+2=4`，故 Stop210/paid214。每次 OS draw 另加两个 entropy 原件，所以 Stop214/paid220。Stop 不调用 event entropy；绑定中的固定 event 词只是未消费输入。两个 log-law 分别沿独立原 FixedMath，合计 99 exp intervals；每个最多 100000 个算术操作，不把它写成一个共享 100000 总预算。

费用仍是原规范现金：Stop=`static_total[15]+critic`，paid=`dynamic_root+current[m]+terminal[m]+critic`。原 ActiveStep 的一个 P 已在 terminal 费用里，只计一次；剩余 cash 在调用前验证。law preparation、随机词、文本额外复制/赋值、读回和保全 I/O 不是已校准到这个 P 的硬件成本，包内已明确单列。所选动作影响实际计算和原规范分支账，但不能据此报告测得的节能、延时、或原完整 N2 同目标质量改进。

## 4. Sampler 条件和语义

sampler 三份原代码分别逐字匹配冻结 `2b7a2ca5…` manifest。新 law 的五字段 context 都由实际 packet、root/parent、owner、当前源产生。action reference 是保留 F64 log-policy 词作精确实数后的 exp-normalization，event 是实际 q/p 词的精确归一；二者没有被冒换为原 softmax/libm 的无误差结果或旧 native wire 的新概率。

整数 partition 保留原 mandatory-one/CDF-floor 构造，全部支持计数严格正，故 `ff…ff` 确定选择最后 V、零词选择 Stop/minus/ASCII33。这里是端点资格输入，不是随机样本。OS 模式真实 `os.urandom(16)` 在意图之后、draw 之前完整保存；API 不证明物理均匀性。

文稿的五 action `13/(2M)`、二 event `2/M`、94 字符 `140/M` 与原 `(3n−2)/(2M)` 界一致。action→event 的保守 `17/(2M)` 还须加实际 action interval-TV，并以同确定性分支算子、所有比较分支都在有效域为条件。只准备一个节点的 text law，不能把本次 local interval-TV 扩成所有未执行节点的统一界。没有声称上游模型/F64/libm 误差或机器 draw 的实数可导性。

## 5. 保全、源准入和资源

四个源的 whole manifest/所有 payload 都在运行时先核，保留入档，并在关闭时重新核：本包、58b6 same-point、实际 V5 08d F provider、2b7a sampler。23 份 preserved reference 与各自原 manifest/现存原字相符；projection 的参考算法另核等于实际 V5 对应源，参考 MF 没被拿来替代实际 F MF。没有在本次 peer 声称重读全部 504 个 inherited 文件的每行语义。

`completed_unit` 先核真实成功 normal：canonical start.job.id、请求 args/cwd/key/资源、终态 exit0/完整持久双流、原 stdout receipt、V5 的限定 stderr grammar，然后全 ZIP/standalone/source/RESULT。`complete_readback` 随后重新读全 typed/ACK 链。不是仅核 report.passed，也没有移除旧 stderr。

新的 BoundedStore 只加更小总 caps，原 Encoder/GraphView、stencil/dense/实例别名、每次原件读回后 ACK 和最终 full close 都保留。SamplerJournal 保留每次完整 JSON 原字、大小/SHA、顺序/标签与 durable ACK，最后逐件全读。失败不生成缺失 return、不调备选动作、不重放成功图。closing 同样保留已有失败/未完成 index；硬期限只能保证此前已耐久前缀，不能许诺总有最终 receipt。

work900s，close180s，absolute≤1080s，normal1140s，CPU840/900，AS/外部 memory3GiB。work handler 先永久标 expired 并武装原绝对 closing 截止，再抛异常；以后各关闭阶段沿同一截止，最后 `_exit`。hard handler 不借异常展开延长 deadline。单 CPU/线程设置在 NumPy 导入之前。正常数据限制为 unique raw/evidence各1GiB、normal evidence写入预留64MiB、sidefiles192MiB、ZIP2GiB、开工可用盘4GiB，并保留 inherited 单图/节点/tuple 限额。

这些是可拒绝的硬资源限额，不是已证明成功路径必定在 3GiB/900s 内完成的峰值结论。当前源仍用旧全图 close，没有将新缓存资格的速度外推进来。PROCESS 的四阶段耗时明确含 I/O/验证/保全，不能读作纯数学算子时间。

## 6. 安装器和 BUILD_BINDING

安装 normal 使用真实 `stdin` 字段。其 `-c` 脚本与独立 INSTALL_SOURCE.py 全字一致，stdin 与 SOURCE_PACKET.json 全字一致，base64 解码就是 44 成员原 ZIP。安装器只在独立新 root create-only 写原件、每文件 fsync/parent sync、完整回读、32 AST/compile-only；不 import 候选。失败会清 `ok`，不将完成前缀当完整安装。120+30 的绝对150s及 normal180s 与源码一致。

BUILD_BINDING 是 metadata serializer，不是 F/science admission。它核 own MF、真实 descriptor 形状、明确授权和新 output/key；保存原 actual-inputs，并生成可审阅的 binding/normal。不会自动填执行授权或成功。保留原 venv Python 启动路径，避免 resolve 后丢失已安装 NumPy 环境；运行入口仍新核 resolved binary、NumPy/核心模块原字并拒绝 Torch 已加载。

模板的实际 source root、F job/normal/receipt/archive、checkpoint、环境仍为空，执行授权为 false。root 必须用真实已有原件填充，后续实际执行/完整终态仍由 root 独占；本审阅没有添加额外矩阵，也没有改变建议的首次 V/minus/ASCII33 或独立 Stop 方案。

## 最终范围

可以进入 root 对本 frozen source 的实际安装/单次调用决策。没有已发现必修项，不要求改冻结包。这个入口只回答：从一个实际已成功 F、固定 owner、一个新 common prefix 出发，能否真实只算选中的续算并完整保存输出。它没有证明质量变好、最优停止、任意输入泛化、全模态自回归文本、完整训练梯度或 Agentd journal/currentness/witness 提交已经接通。
