# 完整 H2 固定策略递归 NDU 到真实输出头参数的梯度链

## 本轮已经验证的接口

本轮将已验证的 dV/dU 与真实 frozen generator 的四个末层 affine 接起来。完整 73 节点随机生成树上的条件后验 CE、生成硬币 CE、固定策略、费用和最终多模态真实质量，已组成一个可执行的 5200 参数 VJP。

实际执行保留 seed11 的 Hepta/ordinary × latest/initial_only、全部 32 条既有请求，以及 neutral=(0,0,0)、constant=(4,4,4)、increasing=(2,4,8)，共 12 格、384 个请求策略。7680 个请求级方向差分最大误差为 1.863038114622087e-11；240 个均值方向差分最大误差为 1.3042254776163276e-11。没有训练或重新选择策略。

目标是先对每个输入计算完整条件递归 NDU，再对 32 个输入取算术平均。它没有在请求维度外面另加 CE，也没有把终端效用的平均冒充递归 NDU。所有 STOP 均采用已冻结的固定 T 结算合同，终局隐藏目标风险参数为 eta_2。

## 1. 固定目标与可微参数

对请求 i，其已保存后验是 p_i(h)，h 有 60 个状态；生成过程中每个所选动作之后有独立公平 ± 噪声。模型状态明确保存 latent、core、anchor、计数/预算和所在历史节点。本轮噪声范数固定为 0.20，预算固定为 25184，显式 horizon 为 H=2。

使用之前 fixed-T 分析保存的每个请求策略 pi_i。节点 n 若 STOP，按 eta_2 对 U_n,i,h 取条件 CE；继续时，按节点深度的 eta 对两个后继价值取 CE，再扣已声明动作费用。根还扣固定初始费用：

\[
V_{n,i}(\theta)=
\begin{cases}
 C_{\eta_2}^{p_i}\bigl(U_{n,i,\cdot}(\theta)\bigr), &\pi_i(n)=\mathrm{STOP},\\
 C_{\eta_d}^{(1/2,1/2)}(V_{n-,i}(\theta),V_{n+,i}(\theta))
 -\kappa A_{\pi_i(n)},&\text{继续},
\end{cases}
\]
\[
J(\theta)=\frac1{32}\sum_i
 \bigl[V_{0,i}(\theta)-\kappa\,10368\bigr],
\qquad \kappa=0.01/18336 .
\]

只有四个 head 最后的 weight/bias 属于 theta，维度为
\((32+32+36+108)(24+1)=5200\)。encoder、core、drive、delta、首层 head、posterior、风险参数、费用、硬币 law 和策略全部固定。由于这些末层输出在冻结策略下不会反馈进入 latent/core 更新，node z 对这些 theta 的导数确实为零；这是此次子空间的定义。

如果以后更新 encoder/core/refiner 或让策略随参数变化，本轮偏导不能充当那些变化的总导数。本轮保存的 pi 是此前优化出的策略；微小参数扰动后不再求 argmax，因此不对新的最大化策略价值声称可微。

## 2. 先收缩隐藏目标，再计算参数 VJP

递归 CE 的局部倾斜权重和反向链式法则给出
\(w_{nih}=\partial V_{0,i}/\partial U_{nih}\)。
这些权重在未终止/不可达节点为零，对每个请求非负且
\(\sum_{n,h}w_{nih}=1\)；变化 eta 时使用各层不同的倾斜，不能替换成一次终端指数加权。具体递归证明和独立见证见 RECURSIVE_ADJOINT_ZH.md。

固定首层 head 的 feature 为
\(\phi_{nim}=\tanh(A_m z_{nim}+a_m)\)。
末层预激活 \(r_{nim}=B_m\phi_{nim}+b_m\)，再经过原始的文字 logits、音频 tanh 或图像/视频 sigmoid。真实质量仍是
\[
U_{nih}=0.55\,\frac14\sum_mq_{nihm}+0.45\prod_mq_{nihm},
\quad q_{nihm}=\exp(-L_{nihm}).
\]

定义隐藏状态上的损失伴随
\[
g_{nihm}=-w_{nih}
 \left(\frac{0.55}{4}q_{nihm}+0.45\prod_\ell q_{nih\ell}\right).
\]
给定节点 n 和请求 i，先求 \(G_{nim}=\sum_hg_{nihm}\)，以及目标加权和
\(\sum_hg_{nihm}y^\star_{hm}\)。然后直接得到预激活的伴随。

