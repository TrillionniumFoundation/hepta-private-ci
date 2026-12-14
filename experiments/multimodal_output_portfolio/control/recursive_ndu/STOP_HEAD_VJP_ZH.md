# 真实多模态 STOP 输出头的参数梯度审计

## 结论与范围

真实 frozen generator 的四个末层 affine 共 5200 个参数已经接通真实多模态质量到经验 CE 的解析 VJP，并通过独立 float64 标量前向和方向差分。seed11 的 Hepta/ordinary、已开放 test/ood、eta=0/4/8 共 12 格全部报告；240 个预定方向/步长组合的最大误差为 5.120203577530652e-12。

这一步补上了上一轮「终值表 dJ/dU」到真实模型部分参数的具体链路：`U -> text/audio/image/video decoder logits -> final affine weights/bias`。保存的初始 latent z 和每个 head 的首层 affine+tanh 都保持固定，所以它验证的是 STOP 末层参数链，尚未执行 encoder/core/refiner 的参数反传，也不是完整 H2 递归目标的神经梯度。

数据是之前已开放的 control-v2 test/ood。没有训练、没有参数更新、没有选模型或步长，不提供新增泛化、架构优越性或性能改善结论。这里 CE 的概率空间是固定 32 条请求的均匀经验分布，不是 recursive 实验中给定一个输入后的 60 状态后验。两个合同须在训练接口中分开。

## 1. 冻结来源与参数化

输入来自原始 seed11 checkpoint 的 `generator` 字典。初始 z 是 control-v2 latest-arm 中 `all_open__root_features` 的前 12 维；其原始 root 不经过 residual refinement。模型四个 head 均为

\[
h_{im}=\tanh(A_m z_i+a_m)\in\mathbb R^{24},\qquad
r_{im}=B_m h_{im}+b_m .
\]

A、a、z 固定，只对 B 和 b 微分。四模态维度 d=(32,32,36,108)，因此参数总数
\(\sum_m d_m(24+1)=5200\)。文字 r 为四个 8 类 token 的 logits，音频输出为 tanh(r)，图像/视频输出为 sigmoid(r)。

test 数据按冻结 `base.dataset(1024,920505,False)` 目标生成式独立重建，ood 按 `(1024,920606,True)` 重建，随后取原始顺序的前 32 行。目标先按原代码转换成 float32，再升为 float64；checkpoint 权重和保存 latent 也升为 float64。没有重新采样或对观测样本排序。

源、原始 manifest、checkpoint、v2 result/manifest/evidence 以及窄类型 NumPy checkpoint reader 均核对 SHA256 和成员字节数。代码不导入 Torch，不运行 pickle 指定的任意类。实际 NumPy reader 由实验已有的受限 FloatStorage/OrderedDict/tensor 重建实现提供，文件自身 SHA 为 b11c5ec8aa07394701d46e9b9c85c5f302f0b70ed5ab5c440fa4276c6f0db5f5。

## 2. 真正被微分的质量函数

每条请求 i 的文字损失是四个 token 交叉熵的均值，再除以 log(8)：

\[
L_{i0}=\frac1{4\log8}\sum_{k=1}^4
 \left[\log\sum_{j=1}^8e^{r_{ikj}}-r_{ik,t_{ik}}\right].
\]

音频损失是均方误差；图像和视频均方误差再除以 0.25：
\[
L_{im}=\frac1{d_m s_m}\sum_j(y_{imj}-y^\star_{imj})^2,\quad
s_1=1,\ s_2=s_3=0.25 .
\]

令 \(q_{im}=e^{-L_{im}}\)，\(P_i=\prod_mq_{im}\)。原始外部质量为
\[
U_i=0.55\,\frac14\sum_mq_{im}+0.45P_i .
\]
所以真实效用对各模态损失的导数为
\[
\frac{\partial U_i}{\partial L_{im}}
 =-\left(\frac{0.55}{4}q_{im}+0.45P_i\right).
\]
四模态通过 product 项耦合，不能把它替换成四个独立回归 loss 的任意加权平均。

文字损失对 logits 的导数是
\((\operatorname{softmax}(r)-\operatorname{onehot}(t))/(4\log8)\)。
音频为
\(2(y-y^\star)(1-y^2)/d_1\)；
图像和视频为
\(8(y-y^\star)y(1-y)/d_m\)。
这些 softmax/tanh/sigmoid 链式项全部进入参数梯度，不把 decoder 的预激活当作最终输出。

