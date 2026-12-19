# 固定策略递归 NDU 到完整生成器参数：公式与真实核验

本次已将递归 NDU 从终端效用表和 5,200 个末层参数，接到当前生成器与 residual 的全部 **16,792 个注册参数、67 个张量**。真实 12 格全部完成，保存 201,504 个平均目标参数偏导。52,992 个逐请求方向有限差分比较和 1,656 个平均目标比较全部通过；最大误差分别为 \(1.8588101977773386\times10^{-10}\) 和 \(1.1558762562542679\times10^{-10}\)。

这是已开放数据、固定 H2 策略、固定后验与外部噪声律的完整参数链核验。训练更新与策略重新选择次数均为 0，没有生成质量或泛化提高的实验结论。主数据为原始 `summary.json`，SHA256 `c7ceec559b19b64bb87aaa3bd1162857d9a18d88d4c666340566e82c85a50058`；完整明细为 `analysis.json`，SHA256 `949b0c9e8be9ffe7433d6666253774b5c661f6287be6b1e07d406e97ecf49e6e`。发布时若仅脱敏精确任务路径前缀，应保留此原始 SHA lineage。

## 1. 数学合同

对请求 \(i=1,\ldots,32\)，观测 \(x_i\)、60 状态后验 \(p_i(h)\)、生成硬币分布、噪声方向和费用均固定。保存策略是请求与历史节点到动作的表 \(\pi_i(n)\)。参数扰动后动作表不变：

\[
s_{i0}(\theta)=F_{\rm init}(x_i;\theta),\qquad
s_{ic}(\theta)=F_{\pi_i(n),k(c)}(s_{in}(\theta);\theta).
\]

这不同于将改变后的状态再次送入某个固定权重的反馈分类器。后者的动作可能改变，或需要状态到策略的额外导数。

本次沿用固定 \(T=2\) 结算：STOP 冻结输出至终点，其 hidden-state 风险始终用 \(\eta_2\)。设

\[
U_{inh}(\theta)=.55\,\frac14\sum_m e^{-L_m(y_{in}(\theta),h)}
+.45\prod_m e^{-L_m(y_{in}(\theta),h)}.
\]

STOP/叶端值为 \(J_{in}=\mathcal C_{\eta_2,p_i}(U_{inh})\)；继续执行动作 \(a\) 时，

\[
J_{in}=-\kappa A_a+
\mathcal C_{\eta_{\mathrm{depth}(n)},(1/2,1/2)}
(J_{ic_-},J_{ic_+}),\quad
\kappa=.01/18336.
\]

主标量是
\[
\mathcal J(\theta)=\frac1{32}\sum_i
\{J_{i0}(\theta)-\kappa\,10368\}.
\]

它是逐请求条件递归 NDU 的算术平均，不是跨请求 CE。预算为 25184；H2 范围不等于该预算内所有更长历史。状态与预算范围见 [MODEL_WELLPOSEDNESS_ZH.md](MODEL_WELLPOSEDNESS_ZH.md)。

## 2. 完整参数梯度

固定概率和 \(\eta>0\) 下，
\[
\mathcal C_{\eta,p}(v)=-\eta^{-1}\log\sum_jp_j e^{-\eta v_j},
\quad
\frac{\partial\mathcal C}{\partial v_j}
=\frac{p_j e^{-\eta v_j}}{\sum_\ell p_\ell e^{-\eta v_\ell}}=:q_j.
\]
\(\eta=0\) 时导数为 \(p_j\)。有限树、固定离散策略与概率律、参数无关费用，以及所调用前向算子的局部可微性，给出
\[
\nabla_\theta\mathcal J=
\frac1{32}\sum_{i,n,h}
w_{inh}(\theta)\nabla_\theta U_{inh}(\theta),
\quad w_{inh}=\frac{\partial J_{i0}}{\partial U_{inh}}.
\]

\(w\) 是各层 coin 倾斜权重与终端 hidden-state 倾斜权重的链式乘积，并将重复到达同一终端的历史相加。每请求权重非负且总和为 1。它既不是参数梯度本身，也不能把 BSDE 的 \(Z\) 直接换名为参数梯度。