对文字四个 8 类 token，记对应 softmax 为 s，目标 one-hot 为 t：
\[
\bar g_{nim}
 =\frac{s_{nim}G_{nim}-\sum_hg_{nihm}t_{hm}}{4\log8}.
\]
对其余模态，令 d_m 为输出维数、损失尺度 s_1=1、s_2=s_3=0.25，则
\[
\bar g_{nim}
 =\frac{2}{d_m s_m}\,\sigma'_m(r_{nim})
 \odot\left[y_{nim}G_{nim}-\sum_hg_{nihm}y^\star_{hm}\right].
\]
这里音频的导数为 \(1-y^2\)，图像/视频为 \(y(1-y)\)。

最终共享末层梯度为
\[
\nabla_{B_m}J=\frac1{32}\sum_{n,i}
 \bar g_{nim}\phi_{nim}^{\mathsf T},\qquad
\nabla_{b_m}J=\frac1{32}\sum_{n,i}\bar g_{nim}.
\]

代码先对 h 求和，因此不构造 [32,73,60,5200] 张量。逐节点仅产生当前请求的预激活伴随和 rank-one 末层贡献；内部暂存 [32,5200] 请求梯度，用于检查所有请求的方向导数，之后保存完整均值梯度和每请求方向投影。平均后的误差可能相互抵消，所以不能只验证均值。

这里 w 是已经评估好的目标敏感度，VJP 不再对第二份 w 求导。完整固定策略目标的独立差分会重新计算 CE 权重随效用的变化；二者必须一致。没有更新概率 law、posterior、风险参数或费用，所以本轮无需加入它们的 score/参数导数；若以后更新这些量，不能继续省略。

## 3. 三条相互独立的核对

### 3.1 生成状态和原始效用

NumPy/SciPy 前向独立实现 encoder、正 epsilon 的 LayerNorm、冻结区间 first-passage/mean-reset core、residual context、anchor 和 ± 噪声。该 core 仍是原源码的冻结区间均值更新，并未声称模拟连续多次 spikes；树上额外随机冲击来自明确的公平 generation coins。

另用原冻结 Torch 源在 CPU float32 重放同一四模型的全部 73 节点。观测和噪声常量遵守原始 float32 输入转换，参数按 manifest 校验。NumPy 与 CPU 的最大 latent 坐标差为 6.836694459444459e-7，core 坐标差为 4.6114138818609263e-7，均低于事先冻结的 3e-6 门限。

全部 4×73×32×60=560640 个重建效用逐项核对原 GPU 表，最大差为 1.495097788906108e-7。冻结 CPU 与原 GPU 的最大差为 1.7881393432617188e-7。这些是 float64 实数解释与已存 float32 执行的一致性检查，不是机器全域误差证书。

### 3.2 新损失公式和固定策略递归

原 recursive NPZ 没有保存逐模态损失。故本轮没有宣称核对不存在的原 loss 数组；新生成的全部 2242560 个模态损失，在相同预测/目标上与冻结 base.losses 的 float64 计算逐项比较，最大差为 4.440892098500626e-16。

每个请求的递归伴随根值与另写的向量化固定策略求值相符，最大差为 3.3306690738754696e-16；与已存 fixed-T 根值的最大差为约 7.84e-8。每条策略的终止节点、物理期望/最大 MAC、逐路径预算保持一致。常 eta 的根值还与补齐硬币路径、保留路径相关总费用后的扁平 CE 一致，最大差为 3.33e-16。变化 eta 不要求这种扁平等式。

所有风险权重非负且每请求总和为 1，最大质量误差为 2.220446049250313e-16。文字共同 logit 平移的梯度零方向和完整固定策略目标不变性也通过，梯度内积最大约 8.67e-18。

### 3.3 独立真实参数方向差分

四个 head 的 weight/bias 各取一个预定 sin 单位方向，再加覆盖全部 5200 参数的 dense sin/cos 两个方向。每方向保留 h=1e-4 与 1e-5；没有选择更合适的步长或方向。

扰动后的真实 head/质量采用独立 Torch float64 计算，再通过独立的固定策略 CE 递归求值。这里只重算三种冻结策略的终止节点/请求并集，是固定目标的精确稀疏求值，不是按结果过滤数据。四模型分别有 73、73、72、74 个这样的节点/请求对；初始的一致性检查仍覆盖全部 73 节点和 32 请求。

