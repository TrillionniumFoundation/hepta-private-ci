# 固定 HCSN hidden 的单一二次读出诊断

**状态：blocked / not executed。** 本轮只设计协议，没有训练、重建 hidden、拟合新 readout 或安装依赖；没有改动已发布文件。固定规则见 [PROTOCOL.json](PROTOCOL.json)，原文件/状态/hidden 身份与旧验证控制值见 [INPUT_REQUIREMENTS.json](INPUT_REQUIREMENTS.json)。后者提取的是既有回执的 train/validation 白名单，不是本次新成绩。

## 1. 唯一问题与唯一配置

原 32 维 moment 诊断不能区分表示信息丢失与当前 affine score 读不出来。本项仅检验：**在原 hidden 完全相同的条件下，一个预先固定的二次 score readout 是否能利用原 affine head 未使用的预测关系？**

沿用 seeds 2941、2942、2943、2944、原四个 `zero_bp_ridge_<seed>.pt`、原 100×8×64 窗口，共每 seed 51,200 次目标曝光。训练章 I–VIII、验证章 IX–X、原状态重置规则、字节标签、窗口顺序都不变。全部模型参数冻结，零 backward。不增加 byte identity、输入历史或其他模型特征，不加载 BP checkpoint。

**每 seed 只新增一个完整二次 lift 和一次 ridge，λ 固定 10⁻⁶。** 原四 seed 都曾选此值，本轮在任何新分数前固定它；不重新运行五点 grid，不以新验证结果选择 λ、特征、degree、缩放或模型。原 affine 控制直接加载已保留、已固定 SHA 的 `ridge_readout_<seed>.npz`，不另拟合。四 seed 全部报告，不选最好 seed。

## 2. 全部四个 seed 必须先通过身份门

原回执环境为 Python 3.13.18、Torch 2.14.1+cpu、NumPy 2.4.6、CPU。后续记录实际 Python/Torch/NumPy、CPU、BLAS 与线程设置并尽可能复用原环境；版本字符串不能替代或放松身份门。七份原 protocol/runner/readout/parser/encoder 源码，以及 21 个原 corpus/checkpoint/window/ledger/readout/statistics 文件的 bytes/SHA 均已写入输入清单。

1. 每个文件必须匹配原 SHA/bytes。corpus 固定 174,311 bytes、SHA `01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e`。使用原 `corpus.load_book`，解析后只把 train/validation 章交给诊断。
2. `torch.load(..., map_location="cpu", weights_only=True)` 与完整 `load_state_dict(strict=True)`；原 `state_hash` 必须匹配 checkpoint、initial、encoder frozen hash。所有参数 `requires_grad=False`、grad 为 None；每阶段后检查完整 state hash 未变。不能用相同 seed 的重新随机初始化替代缺失 checkpoint。
3. 直接读取原 `[100,8,64]` windows，按原 window ledger 的 chapter/offset 与原字节逐段核对，检查 `exact_window_stream_sha256`。不重抽、不去重、不改成全部 104,061 个训练转移。
4. 使用原真实 `model(..., return_logits=False)["hidden"]` 与原 cache 算法。每 seed train 100 次 forward/51,200 targets；validation 53 次 forward/26,149 targets。`array_digest` 原样绑定每个数组的 dtype、shape、contiguous bytes；总 cache SHA 按原块顺序累计。**train 和 validation 都必须逐位匹配原 cache SHA**，数值接近不算通过。
5. 在原 100 个训练块上原样重算 `RidgeStatistics(32).add`，仅作身份复现。`count,x,xx,xy,counts,minimum,maximum` 的 dtype、shape、数组字节必须与原 statistics NPZ 全部相同；不设置事后浮点容差。
6. 用原 readout、原验证 cache 和原概率/评分函数，重现旧 validation target-loss digest、覆盖数和分数。digest 必须一致，不换用另一份旧 readout。

先完成四 seed 的全部 preflight 并保存回执，之后才允许任何新的 quadratic fit。任一门失败即停止新拟合阶段，保留实际差异，不能跳过该 seed 后挑选通过者。可临时保留约 40.13 MiB 的四 seed 原 32 维 hidden+labels 与块边界；不构造测试 hidden。

## 3. 精确 lift、缩放和目标

令原 hidden 为 \(h\in\mathbb R^{32}\)，使用原训练矩的均值/尺度：

