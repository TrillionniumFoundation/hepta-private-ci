# 联合模型候选的独立评估、接受与回滚合同

本文允许 encoder、Hepta core、decoder 和 policy 一起变化，使用候选各自真实 law 的新样本比较固定外部目标。它不沿用“环境固定”的 policy-improvement 保证，也不依赖候选梯度一定正确。当前状态为前瞻合同：未启动新的训练、科学评估或自动部署。

## 1. 下一自然任务的范围

与运行侧对齐的下一任务是 caption → image feature。旧 8 张公共图的 image-feature pilot 不作为新任务的训练或 heldout 证据；243M 参数组件回执中的 synthetic_features=true、natural_media=false 也不能提供自然评估结果。

计划只向控制器提供文本及已声明的内部状态；image target 只用于训练损失或独立评分，不能泄漏到推理条件。缺失的 image/audio 条件按固定 mask 处理。当前没有已接通的自然 audio/text rendering 或 video 验证，本任务只报告 image-feature 质量。

文本路径沿用固定 MUNI source 的 EmbeddingGemma-300m 配置、BF16 SentenceTransformer 调用、normalize_embeddings=False 及原 text mean/std。CLIP text 不是这个编码空间的替代品。[3] 新文本模型 revision、tokenizer、许可证授权状态、全部字节身份、caption/image split 仍须在执行前完成接纳和冻结。

外部候选主评分拟采用冻结 CLIP image target cosine，生成特征先按固定规则反标准化，再归一化。MSE/retrieval 可另报为预声明辅助指标。这个评分衡量特征任务，不能直接声称像素图像、人类偏好或自然四模态生成质量。147 参数 reference 内可学习的四头自评分 G 不用作联合 decoder 候选的外部改进证据。

## 2. 执行前冻结的最小记录

| 字段 | 必须固定的内容 |
|---|---|
| target | joint-root CE、平均 conditional CE 或风险中性均值；prompt 总体或固定 benchmark 权重 |
| quality | 外部 scorer source/weights/preprocessing、输出单位、辅助/非劣指标及其独立门槛 |
| reward | 全部质量权重、实际执行调用的费用函数、STOP/decoder 费用时点、风险参数及折扣 |
| domain | 对全部合法轨迹成立的共同 \(T\in[L,U]\)、failure/timeout 处理、数值误差预算 |
| candidates | incumbent 与全部待评估 encoder/core/decoder/policy 的 source、权重及 sampler 身份 |
| data | train/tuning/evaluation 的内容身份、分组去重、可见/缺失模态、target 可见性 |
| sampling | 各自 law、coupling、独立评估单元、每 prompt 样本量及固定/序贯 looks |
| decisions | 最低有效增益、非劣门槛、总错误概率、候选/looks 分配、最大评估资源、回滚版本 |

若成本用 logical work units 定义，就报告该单位；若声称 latency/energy 收益，须另固定实际测量与噪声块的合同。controller、filter、额外 critic 查询和 decoder 的真实调用不能漏记。离线评估额外枚举的资源单独记账，不伪装成在线推理免费计算。

训练、tuning 和本轮候选身份的生成/筛选与新的 evaluation 单元隔离。单候选在评估前选定；多候选先冻结完整有限家族，才可使用第 6 节的联合门选择赢家。按同一 image/scene/subject 派生的 captions 或裁剪不能未经分组说明就充当独立 train/test 记录。固定有限 benchmark 上的结论与面向新 prompt 总体的泛化结论分开。

## 3. 从各自真实 law 取 paired 样本

设候选 j 和 incumbent 0 在 prompt \(X_i\) 下分别产生完整回报 \(T_{j,i},T_{0,i}\)。每一边都要执行自己的 encoder、状态转移、动作/STOP、decoder 和成本路径。

可以使用同一个独立 base-noise \(U_i\) 构造两边，也可以在 pair 内独立采样，但各边 marginal 必须是对应模型真实 law。不能把 incumbent 的固定 N/U/action 历史强行 replay 给候选，然后把固定历史梯度验收当作真实候选质量分布。

