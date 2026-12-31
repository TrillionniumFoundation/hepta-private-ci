# HCSN 基座研究：跨仓当前范围、证据与设计约束

审计日期：2026-12-27，America/New_York。

## 1. 本轮覆盖与结论

本文件补充主仓 HCSN / Hepta Cell 审计，单独检查 **Hepta、hepta-runtime、HeptaTorch、heptatrader、NDU、hepta-papers、hepta-paper 七个相关仓库**，避免组织级搜索的前 100 项被主仓占满。共保存 22 个按仓限定的搜索、七个当前 main 头、一个主动跟进的论文分支头，以及 20 个实质源文件的 Git blob 身份。机器可读记录见 [CROSS_REPOSITORY_INVENTORY.json](CROSS_REPOSITORY_INVENTORY.json)。主仓原生 Cell / Neuron 接口与 PFT V1 分片限制见 [CELL_REQUIREMENTS.md](CELL_REQUIREMENTS.md)。

**可支持的整体判断是：HCSN 已有真实神经状态、有限任务训练、直接权重求解、HIA 数值门与原生权重事务；这些组件尚未共同构成一个具备广泛语义能力、完成生产干细胞接入的 0.1B / 0.5B / 1B foundation model。** 跨仓工作提供了可复用的实现和必须保留的失败边界。直接生成一个大参数工件，只关闭“真实系数可构造、可存储、可加载、可执行”的问题；对 Cell 的任务能力、独立 NDU 收益与整套生命周期仍须分别给出证据。

本次是当前相关仓库的定点全文审计及搜索盘点，并非所有 GitHub 仓库、所有分支、所有归档的逐字审计。GitHub code search 只覆盖默认分支索引，单次上限为 25 个结果；“返回 0 项”不能推出全仓不存在。主仓引用数量的全枚举属于主审计工作，其引用数不计为本文件已阅读或执行的分支数。本次跨仓审计没有重新训练任何历史实验，也没有重跑报告中的 Rust、GPU、HIA 或市场试验。

## 2. 固定源码快照

下表的时间为 Git commit 时间（UTC），不是实验执行时间，也不是声称文件内容当天全部更新。

