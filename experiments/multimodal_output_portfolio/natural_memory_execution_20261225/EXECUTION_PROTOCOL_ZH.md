# 自然四模态 memory 切片的有界执行与全候选封存

本目录只修复执行和原件传输合同。科学定义继续逐字复用 [a20f39b 的自然 memory 源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a20f39b0358bfd516f9cd217b08cdde7f583448b/experiments/multimodal_output_portfolio/natural_memory_decoder_20261225)，完整 source manifest 为 `23328a5c4d5feb460cc2e21a4bd338cd9dcb16f82033e935092ced817d84e526`。没有更改那 27 个文件，没有重算先前研究结果，也没有运行本轮自然数据或资格。

自然模型仍使用原有 16 坐标 stateful Hepta carry 与原 head8 anchor，输入来自已恢复的固定 E64 feature bank。本目录不把这条历史模型线称为当前原生 400 坐标 QVI，也不新增 foundation encoder forward、训练或全模态大模型效果声明。

原三阶段接口要求后续阶段逐文件重读 prepare 的全部原件。七套完整参数有 23,163,532 bytes，两套梯度有 6,602,408 bytes；仅这两项就超过实际 private profile 的 8 MiB 输入上限。原源仍保留，并由同目录 `RESOURCE_ADMISSION_BLOCKER.json` 明确标为不能据此提交该 profile。本目录把后续工作拆为**一个候选一次完整八情景评估**，全部候选齐全后才统一选择。

## 1. 实际资源约束与固定执行图

使用已经存在的 `private-ml-cpu600-as16g-art96m-v1`。部署的 private protocol SHA 为 `1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9`；其第 18 行规定最多 16 个输入文件、单文件 4 MiB、输入原件总量 8 MiB、transport 9 MiB。部署的 `hepta_compute_base.py` SHA 为 `930cb45c210cf6c2e88babb6805861bb0cd70a56600d1f611192004c7a6697a0`，Colab source 超过 262,144 bytes 时拒绝。通用 2 MiB source 限额不能替代该 Colab 门。

资源合同 SHA `5262a4deef15c0351b85daf87ff8afea07fc8582ce7f865f4adcae45cf7bf625` 另限制 wall 600 秒、CPU soft/hard 550/560 秒、AS 16 GiB、一个 affinity CPU、nofile 64、单 work file 4 MiB、artifact 总量 96 MiB。源代码不能提高这些限制，不能把更多私有权重藏进代码。

| 任务 | 固定内容 | 私有输入 | 完整科学原件上限 |
|---|---|---|---:|
| 统一 qualification，1 次 | 新纯 I/O 资格，再调用原 pooled + memory/carry/decoder 资格一次 | 原真实 head8 与原 eight-train bundle，仅满足 genuine 声明；资格本身不读取这两份数据 | 40 MiB |
| prepare，1 次 | 原完整八 train soft 图、两套目标梯度、六个独立单步候选和两个同参数对照 | 完整 bank 容器、head8、layout、time admission；前三项合计 6,117,296 bytes | 40 MiB |
| train candidate，固定 8 次 | 每个候选全部八 train actual 树及评分；memory 模式各八 soft 报告 | 同完整 bank、该候选完整 22-block words、原 prepare 的必要封存元数据、time admission | 每次 16 MiB |
| train collection，1 次 | 逐字校验八个任务的所有原件；比较两个 anchor 的物理/actor/head；按原规则选择一次 | owner 已保全的八套完整输出；这是不载模型、不解码媒体的收集动作 | 仅元数据 |
| eval candidate，固定 8 次 | 全候选、各八 eval；只报告，不重新选择 | 与 train 相同，加上明确 SHA 的完整 train seal | 每次 16 MiB |
| eval collection，1 次 | 八个 eval 任务全部齐全且绑定同一 seal；完整报告所有候选 | owner 已保全的八套完整输出 | 仅元数据 |

八个候选顺序、三步长、两套梯度、完整 8+8 development 分割、actual/soft law、mask、codec、价格、接受规则和 tie rule 全部继承原冻结定义。legacy 与 memory anchor 必须具有相同完整参数 SHA。copy-only 参照分别只在各 split 的 legacy 任务计算并保留一次；其他七个任务不重复计算它。每个 split 总计 64 actual trees、56 soft report trees，零新梯度、零新 proposal。prepare 仍只产生两套梯度与六个从原 anchor 独立出发的 proposal。

两个 split 都在旧研究中使用过，因此只能称 development。此执行修订没有创造独立 holdout。

## 2. 源、环境与真实 native 准入

