# 固定 main 的三个 foundation 依赖：补充正文审阅

## 结论与覆盖范围

已按新增明确授权，从正式 GitHub connector 只读取回固定 main `0b508458f7fa0d5b6ac3345eae5100e21929410f` 的三个指定源码：`tools/hcsn/foundation_20261227/{compact.py,model.py,program.py}`。三件共 **33,435 B、674 行**，正文全部阅读；每件 Git blob SHA 和 SHA256 均独立按完整字节核对，SHA256 与既有 budget/compact manifest 的原 source pin 相同。只有三次固定文件只读请求，0 Git 写入、0 H、0 候选导入/执行、0 模型/native/Rust/CI。

这关闭了先前报告中这三个**未变依赖的正文缺口**。原 `runtime_hia_main_0b508_remaining_v1` 和 `runtime_hia_latest_hia_main_f62e010_v1` 均保持原字；原 **176 个变更正文＋9 个未变补充正文** 的统计不重写。合并时应表述为上述原范围，再加本次 **3 个未变依赖**，不是新增三个 main 变更，也不是全仓或最新 HEAD 审计。

三文件支持的真实能力是：把四个有界数值坐标映射为十四个事先声明的数值字段；从受验证的 F32 checkpoint 读取程序系数或格点；按需调用独立 CPU HCSN 相位适配；用本地模型身份保存/恢复状态及头权重。**没有发现这三份原字足以推翻既有固定有效输入测试的确定矛盾；但它们没有闭合四模态 encoder→400 state→全 NDU 反传→HIA Runtime owner 链。**

## 1. 三个文件不是同名的 direct_stem

| 文件 | 字节 / 行 | 完整 SHA256 | 本次读到的角色 |
|---|---:|---|---|
| compact.py | 12,584 / 232 | 4fd485899506d38ce8f35cd2080a186d55eeb1c179dcf06212a255327f87a5fa | 持久化 1,438 个 F32 系数，直接执行固定数值程序 |
| model.py | 12,591 / 248 | cd2572443d641e6f25f21bed336b62f7092391b8de53906c6587036fdcb0159a | 格点插值、显式状态、头权重、本地 Q24 投影 |
| program.py | 8,260 / 194 | d27c7b6571ca36094a1cfaab5feb14cf2f239966c021a359c893332893785d3c | 数值规则、格点规格和分块编译 |

它们不同于先前已读的 `direct_stem_20261227/program.py` 和 `direct_stem_20261227/upstream/model.py`，本次没有用同名文件代替缺失依赖，也没有混同两状态事件模型与这里的三状态 `x/v/b` 相位模型。

原目录缺正文的事实保存在 `PREREQUISITES.original.json`。随后新增授权下三次成功返回原件在 `fetch/`，其完整 base64 正文已解码为 `canonical/`；`FETCH_RESULT.json` 的“pending”只表示取回当时尚待语义阅读，最终阅读范围见本报告和 `READ_LIST.json`。

## 2. 输入、参数、输出及成本

`program.coordinates` 接受最后一维为4的有限数值数组：signal/target∈[-1,1]，uncertainty/budget∈[0,1]。但两个实际 `field` 方法进一步只接受精确 shape `(4,)`，一次评估一个事件。这里的 target 是控制任务公开的设定值，不是四模态私有评分目标接口。

七个 family 为 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN，十一种 role 名称映射到这些 family。没有 Text/Image/Audio/Video 模态数组或 TIAV/TAIV 转换。十四个输出固定为 drive、boundary_logit、belief_score、innovation、forecast、running_utility、uncertainty、budget_gate、continuation、verify_margin、learn_gate、act_score、communication、abstain_score。

`CompactProgrammableStem` 实际从五个已验证 checkpoint tensor 读取：family coefficients 35、shared coefficients 20、crease parameters 9、role heads 1372、cell profile 2，总1438；默认非零163与旧 manifest 一致。每个 family/event 的声明系数上界为232。参数持久化 F32，field 使用 Python float / NumPy F64 算术并返回14个F64值；它不等同于原 F64 实数公式的逐位结果。

`compact.field` 真的使用存储的系数，没有调用 `knowledge_field` 作为隐蔽前向。其两个 ReLU 在默认权重下给出 `abs(target-signal)`，分别合入 verify、learn、abstain 三条；十四维头矩阵再作用到完整输出。共享系数和 family/crease 数组设为只读，头矩阵是明确允许本地替换的部分。显式 override 的名称被记录，不能称作未经修改的默认模型。