| 仓库 / 分支 | 固定 commit | Commit 时间 UTC | 与基座的关系 |
| --- | --- | --- | --- |
| Hepta / main | [e8e4620c38ddad64a57a8fc54aed027fb85b82b7](https://github.com/TrillionniumFoundation/Hepta/tree/e8e4620c38ddad64a57a8fc54aed027fb85b82b7) | 2026-12-26 01:11:04 | HIA 语言、编译、运行身份与 NDU 桥 |
| hepta-runtime / main | [ba4ff924efcf02d166394bf6da010631de2f4eac](https://github.com/TrillionniumFoundation/hepta-runtime/tree/ba4ff924efcf02d166394bf6da010631de2f4eac) | 2026-12-27 07:34:38 | 权重求解、工件补丁、HIA 门、故障恢复 |
| HeptaTorch / main | [3ad7ea11f6271fe800194dca3f2c2c562fc2c60c](https://github.com/TrillionniumFoundation/HeptaTorch/tree/3ad7ea11f6271fe800194dca3f2c2c562fc2c60c) | 2026-12-27 16:46:41 | HIA 张量执行与 Python 客户端 |
| heptatrader / main | [51bb798efd594d556bd13e6ba0c64b165986656a](https://github.com/TrillionniumFoundation/heptatrader/tree/51bb798efd594d556bd13e6ba0c64b165986656a) | 2026-12-26 03:14:31 | 真实预训练 DecisionCell 与受限专业化实例 |
| NDU / main | [419b467c6db6460959e4bf26c6089b1c17861c3f](https://github.com/TrillionniumFoundation/NDU/tree/419b467c6db6460959e4bf26c6089b1c17861c3f) | 2026-12-26 13:00:25 | 信用、直接编辑、独立验收与完整成本 |
| hepta-papers / main | [90a602cef330309a7c34638731a00a6df18a4597](https://github.com/TrillionniumFoundation/hepta-papers/tree/90a602cef330309a7c34638731a00a6df18a4597) | 2026-12-26 01:54:09 | 论文目录与分支指针 |
| hepta-papers / journal/jmlr | [da4625531ec6f317aaf05e4e8b8f50040b47a3b4](https://github.com/TrillionniumFoundation/hepta-papers/tree/da4625531ec6f317aaf05e4e8b8f50040b47a3b4) | 2026-12-26 22:12:30 | PFT 正文及复现材料的实际所在分支 |
| hepta-paper / main | [156938b3f0ddea97660409e7d3f01411839d4501](https://github.com/TrillionniumFoundation/hepta-paper/tree/156938b3f0ddea97660409e7d3f01411839d4501) | 2026-11-08 12:38:24 | 研究服务资源、租约与成本控制面 |

### 搜索结果必须按语义判断

| 仓库 | `HCSN` 返回项 | 精确短语 `"parameter field"` 返回项 | 解释及补充阅读 |
| --- | ---: | ---: | --- |
| Hepta | 0 | 0 | `DecisionCell`、`"stem cell"` 也为 0；实际 HIA README、当前实现索引、NDU 桥已读 |
| hepta-runtime | 7 | 1 | HCSN 有真实 ridge / trust-region / Bellman 实验；短语项只是 PARAMS ABI 普通字段。另查 E6 并读当前可执行参数依赖 |
| HeptaTorch | 25，上限 | 12 | HCSN 返回的是编码归档内偶然字符，不能算架构论文；短语项为 ABI 字段或优化器字段。`"Hepta Continuous"`、`DecisionCell` 均 0 |
| heptatrader | 0 | 0 | `DecisionCell` 返回 25 项上限，读真实 Laya Cell 和最新独立数值训练合同。普通 `stem` 多为文件名属性或 system 子串 |
| NDU | 25，上限 | 2 | HCSN 含研究审计与搜索清单，不能把清单副本计作新实验；PFT 两项为历史发现记录 |
| hepta-papers | 0 | 2 | main 为目录与导入清单；跟随目录进入 journal/jmlr 才读到 PFT 正文 |
| hepta-paper | 0 | 0 | 已读资源模型；它与复数 hepta-papers 是不同仓库 |

HeptaTorch 的搜索结果链接指向 `6d9b829d665494300e316f0a3742ab198c28f846`，与直接读取 main 得到的 `3ad7ea11f6271fe800194dca3f2c2c562fc2c60c` 不同。本文件显式保留这个索引滞后，不把旧索引的无命中扩大为当前完整树的不存在证明。没有解码庞大无关运输归档来制造“全量阅读”数量。

## 3. Hepta：HIA 应承担可检查的执行表示

[当前 README](https://github.com/TrillionniumFoundation/Hepta/blob/e8e4620c38ddad64a57a8fc54aed027fb85b82b7/README.md) 将 HIA 定义为有类型的抽象汇编与结构化 Core：检查控制流、类型、能力、所有权和借用资源，再生成机器码。当前源文件统一使用 `.hepta`。普通 `hia` 入口仍有 Python 宿主桥；若干显式选定的 native 组件已经承担真实功能，不能由此概括整个编译、持久化、服务和部署均已完全原生。

[CURRENT.md](https://github.com/TrillionniumFoundation/Hepta/blob/e8e4620c38ddad64a57a8fc54aed027fb85b82b7/docs/CURRENT.md) 明确区分源码、cold、native、Worker、Rust MCP 资格。历史成功绑定具体 Hepta / Runtime 配对，后续 commit 或新选择必须取得自身证据。因此基座的 HIA 接口至少要绑定输入/状态/输出 ABI、源码与实际加载镜像、参数 manifest、精度及代际；存在 HIA 文件不等于该模型的 HIA 路径已经执行。

实际 [hia_ndu.py](https://github.com/TrillionniumFoundation/Hepta/blob/e8e4620c38ddad64a57a8fc54aed027fb85b82b7/hepta/hia_ndu.py) 调用原 Rust NDU 算法，输出是建议。源码的有限规划入口包含显式图、未来成本、generation、预算与 literal abstention；超过完整见证容量会拒绝。它不是未知环境学习器，也不是从标量 utility 自动产生任意神经网络权重的接口。

**设计约束：** 首先让 HIA 表达确定的参数读取、状态推进、有限输出与编辑边界，再做 Python / 原生双路径一致性和真实加载验证。HIA 的类型/能力语义可以让 ACT、LEARN、VERIFY 的数据和权限分离，但不能替代表示能力或独立科学验收。

## 4. Runtime：直接编辑已有强基础，必须修改实际被执行的张量

### 4.1 受限直接求解已经存在

[原生 trust-region 工作](https://github.com/TrillionniumFoundation/hepta-runtime/blob/ba4ff924efcf02d166394bf6da010631de2f4eac/experiments/weight/native_trust_region_20261105/README.md) 是冻结特征上的 F64 近端加权最小二乘，多个 head 共享一个联合 L2 约束；F32 落盘后重新验证实际字节距离。它支持无需梯度下降的有限头编辑，但不证明冻结表示足够、任意知识可写入，或多次补丁的累计漂移受单次半径自动控制。

[ridge QR 资格](https://github.com/TrillionniumFoundation/hepta-runtime/blob/ba4ff924efcf02d166394bf6da010631de2f4eac/qualification/ridge-qr-20261204/README.md) 修复极小正则在 Gram 对角加法中消失的数值问题，使用中心化增广 QR 保留惩罚和 anchor。其实际 HCSNPen 冻结特征案例是数值压力资格，不是新的独立质量收益。新基座若使用闭式头求解，应保留条件数、残差、实际 F32 约束与保护子空间检查。

[native Bellman 资格](https://github.com/TrillionniumFoundation/hepta-runtime/blob/ba4ff924efcf02d166394bf6da010631de2f4eac/experiments/weight/native_bellman_20261105/QUALIFICATION.md) 保留真实 Rust MCP 重放与有限 DAG 比较。把相同已暴露世界迁到 native 执行，不能计为新的独立 holdout 或模型改善。

### 4.2 当前 E6 发现：存储元数据更新可能完全不改变推理

当前 [E6 dependency preflight](https://github.com/TrillionniumFoundation/hepta-runtime/blob/ba4ff924efcf02d166394bf6da010631de2f4eac/tools/wsp-quality/e6_dependency_preflight_v1/README.md) 识别了与本次“直接填权重”直接相关的缺口：联合 renewal 工件同时存 raw、physical、generator 和 transition tables，但部署 NumPy consumer 读取缓存的 tables 执行转移。只修改 raw 或 physical，不重建派生表，可能让可执行函数逐位不变。

固定 profile 为 31 个内部 grid 节点、33 个状态、43 维 public features、85→48→4 head、12 个转移上下文。head-only 修改可继承逐值相同的 core；raw-led 物理修改必须实际重建并核对 8 个物理量、3 个 33×33 generator 和全部 12 个 33×33 transition table。保存 JSON 声称通过、或字节摘要变化，都不能替代这一计算。四场景资格保留 raw-only 拒绝和实际重建结果，质量仍未证明。

[依赖范围论证](https://github.com/TrillionniumFoundation/hepta-runtime/blob/ba4ff924efcf02d166394bf6da010631de2f4eac/tools/wsp-quality/e6_dependency_preflight_v1/DEPENDENCY_SCOPE.md) 进一步强调：可执行投影不同也不必然改变动作或改善效用；改动可能不可达、相互抵消或数值无影响。该 guard 还没有接入 coordinator 的写生命周期或注册 runtime service。

**对新基座的要求：** 每个计入容量的 tensor 必须对应实际 consumer；同时报告 stored、reachable、每次 active、编辑过、从数据 learned 的数量。若使用四维 field，每个单元必须可由允许的坐标选择，运行时必须确实读取它；仅凭 manifest 列出 1B 个数不能证明有效模型容量。解析生成器自由度应单列，不能把重复采样的规则误算为 1B 个独立学得事实。

### 4.3 编辑事务已有故障恢复，规模与权限边界仍不同

[failure_recovery_v1](https://github.com/TrillionniumFoundation/hepta-runtime/blob/ba4ff924efcf02d166394bf6da010631de2f4eac/tools/wsp-quality/failure_recovery_v1/README_ZH.md) 记录 13 项真实故障资格，包括持久 prepared 日志、只读父快照、单写者锁、MCP 子进程死亡、发布窗口 SIGKILL 后新进程恢复、冲突拒绝与重复恢复。其工件是 147 个 F64 head 坐标，共 1,656 字节，不是整个网络 checkpoint；HIA 承担数值门，宿主仍承担锁、日志与发布恢复。

因此可复用这些事务原则，但大体积 chunked checkpoint 的 streaming 验证、原子目录发布、内存映射身份、跨代状态恢复与完整回滚要取得自己的证据；小 head 的资格不会自动覆盖 4 GB 参数集合。

## 5. HeptaTorch：可作为 HIA 数值后端，不能视为基座能力证据

固定 main 的 [README](https://github.com/TrillionniumFoundation/HeptaTorch/blob/3ad7ea11f6271fe800194dca3f2c2c562fc2c60c/README.md) 声明当前开发源有 4,433 个 HIA 函数、64 个 typed units，持久原生 CPU 进程执行已实现域内的张量算术、梯度、存储、alias 与 mutation，并有对应冷构建和固定测试记录。同时完整子系统合同的生产资格仍为空，六阶段 baseline 表列完整合同 0/17 闭合。

这些实现可以支持后续 F32 / F64、张量视图、存储、线性头与 CPU 验证移植；当前库的特定 dtype / rank / client / image 组合须保持一致。不能将“存在 PyTorch 兼容项目”写成所有算子、所有规模已满足，更不能将后端测试算为 HCSN 预训练或 NDU 能力提升。本文件没有发现可直接接管的新 HCSN foundation checkpoint；搜索边界见第 2 节。

## 6. heptatrader：真实干细胞替换需求比四标量原型更强

[Laya DecisionCell README](https://github.com/TrillionniumFoundation/heptatrader/blob/51bb798efd594d556bd13e6ba0c64b165986656a/research/neuron_learning/laya_cell/README.md) 记录严格加载的 **321,908,995 个预训练参数**，初始 profile 冻结 base，只在既有 scorer 层增加 2,313 个低秩系数，最多改变 3,840 个有效权重坐标。初始 action head 未训练且不连接订单。必须区分这个真实预训练基座与早期 562 参数 MLP，也不能把 README 的初始 profile 当成所有后续研究配置。

该实例的需求包括冻结 encoder/tokenizer 身份、zero-delta 完整 forward 保持、真实数据截止时间、未来观测前冻结输出、缺失/迟到/censoring、同输入同预算 parent 比较，以及由 canonical Model owner 决定采用。预测 Brier / CE 收益、实际执行收益、风险与真实交易权限不是同一指标。

最新读取的 [A15 数值训练合同](https://github.com/TrillionniumFoundation/heptatrader/blob/51bb798efd594d556bd13e6ba0c64b165986656a/research/wsp_original32_scorer1_20261222_a467/a15_numeric_training/README.md) 已在真实六张 F32 因子上资格验证完整 AdamW 事务：失败后恢复参数、梯度、requires_grad、generation、参数组和 optimizer moments，后续成功更新与未发生失败的参考一致。两组各 2,379 个因子参数的合成事务试验没有调用 encoder、tokenizer、head forward 或市场标签，也未执行完整 v8 训练。它说明推理容器与训练容器的参数身份/mask/状态恢复必须分开验证。

**对 HCSN stem 的实际含义：** 四个已结构化标量的解析控制场可以先服务已定义的数值任务，但没有覆盖现有 Laya 的文本输入、完整 encoder 表示与预测接口。若要宣称替换其基座，必须提供同输入和预算下的真实对照、任务头/adapter 迁移、完整 preprocessor/tokenizer 或明确的新输入合同，以及同样严格的未来独立评估。不能用更大的数值网格绕过这项能力缺口。

## 7. NDU：表示可达、根效用和完整费用必须一起评价

当前 [NDU 组织研究审计](https://github.com/TrillionniumFoundation/NDU/blob/419b467c6db6460959e4bf26c6089b1c17861c3f/research/ndu_joint_edit_20261226_27ca91/NDU_ORGANIZATION_AUDIT_AND_RESULTS_ZH.md) 保留了真实直接编辑、BP、混合、表示增补及独立验收成果，也明确没有建立任意网络/环境的一般 BP 替代或稳定同质量全费用优势。本文件阅读该保存审计，不将其引用的每个原实验说成本轮重新核验或重跑。

与基座最相关的已知反例是：固定特征代理可被解到很低残差，实际旧/新联合 TEST 仍失败；局部更新或抽象动作表在原共享参数类中可能不可实现；对不可达状态的权重变化不改变根效用；正确梯度的大幅端点更新也可能降低递归效用。审计还区分完整冷启动速度与 controller 内部时间，避免用框架导入成本夸大算法本体优势。

这要求新基座至少保留三种对照：紧凑解析规则本身、相同输入的冻结 parent / 简单基线、同精度同预算的已知直接求解或训练方法。验收对象是实际落盘权重产生的完整行为与总成本。解析规则和插值表的一致性是数值自洽证据；它不是独立任务收益或普遍知识的证据。NDU 接口应接真实 outcome / credit / candidate / independent evaluation / adopt-or-reject 闭环，不能只把模型某一通道命名为 utility。

## 8. PFT：必须读实际论文分支，并保持理论对象一致

main 的 [catalog/papers.yaml](https://github.com/TrillionniumFoundation/hepta-papers/blob/90a602cef330309a7c34638731a00a6df18a4597/catalog/papers.yaml) 将 `LLM_theory` 指向 `journal/jmlr`。本次跟进该真实分支，固定 `da4625531ec6f317aaf05e4e8b8f50040b47a3b4`，读取 [main.tex](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/source/main.tex)、[Framework](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/source/sections/02_framework.tex)、[Conclusion](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/source/sections/07_conclusion.tex)、[复现说明](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/REPRODUCE.md) 和 [paper.meta.yaml](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/paper.meta.yaml)。主线目录原始导入的文件数和日期不代表当前论文源码规模；该分支最新 commit 涉及别的论文，也不代表 PFT 正文当天重新完成实验。

正文的对象是明确训练问题：完整状态包含可变参数、optimizer memory、data context，下一步由事先选定的 action 与声明的 minibatch law 驱动。field map 在评价前固定，其坐标有可测含义；backward value 表示未来训练成本。参数空间 intervention penalty 与实测计算成本分开记账。低维投影是否闭合、隐藏状态遗漏、系数估计误差、非线性 value transfer 都须纳入控制论证。

复现材料包括固定预训练特征上的因子/adapter 实验，以及独立声明的 whole-backbone GPU 实验；保存结果重聚合和新训练明确分开。该理论没有给出“凭通用知识写入任意大模型所有权重即可获得 foundation 能力”的构造。

**本次可用的方法论：** 明确有限任务状态与 field 坐标；把可控权重子空间、生成规则、误差和预算写入合同；实测前向与独立 value residual；按实际成本决定更细分辨率是否值得。四维 lattice 是一种工程表示选择，除非另行满足论文的状态、控制、闭合和 value-transfer 条件，不应直接标为完整 PFT 学习器或全局最优解。

## 9. hepta-paper：资源连续性与科学闭合分开

单数仓库的 [RESOURCE_MODEL.md](https://github.com/TrillionniumFoundation/hepta-paper/blob/156938b3f0ddea97660409e7d3f01411839d4501/docs/control-plane/RESOURCE_MODEL.md) 描述资源向量、prepare/finalize、租约与 fencing、未知用量保守记账和恢复。它明确资源 allocator 不选择科学内容，不验证研究结论；文档中的本地 Node governor 只是较窄的 in-process admission 子集，不能把源级计划当作完整 durable allocator 的生产资格。

对长时间研究的约束是保存实际执行身份、日志、费用、checkpoint、失败与重启边界。已分配资源、任务仍在运行或完成一定时长，都不会自动关闭能力与集成 blocker。没有为本轮创建定时“续研”任务；这项文件审计也未代用户执行任何交易、账户变更或资源服务部署。

## 10. 跨仓要求落到当前基座的闭合条件

| 要求 | 已有可复用依据 | 新基座必须补出的证据 |
| --- | --- | --- |
| 参数确实驱动执行 | Runtime E6 依赖审计 | 每个 tensor 的 consumer、形状/owner/category、可达性与实际读取；派生数据改动须重建 |
| 编辑数值稳定 | Runtime ridge QR / joint trust region | 真实落盘精度下残差、保护约束、有限性与 no-op |
| 状态与权重代际相符 | Cell state 合同、A15 generation 恢复 | snapshot 同时绑定模型 identity 与 generation，拒绝跨代静默恢复 |
| 大工件真实完整 | 主仓 PFT V1 及本轮 V2 writer | 逐块实际 scalar、offset、长度、hash、≤64 MiB、缺失/重复/重叠拒绝、一次完整验证后受控 mmap |
| HIA 实际执行 | Hepta 当前 source-pair / cold / MCP 合同 | 当前模型核的 HIA 真实构建、加载、状态/输出逐例对照 |
| 专业化后保持能力 | Laya prospective / matched-parent 方案 | 同输入数据与预算的 parent、简单基线、旧任务和未来独立评价 |
| NDU 真闭环 | NDU 原始结果与反例 | 实际 outcome → credit → candidate → 独立评价 → 采用/拒绝 → 下一代冷用 |
| PFT 方法落地 | 论文完整状态、field/value-transfer | 可测 field 语义、隐藏状态误差、控制空间、数值/统计残差与完整成本 |
| 故障可恢复 | Runtime 147-word 故障注入资格 | 大 checkpoint 的原子发布、父代保护、未知状态拒绝与新进程恢复 |
| 规模带来实际价值 | 无跨仓材料自动证明 | 紧凑规则、smoke、0.1B、0.5B、1B 同任务比较；报告改善、无改善与读取/存储费用 |

本轮跨仓材料支持优先构造**边界清晰、实际 HCSN 状态核驱动、可独立编辑和回滚的数值 stem 原型**。它提供 Cell 研究用的基座候选，并允许逐个关闭真实接口和质量缺口。要称为新的通用 foundation model，仍需共享表示、任务迁移、独立数据能力与生产生命周期的进一步证据；本报告没有把这些未完成项改名为已闭合。
