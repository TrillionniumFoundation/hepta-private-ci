# 固定真实权重的 single-path 对照阶段 v1

## 1. 已闭合来源与本阶段范围

本包只接现有三个 seed1103 检查点：initial_baseline、mean600、full_root600。18 参数和 mean/scale/costs 三个 buffer 的逐项原 SHA 来自未改 INPUT_PLAN；原 capture 的完整 RESULT/MANIFEST 在执行中各读首末两遍，并与新构造模型的首末身份相接。capture 并未保存叶图像，因此它不是这次图像等价的证据。

新 v2 非零合成资格已经 Root 全文验收：H 1a2ae2c9622-d253-282ac，16/16、18 generate 中10返回8指定拒绝、738848 MAC。实际原件发表于 2159b808fe139587695032f3ac840a26a058d0fb 的 root_moment_eta5_training_20261222/single_path_generation_v1/qualification_v2/actual_v1。作者本阶段完整读取了其 MANIFEST 和 ROOT_REVIEW，没有把这当成作者已全文重读3810959 B RESULT。新执行会按固定 SHA 完整消费该 RESULT；不重跑16、旧18、capture、训练或LP。

本阶段仍是 source-only。真实权重比较 H、输出、严格等价结果均为 null。只有 Root 审阅、正常发布、逐字物化新40文件并填实际 AUTH 后才可单次派发；不自动重键或重试。

## 2. 固定输入与唯一原图

使用原 P1078 的公开数组第0、1行，ID分别1059、205。选择理由只是原顺序的前两行，在观察这次输出前已经冻结。两行属于已训练域，不能称新留出集。继承 data_gate 完整核原 x/target/label/id 及 C512 投影，但 target/label 不进入新参考图、单路径、票据或路径选择。

每策略每 context 恰一次原 JointLowCost.tree + action_probabilities，共6次。每组五条指定完整叶：

|路线|原 token i|后 token j|原320叶索引|最终 token|
|---|---:|---:|---:|---:|
|STOP|0|无|0|0|
|T|9|0|100|0|
|TI|0|9|119|9|
|I|9|无|219|9|
|IT|0|9|229|9|

五条参考图像、9个 actor 96维原特征、17个节点概率向量和5个原 terminal_mass 都来自这同一次参考，不再做参考 reforward。原 capture 的 B64 数字没有作为 B1 同字证据。

每条 generate 调用仍是冻结 v2 的真正单路径实现；该实现不调用 tree/draft/objective。根票为0，根计数是仅对应策略有2^32质量的退化表，以分别核三个模型；它不是常数或条件混合权重的部署实验。

内部路径在冻结的节点/叶上取参考 Q52 正单元的中点 start+floor((count−1)/2)，未用票补0。这是公开的付费诊断参考票，不是免费推断路径或随机票真实性证明。若某指定单元质量为0，保存 unreachable，不换叶、不重采样，完整30路径门失败。若实际单路径因字差走了别枝，保存它真正计算的节点、token、图像和费用，不强制改写输出。

## 3. 严格验收与数值边界

每条路径核七门：结构/token/叶索引；64个图像 word；所有 actor 原始96特征；节点 probability word；Q52完整计数及选择单元；原 soft terminal_mass 与顺序标量乘积；共同2^208分母下的 Q52路径乘积。

所有有限 F64 word 精确比较，保留负零；记录完整两侧 hex、首个不同位置、不同数量和排序 ULP 距离。ULP仅是观测，不是未来误差界。没有 allclose，没有按结果改变阈值。

即使公开输入 B=1，原 tree 的 refiner 仍按10/100行计算，而 generate 按1行计算。GEMM/GEMV 的归约、向量化非线性与中间舍入可能不同；相同实数公式不能证明逐字相等。一个归约顺序的有限示例是 (2^53+1)−2^53 与 2^53+(1−2^53)。本包不假定Torch/libm正确舍入，也不把任何观察到的差异唯一归因为AD、libm或编译器错误。

数值比较不等仍继续其余预先固定组，保留全部不利结果；真正执行错误停止，余下标 not_run，失败前的工作账保留。仅所有30路径完整、七门全真、身份和末次输出门完整时 H0。执行完成但存在严格差异仍 H1；它不会被写成真实等价通过。这个有限实验也不认证全部320叶、全部1078输入或未来权重。

## 4. 明确费用

6原图 MAC 为3878592，30个预定单路径正常 MAC 为335616，总4214208。每个 generate 仍先保留其原14496帽；若实际枝不同，六原图加全部调用最大预约4313472。保存完整尝试/返回 Ledger，不以成功调用代替全部费用。

每原图的逻辑 operand 计数另列于 reference.SHAPE_WORK：tanh4208、sigmoid7104、softmax570元素、linear-bias11882、residual-add7240、actor-center/scale各11520等。它们不是硬件周期或完整物理费用。原 terminal_mass 每组550乘/320concat，另5 gather及5索引构造；全6组3300/1920/30/30。

正常单路径102 Q52节点、642概率值、54次actor、5826个 float exports。独立参考也102节点/642值。两侧比较共7776 word；222次有限导出/9696值。Q52路径乘积最多240因素、209bit；标量soft路径乘法最多90。所有新参考导出、比较和调用在操作前收费；失败的尝试不抹除。

三次原模型构造不是额外forward；固定18参数/3buffers每模型F64 payload119864 B。准备失败保留部分/未完成状态，不把构造工作称零。完整模型身份6次共719184 B，两公开tensor复制2048 B和首末hash4096 B另记。原解码器8个NPZ、256成员/16MiB解压帽不变。

零训练更新、零反向、零科学随机抽样、零显式reward-moment exp/root log/LP。softmax/tanh/sigmoid自身的工作已明确，不能把“无额外moment exp”误读为没有非线性计算。外部票源、decoder、encoder/dispatcher实际执行时间与完整物理费用仍未认证；旧表MAC不能作为新完整成本直接沿用。

## 5. 原外层的最小接线

38运行payload＋SOURCE_FREEZE/MANIFEST，共40文件；32个旧payload逐字复用。checked/put/json_bytes/core_sources以及原Reader/Epoch完全不改；新入口相对实际 v2 入口8hunk、+87/−109。新源/输出/AUTH根独立，旧原件不动。

12个实际输入是8原NPZ、资格RESULT/MF、capture RESULT/MF。普通首末106次读，精确上界预约17641926 B（AUTH按65536 B），低于原192次/32MiB。两RESULT有显式6MiB cap，其余默认4MiB；当前两原RESULT都小于4MiB。所有真实pin仍以本包固定值验收，不把较宽cap作为可替换内容。

原300/240/280秒、2GiB/CPU200、18关键内容预检及全部loaded modules/maps/files首末检查保持。所有新helper import和模型准备在 numeric before 前；after后仅JSON序列化，沿原范围记录。当前历史1897文件不是未来集合大小保证，仍按原2048/4100/16384和2GiB运行库帽拒绝超限。

COMPARISONS最多1.5MiB，RESULT最多6MiB，MF正常界4096 B；总8MiB，保留65536 B失败写余量。原put逐件完整读回；全部字值和partial工作在COMPARISONS，RESULT只放可独立解释的摘要与完整Epoch。输出超界、读回、close、fsync或晚期时限失败一律非零，保留原尝试记录；不承诺任何硬限制之外还能写出失败文件。只有Root完整回读实际原件后才可把本包 source-only 状态与后继执行事实关联。
