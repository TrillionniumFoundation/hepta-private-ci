# 真实 encoder、V3 控制观测与有序记忆的架构审计

## 1. 结论与审计范围

当前 sampled V3 **已经保存完整 public 输入，并为 `full_public` controller
提供有序 tokens 和完整 Hepta recurrent state**。不能因为基础 `model.py`
使用 token embedding 的均值，就说当前整个运行时只剩一个 32 维初值。
也不能把基础版 actor 的 summary 输入错误归给当前 V3 actor/critic。

实际剩余限制位于不同路径：内容生成的 `encode` 仍对 tokens 求均值；固定动作
下的 sampled 内容更新只读压缩 context、shared、slots、feedback 和完整 core，
不直接读保存在 state 中的有序 tokens。`full_public` actor 可以通过动作选择
使顺序信息间接影响生成；当前 temporal fitting 则冻结全部 actor/critic，采用
固定 `shared × H`，不走这个适应性选择路径。这是需要研究的具体信息接口，
不能用“已有 encoder”或“已有 full_public controller”互相替代。[S1–S8]

本附录只审查 `temporal_ai395_v3_candidate/source/experiments/`
`multimodal_output_portfolio/joint_hepta_20261029/` 的十三个相关源文件及其调用链。
原 source、模型、checkpoint、TRAIN/TEST 协议均未修改，也未增加神经执行。
十三个完整源文件的 SHA-256 与字节数记在随附 reference 结果的
`audited_source_files`；下列行号均相对于这些原字节。

| 标记 | 文件与关键位置 | 实际职责 |
|---|---|---|
| S1 | `model.py`：`State` 42；`JointGenerator.__init__` 63；`encode` 90；`outputs` 105；`features` 111；`advance` 125 | 基础 encoder、有限输出头、旧 summary controller 与生成/verify 路径 |
| S2 | `model_v3.py`：`ControlContext` 30；`StateV3` 62；`encode` 138；`_public_features` 173；`features` 181；`advance` 234 | immutable public 快照、完整有序 controller 观测、预算与 freshness |
| S3 | `sampled_model_v3.py`：继承声明 31；`encode` 48；`advance` 69 | 继承 V3 观测，替换 sampled core；明确生成内容依赖 |
| S4 | `sampled_hepta_core_v3.py`：`_layer_step` 96；`step` 184 | 下一步实际依赖 content、voltage、adaptation、previous event |
| S5 | `sampled_branch_worker_v3.py`：`load_sampled_ancestor` 64–100 | 明确以 `observation="full_public"` 构造当前模型；旧 actor/critic 参数不导入 |
| S6 | `sampled_runtime_v3.py`：`control` 160；encode 168；actor 180；advance 212 | runtime 保留 public、供给资源状态，按固定或适应性策略执行 |
| S7 | `proper_fitting_worker_v4.py`：`configure` 44；`objective` 144 | generator-only 更新；actor/critic/delivery_critic 冻结 |
| S8 | `temporal_fitting_plan_v1.py`：训练 schedule 221；评价 schedule 245 | 当前 temporal 对照为固定 `shared × H` |
| S9 | `conditional_mechanism_v4.py`：`public_input` 83–113 | 结构类标签、mask、缺失值清零；不是自然语言任务 |
| S10 | `observable_codec_v3.py`：固定 schema 17–21；`validate_observation` 24；`read_observation` 69 | 固定形状、2048 Hz PCM、120 ms 帧时钟、两项 ontology 文本 |
| S11 | `temporal_fitting_run_v1.py`：`train_chunk` 885；初次 import 952；`configure` 955；`train_update` 1035 | 实际训练入口调用当前 full_public ancestor loader |
| S12 | `temporal_fitting_worker_v1.py`：`train_update` 中 public/target 构造 280；objective 281 | 实际更新调用已声明 objective，不经过 actor 选动作 |
| S13 | `kernel_control_variate_v4.py`：`fixed_schedule_kernel_control_variate` 125；encode 143；advance 147；emission 149 | 当前 kernel_cv_k4 的完整固定 schedule 内容路径 |

这是一项有源代码依据的架构审计，不是对未读取分支或所有历史模型作统一断言。
`ENCODER_CONTROL_SUFFICIENCY.zh-CN.md` 的受控状态等价定理仍是判断“初值是否足够”
的准则；本附录把该准则对应到真实实现。

## 2. 实际调用链不能省略继承层