不同评估单元之间须满足所用浓缩界的独立性；一个 pair 内允许任意已声明的相关性。共用 base 只选择 coupling，其方差作用取决于
\({\rm Var}(Y_j-Y_0)={\rm Var}(Y_j)+{\rm Var}(Y_0)-2{\rm Cov}(Y_j,Y_0)\)。
协方差可正可负，不能承诺必然降方差。它也不提供 score/path gradient 的正确性证据。

数值拒绝、超时和非有限输出不得被丢弃后静默重采样。若评分定义已预先给出合法的有限 failure 回报，则按该定义计入；否则本轮证据记为无效或 inconclusive，保留原件。不能看完结果再修改 bounds 或 failure 规则。

## 4. Joint-root CE：直接 paired 有界量

以下只针对已声明的加性回报 + entropic CE 子类。固定全局 \(\eta>0\) 和共同常数 center \(c\)，令

\[
h(T)=e^{-\eta(T-c)},\qquad u_\eta(T)=\frac{1-h(T)}{\eta},\qquad
a=e^{-\eta(U-c)},\quad b=e^{-\eta(L-c)},\quad V=(b-a)/\eta.
\]

Joint-root CE 把 prompt 也纳入根期望；提高
\(E[u_\eta(T)]\) 与提高该 CE 精确同序。这里 c 对所有 prompt 和候选相同；prompt-dependent center 会隐式重加权 pooled surrogate。

取 \(D_i=u_\eta(T_{j,i})-u_\eta(T_{0,i})\in[-V,V]\)。
对 N 个独立评估单元，经典 Hoeffding 界给出双侧半径 [1]

\[
r_N=2V\sqrt{\frac{\log(2/\delta)}{2N}},\qquad
P\{|\bar D-E D|>r_N\}\le\delta.
\tag{1}
\]

若 \(\bar D-r_N-e_{\rm num}>0\)，则在覆盖事件上候选的真实 joint-root CE 改善。\(e_{\rm num}\) 必须覆盖 pair 两边及均值计算，不得在没有依据时缺省为零。

若要求 CE 至少改善 \(\Delta>0\) 个奖励单位，可以直接比较

\[
D_i^\Delta=e^{-\eta\Delta}h(T_{0,i})-h(T_{j,i}).
\]

其期望非负当且仅当候选 CE 增益至少为 \(\Delta\)。该量区间为
\([e^{-\eta\Delta}a-b,e^{-\eta\Delta}b-a]\)，幅宽
\((1+e^{-\eta\Delta})(b-a)\)，代入 (1) 的通用有界均值公式即可；数值预算还需覆盖阈值指数。

\(\eta=0\) 单独使用 \(T_j-T_0-\Delta\)，不从近 1 指数相减恢复均值。tiny-\(\eta\) 的近中性分支必须沿用已有显式 value/gradient 误差预算，不能无声把真实 CE 换成均值。

## 5. 平均 conditional CE：先分层，再转 log

目标若为
\(\sum_{\ell=1}^n w_\ell\,{\rm CE}_\eta(T_\theta\mid x_\ell)\)，其中固定 prompt 权重 \(w_\ell\ge0,\sum w_\ell=1\)，不能用第 4 节 pooled J 差替换。

对每个冻结 prompt、每个 arm，从其真实条件 law 取得 M 个完整 trajectory。记
\(z_{\theta,\ell}=E[h(T_\theta)\mid x_\ell]\)，样本均值为 \(\bar h_{\theta,\ell}\)。
给每个 cell 分配 \(\delta_{\theta,\ell}\)，构造

\[
\rho_{\theta,\ell}=(b-a)
 \sqrt{\frac{\log(2/\delta_{\theta,\ell})}{2M_{\theta,\ell}}},
\quad
z^-_{\theta,\ell}=\max\{a,\bar h_{\theta,\ell}-\rho_{\theta,\ell}-e^z_{\rm num}\},
\quad
z^+_{\theta,\ell}=\min\{b,\bar h_{\theta,\ell}+\rho_{\theta,\ell}+e^z_{\rm num}\}.
\tag{2}
\]

全部 cell 同时覆盖时，固定 benchmark 的真实平均 CE 增益至少为

\[
G^-_j=\sum_\ell\frac{w_\ell}{\eta}
 \log\frac{z^-_{0,\ell}}{z^+_{j,\ell}}-e^{\log}_{\rm num}.
\tag{3}
\]

