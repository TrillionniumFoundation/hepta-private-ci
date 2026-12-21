# 三端点 L2／τ 恢复作业的独立数据接收

## 1. 要确认的对象

本包只接收唯一原作业 `1a295b4904e-d253-118e` 的正常完整输出。原生产者使用固定的 48 条历史 F32 质量 VJP，构造新的 L2 二次幂基底和 τ 坐标有限提案，冻结三个参数端点后，实际生成并评价训练集。接收任务不再调用生产者、模型、Torch、VJP、优化器或编码器，也不生成任何新的候选。

本包的正常状态意味着保存的参数、媒体、概率律、递归区间、质量门和选择记录相互吻合。它不意味着候选满足科学约束。三个端点中的任意一个可以通过或不通过范数、质量、文本、完整性或目标值域检查；接收器仍完整保留并重新推导对应的拒绝原因。若数据不一致、原文件缺失、预算耗尽或解码器遇到其范围外的格式，接收器产生不完整或失败回执，不把原作业改写成另一种科学结果。

冻结菜单在读取三个候选媒体及重新计算分数之前确定。ROOT 已通知正常退出及概要结果，这一事实在 FIXED_MENU.json 披露；没有据其分数选择门槛、删减端点或选择解码菜单。

## 2. 固定范围与数据身份

原输出共 57 件，完整 manifest 同时绑定全部字节和名称。接收器进入时逐件完整读取，完成全部计算后再次完整读取所有消费过的原件与依赖；至少两次覆盖全部 57 件。生产者源码只作为字节来源核对，绝不导入。原正常 H 终态 JSON 也完整固定，不从 RESULT 中的成功布尔值推断进程正常。

所有数值入口都来自固定原件：

- θ0 是原 3,308,492 B 的 827,123 参数 F32 checkpoint；16 个参数块布局不变。
- 三个新端点、完整 6,616,984 B F64 direction、每个 edit/layout 与 CANDIDATES_FROZEN 互相绑定。
- 8 个原 θ0 训练树和 24 个候选训练树均为完整 TREE／CALLS／76 媒体 ZIP。
- 原 bank manifest 的 8 个 train packet 与 72 个 train 文件完整校 SHA。仅解码 32 个 train target；不打开 eval 的输入、target、embedding 或预测文件。bank manifest 中的参与者与 split 元数据只用于准入，不能参与候选排名。
- 原 32 个 κ 从固定 original_inputs_v2.zip 重建；原 baseline assessment 由重新解码的 baseline 媒体和原概率律再核验，不能把 baseline 重新定义为三律共同可行。

本包会读取历史 48 VJP 的 manifest、声明以及先前正常独立接收回执，核对其身份继承。它不再次逐词读取 158,807,616 B 的梯度，不重新计算 48 个 L2 范数或 2,304 个 Gram 元素，不重放 Hildreth，也不认证历史 VJP 的微分正确性。保存的 direction 是一个完整绑定的输入，不能借本包声称其已从梯度独立重构。

## 3. 实际参数关系

对每个 λ∈{1,1/2,1/4}、每个参数词，按照原规定的两个分离 F64 运算：
`product = lambda * direction`，`updated = baseline + product`，再投影到 [-4,4]，最后独立整数 ties-to-even 舍入到 F32。此顺序与 FMA 不等价，接收器不替换它。

原生 F32 被精确表示为整数乘 2^-149；因此实际编辑平方范数是整数和乘 2^-298。三端点共 2,481,369 个参数词逐词验证，完整 16 块的位变化、数值变化、投影次数和平方和都重新构造。条件为实际平方范数≤1/64，不能用名义基底半径代替。

旧 data core 将范数超限作为异常。本包唯一相关修改是：返回独立计算的布尔门；选择函数显式合取该门；wrapper 将生产者保存的布尔值与重算值比较。质量可行性、局部 cell 状态与参数范数分别保存，不把三者合并成无法解释的单一失败。

## 4. 完整媒体与真实公开结构

对每一个原 baseline 和候选 archive，都执行完整独立解码：

| 范围 | 固定数量 |
| --- | ---: |
| 原 θ0 训练树 | 8 |
| 三端点训练树 | 24 |
| train target 解码 | 32 |
| 实际输出媒体解码、评分、feedback 各 | 2,432 |
| feedback F64 词 | 38,912 |
| 保存的有序 call 记录 | 12,736 |
| 物理叶 | 2,336 |

即使媒体与 baseline 字节完全相同，也重新解码与评分。媒体变化只作诊断记录，不改变任何接受规则。支持原受限格式：最多 63 B 的 UTF-8 文本、32×32 RGB PNG、16 kHz PCM16 WAV、4 帧 32×32 raw DIB AVI。文本的无效 UTF-8、空完成状态和质量零等分支按原规则保留。未知格式或破损的非文本容器不能靠旧分数通过，应明确停止为接收范围失败。