证明从叶端 CE 导数出发，逐层应用有限树链式法则即可。真实质量链仍需展开：
\[
\nabla_\theta U=
\sum_m\frac{\partial U}{\partial y_m}
\left(\frac{\partial D_m}{\partial\theta}
+\frac{\partial D_m}{\partial s}\nabla_\theta s\right),
\quad
\nabla_\theta s_c=
\frac{\partial F}{\partial\theta}
+\frac{\partial F}{\partial s}\nabla_\theta s_n.
\]
共享 core、共享初始 latent、initial-only anchors 和同一参数多次调用的贡献必须全部相加。初始状态 \(c=h\) 与 core 输入 \(x=h\) 有共同来源，两个路径都需保留。

独立核对 \(w^\top dU/d\theta\) 时，\(w\) 是当前点的固定 cotangent。不能另造依赖 \(\theta\) 的加权效用后又对 \(w\) 求导，那会增加不属于原一阶链式法则的项。实现以 NumPy 递归伴随产生常量权重，再用 Torch 做真实质量 VJP。相关证明见 [RECURSIVE_ADJOINT_ZH.md](RECURSIVE_ADJOINT_ZH.md) 与 [H2_HEAD_VJP_ZH.md](H2_HEAD_VJP_ZH.md)。

本公式没有包含可学习后验/转移概率的 law derivative、动作随机化 score、参数相关费用或 \(\eta\) 的导数。当前 Hepta first-passage 概率参与确定性均值 reset，没有抽样成 spike 事件。若改变这些合同，需另加相应导数；上游 NDU-RL 的 CE 外动作混合也不能混用 CE 内动作公式。

## 3. 修复梯度语义，同时保持冻结前向

冻结 residual 源的构造函数会 `freeze(base)`，其 initial 又用 `torch.no_grad()` 调用 base.initial。因此只打开 requires_grad 仍会截断 encoder、fusion 和初始 core 的梯度。

新 [full_generator_vjp.py](full_generator_vjp.py) 独立定义可微 initial，调用原 base.initial 并保留原 latent/core/anchor clones，同时解除这一处梯度隔离。旧文件和旧训练行为不变；这是以后训练完整生成器所需明确采用的新语义。

真实核验中，新包装器与原同稀疏 F64 图的 latent/core 逐值误差均为 **0**。原全 73 节点 F64 与既有独立 NumPy latent 的最大误差为 \(1.3322676295501878\times10^{-15}\)，效用为 \(3.3306690738754696\times10^{-16}\)。这报告实际有限计算，不承诺不同 BLAS 形状恒等逐比特相等。

| 参数组 | 参数数 |
|---|---:|
| encoders | 2544 |
| fusion | 588 |
| core、LayerNorm、七个 softplus 向量 | 1308 |
| 原 base.refine | 624 |
| first heads | 1248 |
| last heads | 5200 |
| residual drive | 4656 |
| residual delta | 624 |
| 合计 | 16792 |

base.refine 从未被 residual 转移调用，624 个参数严格零梯度，但仍保留在 67 张量、16,792 参数及方向检查中。当前固定策略还使 Hepta drive/delta 模态 1、2、3，以及 ordinary 模态 2、3 的梯度为零。报告保留逐张量最大请求梯度范数及 unused 次数，不把平均抵消与整块未使用混为一谈；也不把这些局部零解释为模块对所有策略都无训练价值。

## 4. 预冻结检查与全部 12 格

[协议](FULL_GENERATOR_VJP_PROTOCOL.md)、[实际驱动](audit_full_generator_vjp.py) 和 [合成预检](verify_full_generator_vjp.py) 均先冻结后执行。每个张量取一条本块 \(\sin(j+1)\) 单位方向，再加全参数 sin/cos 两条，共 69 条；步长固定 \(10^{-5},10^{-6}\)。两步长分别通过
\[
|\mathrm{FD}-\mathrm{AD}|\le
2\times10^{-9}+2\times10^{-6}\max(|\mathrm{FD}|,|\mathrm{AD}|).
\]
没有改阈值、步长、方向或择优报告。

有限差分走独立 NumPy/SciPy encoder、LayerNorm、Hepta/ordinary core、residual 和 head/quality 全链，不读 Torch 梯度。它检查 69 个声明线性组合，不是逐坐标独立核验全部标量偏导，也不是全局浮点证书。合成 seed 930299 的四种 mode/arm、104 个预定方向比较先通过，最大误差 \(4.736416367077077\times10^{-11}\)，并检验恢复的 encoder 连通性、anchors 和预定多动作路径。