对应上界把 numerator 换成 \(z^+_{0,\ell}\)、denominator 换成 \(z^-_{j,\ell}\)，并加 log 数值预算。共同 \(a>0\) 保证数学上的 log 有定义；若浮点不能兑现该范围或数值预算，本轮不满足接受条件。

固定 benchmark 用 (3) 即可。若 n 个 prompt 本身是从目标总体独立抽取、要声称总体平均 conditional CE 改善，还需加入 prompt 层误差。共同回报幅宽 \(W=U-L\) 给真实每-prompt CE gain 范围 \([-W,W]\)；例如均匀权重时，再减
\(2W\sqrt{\log(1/\delta_X)/(2n)}\)，并把 \(\delta_X\) 与所有 inner-cell 的错误预算相加。相关 caption/同一 scene 必须先按真正独立单元分组。

可选的已实现路线是每 prompt 用 M≥d 个条件 IID 完整 trajectory 构造 distinct-index polynomial forward 值 \(\widehat P_d\)。若统一截断界为 \(B_d\)，且
\(|\widehat P_d-c_0|\le S_d=\sum_{k=1}^d r^k/(\eta k)\)，则 paired group 差幅宽为 \(4S_d\)。对独立 prompt/group 的均值，真实平均 CE 增益下界为
\(\bar D-4S_d\sqrt{\log(2/\delta)/(2N)}-2B_d-e_{\rm num}\)。
这条路线需要此前的独立 group、固定 bounds/eta/degree 及 \(M\ge d\) 合同，不能把四个非 IID 模态当成四个复制样本。

## 6. 多候选、重复查看与自适应轮次

对预先冻结的有限 J 个候选，即使共用 prompts 和 base seeds，也可把错误预算分给所有候选、所有必要 score cells 和全部预声明 looks。联合覆盖事件上，再按结果选最大下界的候选仍然有效。只给最后选中的赢家分配 \(\delta\) 无效。

自适应研究可在第 j 轮使用过去信息训练并选择新 candidate/incumbent；但本轮两者、目标和抽样计划必须在新评估数据前冻结。已经参与后续训练或 tuning 的历史评估记录，不再充当新的 heldout。只换 seed 而复用已见 prompt，只能增加相应固定 benchmark 的条件随机性证据，不能恢复 prompt 泛化的独立性。轮内不可一边查看 heldout 结果一边修改 candidate，还继续沿用同一个已检验身份。

一个简单的可审核分配是

\[
\delta_{j,t}=\frac{\delta_{\rm total}}{j(j+1)t(t+1)},\qquad j,t\ge1.
\tag{4}
\]

t 是预声明的 look/sample-count 身份，不是事后重编号的成功查看。每个 \((j,t)\) 再分给相应 cells；总和不超过 \(\delta_{\rm total}\)。条件于过去，本轮 fresh 数据上的 Hoeffding 界成立，再作可数 union bound，所以允许按已覆盖的 looks 提前停止。[1,2]

不重复使用固定样本量的 t 区间来无预算地窥看。若要采用更紧的 confidence sequence，可替换为经过单独证明、实现及冻结的边界；本协议的默认公式就是 (1)–(4)，不把方法名当成实现。

## 7. 接受、保持 incumbent 与回滚

| 结果 | 动作 |
|---|---|
| 数据/模型/scorer/成本/数值合同未满足 | 不作质量接受决定，保存原因及原件 |
| 主目标 lower bound 达到预声明 gain，且全部非劣门通过 | 接受此完整候选身份，保存原 incumbent 供回滚 |
| 区间跨越门槛 | inconclusive；按已冻结 looks/资源继续 fresh 评估或保持 incumbent |
| upper bound 显示不满足预声明退化门槛 | 拒绝候选；若它已经在独立 guard 阶段运行，恢复已保存版本 |

上线后再次作质量 guard 或统计性回滚也消耗错误预算，不能无限免费重检。纯工程身份不符、解码失败或预算违约可以按已声明运行合同立即回滚；那是工程事件，不伪称得到了统计退化结论。

