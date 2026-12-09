# 末层 actor 的两臂有限更新诊断：未封存、未执行

## 1. 要回答的窄问题

在已经通过完整原件和官方执行账本资格的 Hepta 原生生成路径上，检查两种具有相同理想总体目标的 actor 梯度能否完成真实参数更新、完整冷恢复和独立目标读数。生成器、encoder、Hepta core、四模态 decoder、actor 第一层全部冻结；仅更新 `actor.2.weight` 与 `actor.2.bias`。

两祖先固定为 `hepta-17-32` 和 `ordinary-17-32`，各有 root-success 与 own-excluded-cycle 两臂，每臂四次更新，总计 **16 次 SGD 更新**。每步在同一参数快照下计算 **两个独立的 H3 / N8 完整根估计**，取算术平均作为本臂的上升方向。固定 `lr=0.001`、无 momentum、无 clipping、无 weight decay；不依结果调参、追加样本或更换随机种子。

另有 **2 个初始状态与 4 个末端状态，共 6 个诊断读数**。全部 16 个原更新及其完整留存、官方账本门通过后，才打开 `DIAGNOSTIC_VALIDATION`。每模型恰好读取 8 个完整 iid root pairs，不做接受/拒绝筛选、不选择表现最好的 endpoint。该人口足以形成可核对的小规模数值诊断，不足以认证训练优越性、梯度方差优势或真实世界泛化。

## 2. 同一目标、两种估计

每个完整根独立抽取一个数据条件，再在这个 public condition 下生成两个独立的完整路径。固定外部 characteristic kernel、完整四模态 canonical codec 及 63×17 文本法则不变。

$$
S=k(Y_1,T)+k(Y_2,T)-k(Y_1,Y_2),\qquad X=(5-S)/6,\qquad q_\theta=\mathbb E[X].
$$

文本使用已经验证的完整解析积分；媒体使用实际量化读回值。每组合先计算相应 canonical 项，未截断 off-target 支持。外部 kernel 与评分定义不随被评分的 actor 参数学习。

独立 Bernoulli acceptance 使用当前根的原始 $X$，在第一个成功根停止，最多完成 $N=8$ 个完整根。两个估计都针对

$$
\Phi_8(q)=\sum_{n=1}^{8}\frac{(1-q)^n}{n},\qquad
\nabla_\theta\Phi_8(q_\theta)
=-\left(\sum_{n=0}^{7}(1-q_\theta)^n\right)\nabla_\theta q_\theta.
$$

Root-success 使用成功根的负完整 actor score；8 次均未接受则返回明确的全零向量。Own-excluded 使用同一已发生根序列上的

$$
-\sum_{j\le\tau\wedge8}
\frac{(b_j-a_{j1})S_{j1}+(b_j-a_{j2})S_{j2}}6,
$$

其中 $a_{ji}=\mathbb E_{\text{text}}k(Y_{ji},T_j)$、$b_j=\mathbb E_{\text{text}}k(Y_{j1},Y_{j2})$，$S_{ji}$ 为对应路径的完整 actor score。后一向量在无成功的 cap 上可以非零。旧 centered-cycle 也从同一序列计算并留存，作为代数诊断，不构成第三个训练臂或独立样本。

固定 θ 时，完整根独立且 score/可积性条件成立，两个原始向量的理想均值相同。有限 root cap 的系数相对 `log H` 梯度差至多 $3^{-8}=1/6561$，且 $\Phi_8$ 对 q 严格递减。此处是 terminal proper-pair global-data objective；**不继承正即时效用递归 NDU 的 proper 性，也不把这些结论用于 finite-catalog 的全 primitive cap**。

SGD 的上升向量直接为两个估计的平均值；不通过 Adam 的自适应归一化改变本轮对两种原梯度的比较。数学期望结论不等于 binary64/有限 PRNG 下严格无偏，也不意味着四步后实际目标必然改善。

## 3. 数据、随机性与信息边界

|角色|固定有限人口|何时构造真实数据|进入 actor 的信息|
|---|---|---|---|
|TRAIN|source 0…7 × mask 1…15，120 cases|每个实际尝试的完整根独立均匀抽样、有放回|仅该 case 的原始 public 张量及生成历史|
|DIAGNOSTIC_VALIDATION|source 1000…1007 × mask 1…15，120 cases|全部原 16 更新通过后，每模型固定 8 对|同一 target-free path 接口|

两个角色使用新研究独立 namespace，均不调用旧 qualification-only wrapper，不修改其 guard。新的 adapter 仅复用已 pin 的 `_draw_path(model, public, ...)` 原生 primitive；它没有 target 参数。target 只在两个路径完成以后进入 canonical proper score。

TRAIN 的种子由新 study profile、ancestor seed、step、estimate index、root attempt、stream role 派生；不包含 arm、模型参数、target、source index、case index、评分结果或实际停止次数。两臂有意使用相同潜在 owned seeds，初始模型数值身份也相同；模型分化以后不声称同轨迹，实际 PRNG 消费与 acceptance bit 长度全部记录。两个 estimate 及不同 step/attempt 的流彼此分离；不会因为前一估计早停而挪用其未发生的 suffix 流。