`program.fill_weights` 则把同一设计规则在张量格点上计算并存为F32。一次 fill 临时求值块最多16384个顶点；外层按物理 chunk 写入。这是直接赋值规则的物化，不是增加独立语义知识。0.1B/0.5B/1B的容量是格点参数个数；不能把它表述为这些数量的已训练语义能力。

## 3. 格点路径的精确范围

`StructuredStem.field` 在 signal、target 两轴分别取4点局部三次 Lagrange 插值，在 uncertainty、平方网格 budget 两轴各取2点线性插值；最多 `4×4×2×2=64` 个顶点，每顶点14个数，随后同一 crease/head 操作。其声明单 family/event 系数读量为1103。

**这些三次插值权重不是一般的正概率核。**例如等距四点在中间两点的中点，四个 Lagrange 权重为 `(-1,9,9,-1)/16`。这是插值公式的直接代数例，不是运行候选所得的新数值结果。它说明即使权重和为1，也不能把这一读取操作当成正转移概率、借用 NDU 正核单调性/CFL 定理。若未来价值控制接线需要正核，须独立指定映射并证明相关条件，不能重新命名此插值来满足门限。

`AnalyticStem` 是直接调用 `knowledge_field` 的另一基准；compact 是F32程序参数的直接计算，lattice是F32采样场插值。三者数学目标有明确对应，但舍入、插值和调用路径不同。本文没有重新求误差、跑模型或提升既有资格范围。

## 4. 真正执行了什么 HCSN，什么没有执行

`StructuredStem.step`（compact 继承）先计算14个字段，再把 field[0] drive 与 field[1] boundary_logit 送入 `HCSNCell.step`；状态是 `x/v/b`。返回同时保留输出、family、model_digest、generation，并明确 `executed_external_action=False`。

复读已有 `hcsn_adapter.py` 可确认此适配器指向仓库的 `MovingImplicit/MovingPhase`，其 describe 明写 Python/NumPy/SciPy CPU reference。它不是本次新增的 HIA/native kernel，也不提供权重训练或反向接口。其 reset-corrected Risk 字段不能混同 NDU C0 的系数/风险定义；phase 没有硬 reset 事件。

更具体地，已审 budget-controller 的新 candidate 每 tick 调用的是 `base.field("CTRL",public)`，再以显式 horizon 系数和因果 velocity EMA 构造命令；同批 `parent_compact` 调用 `StemController(base,False)`，同样走 field。**这两个 budget arm 没有在每 tick 调用本文件的隐式 HCSN step**。另一个 `StemController(...,True)` 才有 actual/shadow 两条相位调用。旧实录的控制成本和胜负可继续按其实际 arm 解释，不应把该 budget 比较改写成新的 implicit-kernel 或 NDU 学习验证。

## 5. 不能直接作为全局 NDU 的字段

源码已明确：belief_score 是 logistic score，不是经校准的 posterior；running_utility 是局部平方误差设计，不是完整全局 NDU；act/abstain 是未归一化 score。field 没有费用账本、真实硬模态评分、共同 C0 law 或 action/context CE 计算。

一个直接域差异：CTRL 的公开坐标 `(-1,1,0,1)` 在所声明盒中，running_utility 公式约为−2.8；这是源码公式代入的量级说明，未执行程序。它不在新 NDU 名义 `[-2/5,1]` 盒中。因此 role 名称 `Value→CTRL` 不能充当递归 NDU admissibility。需要声明新的域映射/目标含义；不能静默 clip 后声称目标未变。

这些文件也没有 `pullback/backward/VJP` 实现。全部 field 都是 NumPy/math 前向，头更新是显式替换或外部写入，不是已有 joint NDU 反向链。两 ReLU 的拐点、插值 stencil 分支、Q24量化和以后任何 hard codec 边界都须独立规定导数/不可微范围，不能从 finite 输出推出可微。

## 6. 本地状态、头权重和持久化边界

`model_digest` 是原 manifest 的 SHA 加上当前 little-endian F32 头字节再 hash。snapshot/restore 联合检查该身份和严格整数 generation，因此头变化后的旧状态不能直接恢复。`load_heads` 在完整字段集合、精确7×14×14形状、F32有限值、base与新 digest检查完成后才更新 heads/generation；它明确允许较旧 generation 的**本地研究回滚**，不是生产单调 admission 或质量批准。

