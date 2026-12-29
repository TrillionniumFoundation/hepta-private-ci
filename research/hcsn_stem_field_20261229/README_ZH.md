# HCSN 干细胞审计与直接权重编辑：实际交付

日期：2026-12-29（America/New_York）。

源码执行基线固定于 `4d328bcbf01400e869a8cb0206411a577e471ec0`；
主线增量审计截止 `08224d23147d45716c604c9da0f314483bba46b7`
（2026-12-29 09:37:28−05:00 的提交）。

**本轮已实际构造并修改一个有限HCSN干细胞数值原型，完成CPU、真实HIA、
真实GPU和现有Rust细胞消费者的对照。它目前是可执行基座构件，尚未成为
具备开放语言、全模态、多应用电脑及手机任务闭环和自主RSI能力的foundation model。**

## 1. 已交付内容

- CPU明确赋权的共享动态核：四个双状态renewal通道、十二个低通记忆状态、
  26维特征、11种四维角色读出、1,144个实际存储系数。
- 固定祖先、共享base/role增量与图度量的累计等式约束编辑器；实际权重
  残差检查、旧角色保护、冲突拒绝、候选身份检查和进程内原子采用。
- 独立的 26→27→28 维特征增长版本，实际系数 1,144→1,188→1,232；
  编入观测过期和执行时间不足两条明确规则，并保存完整新权重与旧域保持条件。
- 实际执行不同读出的分化接口、十一种角色快照，以及七个独立scope的
  状态分裂产物。它们不等同于生产细胞的分区迁移或已经形成通用器官。
- HIA Core v9直接生成的三个原生数值核；CPU生成权重只在GPU上做推理测试。
- 现有Population JSON精确导出与真实`CellHeadV1`读出；旧请求保持旧头。
- 原始 Event 经真实 SharedEncoderDriver/Owner、HIA 状态推进和 CellHead
  的外层持久化桥接；54 个独立 scope 在新进程恢复后继续处理下一事件。
- 实际前后权重、冻结协议、原始日志、执行身份、数值结果和可复现脚本。

入口：[源码说明](../../tools/hcsn/stem_cell_20261229/README.md)、
[架构与设计](DESIGN_ZH.md)、[实际权重](evidence/weights.json)、
[四份实际权重的集中读取](weights/README_ZH.md)、
[基础执行证据清单](evidence_manifest.json)、[全阶段交付索引](DELIVERY_INDEX.json)。

## 2. 实际任务结果

新规则明确将Decision和ActionProposal的OBSERVE不确定性系数从1写为2。
CPU求解器只接收角色、坐标基与指定算子，不接收行为验收案例。
下面的27个案例由开发者预先指定，属于有限结构化控制验证，不是外部盲测。

| 项目 | 编辑前 | 编辑后 |
|---|---:|---:|
| 原18个历史风险任务 | 18/18 | 18/18 |
| 新9个高不确定性观察要求 | 0/9 | 9/9 |
| 满足新目标的总案例 | 18/27 | 27/27 |
| 其他9角色最大权重变化 | — | 2.444454847215818e−15 |
| 累计约束最大实际残差 | — | 2.571189233147918e−15 |

分别去掉ready_0读出、16秒风险记忆读出，历史任务均降到9/18。
这说明这两条通路在当前任务中有因果作用；没有据此宣称全部双状态、
全部三时间尺度或更大参数主干均优于更小模型。

来源：[冻结协议](evidence/protocol.json)、[CPU结果](evidence/cpu_result.json)。

![有限任务与实际数值执行](figures/qualification.png)

## 3. 实际数值执行

| 后端与执行范围 | 实际结果 |
|---|---|
| CPU独立回归 | 42项通过，3.534秒；包含独立ODE、编辑事务、冷恢复、导出与坏数据拒绝 |
| HIA完整27案例、前后两模型 | 108/108事件动作与CPU一致；状态最大误差1.9501874398697439e−7，头输出1.56072507390137e−7 |
| HIA专项整数资格 | 15,504状态分量与独立任意精度整数参考逐位一致；512步最大F64差3.2981871320725276e−6 |
| AMD890M、float64、前后两模型 | 108/108事件动作一致；最大头误差2.220446049250313e−16 |
| AMD890M、float32、前后两模型 | 108/108事件动作一致；最大头误差1.0721450571793412e−7，最大时钟误差1.5258789076710855e−6秒 |
| 现有Rust Population消费者 | 108真实特征行×6输出=648项Q24整数精确一致；2版head digest一致；旧请求保持父头 |
| Pocket4 隔离 X11 表单 | HCSN/HIA 输出 OBSERVE→ACT；3 个真实键鼠命令完成输入和提交；独立界面收到 24 个按键事件与准确文本 |