每个 readout 内的八对在理想模型下 iid。验证数据流与 TRAIN 全部分离；六模型使用同一预定验证 case 抽样，而每个 ancestor 的 initial 和两个 endpoint 有意共享生成流。它们是配对读数，不是六组独立实验。固定 readout namespace 的两个 ancestor 都使用相同数据条件，生成流由 ancestor 区分。

每对保存 public/target 原件、每层 policy/hidden/legal mask/selected score、所有 native trace 与原始 H-score 的 `None`、全部媒体、完整 RNG 前后身份、两条实际路径的 autograd score 与解析 softmax score。TRAIN 每对分别计算两次路径 autograd 后相加；READOUT 不调用 actor autograd，不把缺少的导数写成 0。

## 4. 人口与实际费用

|范围|完整 root pairs|core transitions / actor forwards|媒体文件|actor score autograd|优化器更新|
|---|---:|---:|---:|---:|---:|
|单次 TRAIN estimate|1…8|6…48|8…64|2…16|0|
|单次 TRAIN update，2 estimates|2…16|12…96|16…128|4…32|1|
|全部 16 updates|32…256|192…1536|256…2048|64…512|16|
|单个 readout，8 pairs|8|48|64|0|0|
|全部 6 readouts|48|288|384|0|0|
|完整研究|80…304|480…1824|640…2432|64…512|16|

每个完整 root pair 另计一次 data draw、一次 source constructor、一次 public tensor constructor、两次真实 encode、两次 Gaussian/categorical emission 与 canonical codec、一次完整 pair score。TRAIN 每根再计一次 acceptance coin；READOUT 没有 acceptance coin。每次模型初始化、checkpoint 恢复、完整留存和输入运输在对应任务资源账本另外计费；primitive、root 数或文件数都不冒充 FLOPs 或物理时间。

最后层 hidden width 为 32，单决策 score 范数上界为 $\sqrt{66}$。单步平均梯度的确定性上界分别为 $6\sqrt{66}$ 与 $8\sqrt{66}$，故单步理想参数位移上界约 0.04875 与 0.065。该界不要求减少 cap 分支或丢弃坏样本。实际 wall/CPU/峰值内存、完整字节数和所有失败原前缀仍必须分别通过运营门；数值域错误不会改称数学 cap。

## 5. 参数、checkpoint 与冷链

四个训练链都从对应公开原始 ancestor 经原 seed-0 loader 构造。训练开始前，完整模型参数 payload identity 必须匹配已经实际资格的初始模型；两个 arm 的完整 model/buffers/执行 flags/空 SGD state 数值 identity 还要在最终 16 更新总门中做实际比较。

每步保存完整原始均值向量、两个独立估计及所有根、前 checkpoint 身份、完整 model/buffers/SGD/history/下一步 owned-stream 定义与后 checkpoint。SGD 无 momentum 的 state 为空是算法定义；步数由显式完整 history 维护，不伪造 Adam 风格的 optimizer step tensor。数学全零梯度仍执行一次预登记 SGD 调用，不把未改参数当成未执行，也不要求参数位移大于某个阈值以通过。

后继仅消费完整准入的原前驱 checkpoint。禁止从 failed/UNKNOWN/未完整留存的 prefix 续训；失败后不换 key、不补抽，不把后来的成功 checkpoint 混入原链。前驱的完整原始文件由其原任务独立持久留存；后继保留精确版本、全部实际 mounted artifacts 校验、原件 manifest 与 checkpoint 身份引用，不递归复制所有祖先原始输出。

Kaggle `kernel-source` 的实际额外系统输出必须完整观察、计量、保全；不能照抄已经实际失败的旧“仅 30 文件 exact set”假设。运营层须基于已经真实通过的新 V2 输入准入语义，再独立固定本研究的 source/protocol/原任务身份。

## 6. 六个读数的解释

每个模型报告八个原始 X、八个 proper score、其算术均值与实际费用。独立验证流下，q 的算术均值在理想法则中是固定训练后模型的无偏条件读数；不把 `1/mean(X)` 宣称为无偏 harmonic utility。所有 initial 与 endpoint 都预先指定；不以最好的 endpoint 决定是否打开数据。

四次变化参数后的梯度不是同一个 θ 下的方差重复。每步两个独立估计、同根三种向量、六个配对读数分别具有不同相关结构，报告会保留这些区别。结果只能说明本轮完整数值接口是否运转及这些固定原读数如何变化；不承诺估计器普遍方差更小、架构胜出、foundation-model 级能力或最优预算/STOP。

## 7. 当前状态与封存前必须完成的事项

当前八个新源码模块、六个不变依赖、十一份固定输入已组成 29 成员的正式 DRAFT 科学封包。纯 stdlib 已逐字节核验全部来源/输入/归档，且运行入口明确拒绝 DRAFT；没有执行 Torch、生成数据、模型、optimizer 或 provider。旧 qualification、正流 catalogue、18+8 generator 研究的源码与原 key 均未修改。

Outer CLI 已覆盖 pre-claim/init/输入失败原前缀、22 个原 logical tasks 的纯文件准入，以及 16 更新→cohort-ready→6 readout 的不可跳过门。完整原前驱与初始输入、同一 18 字段环境和真实 checkpoint 状态必须逐任务核对。剩余事项是完整 DRAFT 的独立审阅、最终 metadata 封存、固定 URL 发布和新运营封装/留存门；封存后的 runtime owner 才能在新原 key 上执行，本草案没有 dispatch 权限。
