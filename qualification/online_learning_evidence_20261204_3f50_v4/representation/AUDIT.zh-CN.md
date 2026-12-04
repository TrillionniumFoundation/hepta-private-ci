# 词法投影的碰撞、多 Cell 能力边界与最小扩展

状态：静态源码审计与解析推导。没有执行模型、训练、数值脚本、Cargo、formatter 或新的实验；冻结 finite V2 与当前 Provider 10034 输入保持不变。

## 1. 结论

现有 ByteClass64 与 ExactByte257 都是无序 byte 直方图。即使增加很多 Cell，只要它们的数值输入仍是同一个直方图，且其余状态/上下文相同，就不能分辨落在同一个直方图等价类里的不同文本。这个限制来自已经丢失的信息，增加下游参数、非线性或并行计算本身无法恢复它。

这不等于“64 维不能有语义能力”。一个真正读取原始有序文本的、任务合适的学习表示可以把相关信息压到较少坐标；当前固定 byte 直方图没有做这件事。也不能把当前已实现的可信来源/用途边界误称为语义表示或完整 agent 学习能力。

## 2. 确切源码与接口

SOURCE_IDENTITIES.json 逐文件记录绝对路径、完整 SHA256、Git blob 和大小。主要源如下：

| 标识 | 源码 | 确切身份/相关行为 |
| --- | --- | --- |
| S1 | hepta-infer-worker-host/src/native_lexical_input.rs | actual worker24；14,435 B；blob 9962ecc1fb8fc8b8d6d047f99f42059254ae4777；两配方、实际 Text 验证、私有输入对象 |
| S2 | 新 native_cell_input.rs | finite V2 SOURCE_ONLY；13,900 B；SHA600ddc08e1378faef46a26d12a787a249a74e91d0a4454e68dce03a5eefc4b12；只取 ByteClass64 并经真实 SharedEncoderOwner |
| S3 | 新 native_cell_sample.rs | finite V2 SOURCE_ONLY；4,413 B；SHAabd51d557d320058c596637a9688ce2ffacc1d142def7966e6d4cc3e28016bf5；当前 Replay 与真实教师动作关系 |
| S4 | 新 native_app_server.rs 实际调用 hunk | finite V2；pre-send 先 lexical，再 Cell input，再原最终检查和发送 |
| S5 | hepta-neuron/src/cell_head.rs | e3b801…；11,391 B；blob43e2259fd71a000c953cad69b85f024e506de1e3；实际仿射计算与严格 generation/membership |
| S6 | hepta-neuron/src/shared_encoder.rs | 本审明确是 e3 版本，11,677 B；blob63feccfa47111c384420d9ffba682cc8ac6167fc；原 numeric 请求与私有共享 batch；未借新 membership 版本身份 |
| S7 | hepta-neuron/src/cell_head_update_data.rs | e3；11,040 B；blobb8c15268c705c7e3eac14ebc43350dd6d7a967ba；<=64 维与1024标量更新门、真实父/候选代批次 |

S1 已逐字节核对原 worker24 actual freeze；该原9930的 upstream_base_reference 是 e3b801afa2f6d8db3bdef847a99c1c5fa012a3cb，不称其整个目录是 main494。这里只声称这些实际可读文件/调用，不给完整仓库的不存在证明。

## 3. 两种投影究竟保留多少信息

记 Q=2^24，原输入 byte 数 1<=n<=32768。ExactByte257 的第 b 个坐标为 floor(c_b Q/n)，最后坐标为 n*512。ByteClass64 使用 63 组计数：组0..61各包含连续4个 byte 值，组62包含248..255；最后坐标同样为 n*512。均没有 Unicode normalization、词/字/位置编码。[S1]

在这个受限长度域内，Q24 取整没有额外合并不同的计数：最后一维能精确恢复 n；固定 n 时，计数 c 每增加1，cQ/n 至少增加512，所以 floor(cQ/n) 严格增加。更直接地，由 f=floor(cQ/n) 得 f*n/Q <= c < (f+1)*n/Q，区间长度 n/Q<=1/512，因此只能包含原来的那个整数 c。

所以，在完整保留这些坐标、没有再经过另一个有损映射时：

- ExactByte257 相等，当且仅当原 byte 计数直方图相等。
- ByteClass64 相等，当且仅当上述63组的计数直方图相等。

主要损失是顺序丢失与类别合并，不应把问题归因于本范围内频率的 Q24 精度不足。

具体反例无需运行程序即可从配方得到：

| 输入对 | ExactByte257 | ByteClass64 | 不能恢复的区别 |
| --- | --- | --- | --- |
| `AB` 与 `BA` | 相同 | 相同 | 两个 byte 的顺序 |
| `A` 与 `B` | 不同 | 相同 | 65与66都属于第16组；相同长度 |
| 任意两个相同 byte 多重集的有效 UTF-8 文本 | 相同 | 相同 | 任何仅由排列产生的语义差别 |