\[
z_i=(h_i-\mu_{h,i})/s_{h,i},\quad
s_{h,i}=\sqrt{\max(\operatorname{Var}_{train}(h_i),10^{-12})},\quad
q_{ij}=z_i z_j\ (0\le i\le j<32).
\]

取全部 528 个平方/交叉项；顺序为外层 i 递增、内层 j 从 i 递增；无 √2 因子，不做 feature pruning、clip、PCA 或随机投影。只用原训练行拟合 q 的均值和标准差，同样固定 10⁻⁶ scale floor，定义

\[
\phi(h)=[z;(q-\mu_q)/s_q]\in\mathbb R^{560}.
\]

前 32 列与原 affine head 缩放完全相同。含截距维度由 33 变为 **561**。验证只使用训练尺度。bias 为训练 label mean \(\bar y\in\mathbb R^{256}\)，不受惩罚。令 W 为 560×256，N=51,200，只求一次

\[
\min_W\frac1N\sum_t\|W^\top\phi(h_t)+\bar y-y_t\|_2^2+10^{-6}\|W\|_F^2.
\]

G 为 560×560、B 为 560×256，按平均损失 convention 组装，解 \((G+10^{-6}I)W=B\)。不能把 λ 加到未除以 N 的 Gram 后仍称相同正则。normalization、moments、solve、scores 为 float64；hidden 身份检查保留原 float32。

每块至多 512 行，在原顺序累积 q 的 sum/min/max、QQ、HQ 和 QY；h 的统计块直接采用已严格重现的原 32 维矩。QY 用 `np.add.at` 聚合类别，禁止 N×256 one-hot。用原 centered/standardized 公式形成 G/B；不创建 N×560 或 N×561 大矩阵。严格 min==max 的常数列，centered covariance 行列与 cross 按原规则置零；负方差超过原 `1e-10*max(1,second_moment)` 容差即拒绝。

同一对称 regularized matrix 进行一次 `eigvalsh`，要求最小特征值为正，记录条件数估计；随后 `numpy.linalg.solve` 一次。禁止 inverse、jitter、伪逆、rank truncation 或改 λ 重试。相对 normal residual ≤10⁻⁸；所有数值有限。矩公式与逐训练块直接评分的 raw squared loss 绝对差须 ≤10⁻⁸。

检查嵌套 penalized objective：原 affine 权重扩展为 `[W_a;0]` 是新模型的可行值，故新最优 penalized objective 理论上不高于该值，数值容差固定 10⁻⁸。**这不意味着 raw training loss 必然下降，更不意味着 validation 必然改善。**

## 4. 指标、无选择规则与预定解释

两个 score head 都使用原 Euclidean simplex projection，再混固定 δ=10⁻⁶ 的 uniform(256)。不换 softmax、温度或新校准。原 affine score 后本来已有非线性投影；本项改变的是 projection 前的 score family。

主要比较固定为每 seed 的 `quadratic validation Brier − original affine validation Brier`。Brier 对 256 类求和后按 target 平均。全部四 seed、mean/median/range 都报告，不作确认性 p 值；四 seed 不是四本独立书。绝对差 ≤10⁻⁸ 标记为预定数值带内，不据此调参。

train 与 validation **分别**报告 raw squared loss、projection 后 Brier、NLL、accuracy；另报 penalized objective、条件数、normal residual。raw loss 与概率 Brier 不混用。统计贡献仍只有原 51,200 次曝光；额外 cache/评分扫描不创造独立数据。

已有浮点 affine 最小残差参考为 0.8269996152825285、0.8316176723215464、0.8318196147212297、0.8240279415535957，其来源 SHA 已固定。同步报告 quadratic raw training loss 是否低于该参考超过 10⁻⁸，避免把仅优于正则化 affine 估计器误称为优于全部 affine 函数。**这些参考仍是数值估计，不是严格证明的精确下界或概率 Bayes 界**，不为本项另做 affine 模型选择。

| 观察 | 允许的有限解释 |
| --- | --- |
| 仅 raw training loss 改善 | 原 affine head 未利用的训练样本关系可被此固定二次读出利用；不能由此声称泛化。若还低于已有 affine 数值残差参考，证据更直接，但仍不是形式化证明 |
| validation 概率 Brier 也改善 | 同书既有验证目标上有额外预测收益的探索性迹象；不是新盲测或跨用户推广 |
| train 改善、validation 不改善 | 更大函数族的拟合收益未转为本验证集收益，可能存在过拟合或估计问题 |
| 不改善或数值门失败 | 该固定配置未给出正面证据；门失败只说明无法形成同输入比较。不能证明信息全丢失、所有非线性读出失败或 BP 必要 |