接受记录包含所有尝试过的候选、每个 prompt/seed 的两个原始输出与质量/成本、完整 continuation/STOP 路径、评分 bytes、raw confidence cells、预算消耗、失败原件和最终版本身份。只保存 best seed 或最终均值不构成这个合同。

这些结论是给定外部目标与抽样假设下的有限错误概率保证。它们既不证明全局最优，也不意味着每个 prompt 或每种模态都改善。若要求各模态不退化，须预声明相应外部指标及联合门；没有自然输出或评分器的模态不能标作通过。目标/数据分布/scorer 改变后需重新声明比较，有限样本接受不意味着永远无错。

## 8. 两个实现边界

**直接采样优先于无证 importance weighting。** joint encoder/core 改动会改变 reset law。用旧 law 的样本重加权时，似然比可能无界；有界回报不意味着加权回报有界，因此不能直接套 (1)。需要先证明所用支持、ratio 上界或有效矩/截断偏差预算。默认合同从两边各自 law 直接采样，不需要这个额外条件。

**精确 STOP 边缘化可以接入评估。** 给定完整 world/noise 的唯一 CONTINUE 前缀，若合法可选 STOP 概率为 \(h_k\)、\(S_0=1,S_{k+1}=S_k(1-h_k)\)，则
\(\sum_{k<K}S_kh_k+S_K=1\)。
用这些权重对全部可行 stop-time 的 utility 或 h-value 求和，是原 policy 在该 world 下的 action 条件期望，仍位于原有界区间。这里两臂必须使用同一个已声明 joint coupling，并对同一 sigma-algebra（两臂完整 environment worlds）取 paired 差的条件期望，才有 Var(E[D|F])≤Var(D)。分别改变两臂 conditioning 或 action coupling，不自动得到 paired 方差下降；world、prompt、评分和泛化不确定性仍在。

上述边缘化不允许 controller 读取 target 后挑最优 stop-time。离线枚举与真实在线策略是两个计算过程；在线路径费用按原算法准确记录。prefix features 和 terminal rewards detach 时，只能称相应 policy-only 梯度，不能据此宣称 joint encoder/core/decoder 梯度已验证。平均 conditional CE 仍需先对 world 求 Z 的期望再取 log。

## 9. 已知 source 与尚缺条件

已实际读取的固定 source：

- MUNI commit 581bcab7921f2046342c294dc4559c806d5e301c，文本 feature source blob 0671928b5a13723f982926d2ea6bbde3e8ce2ca3，数据配置 blob 377b6b78870ac1043c01b237bc406924af45d24c。[3]
- 既有自然 pilot 的 quality_contract.py blob 3483f8f79bc9b66949f51962c85ebb1925ed2df7，固定 CLIP source d05afc436d78f1c48dc0dbf8e5980a9d471f35f6，ViT-L/14 weights SHA256 b8cca3fd41ae0c99ba7e8951adf17d267cdb84cd88be6f7c2e0eca1737a03836。

这些身份不自动完成新 caption 任务的数据、文本资产、候选、费率或风险目标冻结。下一实际工作是完成第 2 节记录并建立合法的 train/tuning/fresh evaluation 入口；本文件没有替它们编造通过回执。

## 来源与衔接

[1] Hoeffding, W. (1963). Probability Inequalities for Sums of Bounded Random Variables. Journal of the American Statistical Association 58(301), 13–30. [DOI](https://doi.org/10.1080/01621459.1963.10500830)；[原论文扫描](https://www.cs.rpi.edu/academics/courses/spring06/random/hoefding.pdf)，Theorem 2。

[2] Howard, S. R., Ramdas, A., McAuliffe, J. and Sekhon, J. (2021). Time-uniform, nonparametric, nonasymptotic confidence sequences. Annals of Statistics 49(2), 1055–1080. [DOI](https://doi.org/10.1214/20-AOS1991)。本文件采用明确写出的 Hoeffding 加错误预算求和，不声称实现了该论文全部边界。

[3] [MUNI 固定文本 feature source](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/scripts/data_prep/image_text_audio/features.py)；[固定数据与资产配置](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/configs/data/image_text_audio.yaml)。

仓内方法衔接：trajectory_ce_flattening、controlled_ce_approximation、polynomial_cotangents、tiny_eta_profile；使用前保留各自的固定范围、独立性、一阶或数值合同。