所有真实 12 格如下。不同 \(\eta\) 对应不同目标，表中 NDU 数值不能直接跨风险合同排名。

| mode | arm | profile | mean 条件递归 NDU | 全参数梯度范数 | 最大请求 FD 误差 | 最大 mean FD 误差 |
|---|---|---|---:|---:|---:|---:|
| hepta | latest | neutral | 0.597004998107 | 0.0648239655 | 1.7859e-10 | 7.5306e-11 |
| hepta | latest | constant | 0.595598793623 | 0.0643958537 | 1.5709e-10 | 8.3752e-11 |
| hepta | latest | increasing | 0.594199656381 | 0.0639135052 | 1.3439e-10 | 8.7243e-11 |
| hepta | initial_only | neutral | 0.596994736482 | 0.0650545651 | 1.7859e-10 | 9.7826e-11 |
| hepta | initial_only | constant | 0.595588061192 | 0.0646349265 | 1.5709e-10 | 9.7294e-11 |
| hepta | initial_only | increasing | 0.594188136647 | 0.0641490390 | 1.3439e-10 | 8.0763e-11 |
| ordinary | latest | neutral | 0.595570017018 | 0.0580584027 | 1.8588e-10 | 1.1559e-10 |
| ordinary | latest | constant | 0.594219938650 | 0.0577632220 | 1.6449e-10 | 7.9125e-11 |
| ordinary | latest | increasing | 0.592882186705 | 0.0574203388 | 1.4404e-10 | 1.0626e-10 |
| ordinary | initial_only | neutral | 0.595590466672 | 0.0570717683 | 1.8588e-10 | 1.0411e-10 |
| ordinary | initial_only | constant | 0.594237553417 | 0.0581034363 | 1.6449e-10 | 9.4573e-11 |
| ordinary | initial_only | increasing | 0.592899058750 | 0.0577510260 | 1.4705e-10 | 8.1094e-11 |

neutral=(0,0,0)，constant=(4,4,4)，increasing=(2,4,8)。

直接递归 CE autograd 与独立 \(dV/dU\) contraction 对全部平均参数偏导的最大差为 \(3.469446951953614\times10^{-18}\)。其中 5,200 个末层偏导继续与此前独立解析 H2 头梯度比较，最大差 \(5.204170427930421\times10^{-18}\)。这两项检查分别约束风险递归接合与真实质量到参数的链式关系。

## 5. 可微性边界实查

LayerNorm 的 epsilon 为 \(10^{-5}\)，没有零方差分母；有限输入的 tanh、sigmoid、终端质量与固定 \(\eta\) 的 logsumexp 光滑。目标 argmax 只是固定标签。

Hepta 实现的 \(d=\mathrm{barrier}-v=0\)、pre-clamp logCDF=0 和 softplus 阈值 20 被作为潜在真分段边界检查。原 F64、NumPy 与所有预定 plus/minus 扰动分类一致，没有边界相等或跨越。实际 Hepta 扰动点最小 \(|d|=0.7442801443932228\)，pre-clamp logCDF 距零最小 \(0.5390487076458105\)；softplus 基线阈值距离至少 19.3277258873。没有通过放大误差容差绕过边界。

稳定 first-passage 的 \(rz=0\) 是两个等价 image-term 公式的选择点，不应自动称作数学 kink。它的 crossings 单列，本次为 0。erfcx/log_ndtr 的 AD 经过整条 NumPy/SciPy 方向差分核验。

这些是当前点和声明扰动点的有限检查，不证明整个任意参数盒内光滑、全域浮点正确性或无限期稳定。没有把“端点未跨支”说成整段连续参数邻域的形式化证书。严格数学梯度结论仍以所调用映射局部可微为前提。

## 6. 执行、计算和数据证据

既有独立 CPU venv 执行，Python 3.14.4、NumPy 2.3.5、SciPy 1.16.3、Torch 2.14.1+cpu，单 CPU thread，无新增依赖。真实实际任务 `1a275a788ee-10ced-1a6de` 由正常 H status 读回 succeeded、exit 0、output_complete=true、output_durable=true。主函数计时 14.228413940989412 秒；不含 Python import、远程传输或 Git 发布。预检任务 `1a275a6918d-10ced-1a6cd` 同样正式读回通过。