## 3. 经验 CE 与末层 VJP

对 N=32 个固定 U，以均匀经验概率定义
\[
J_\eta=-\eta^{-1}\log\frac1N\sum_i e^{-\eta U_i},
\qquad J_0=\frac1N\sum_i U_i .
\]
风险权重
\[
w_i=\frac{e^{-\eta U_i}}{\sum_j e^{-\eta U_j}}
\]
满足非负、和为 1；eta=0 时为 1/N。其物理含义是当前目标对每个样本效用的敏感度，不是数据的真实发生频率或后验校准结果。

记 \(g_{imj}=w_i\,\partial U_i/\partial r_{imj}\)，则
\[
\frac{\partial J}{\partial B_{m,jk}}
 =\sum_i g_{imj}h_{imk},\qquad
\frac{\partial J}{\partial b_{m,j}}=\sum_i g_{imj}.
\]
因此每个 head 的矩阵 VJP 是 \(G_m^\mathsf{T}H_m\)，bias 是按样本求和。第一次链式微分使用当前风险权重作为已评估系数；不能在替代加权效用中再对权重反传一遍。梯度没有省掉经验分布的 1/N，它已包含在 eta=0 的 w 内。

固定初始费用 c 不依赖这些末层参数，CE(U-c)=CE(U)-c，故是否显示该常数不改变本轮梯度。若以后预算、策略或费用随参数变化，必须重新声明其导数及可行性边界。

文字每个 token 的所有 8 个 logits 同加常数，不改变 softmax 交叉熵。因此相应 bias 方向应是零方向。本轮预定检查了全部 32 个文字 bias 同移的一个单位方向：梯度内积的最大绝对值为 1.734723475976807e-18，实际目标平移差为 2.220446049250313e-16。这个结构性恒等式独立于方向差分，对文字 CE 的归一化和 bias 排列提供额外检查。

## 4. 实际检查方法与全部结果

独立标量前向不调用解析梯度函数，使用 Python math 的逐输出加权和、tanh/sigmoid、log-sum-exp 和质量公式。它与 NumPy 向量化路径的效用和固定首层 feature 最大差均为 2.220446049250313e-16。独立重建 loss 对原 GPU float32 的最大差为 1.3329490644586883e-7，U 的最大差为 1.0999357769048146e-7，均在事先固定的 3e-6 比较范围内。

每一格都检查十个预定单位方向：四个 head 各自的 weight/bias 共八个方向，另两个覆盖全部参数的 sin/cos 方向。每方向都保留 h=1e-4 和 1e-5 的中心差分，共 12×10×2=240 次导数比较；不选择更好的方向或步长。固定门限为绝对 5e-9 加解析导数绝对值的 1e-6，所有比较通过，最大误差为 5.120203577530652e-12。

同一扰动的效用数组在三个 eta 间复用，仅重新计算标量 CE；没有重复神经参数拟合。真实 5200 维梯度逐格完整保存，共 62400 个偏导数。以下表格是各已冻结审计点的数值，不是训练前后改善：

| 模型 | 数据 | eta | 经验目标 J | 梯度 L2 范数 | 最小风险权重 | 最大风险权重 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| hepta | test | 0 | 0.6100230820 | 0.0355701324 | 0.0312500000 | 0.0312500000 |
| hepta | test | 4 | 0.6045934893 | 0.0392595296 | 0.0201852289 | 0.0433235750 |
| hepta | test | 8 | 0.5994346148 | 0.0445416021 | 0.0125110445 | 0.0576334723 |
| hepta | ood | 0 | 0.5331909212 | 0.1384886339 | 0.0312500000 | 0.0312500000 |
| hepta | ood | 4 | 0.5273027616 | 0.1343997769 | 0.0216178743 | 0.0381961579 |
| hepta | ood | 8 | 0.5219570029 | 0.1323555373 | 0.0143285711 | 0.0447317893 |
| ordinary | test | 0 | 0.6078283629 | 0.0352686449 | 0.0312500000 | 0.0312500000 |
| ordinary | test | 4 | 0.6027163141 | 0.0390715142 | 0.0202264173 | 0.0426504277 |
| ordinary | test | 8 | 0.5978751811 | 0.0442384745 | 0.0125941274 | 0.0559985705 |
| ordinary | ood | 0 | 0.5353508699 | 0.1389490668 | 0.0312500000 | 0.0312500000 |
| ordinary | ood | 4 | 0.5292600183 | 0.1346709394 | 0.0216266731 | 0.0383445883 |
| ordinary | ood | 8 | 0.5237335070 | 0.1325283879 | 0.0143195161 | 0.0450149808 |