7680 次请求级导数比较、240 次均值目标比较全部通过预定门限
\(5\times10^{-9}+10^{-6}|\text{解析方向导数}|\)。
最大误差分别为 1.863038114622087e-11 与 1.3042254776163276e-11。完整均值梯度共保存 62400 个偏导数；差分检查的是声明的方向，不能把 62400 个已计算偏导数说成逐坐标都做过差分。

## 4. 全部 12 格结果

下表是同一固定点的目标和导数审计，不是训练前后比较。不同风险合同的原始值不用于质量排名；不同模型的这 32 条请求也不构成架构优越性证据。

| 模型 | residual 分支 | 风险配置 | 平均条件 NDU | 均值参数梯度 L2 | 最大请求方向误差 | 最大均值方向误差 |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| hepta | latest | neutral | 0.5970049981 | 0.0333443891 | 1.8630e-11 | 6.7772e-12 |
| hepta | latest | constant | 0.5955987936 | 0.0334956897 | 1.4012e-11 | 5.6811e-12 |
| hepta | latest | increasing | 0.5941996564 | 0.0338256949 | 1.3703e-11 | 7.3119e-12 |
| hepta | initial_only | neutral | 0.5969947365 | 0.0333328870 | 1.8630e-11 | 1.3042e-11 |
| hepta | initial_only | constant | 0.5955880612 | 0.0334863988 | 1.4012e-11 | 7.3683e-12 |
| hepta | initial_only | increasing | 0.5941881366 | 0.0338174958 | 1.3703e-11 | 7.1629e-12 |
| ordinary | latest | neutral | 0.5955700170 | 0.0325530777 | 1.8536e-11 | 6.5369e-12 |
| ordinary | latest | constant | 0.5942199387 | 0.0326628954 | 1.7075e-11 | 3.9775e-12 |
| ordinary | latest | increasing | 0.5928821867 | 0.0329869188 | 1.3529e-11 | 6.6425e-12 |
| ordinary | initial_only | neutral | 0.5955904667 | 0.0325575898 | 1.8536e-11 | 9.3347e-12 |
| ordinary | initial_only | constant | 0.5942375534 | 0.0326558230 | 1.7075e-11 | 9.1106e-12 |
| ordinary | initial_only | increasing | 0.5928990588 | 0.0329811553 | 1.1979e-11 | 5.1807e-12 |

全部请求的原值、方向投影与正负扰动根值保存在 NPZ；每个方向/步长的解析均值、差分均值和误差保存在完整 analysis.json。没有因为某个分支表现接近另一分支就删掉它。

## 5. 实际运行与计算费用范围

预检 job 1a2757cf466-10ced-1a32a 已确认 succeeded/exit 0；它用固定随机种子的未训练合成模型核对两种 core、73 节点和隐藏状态收缩公式。最大 synthetic state 差约 2.01e-7，方向导数差约 4.80e-12。这是算子预检，不冒充真实 checkpoint 研究。

真实执行 job 1a2757da1a3-10ced-1a33a 也已确认 succeeded/exit 0，输出 complete/durable 为 true。环境为 Python 3.14.4、NumPy 2.3.5、SciPy 1.16.3、Torch 2.14.1+cpu。源程序计时约 3.9260 秒，使用既有独立 CPU venv 单线程，没有安装依赖、GPU 调用、训练步骤或策略重新优化。此计时不包含远程启动、import 和发布过程，不据此宣称训练速度优势。

冻结 Torch CPU replay 的实际 Linear hooks 合计 38043648 MAC、2664 次 Linear 调用，training_dense_macs=0。NumPy latent 前向按实际矩阵形状计数为 23101440 MAC，所有节点重新 decode 为 57409536 MAC；独立 FD head 参考合计 61558272 MAC。这些分开的离线核验计算不会变成免费部署计算。标量非线性、特殊函数、内存、递归求值和 VJP 运算没有包含在这些 Linear 计数里，也不能据此声称完整物理账单已计量。

本轮仍保留原 planner 和物理生成路径的费用合同，没有因为离线梯度计算很快就删除枚举和控制查询成本。62400 个梯度元素、7680 次方向比较都不是独立训练试验或统计样本。