稀疏执行是三种固定策略的可达历史并集，四模型分别保留 110/110/110/112 个 request-node 对、73/73/72/74 个终端对；数学目标与全部 73 节点前向已核对。它是本次导数审计的精确剪枝，不是把枚举 planner 的成本变成免费的部署收益。

| 已知 dense contraction 项目 | MAC |
|---|---:|
| Torch 原全树、原稀疏与 AD 稀疏 forward hooks | 42,898,368 |
| 396 次 reverse passes 的 Linear backward hooks | 446,259,264 |
| 1,104 个独立 NumPy FD 的 latent/head 前向 | 856,536,192 |
| NumPy FD 的额外边界观察线性计算 | 43,718,400 |
| 四模型 NumPy 基线与边界观察（同固定形状推得） | 3,261,792 |
| 上述已知项之和 | 1,392,674,016 |

Backward ledger 按实际触发的 Linear backward hooks、weight gradient 和存在的 input gradient 形状计数。它是 dense contraction 账本，不是所有硬件指令或 kernel 内部实现的证书。最后一行基线成本由相同固定形状的 FD 总账除以每模型 276 次扰动推得，明确为代数推算。bias、LayerNorm、特殊函数、质量/CE、序列化和内存均非零，未并入 MAC 总数；总 wall time 包含实际主函数工作。没有训练 optimizer step。

保存 4 个 NPZ 共 **17,854,115 bytes**，包含完整基线参数、节点 latent/core、效用、保存策略、全部平均梯度、逐请求方向投影及完整 plus/minus 根值。全 analysis 还保留 tensor layout、零/unused 计数、每方向每步长误差和边界/账本。manifest 有 7 个成员，包括未覆盖删除的中间 `analysis.partial.json`；该文件是完成末模型时、置最终 complete=true 之前的检查点，并非另一次失败实验。

| 原始 artifact | bytes | SHA256 |
|---|---:|---|
| analysis.json | 797218 | 949b0c9e8be9ffe7433d6666253774b5c661f6287be6b1e07d406e97ecf49e6e |
| analysis.partial.json | 796961 | a5a660351391e985f2a6ca045bfde0439492b053efe710c73786ee6ff901fb9f |
| summary.json | 30937 | c7ceec559b19b64bb87aaa3bd1162857d9a18d88d4c666340566e82c85a50058 |
| full_generator_vjp_11_hepta_latest.npz | 4455680 | 1b1286650717753753b527d988a420d35f2c80c553742a929bb55300195ee516 |
| full_generator_vjp_11_hepta_initial_only.npz | 4450009 | da8ca3935843498aa2b259320aafeb1b2fe38abb905d96fe10104b5845cbbb88 |
| full_generator_vjp_11_ordinary_latest.npz | 4477111 | d2e140e93f26908bb758d6de47926e136846acad0f4c947f8c66fad301164b95 |
| full_generator_vjp_11_ordinary_initial_only.npz | 4471315 | 90e229d017c8a3bb3daf335a3446a280e3c47d5cf402f6076c421f486465a2b7 |

原始 manifest：1240 bytes，SHA256 `cf0ff9ef504df587b347028410a1a71421251cb5f287798f82bd073a5ac55739`。预检 witness：23682 bytes，SHA256 `1c8b4fcaa9cce406e2fcf19fb5c2a79a47772587ccfb783af6a32a1bf15d0ead`。四个冻结新文件及复用文件的 source bindings 见运行收据和 source manifest。

## 7. 此结果闭合与尚未闭合的范围

已闭合的是当前固定策略、固定已知 belief/noise 与有限 H2 合同下，从递归 CE 到真实 encoder/core/mean-reset/anchors/heads/residual 的完整参数导数接合；原 no_grad 语义陷阱已被显式识别和修复为独立训练包装器。

尚未得到实际训练改进、局部收敛保证、全局最优生成、可部署低成本策略、新任务泛化或 belief 校准。参数梯度存在且方向差分正确，并不蕴含这些结论。原策略是基于冻结效用表选择，当前没有检查全局 argmax 的唯一性或正间隔，因此不把固定策略梯度冒充重优化价值的 envelope 梯度。下一训练协议必须先冻结目标、参数范围、策略更新方式、数据切分与实际费用，再作新的性能实验。