两项需要在生产 port 中正面补足，而不把旧实验追认为完整生产合同：

- checkpoint 的 compiler hash 只核该 compiler（compact或program）。完整转移还依赖 model、program、artifacts、hcsn_adapter 和其物理 solver。已有研究 freeze 会列这些源的 hash；单独加载 stem 不等于验证了全部传递依赖。未来 Runtime admission 须绑定整个明确 closure。
- `save_heads` 只有 exclusive text write，没有 file/directory fsync和完整 durable回读；snapshot 是返回的Python字典，亦不是归档收据。新的生产保全层需真实持久化源、请求、完整返回和失败前缀，不能把此返回值当成 ACK。

此外，`StructuredStem.__init__` 没有覆盖所有后续初始化的显式 reader-close 异常边界；若已读 mmap 后物理 profile 初始化抛错，源码没有像 compact 的 try/except 那样立即 `reader.close()`。这是局部失败资源释放的加固项，不说明已保存有效 profile 的成功运行失败；本片没有制造失败样本或测试 GC 时机。

## 7. Q24 与最小 NDU/HIA 接线清单

`project_cell_v1` 是明确的本地有界数值投影：对 drive/预测值检查有限及绝对值≤8，用 `np.rint(value*2^24)` 转为 int64；预测前五位替换为 x/v/margin/risk/call。返回含 projection_id、model_digest、family，并明确 `runtime_owner_call=False`。

它没有 owner 注册、operation 票据、执行/费用回执，也没有证明这14个槽与生产 PFT/Cell 字段布局逐项同义。方法依赖本类自己生成的14维 step；若开放外部 step 为新 API，还应显式检查14维形状、对应 generation/model/state身份。该建议不是说已有内部 step 返回了错误形状。

| 对接处 | 可以复用的具体入口 | 仍须显式实现/验收 |
|---|---|---|
| 数值坐标准入 | `coordinates`、`family_name` | encoder 768/原400state 到4坐标的定义、可见信息/费用、loss范围；不能直接截前4维 |
| checkpoint | CheckpointReader+完整源/manifest pins | 全传递依赖与调用资源、不可变身份及失败收尾 |
| 前向数值组件 | compact.field 或 lattice.field，选定其中一种 | 单独新 profile 的精度与语义；lattice不是正概率核 |
| 相位调用 | StructuredStem.step→HCSNCell.step | 独立 source/native worker ABI、真实返回保全；不冒称现有HIA浮点执行 |
| NDU价值/动作 | 14字段可成为新的可见特征 | 真正score→C0→action/context CE→fee目标，以及值域/law/温度门 |
| 训练 | 当前没有全链反向 | 明确参数/状态余切、ReLU分支、immutable tape、fresh native handles、真实梯度资格 |
| 整数投影 | project_cell_v1的显式Q24转换 | 类型化布局映射、精度/溢出门、Runtime owner与原回执；不把int64当F64 |
| 持久状态/头更新 | 本地digest+generation、save/load_heads | 生产权限/质量门、durable ACK、恢复/迁移合同；研究rollback不自动继承 |

## 8. 本片没有覆盖的工作

没有生成/加载大模型或格点、没有运行任何 field/step/compiler、没有重算原budget/sparse指标、没有执行 HIA/native、没有对依赖的外部完整solver重新做全图审阅。未检查实时工具链、运行中的manifest或最新 main。新读三正文不改变旧 N7/CPU28/原归档或费用标准。

完整原件、只读工具返回、Git blob/SHA核验、静态AST与准确阅读范围均在本目录，后续发布可使用 `HANDOFF.json` 和 `DELIVERY_INDEX.json`，无需重取相同源码。

## 固定主来源

- [compact.py，固定 0b508](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b508458f7fa0d5b6ac3345eae5100e21929410f/tools/hcsn/foundation_20261227/compact.py)：参数字、constructor、field、继承边界。
- [model.py，固定 0b508](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b508458f7fa0d5b6ac3345eae5100e21929410f/tools/hcsn/foundation_20261227/model.py)：插值、step、状态、头权重和 Q24 projection。
- [program.py，固定 0b508](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b508458f7fa0d5b6ac3345eae5100e21929410f/tools/hcsn/foundation_20261227/program.py)：坐标准入、十四字段、格点及编译定义。

预算调用路径、CheckpointReader与HCSN adapter引用的是既有两份审计目录中固定0b508原字，准确文件身份与本轮全文/片段区别见 `READ_LIST.json`。