GPU执行环境为AMD Radeon 890M、PyTorch 2.13.0+ROCm7.14.0。四组执行均在
inference_mode下进行，requires_grad和grad_fn检查为空，optimizer/backward为0，
原权重始终未变。216是前后模型、两种dtype合计的事件对照数，不是216个独立任务。
float64和float32预算分别为1e−10与3e−5，相对容差均为0。GPU结果绑定实际脚本
与实际上传输入；远端并没有独立审阅整个源码仓库。

HIA专项资格实际调用516次renewal、10次dense readout和257次lowpass。
HIA编译器为`Hepta@11ce24d78c5e75c00005b2ce5b2dc01227f2f5fc`，ELF摘要为
`7ced68bc184b54839708d65b471b3f003ce2a3efc637ef14469635bed77be529`。
解析通道、指数与系数仍在host上计算，状态更新和点积实际在HIA机器码中运行。
这些执行数据不扩大为整个语言的安全性或后端精化证明。

Rust消费者来自固定主线的三个完整原版crate，在隔离构建中编译，未使用假依赖；
没有运行整个workspace验证。219次实际进程包括2次Install、108次Open、
108次Evaluate和1次旧请求复查。源权重代次0/2与encoder代次1分别记录；
读出编辑不改变encoder。HCSN状态仍在外部宿主，Agentd尚未采用该状态核。

来源：[42项测试](evidence/unit_tests.txt)、[HIA专项结果](evidence/native_kernel_result.json)、
[GPU原始结果](evidence/gpu_result.json.gz)、[GPU远程回执](evidence/gpu_receipt.json)、
[Rust结果](evidence/population_result.json)、[完整Rust请求](evidence/population_commands.json.gz)、
[Rust构建](evidence/rust_build.json)。大体积原始JSON采用gzip无损保存，解压摘要
同时记录在证据清单中。

## 4. 本轮修复的问题

### 现有 artifact owner 的实际发布与冷消费

两份实际构造的 Population payload 已通过现存 `DatasetIndependent` admission、
真实 artifact owner/publisher 发布，并在退出发布进程后，按独立保留的签名收据
冷加载。真实 Population 消费者安装的是 loader 返回的权重字节，108 行、648 项
整数输出全部一致，110 次使用前 registry 校验通过。篡改的 payload 和签名副本
分别在消费前被拒绝，消费者调用均为零。

这是同一套冻结案例经过另一条完整接入路径的验证，不能与上一节相加，声称新增
了 108 个独立任务。隔离探针采用新建的测试 authority，没有改变生产 policy 或
live selection；未伪造 dataset、optimizer 或训练步数。当前 HCSN 状态推进仍在
宿主，完整 stateful CellKernel、十一角色 typed adoption 与 Agentd next-use
仍需独立接通。

来源：[实际发布与冷消费报告](constructed_artifact/REPORT.md)、
[结果](constructed_artifact/RESULT.json)、
[按明确清单打包的复现材料](constructed_artifact/qualified_public_package.zip)。
包内仅包含清单列出的源码、公开验证材料与数值证据，不包含私钥、seed 或原始
owner store。

### 已修复的实现与验收问题

独立审查发现并修复了角色只改标签、候选同权重但身份错绑、采用后的候选对象
别名、源摘要采样过晚、父模型基线未进入采用条件、NaN/空迹线可能错误通过
比较门等问题。最终回归覆盖了这些真实失败模式。

v1、v2是开发阶段历史运行；最终v3在修复后的源码上执行。旧结果没有倒签为
新代码的验证。最终输入在源快照前后不变的情况下生成，实际权重、协议、脚本、
GPU回执与Rust重放之间的摘要已经核对。`just fmt`按仓库规则执行，退出0；
默认格式器报告本次修改路径没有需要处理的文件，不等于对全仓做了格式检查。

来源：[独立审查](CONDITIONAL_THEORY_REVIEW.md)、[格式命令回执](evidence/format_receipt.json)。

### 原始事件、有状态编码与冷恢复

后续接入从原始六字段 Event 开始，完整运行 HIA 状态更新、现有
SharedEncoderOwner、真实 CellHead 和 FileAnchorWitnessStore。两进程处理
54 个独立 scope，共 108 次推进与持久 ACK。恢复后的完整状态、26 维特征和
44 个 HIA 输出，与不中断运行逐位相同；54 个续算结果均不同于从初态重算。
648 个 CellHead 整数输出全部一致，七个身份/状态/anchor 负控被拒绝。

最初严格比较发现两个 JSON 回执值有 1 ULP 漂移。仅在独立 harness 启用
真实 serde_json 的 float_roundtrip 后，使用新 owner 按原协议完整重跑通过；
失败记录一并保留。既有生产源码、旧 owner 和 v3 17 个 Python 文件未改变。