`load_sampled_ancestor` 先核原 checkpoint 的文件和 tensor 身份，再创建
`SampledJointGeneratorV3(..., observation="full_public")`。构造沿
`SampledJointGeneratorV3 → JointGeneratorV3 → JointGenerator`，最终把原
generator 参数逐项转入；新 actor/critic/delivery_critic 不从旧 summary 头
导入。这是显式参数迁移，不是继承旧 episode law。[S5]

实际 temporal 初次 chunk 从 `temporal_fitting_run_v1.train_chunk` 调这个 loader，
随后 `configure` 冻结三组 heads；`temporal_fitting_worker_v1.train_update` 构造
public/target 并调用 `objective`。当前 `kernel_cv_k4` 分支调用
`fixed_schedule_kernel_control_variate`，后者逐 particle 执行 encode、固定 schedule
的 advance、outputs 与 emission，最后才以 offline target 评分。该路径没有
`model.policy` 或 actor 推断。因此已保存的有序 public 不等于这轮固定 schedule
内容训练已经走过一个有序读取机制。[S7–S8,S11–S13]

`SampledJointGeneratorV3.encode` 调 `JointGeneratorV3.encode`；后者先完整校验
public，再 `detach().clone()` 保存快照，然后调用基础 `encode`。结果同时含有：

- 由基础 encoder 得到的 context、shared、逐模态 slots 和初始 core；
- 完整原始 public，包括 tokens 的顺序与长度；
- public 的内容 hash、content/verified revision、feedback freshness；
- sampled profile 和 core transition count。[S2–S3]

快照 hash 用于检查输入未变，并非额外语义 embedding；没有把 hash 提供给网络
就不能把 hash 当作恢复丢失语义的通道。validation 成功同样不等于模型学会利用
快照。反过来，快照确实存在，不能在信息论论证里擅自把它删掉。

### 2.1 Controller 实际看到什么

| observation profile | 内容输入 | 资源与反馈 | 不可作的推广 |
|---|---|---|---|
| 基础版 / `summary_small` | shared、slots 均值 | feedback、remaining 比例、steps/8 | 未证明对完整 core、context、raw public 充分 |
| `summary_matched` | 同一 64 维 summary 的重复缩放 | V3 23 维 metadata | 重复扩维不恢复丢失坐标 |
| `ordered_core` | context、shared、每个 slot、每层四项 core state | V3 23 维 metadata | raw public 没有进入特征；verify 可依赖它 |
| `full_public` | `ordered_core` 加全部 raw media/masks、按位置 one-hot tokens、长度 | V3 23 维 metadata | 输入保留不等于已学到最优 critic、policy 或真实时间模型 |

在 width=32、depth=1、token_limit=16 时，基础特征宽度为 69；ordered_core 为
343；full_public 为 12,120。summary_matched 可分配相同宽度，但其独立 latent
坐标仍只有 64。这些是源定义的算术，不是模型质量结论。[S1–S2]

V3 的 public token 特征是 `[position, 128-way one-hot]` 展平、在尾部补零，并
附上原长度；在合法有限 token 域上可直接恢复原序列。它不是 bag of words。
media 原值和 mask 也完整展平。固定 profile 给出形状；有限 horizon 内的计数器
可精确表示。若把计数器扩到浮点无法逐整数表示的范围，需另行设计编码，不能从
当前有限范围外推任意大整数的无损性。

### 2.2 内容更新、verify 与控制输入是三条不同路径

sampled 内容动作 `shared/image/audio/video/text` 的 signal 来自
`context, shared, slots.mean(1)`，再加 action embedding 和 feedback projection。
core 使用完整四项 recurrent state；相应 modality adapter 读取
`shared, its slot, context`。这里没有对 raw tokens 或其它 raw public 的内容读取。
`outputs` 仅使用 shared 与各自 slot。[S1, S3–S4]

`verify` 则确实回读 **image/audio/video 及其 mask**，计算生成的对应连续均值与
公开观测的误差，写回 feedback；它不读取 tokens。已有 public 快照因此能够通过
verify 区分某些初始 context 相同的媒体输入。声称“任意媒体压缩碰撞在整个运行时
永远不可区分”是错误的。[S1–S3]

基础与 sampled `advance` 还允许声明的 `feedback_override`；sampled 版只准其
通过 verify 动作到达。若外部 feedback 含文本相关信息，它也会成为新的信息通道。
下面的文本不变性命题明确要求两条运行收到相同的合法已到达 feedback；不能悄悄
把 private target 填进 override，再声称 encoder 已经恢复语义。实际
`execute_sampled` 的这条默认调用没有供给 override。[S3, S6]