质量使用原 byte edit 或精确整数 sample MSE 定义。feedback 使用已审的 CPython 3.12.3 Neumaier 加法操作顺序，显式核 16 个 F64 词，不依赖接收宿主内置 sum 的版本。此检查确认保存字节与规定算法一致，不是对原解释器整个编译链的证明。

I.verify_tree 逐条核保存的 initial／advance／policy／head／codec 调用顺序、真实 head 输入路线、全部媒体字节以及反馈 F64→F32 输入关系。它不重算任何神经 forward 或原 head tensor。相同公开 key 的 actor 共享检查仅在同一 checkpoint 的 8 个 context 内进行；跨 checkpoint 必须重新置空共享表，否则会错误禁止参数改变。

root 等价类和所有跨 context 的 child 成员以原 literal public bytes 重建。局部分组与整个 cohort 分组同时保存。每个 context 的 19 次实际 text 调用都与原 target 比较，73 叶的 text 质量也单独检查。不能用 opaque 节点标签替代实际公开延续。

## 5. 三分配律、递归区间与原门

RAT 从保存的 5 个 F32 actor 词的精确有理值归一化，重建 continuous_q、fine64_q 和 legacy_hamilton16。原 legal action、所有离散分配与稳定 tie-break 均保留，不把 fine64 视为 continuous 的直接替代。

固定评估 mean、recursive_mean_variance、implicit_cubic_q8over9 三个 profile。局部 mean/variance 用独立的二阶矩公式复核；implicit profile 只检查原保存的两个 Q80 端点在 cubic 两侧以及相邻格点条件，不再求根。四 cohort 最多核 2,688 个局部值，其中最多 960 个 cubic 区间、1,920 次多项式端点评价。若原值域或支持不满足，原 unavailable 记录必须完整一致，不产生假的零值、剪裁负奖励或只平均可用子集。

对于每个端点，每条 law 的 32 个原 κ 门和 32 个显式增加的 θ0 不回退门分别核验。不可用 law 仍保存全部 32 个位置，值为 None。残差取 target=max(κ,Q0)，精确重建最大正缺口和总正缺口。没有严格 Slater 假设；原 baseline 在 continuous/fine 部分 κ 失败这一事实从原件独立重建。

候选顺序仍是：完整真实门与不回退、文本、域、动作支持、实际参数帽通过，并且残差精确字典序下降，再以最大残差、总残差、实际 F32 编辑平方范数、固定 λ 顺序取最小。跨 cell 或分组改变不自动否定实际科学可行性，只标记旧局部分析不能直接继承。NDU 和 heldout 不参与恢复候选排名。

旧 legacy entropic 输入和保存证书依旧绑定并检查原接口；本包不重新计算 exp/log。相关比较明确以固定保存的 entropic 证书为条件，不把新 cubic 端点检查伪称为 entropic 全链证明。

## 6. 后继精确分解的充分原件

RATIONAL_AND_QUALITY.json 额外保存全部 32×73 物理叶的四维质量和三条 law 的概率，逐树绑定完整 ZIP SHA、checkpoint 和原叶序。这些值来自本包已经重解码和重建的数据，不引入新候选、评分函数或决策规则。后续可使用恒等式

`sum p_new*q_new - sum p_old*q_old
 = sum p_new*(q_new-q_old) + sum (p_new-p_old)*q_old`

分别研究媒体质量变化和分配律变化的贡献。该分解尚未在本包执行，也不能由保存向量推断局部代理梯度已正确。

## 7. 预算、发布与未闭合部分

固定一进程：work 90 CPU 秒／140 wall 秒；发布软 CPU 99 秒、硬 100 秒、wall 150 秒；外部 service 155 秒，ROOT 的 H 等待上限另给 170 秒。真实 cgroup 为 1 GiB、swap0、CPU100%、affinity0、nice15。总输入读取 cap 768 MiB，检查 cap 48,000,000，单输出 cap 8 MiB，总输出 cap 32 MiB。旧负接收约 20.8 CPU 秒、旧 48 档案媒体接收约 10.1 CPU 秒仅用于预算估计，不是本接收器性能承诺。

正常七件输出为 ADMISSION、PARAMETERS、MEDIA、RATIONAL_AND_QUALITY、STRUCTURE_AND_DECISION、RESULT、MANIFEST。失败保留已写前缀及 FAILURE；任何不完整的接收都不能更新科学结论。所有输出 exclusive 创建、完整读回并记录 SHA。

仍未由本包闭合：历史 VJP 与新 Gram 的数学正确性、基底与 direction 的独立完整收缩、优化器全局最优、真实神经 head 输出重新执行、基础 encoder 训练、跨样本泛化及部署。接收完成后唯一可增加的结论是上述完整实际字节与原门的独立一致性。