这闭合了开放 SharedEncoderDriver 与外层 checkpoint/witness 的研究接入。
生产 sealed CellKernel、CellOwnerJournal 的 HCSN codec/replay、完整生命周期
及 Agentd 采用仍未实现。来源：[完整状态接入报告](stateful_owner/REPORT.md)、
[结果](stateful_owner/RESULT.json)、
[原始事件与持久状态的独立复核](STATEFUL_OWNER_REVIEW_ZH.md)、
[明确到生产文件和类型的后续补丁设计](stateful_owner/SEALED_KERNEL_PATCH_DESIGN.md)、
[按清单保存的原始事件、状态和调用证据](stateful_owner/qualified_public_package.tar.xz)。

### 新增有限电脑效果验证

冻结的实际 HIA 候选权重已在 Pocket4 新建的独立 Xvfb 显示中执行。模型先观察
显式表单元数据，再决定 ACT；预定义执行程序经真实 X11 按键输入文本并提交，
独立 GUI 进程记录结果。同一首事件的父模型反事实是 ACT。来源：
[完整电脑效果报告与截图](desktop_effect/REPORT_ZH.md)、
[独立复核](DEVICE_EFFECT_REVIEW_ZH.md)。

这是一项明确 UI 合同的效果接入。原始屏幕语义、多应用开放任务、手机执行和
生产 Agentd 采用仍未由它验证；没有修改模型来迎合该测试。

## 5. 架构判断与原目标差距

### 旧算子锁定后的有效增长

新增两个有类型的元数据特征：观测年龄超过两秒，以及动作耗时上界超过剩余
时间。第一条给 OBSERVE 加 2，第二条给 WAIT 加 4，仅修改 Decision 与
ActionProposal 的新增列；全部旧系数逐位保留。新特征在整个 legacy 输入域
严格为零，保护依据来自接口合同，未用有限旧样本代替全域证明。

两代分别保持原 27/27 案例；新规则通过 48/48 和 72/72 个预设网格配置。
这些配置分别只有 24、6 个不同终态特征，新增知识实际为两条规则，不能相加
说成 120 个独立任务。真实 HIA 读出执行 330 次，14,520 项整数与独立参考
逐项一致。新增元数据谓词仍由 CPU 计算，27/28 维生产 encoder 的代际升级
尚未由本项验收。

来源：[特征增长完整推导与结果](feature_growth/REPORT_ZH.md)、
[CPU 结果](feature_growth/result.json)、
[HIA 读出结果](feature_growth/hia_readout_result.json)、
[完整权重与复现包](feature_growth/qualified_public_package.zip)。

### 基座选择与剩余工作

后续采用稳定共享HCSN事件核、多尺度记忆、现有可寻址事实记忆、角色增量和
版本化编辑器。这个选择有当前工程证据支持；尚无全候选同预算比较证明其全局
最优，也不能把三档0.1B/0.5B/1B权重的成功展开当作通用语义能力。

当前main已有七个CellFamily、十一角色、typed V2绑定与部分运行时更新边界。
普通artifact的DatasetIndependent也已有无数据构造路径。完整自编辑仍需对接
construction provenance、后继bundle、生命周期、Agentd owner和不同run的
真实next-use；不能把某个Cell接口的修订当作整条RSI链路已经接通。

完整要求与证据分别见[架构审计](ARCHITECTURE_AUDIT_ZH.md)、
[细胞需求](CELL_HIA_REQUIREMENTS_ZH.md)、[接入计划](DIRECT_CONSTRUCTION_ADMISSION_ZH.md)、
[一手权重编辑研究](WEIGHT_EDITING_RESEARCH_ZH.md)。

固定主线增量另见[main a73eafa 复核](MAIN_DELTA_a73eafa_ZH.md)。
最终截止增量另见[main 08224d2 复核](MAIN_DELTA_08224d2_ZH.md)：新增17个提交、
130条净变化路径，所用生产接口未变。新视频V2的有限未来帧候选优于复制末帧，
但MLP聚合误差更低、梯度更新时间更短；视频V2使用CPU AdamW与反向传播，
属于上游另一项研究，不能转记为本轮直接赋权或完整跨进程恢复成果。
fixed-gain linear/guarded候选仍因lowering_refinement超时而未执行native用例，
其资格与本轮固定renewal/readout ELF分别记录。
2,547 份命名文件、257 条命名分支均已逐行交付，详见
[完整清点表和方法](audit/HCSN_INVENTORY_METHOD_ZH.md)；这些清点不冒充逐份内容审读。

仍待闭合的核心包括：原始多模态语义表示、知识与程序到权重的丰富编译、
实际多模态解码、生产HCSN状态owner与迁移、开放任务及多应用电脑/手机结果闭环、
扩表示后的旧轨迹保持，以及强父模型和改进器在未来任务上的净收益。
本轮没有通用RSI完成证据，也没有连续40小时研究已经完成的记录；没有创建
定时续研任务或以长时间计算替代这些研究工作。