## 3. 文本均值的确切限制及其适用条件

设 token embedding 为 `E`，基础文本编码为

\[
\bar e(x_1,\ldots,x_n)=\frac1n\sum_{j=1}^n E(x_j).
\]

对任意排列 π，在实数算术中 `e_bar(x)=e_bar(x_π)`；把整列 tokens 重复同样次数也
不改变均值。因此这个内容 encoder 不保留一般 token 顺序，也不总保留长度。
不论训练多久，单靠这条映射无法区分这些实数意义下的碰撞。

**固定动作内容核命题。** 取两个 public，其媒体值和 mask 完全相同，tokens 的均值
编码相同。固定参数与 profile，使用同一外生动作序列、同一合法 feedback 过程，
并用共同的逐步 innovations 与 emission augmentation 耦合两条运行。则基础
encoder 产生的全部内容坐标相同；随后每一步的 context/shared/slots/core/feedback
内容坐标及最终输出相同。完整 V3 state 的 public_input/hash 仍可能不同。

证明是直接归纳：初始内容坐标仅是相同 context 的确定函数。内容动作只读取已相同
的内容坐标和相同动作/创新；verify 只读取已相同的生成内容与相同媒体/masks；STOP
不创造新内容信息。最后 emission 在相同条件参数与共同随机数下相同。由共同耦合，
理想随机 law 下两条固定 schedule 的条件输出分布相同。

此命题**不适用于忽略动作差异的 full_public 适应性 controller**：该 controller
可以看见 token 位置，因而选出不同动作、不同停止时间或不同计算路径。这种间接
条件化是否足够满足某一任务，需单独证明或评价。源代码存在此通道，已足以否定
“所有当前政策都对排列不变”的过度断言。

另外，不能把实数求和的排列不变性改写为“任意长 token 序列重排后 Torch 输出
必然逐 bit 一样”。浮点加法不满足结合律。例如 binary64 的左结合求和，
`(2**53 + 1) - 2**53` 为 0，而 `(2**53 - 2**53) + 1` 为 1。这个标量反例不指定
Torch 当前 reduction 的具体实现；它说明任意排列逐 bit 恒等需要专门限定。
随附有理数 reference 验证的是结构恒等式；未来原生核资格可选两个 token 的交换
或精确可表示 fixture，并记录实际全部差异，不把偶然舍入差当作可靠语义能力。

### 3.1 一个严格的任务损失反例

两个等概率公开指令 `(u,v)` 和 `(v,u)` 要求输出其第一个 token。正确效用为 2，
错误为 1。若只给控制器均值内容编码，且禁止任何后续有序 public/feedback 通道，
任何输入无关随机动作都只命中一半，harmonic value 为 `4/3`；有序输入可见时为 2。
最优值的差为 `2/3`。这是原 encoder 充分性附录反例的明确顺序实例。

加入正即时流 `i=β=1/2` 后，两个值分别是 `7/6` 和 `3/2`。精确优化被压缩模型
的 Bellman 并不能恢复这个差。反例的“无其它有序信息通道”条件对基础或固定
schedule 内容路径成立；不能不加限制套到当前 full_public actor 上。

### 3.2 当前小任务并不要求一般语言顺序

真实 conditional mechanism 的文本存在时为 `[1, 2+shape, 6+tone]`，其中
shape/tone 各有四类；缺失时为 `[0,0,0]`。三个 token 角色使用互不重叠的数值域。
这 16 个合法结构指令的 bag 本身就唯一确定 shape/tone。因此仅发现均值的排列
不变性，不能证明当前任务的类条件信息一定丢失；实际 learned embedding 是否
区分所有类组合仍是另一个问题。[S9]

当前输出的“text”也只是两个 categorical heads（63 和 17 类），codec 写成
`action=...;sound=...` 的固定句法；图片为 16×16，audio 为 1024 点，视频四帧。
这些明确有限对象不能被论文叙述扩写为任意自然语言、一般语音或长视频能力。[S1,S10]

## 4. 32 维压缩与 summary 的正确反例边界