`build_payload.py` 只把公开冻结 core、12 个上游源码、当前执行源和**真实取得且另行发布的**环境 lock 放入 UTF-8 JSON/zlib/base64 envelope。每个源在打包前校验原 manifest，展开后原 bootstrap 再校验。环境 lock 只有 Python 与 Torch/NumPy/SciPy/mpmath 的精确版本；不接受编造环境来替代实际 import。CUDA-built Torch wheel 可以使用，但实际默认 device、参数、输入与算子仍为 CPU，CUDA 不得初始化。

包装器编译完整 ENTRY 而不执行，并按真正 256 KiB 上限拒绝超限。公开 core+12 依赖 264,570 bytes 已仅作源字节压缩验证：公开 envelope 为 106,932 bytes，逐字还原一致。完整最终 ENTRY 仍必须由 builder 对实际执行源、真实环境和实际 configuration 再测量；这个前置容量测量不等于完整 payload 已就绪。

`build_private_inputs.py` 另行复制和哈希真正原件，生成最多 16 项、每项≤4 MiB、总计≤8 MiB 的 genuine private declaration。它不申请资源，不执行模型，不制造 dummy private manifest。qualification 的声明沿用已恢复的真实两项原件；prepare 和候选任务声明的是完整 16-context bank。每个候选的参数 words 独立作为二进制输入，约 3.31 MB；不会把它们嵌入公开 source map 或隐藏在 metadata 中。

实际计划还须核对 native transport≤9 MiB、remote delivery 字节与真正 owned resource。`native_admission.py` 从当前 child 的 `HEPTA_PRIVATE_INPUT_ROOT`、native input attestation 与 `hepta-process-resources.json` 核对 request、manifest、代码 SHA、kernel/session 身份、真实 rlimits/affinity/nice。它只读取限制，不修改限制，不接管已有公共任务或别人的 kernel。native after-child 字节检查、实际退出状态和工具原件由 operator 一并保留；child 内的完成记录不冒称提前知道自己的最终 process exit。

## 3. 一个候选的完整参数与父原件链

owner 先收集 prepare 的全部 20 个 journal parts/index，校验每部分、完整 archive 和每一个原始文件。`checkpoint_slice.export` 再逐文件验证完整 prepare manifest，确认 COMPLETE/PREPARATION 一致、八候选齐全、两 gradient/六 proposal 与 anchor unchanged，才导出一个候选。

slice 包含完整父 FILE_MANIFEST、ADMISSION、COMPLETE、PREPARATION、该候选的完整 words/layout 以及 slice descriptor。其他六套参数和两套梯度不进入这次 8 MiB input，但必须继续保存在 owner 的完整原件中。worker 逐一核对**实际传输的原件**与完整父 manifest；它不会假装重新读取了没有传输的文件。slice descriptor 的外部 SHA 和父 manifest SHA 也必须明确给出。

原 `memory_restore.restore` 仍检查全部 22 blocks 的名字、shape、dtype、offset、byte count、per-block hash 和完整 model words；恢复后再次逐字核对。inactive flow blocks 没有省略。worker 结束再次检查完整候选 SHA，不能在评估时更新模型。source、execution source、environment、物理 profile/signature 和 bank identity 沿全部任务保持一致。

## 4. 全候选选择与 eval 的先后关系

`cohort_seal.collect` 对每个候选的完整原件逐文件校验。它要求固定八个名字、固定八个 context、八 actual trees、正确的 soft 数量、零新梯度/proposal，以及与 prepare 一致的完整参数身份。所有实际分布仍需质量和为一、每叶四个 payload；核心实际 scorer 的每情景和全局指标作为原件保存，不在收集端重算模型或 codec。

两份 anchor 的 signature 必须逐字一致：每个 context 的九个物理状态、actor words 及 76 个 head digest。这样同 anchor 无更新对照的接线事实跨任务仍可核对。没有按结果删掉失败候选，也不把缺失任务视为完成。

train seal 保存八套 aggregate panels、它们的原 FILE_MANIFEST/PANEL 身份、完整 candidate identities、source/environment bindings 和原 `memory_selection.select` 的唯一结果。该选择仍是实际 train pooled CE 的冻结接受门。eval worker 先核对完整 seal 与原 train aggregate 上的同一选择规则，再开始**任何 bank 成员解包或 eval observation 读取**。native private transport 可以在此前哈希不透明原件容器，这是传输检查，不是 codec/feature 的读取或模型输入。