## 6. 完整产物与可复核范围

ROG 真实输出目录为
`operator-task-workspace/h2-head-vjp-theory-20261214/actual_v1/`。
四个 NPZ 总计 23313782 字节；保存全部 node z/U/新模态损失、原固定策略、三个风险配置的均值参数梯度、全部请求方向投影、完整 FD 根值和终止请求并集。内部请求梯度矩阵在投影检查后释放，不复制庞大的四维参数 Jacobian。

| 文件 | 字节数 | SHA256 |
| --- | ---: | --- |
| h2_head_vjp_11_hepta_latest.npz | 5831596 | ae936492ae028ac91e7e3541f15512bd60d49f8c140c16420f016e032c1307b7 |
| h2_head_vjp_11_hepta_initial_only.npz | 5825813 | 1ff6f48c751b8ec485c46d4e176e9fa92185c80b3332de9efeae0a33a488dd88 |
| h2_head_vjp_11_ordinary_latest.npz | 5830741 | f9b3f09347f386048d6719dcdb77a5d1648ea7980448a90c499f63c1198a39f5 |
| h2_head_vjp_11_ordinary_initial_only.npz | 5825632 | aa3166b90865d79ae7b3ff49734ec3f000bb00de3e5a150638973672873b11d7 |
| analysis.json | 107907 | d0ba90361a3b6ee233df987faea19a3e02ed3e1e2cd07ca1d0a4dce54adb2fad |
| summary.json | 22317 | d49228e06210109cc4598c5bd5ee9ab68e272ee1db61459bdae4b24c75afdab7 |

manifest 自身为 5954 字节，SHA256
cebc8a4c25739ce2e4b33d09d1e730ecaf24dccb04db6a38196a13edabae9e97。
预检文件 h2_head_vjp_preflight.json 为 2411 字节，SHA256
1adacc1e9f61a3f27917d9da6bb5187aceeb1d48cc08fa09a67d0f31062de96f。

| 冻结新文件 | SHA256 |
| --- | --- |
| frozen_numpy_forward.py | 8cb91c2bd48b2b90cc5300ec39127af4da1f9f752105da54fe205fa178009e83 |
| audit_h2_head_vjp.py | 012bc9ddb03383ccd47d84f3e519691d1c6841cf11601d7e831544265fb68020 |
| verify_h2_head_vjp.py | 092a934c908e216feda2bec1fc2cf7c9fa2ab00f29b931a27f4d5bc90775bd69 |
| H2_HEAD_VJP_PROTOCOL.md | cd656274ec8e8084f373f02e594980faa99ed1ef8010a3f9d46f5abfa0ed8b0c |

原 base、residual、recursive runner、checkpoint reader、上一轮 STOP/recursive adjoint/risk reference 均以固定哈希复用，完整输入和依赖绑定保存在 source_manifest、protocol、summary 和结果 manifest 中。新源码/协议先冻结为 Git blobs，之后执行预检和唯一一次实际研究；这两次真实执行均通过，没有隐藏失败重跑或放宽门限。

## 7. 已闭合与继续开放的接口

已经闭合的是：原 frozen 生成器的独立 73 节点重建、全原效用一致性、固定策略条件递归 NDU、真实四模态质量函数及其共享末层 affine 参数 VJP。该接口现在具备解析公式、非镜像前向核对、条件/费用语义以及实际参数方向差分。

尚未在本轮验证 encoder、core、first-passage 参数、mean-reset、residual drive/delta、anchor 共享路径和首层 heads 的总参数导数。后继全模型审计必须去掉新可微重放中的人为 no_grad/detach 隔离，同时保持旧冻结源不变，并先证明新重放与原前向等价。模型原始代码为冻结训练模块而设置的隔离不能被误当作真实总梯度为零。

本轮没有微分重新优化后的 hard max。并列策略时，固定选中分支的梯度只是活跃策略梯度；它不等于最大目标在所有方向上的导数。是否在参数邻域保持唯一最优需独立 margin/可微性条件。

H=2 也不是原预算下所有可行时域；在全部费用、开放观测、未知真实后验和完整模型权重空间中实现最优训练/推理，仍要继续研究。概率 law、actor、偏好和计算费用的额外梯度、真正训练收益与全模态语义有效性没有因这一局部链式核验而自动成立。