“32 维”本身并不能证明一个有限数据集上必然有输入碰撞；有限集合可被注入到
更低维的实数集合。这里有更具体的连续域依据：固定一个仍允许超过 32 个已观察
样本独立变化的 audio mask 后，第一层是从这些样本坐标到 32 维的线性映射加偏置。
其样本部分矩阵秩至多 32，存在非零 null direction。对位于连续有效范围内部的
输入加足够小的此方向，第一层、
后续 tanh 和 context 都不变。这是本架构在连续开放输入域上的严格碰撞。

但 null direction 未必落在 frozen integer codec lattice；不能把这个连续域
论证伪装成已经在原 canonical benchmark 找到碰撞。且 full_public controller
和媒体 verify 保留了额外访问权，这也不是整个运行时不可区分的证明。

对旧 summary 可给两类有限反例：

- slots 为 `(1,-1,0,0)` 与 `(-1,1,0,0)` 时，slots.mean 相同；逐模态 decoder
  却可以读取不同的 image slot。相同 summary 不保证相同当前交付分布。
- 保持 shared/slots/feedback 相同，而隐藏 core bit 改变某动作到高价值状态的
  概率 `1/4 → 3/4`，在后继值 `(1,2)` 下 harmonic continuation 从 `8/7` 变为
  `8/5`。相同 summary 不保证同一动作下的受控转移分布。

第二类与真实 core 读取 voltage、adaptation、previous event 的依赖相对应，但
随附例子是**显式有限模型**，没有声称这些人工 state 对当前 checkpoint 都可达。
要把它升级为某个已训练模型上的反例，需从真实合法前缀构造碰撞或给出可达性证明。
当前 `ordered_core` / `full_public` 已把这些 core 坐标纳入输入，不受同一省略反例
直接否定。[S2,S4]

反过来，仅 `ordered_core` 即使保存了完整 native latent，也还省略 raw public：
相同 decoder 均值 1/2、相同 mask coverage 下，public 值 0 与 1/2 的 verify
feedback 分别为 1/4 与 0。于是仅凭这组 latent features，不能对整个包含 verify
的动作核自动作 Markov 断言。完整 runtime state 应包括所保留的 public。

## 5. 面向全模态目标的最小非泄露接口

不必强制把全部条件信息挤进单个向量。可定义

\[
S_t=(M_t,Z_t,P_t,B_t,R_t),\qquad
S_0=(\operatorname{Memory}(x_{\le0}),\operatorname{Init}_\theta(M_0),P_0,B_0,R_0).
\]

这里 `M_t` 是当前已到达的有序公开记忆，`Z_t` 是完整 Hepta native/recurrent
及逐模态内容状态，`P_t` 是外部偏好，`B_t` 是真实资源/交付预算，`R_t` 保存动作、
时间、freshness、输出义务、停止标记与必要的已观测环境状态。

| 字段 | 至少保留的内容 | 信息边界 |
|---|---|---|
| text memory | token IDs、位置、有效长度、可见 mask、必要的 segment/arrival 信息 | 离线 target 和未到达后文不进入 public memory |
| image memory | spatial coordinates、shape、可见 mask、输入数值或明确可逆表示 | 改变 shape 后不能仅复用相同展平数组解释 |
| audio memory | 样本/块顺序、长度、sample rate、到达时刻、mask | 未来尚未接收的片段不提前编码 |
| video memory | frame 顺序、时间戳/持续时间、空间 shape、mask、跨模态同步 | 仅 frame index 不能替代可变真实时钟 |
| native state | 所有层 content/voltage/adaptation/event，及新核声明的 trace/reset 状态 | 不因 actor 摘要短而删除真实转移依赖 |
| control state | 外部 preference、实际剩余资源、freshness、delivery obligations、STOP | policy 不能通过重命名 preference 或预算改变全局目标 |

当前 V3 full_public 已实现该思路在固定小 schema 下的相当一部分。真正需要新增
的是：让内容 transition 有一个明确的、按动作付费的有序 memory read 接口；
支持一般长度/时间/shape 与输入到达；并建立新任务与评价。一个可实施的新 profile
可令 `read_theta(M_t,Z_t,a_t)` 产生本次 read context，再送入 Hepta 内容更新。
reader 可以学习，但若 memory 本身又不可逆压缩，信息充分性仍需要重新证明。
“换成某个 encoder 名称”不是充分性证书。

理想数学转移写成联合核

\[
(S_{t+1},\Delta C_t,\Delta\tau_t,O_{t+1})
\sim K_\theta(\cdot\mid S_t,a_t),\qquad a_t\in A(S_t).
\]