每个 eval 任务在 COMPLETE 中绑定同一 seal SHA。最终收集只报告这个已经固定的 decision 和全部八个候选；不会按 eval 重新选择。代码中的 train decision 复核只是验证原决定，不是把 eval 信息接回 selector。

## 5. 原件保全与 Store 接口适配

继续使用原冻结 `OriginalJournal`：每次 record 写入时追加无压缩 USTAR，20 个 parts 每个≤4 MiB，完整 index 给出逐部分和整体 SHA。40/16 MiB 的 task 原件上限均小于既有 journal 的 72 MiB raw 和 80 MiB archive 边界；每个 native request 的 artifact 总额还须包含 index、ENTRY_EXECUTION 和 provider 日志并保持≤96 MiB。

原资格函数内部直接构造 Store，没有 journal 参数入口。`run_task.qualification` 显式、临时用一个 I/O-only Store factory 组合器：仍构造原来的 Store 类，只传入它已经支持的 journal 参数并把原 256 MiB 上限收紧至 38 MiB 数据窗口；结束或异常后恢复原 factory。原科学函数、全部数据、数值运算、梯度和资格断言均未替换。这个组合器属于新执行源身份，不能只引用旧 core hash 来掩盖它。

原资格照常写自己的完整 FILE_MANIFEST。任务级 native 元数据与退出前状态另存为 ENTRY_EXECUTION，不伪装成旧科学 manifest 的一部分。qualification 发生异常时保留 FAILURE prefix。没有 index 或存在截断尾 record 时，只能保留和诊断，不能接受为后继输入；没有自动 retry。

`restore_archive.py` 要求外部明确的 index SHA，校验全部 20 parts、完整串联 SHA、所有 regular members、原 FILE_MANIFEST 和无遗漏成员集合，才恢复不透明原始字节。它不解码媒体。失败 prefix 可以被保全，但不能满足完整 stage 准入。

## 6. 资格、时间与未执行状态

统一资格先执行新 `verify_execution_io.run_checks`，只用标为 synthetic 的不透明字节/metadata：完整父原件存在才可导出；一个完整 checkpoint 逐字保留；拒绝错误 slice、错误 candidate、错误物理 identity、截断 checkpoint、缺父原件、缺 train 候选。另用 spy 确认 SHA 正确但不完整的 train seal 在 bank 解包之前被拒绝。这些 fixture 不会作为 genuine private manifest 提交，也不进入模型构造。

随后原 `verify_memory.qualify` 仅调用一次，继续执行原 pooled 完整梯度、actual/soft decoder、真实 carry、完整四产物 law、target perturbation、费用和 22-block restore 资格。新 I/O 结果绑定在同一 ADMISSION 中。当前仍未执行这些资格。

资格完成并完整收集后，`plan_task_time.py` 使用同 source/environment 的实测 synthetic 时长。令 A 是两 actual-tree 时长最大值、Q 是评分时长、S 是 soft tree+reward、B 是一次完整 backward、W 是两棵树的持久化时长。固定调度估算为 prepare `2*(8S+16B)+90`，单 candidate `2*(8(A+Q)+8S+4W)+90` 秒；两者都≤500才允许真正自然任务。系数和保留量是调度假设，不是最坏时间证明。

prepare/candidate 的 cooperative 窗口在 Store 创建后按绝对 entry 起点计算为 520 秒，留出 native CPU soft 550/hard 560 与 wall 600 的封存余量。原 qualification 没有逐步 check_time，因此明确只受 native CPU 550/560 与 wall 600 限制；其 ADMISSION 中 cooperative 字段为 null，不把 prepare/candidate 的检查冒称为资格函数的功能。所有 role 的初始化/输入准备消耗≥60秒时都在任务开始前拒绝。已有核心 prepare/candidate 的逐 context/gradient/proposal 检查继续生效；不能声称 Python 检查可打断任意数值库调用。估算失败时保留拒绝记录，先修执行分片并重新发布，不少跑数据，不改科学超参数，不提高 native 限额。

正常路径和失败封存路径均直接使用角色固定原件上限：qualification/prepare 40 MiB，candidate 16 MiB。失败处理恢复到该固定上限，不在可能已经恢复过的 cap 上再次加 reserve。

操作顺序固定为：发布本执行源与真实环境 lock → 构造并检查 qualification payload → owned native plan/execute/完整收集 → 时间准入 → prepare 一次及完整保全 → 固定八 train candidate → 唯一 train seal → 固定八 eval candidate → 完整报告。当前资源忙的原前置拒绝仍保留；本文没有把排队、源码完成或静态容量测量写成科学成功。