J 随 eta 增大下降，是同一效用分布的风险敏感评价性质。跨模型的这些固定点数值不能根据本轮小样本导数审计解释为某一架构优越；OOD 梯度范数更大也不能解释为泛化更好或训练更有效。全部四模态梯度范数、每个方向差分和所有原始数组均保留。

执行 job 1a2755a26b2-10ced-1a05f 已确认 succeeded、exit 0，输出 complete/durable 均为 true。环境 Python 3.14.4、NumPy 2.3.5，ROG 单 CPU，实际计算约 1.6771 秒。新训练步数为 0，Torch 调用数为 0；168 个独立标量 head 批次是离线验证工作，不是 168 个模型实验或独立统计样本。另有本地预检 `stop_head_vjp_preflight.json`，检查固定随机种子的 5 行合成输入，30 个方向/eta 组合最大误差约 5.01e-12，未冒充真实模型检查。

## 5. 产物与重放

ROG 目录为
`operator-task-workspace/stop-head-vjp-theory-20261214/actual_v1/`。
四个 NPZ 总计 1449907 字节，均保存初始 z、固定首层 feature、目标、真实输出、重建及保存的 U/loss、完整参数向量、三个目标的完整梯度和风险权重、十个方向以及全部扰动后的效用。未保存模型更新，因为没有发生更新。

| 文件 | 字节数 | SHA256 |
| --- | ---: | --- |
| stop_head_vjp_11_hepta_test.npz | 367325 | 3d7c183e70d6df7fb63a5d78cb7aa9b2fc8dfc2f07d4cb0514d438f4a4d91bd5 |
| stop_head_vjp_11_hepta_ood.npz | 357661 | 17912d2c9adbf0fb9a4d64e69cf45590d361391846668865735fac680a294b38 |
| stop_head_vjp_11_ordinary_test.npz | 367340 | 0e44daee4ddfc144a77864571e9ea36755c1e415978d1525f47e78c41ab9b21e |
| stop_head_vjp_11_ordinary_ood.npz | 357581 | 399b44f4ebd43cae8f5294683132f9cfd6481d28a6f87606044077a61efdb028 |
| analysis.json | 75299 | 9d586b112f1815c09438cac99307309d0a4c16e44898a0aef4f35e728071db7c |
| summary.json | 9672 | 28a0fabd105dc1067aefb20eb9ddd737bdc7d4aa0edfaf9ae62e7cfa6dee4f53 |

manifest 自身 3345 字节，SHA256 为
5af607ca4538ff98ecd1bad121d7c45e6f110aaa36255a088af0273f76b3e2d7。
源码 `audit_stop_head_vjp.py` SHA256 为
732933c6b8bfacf027b5dd464da6b15115415d1558fe5d491abaa523fc025639；
冻结协议 `STOP_HEAD_VJP_PROTOCOL.md` SHA256 为
e6aa4a7d06bfda32fae6177d60226aba3c1fc0a9c23b9b2977462381121adc67。

重放使用相同不可变 v2/original 输入、受限 reader 和源公式；必须另选空输出目录。脚本 `--base-source` 指向冻结的 `frozen/sources/base.py`，其哈希与 v2 原始绑定一致。不能将已开放数据重新标记为 sealed holdout。

## 6. 与完整递归训练的接合

本轮的末层质量导数可作为完整树训练的一个真实局部 VJP：给每个终止节点和隐藏目标传入 `recursive_adjoint.py` 计算的 w，再把对同一个共享输出头的贡献相加。若要更新首层 head、encoder、core 或 refiner，必须继续传递中间状态的梯度，保存或重放所有对应前向状态；不能把固定 z 的偏导数称为它们的总导数。

真正训练还须明确采用每输入 hidden-posterior 的递归风险、跨请求经验风险或二者的哪种嵌套。它们有不同概率空间和倾斜权重，不能随实现方便交换顺序。控制器随机化 inside/outside CE、参数化概率 law、可学习风险规则、成本与硬预算边界也须继续使用 `RECURSIVE_ADJOINT_ZH.md` 的区分。

这里已经得到能用于局部训练的真实解析梯度接口和独立误差核对，未对任何参数采取梯度步骤。训练的改进方向、步长有效性、共同外部任务效用、成本以及未见分布评价应另行冻结和测量，不能从「梯度数值正确」直接推出「方法有效」。