动作可控制读取位置、生成分支、verify 或 STOP，但须把 memory read、规划、状态
克隆、codec 与交付的实际费用纳入同一声明。若真实 wall-time 受未观测机器负载
影响，只有一个 elapsed-time 标量不自动使物理成本 Markov；应声明条件环境模型、
保留必要观测或使用 belief/history。固定计算 profile 的表示保证不可越过这条界限。

实现中的 RNG 状态属于可追溯执行身份；理想控制政策不得读取未来创新或 private
seed 来预测其实现。正确的 filtration 是已到达 public、过去实际输出/动作/反馈
与合法内部状态生成的信息。外生 preference 和新输入到达 law 应固定，不能由
policy 修改其定义来抬高 NDU。

## 6. 与 NDU Bellman 和训练资格的衔接

对已声明的有限时域正值 harmonic profile，条件量仍是

\[
q_t(s,a)=\mathbb E[1/V_{t+1}(S_{t+1})\mid S_t=s,a_t=a],\qquad
Q_t=i_t+\beta_t/q_t.
\]

critic 应条件于这个动作核实际读取的完整状态，或有证明的充分压缩。相同 features
只拟合某一个当前 moment，不证明对改变预算、policy、generator 或 preference 后的
全部 continuation 充分。已发布的 encoder 等价定理要求合法动作、停止/流效用和
下一编码状态的条件分布同时一致；上面的信息反例分别破坏这些条件。

即使 full_public 对当前有限 generator 内容状态作无损展示，仍需分别处理 learned
critic 的误差证书、C1/adjoint、采样/codec 的完整 score、预算下的实际政策改善与
数据分布目标相容性。不能把表示保留直接改写成这些训练或控制保证。

改变内容 reader、encoder、输出 ontology、clock 或 memory schema 后须使用新
model/execution identity，重新训练和资格验证；旧 temporal 或 harmonic 结果不能
自动成为新架构的质量证据。本附录没有修改任何冻结 source。

## 7. 最小可执行资格设计与本次实际完成项

本次已写并执行的 `ordered_memory_alias_reference.py` 仅用标准库和 Fraction：
穷举三 token 字母表、长度 1–4 的 120 条序列，检查 750 个均值排列恒等式和
120 个有序 one-hot 完整恢复，
检验 101 个随机化政策的严格任务损失；同时验证结构指令的 16 个 bag 唯一性、
summary/core/verify 三类有限反例及 shape/mask/rate/time/modality metadata 区别。
它只读取十三个源码的完整字节以登记身份，不 import 或调用源码、Torch、模型、数据集、
随机数或 optimizer。实际数量和哈希以配套结果原件为准。

下一原生资格可以很小，但需预先声明新 fixture/profile；本次没有运行下表项目：

| Gate | 最小操作 | 能证明什么 / 不能证明什么 |
|---|---|---|
| 真实路径核对 | 原 qualified ancestor；合法两 token 交换；同媒体/masks、固定 schedule、共同显式 innovations | 测量实际内容坐标/输出差；不声称这是原结构类任务上的质量退化 |
| 有序控制观测 | 同上比较 full_public features 和完整 state；分开记录 context 相等与 public 不等 | 确认已有 controller 顺序通道；不能要求其随机初始化头一定选出不同动作 |
| verify 回流 | 固定内容状态，显式变更公开媒体或已到达 feedback；记录合法 action/反馈完整转移 | 证明公开回流实际生效；人工 state 若不可达不能冒充训练轨迹 |
| 非泄露 | public/model/schedule 固定，只改离线 target；generation 与 memory 字节、RNG 全部不变 | 检查 target-only 干预不进入生成；不能靠 source ID/seed/私有标签暗藏答案 |
| 新 reader 信息通道 | 预声明有序 memory read，比较两条仅顺序不同的公开任务；检查 reader/transition 依赖与梯度 | 确认新路径能传递信息；非零梯度不是语义正确或最优性证据 |
| 正式能力评价 | 与新任务匹配的训练/选择/测试隔离、同预算强基线、条件 law 和全输出分布目标 | 建立任务范围内实际能力；不外推一般 foundation model 的全局最优 |

应先复用当前 V3 已有完整 state/公开信息保护，新增内容读取与任务范围；不要把
已经存在的 ordered full_public controller 再包装成新成果。这里闭合的是源码
依赖和信息论反例的界限，开放项仍是新内容核、训练与真实受约束政策的验证。