这里没有声称任意 byte 排列仍是有效 UTF-8；`AB`/`BA` 已是合法的实际 Text 反例。合法 UTF-8 从不会使用248..255，所以 ByteClass64 第62频率坐标恒为0。其它坐标也受计数/长度关系约束。维度64既不是64个独立事实，也不是能简单直接用来推断学习性能的秩。

可以给出一个粗的有限信息上界：给定 n、k类的计数直方图最多有 C(n+k-1,k-1) 种；对 n=1..32768 求和是总数上界，真实 UTF-8 约束只会减少可达数。这个组合计数不是模型有效容量或泛化样本复杂度估计，不需要把巨大上界算成具体十进制数。

## 4. 为什么更多 Cell 无法单独解决碰撞

S2 的数值后端只是把64个已计算坐标原样放入原 SharedEncoderOwner。S6 的 input_digest 和 feature_digest 都只编码对应数值向量。原 request ID、完整 payload/text digest 在 private lexical/context 关系里仍能区分 `AB`/`BA`，但它们没有进入 S5 的仿射数值输入。

S5 对某个固定 head 的输出为每行 trunc0((bQ+sum(w_i*phi_i))/Q)，随后执行原范围门。若 phi(x)=phi(x')，同 head 的全部 logits/value/uncertainty 必然相等；源身份不同不会自动给数字增加信息。S5 的 action digest也只绑定 head、numeric input/feature digest及输出，并不因为两个请求 ID 不同就改变同一数值动作。

更一般地，若有限多 Cell、路由和组合只读 phi、相同的其它上下文与相同初始状态，那么整个确定性电路仍是 F(phi)。对 DAG 可按拓扑顺序归纳；带状态电路在相同初态、相同调度输入下也可逐步归纳。所有相同 phi 的输入都得到相同结果。随机电路如果随机性也不携带缺失文本信息，只能给同一条件输出分布。

这个结论有明确条件：若某个 Cell/路由额外读取真实有序文本、一个有来源的状态轨迹、其它模态、检索结果或不同真实特征，那已经增加了输入信息，不能再套用“只读同一个 phi”的前提。直接把 request/text hash当数值 latent 不是本系统已证明的语义表示；它最多做来源区分或有限记忆，不能凭摘要名字推断顺序语义泛化。

### 与当前 action-only 目标直接相关的不可消除误差

一个碰撞组有 n 行、动作 a 的数量为 n_a；每行目标为 Q*e_a。所有行必须共用一个数值输出 z 时，放宽到任意实数输出后的最小平方误差为

    min_z sum_i ||z-Q*e_{a_i}||^2 = Q^2 * (n - sum_a(n_a^2)/n).

最优 z 是组内 one-hot 平均。实际线性 head、正则化、Q24 约束只可能保持或提高这个下界。对于两条等权 `AB`/`BA`、且真实教师分别选择两个不同动作，最小总误差为 Q^2、每行平均Q^2/2；这里Q/2可精确表示，取整不是障碍。任何只依赖该投影的固定单动作分类器最多正确一条。

这只是条件性不可辨识证明。没有声称真实教师一定为这两个例子给不同标签，也没有运行一个玩具训练实验冒充能力测量。

## 5. 现有 private pre-target 对象能否追加位置或学习表示

**现有公开 getter 无法做到。** S1 的 NativePreTargetLexicalInputV1 只持有 exact/classes 数值、原身份摘要、成本与预算；没有原 Text byte getter，没有 setter、公开构造器或 Deserialize。由它的当前两种直方图和摘要，不能正确恢复位置。S2 又在构造/validate中锁定 ByteClass64 feature schema、64宽度、实际 parent与原 generation，不能事后塞任意一组“新encoder”数值。

**真实 pre-send 调用点能够支持一个明确新 profile。** S1 的实际 capture 函数此时已经借用了同一个 TurnStartParams::input 中唯一 Text，且核对完整 payload/intent、client message ID与原输入摘要。因此可以在那里按事先冻结的配方计算真正的位置统计，再产生新的 private immutable observation，随后调用原 SharedEncoderOwner；不需要在看到教师目标后重建一个假的 pre-target对象。[S1,S4,S6]

原 NativeObservedTurn 与 current NativePlainTurnReplay 后来能提供真实完整请求材料；这对获准的历史重编码有价值，但不能把“后来取出原文”改称“当时预先冻结了这个新配方”。历史重编码应有独立声明、当前用途及训练owner合同；旧 V1前置事实不回填。

## 6. 最小可实施位置 baseline：Prefix63 + Length

一个不需要模型权重、不增加数值维数的明确候选为独立 `plain-utf8-prefix63-q24-v1`：

- 对 j=0..62，若 j<n，则坐标 j=floor(byte[j]*Q/255)；否则为0。
- 第63坐标仍是完整实际输入 n*512。
- 输入仍是同一经过原验证的 UTF-8 Text，1..32768字节；不做 normalization。
- 配方明确只覆盖前63字节的位置。实际教师仍收到原完整请求，绝不暗中截断它。

对 n<=63，长度消除了padding歧义，而 byte→floor(byte*Q/255)严格单调，整个原 byte 序列可从这些数值精确识别；所以它能区分 `AB`与`BA`。对 n>63它仍有明确碰撞，例如相同63字节前缀、相同长度、仅后缀不同的两个文本。它没有自动获得长上下文、token、语法或语义能力。首63 byte可能结束在多字节字符中间，这是 byte坐标配方，不把它谎称完整前63个字符。

这只是可实施的、能真实增加位置输入的受限基线，不是建议把它当通用语义编码器。是否对目标任务有用仍需真实授权数据与独立保留评估。

最小源码切片可以形成真实闭合点：

1. 新 private `native_text_projection_v2.rs` 定义明确版本化配方、bounded private结果与真实计算。不要扩写旧 public NativeLexicalRecipeV1 的穷尽 enum而不核消费者，也不要改变旧 recipe/domain/receipts。可用一个新的 V2类型与显式 opt-in builder，旧V1完全保留。
2. `native_turn_capture.rs` 加default-off的实际 producer配置/预算；`native_app_server.rs` 在原真实pre-send点把同一已冻结Text与intent交给它。结果必须保留到原owner，不是无消费者算完丢弃。
3. 新 Cell profile显式绑定新recipe与实际 canonical parent encoder_digest，实际 Encoder owner创建同generation/会员集合的batch。旧ByteClass权重/old head不能直接按新坐标解释；不静默复用旧encoder digest。
4. 原 current Replay/private finite teacher关系可继续收窄，但sample的source_digest要绑定新recipe/新pre-target关系。物理row ID仍沿同一真实观察域，不因换表示或policy就重复计工作。新“来源格式”不能悄然把同一教师观察变成新的独立数据。
5. 预算新增的64维值体为512B/记录；加上实际原文检查、旧向量是否仍保留、其它owner和调用方clone分别计费，不能只报512B为总内存。原deadline/FinalUse/unknown恢复不变；可选投影拒绝不重发教师。

必要测试仍应走真实原hook：发送前已有private新projection且provider尚无请求；`AB`/`BA`新profile不同；长相同前缀控制仍碰撞；旧head/recipe拒绝；原profile与默认None不变；后改builder/容量拒绝不抬权；current Replay撤回后不能再导新sample。这里没有实施这些扩展或运行测试。

## 7. 学习表示还需要哪些真实东西

现成 SharedEncoderRequestV1 只接受有限长 numeric Q24 vector，不接受原Text。NativePreTargetLexicalInputV1的两个直方图也无法恢复丢失顺序。把一个新的通用trait接到同一个直方图，不能宣称学到了原始文本序列。

若选择真正的文本encoder，最小真实入口必须同时拥有：

- 已认证且具体可调用的 tokenizer/位置与截断规则、模型参数/状态、量化/输出布局以及相应的当前model-use控制；不能只有调用者自报的digest。
- 原pre-send实际Text的私有绑定，以及真实encoder执行的完整输入/输出receipt。若走新文本输入协议，声明完整byte/token预算；若保留原numeric输入协议，则必须明确其可表达的实际有序输入domain/长度与拒绝，不能偷偷用histogram摘要冒充完整text。
- 在目标出现前冻结上述recipe/model/state与actual parent/profile。输出维数须满足当前所选训练器门（本片<=64），但维度合法不等于表示足够。
- 原request/returned request ID、generation、membership、预算与用途检查；无具体driver/model/currentgrant时必须拒绝该可选编码，而不是生成零向量或替代身份矩阵说已实现学习表示。

本轮所读这组实际文件没有提供这样的真实文本模型startup；它们只给数值SharedEncoder接口、固定词法producer和actualhost调用点。这个限定不冒充完整仓库不存在证明。实现Prefix63这样的明确计算可以先闭合位置观察；要称learned representation必须接到实际模型执行者并验证原控制，不能靠新API名字或测试fixture代替。

## 8. 对继续增长 Neural Circuit 的含义

已有F(phi)之后再加g(phi)只能改变函数族，不能打破phi原有的等价类；在原始有序输入上新算psi(x)才可能增加信息。这也意味着旧直方图/旧Gram与RHS一般不足以恢复新位置/非线性特征的交叉矩，不能靠重新包装统计量迁移到新表示。

这里可执行的下一步是一个真实pre-send新位置profile或真实获准文本encoder入口，各自绑定新recipe并保留已有source/teacher/current-use链。更多Cell、并发或更快HIA算子都可以是后续实现手段，不能替代这份输入信息和合法来源。