φ 是 h 的确定性函数，并保留其经非零尺度变换的原坐标；没有新增外部信息。真正相同的 hidden 仍不能被 quadratic 区分。本项不能一般识别所有表示碰撞。

**不构造 test batches/hidden，不评分 test，不提取 test NPZ，不根据旧或新 test 分数选择。** 原完整 corpus 和旧回执包含历史测试材料，但诊断仅使用明确 train/validation 白名单；旧 test 已经暴露，不能拼成新盲测。validation 也曾用于历史选择，必须标探索性复用。

## 5. 资源与完整成本上界

CPU、seed 顺序执行；Torch intra-op 2、inter-op 1、BLAS 2，原 deterministic algorithms。总 encoder forward 至多 612 次（4×153），每 seed 一次新 quadratic solve；train/validation 概率评分各一次/方法。不为失败追加 seed 或配置。

| 项目 | 设计规模，非实测 |
| --- | --- |
| 参数量（含 bias） | 8,448 → 143,616，17 倍 |
| centered Gram | 32×32 → 560×560，规模约 306.25 倍 |
| 512 行 float64 lift | 2,293,760 bytes = 2.1875 MiB |
| G+B | 3,655,680 bytes，约 3.49 MiB；另计 solver、系数和概率化工作区 |
| 原 hidden+labels cache/seed | 10,519,464 bytes，train/validation 合计 |
| 朴素完整 Gram | 每 seed 16.05632G multiply-add；按两 FLOP/MAC，四 seed 约 128.45 GFLOP，不含预测、谱诊断、solve |
| 限制 | soft 840 s / hard 900 s；进程 RSS 1 GiB；live numeric arrays 128 MiB；工作文件 128 MiB；最终产物 32 MiB |

外层监督执行硬时间/RSS 限制，块与阶段间检查其余预算；无法执行限制则不启动。超限保留 partial/failure，不缩小特征/seed 或放宽预算后沿用同一协议身份。

计时包括输入校验/staging、load、encoder/cache、原矩与 affine 复现、q/normalization、G/B、谱诊断、solve、train/validation score multiplication、排序投影/混合、评分、写盘/hash 和总 wall time。分别列共享 encoder、quadratic 增量和 affine scorer 成本，不仅报告 solve。

最终每 seed 保留 G/B、两层 normalization、λ、W、label mean、门/失败、资源计量与原 cache SHA；validation 留 paired target、raw loss、Brier、NLL、预测/正确性和块长度，train 留聚合与流摘要。不留完整 256 概率矩阵。临时 32 维 hidden 计入工作目录上限，不自动收入最终包；保存失败也必须记录，不能删除不利结果。

560 特征超过现有 native `HeadLearningContractV1` 的 64-feature 上限，256 byte 输出也超过其 16 action 上限。这是原 Python 小文本模型的表示诊断，不是可直接发布的 native CellHead；不修改 production 合同，也不能省略扩容成本来声称全面训练优势。

## 6. 当前阻塞与停止条件

原 request 为 `ce99-natural-text-zero-bp-20261229-v1`，frozen commit `428200f5e990abfddf3dda73795091ed79646dfd`。历史 8,595,331-byte 包的清单/SHA/成员完整，但没有可用 locator。受控 ROG 任务目录无原 ZIP/checkpoint，`/usr/bin/python3` 无 Torch；进程清单续页因 durable inventory source row bound exceeded 未返回 job 元数据。具名 Git 研究树和根代理 Library 定向查询未定位原包；没有广扫其他目录或绕过边界。

因此当前只有协议与既有身份，不存在可报告的新 hidden 或成绩。缺任何原件、文件/state/hidden/moment/affine digest 不一致、出现梯度/权重变化、数值失败、资源约束不可执行或达到预算，均停止并保存具体 gate。不能以近似 hidden、替代模型或重抽窗口来冒充同输入实验。本轮没有扩大搜索或安装依赖；后续可以在记录来源和版本的独立恢复阶段取得原件并建立运行环境，只有全部身份与数值门通过才允许新拟合，恢复动作本身不计作实验成功。

若原件与环境恢复，应在看到任何 quadratic 分数前一并冻结本协议、输入清单、有限实现与外层执行计划的 SHA。本提议不声称已关闭表示学习 blocker。
