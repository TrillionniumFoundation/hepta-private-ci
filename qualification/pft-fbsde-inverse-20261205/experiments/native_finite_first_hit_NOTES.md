# Native finite-process first-hit observer：已实现的 qualification 实验

日期：2026-12-05。代码：experiments/native_finite_first_hit.py。完整结果：experiments/native_finite_first_hit_results.json。本地另有 native_finite_first_hit_results.compact.json；Git中同名 results.json（即 native_finite_first_hit_results.json）采用compact序列化，数值内容相同而字节hash不同。

**本轮已经实现并运行真实 pinned generator 上的 first-hit observer，不再只是接口建议。** 完成了独立指数杀死时钟/semigroup 验证、连续模型偏差分解、scalar-q 下的原生参数族 NLS 回收，以及更强 full-response 观测下的直接线性条件子类。对象是未合并 PR #6835 的冻结有限过程；没有调用主线 loader、云 collector、owner publication 或 activation。

本实验是 inverse/adapter qualification，不是新增任务学习。原生族自己生成的 q 再回收原生参数，不能证明语言/分类任务质量提升。本轮另一个外部监督 bridge 属于另一受限模型；它尚未与这里的 native 多 cell 最终任务串联。writer、readout 和 LLM 权重均未被识别。

## 1. 精确来源及可复现布局

上游 commit 固定为 3fea71b963e5106db085c9147ad73c1cdabee550（PR #6835，审计时未合并）。脚本启动先计算 Git blob SHA-1，再核对实际 import 的文件路径；任何源码或import来源不匹配都拒绝运行。两份上游源码原字节未改。

| 文件（相对研究包根目录） | 行数 | 字节数 | SHA-256 |
|---|---:|---:|---|
| experiments/native_finite_first_hit.py | 461 | 25722 | a9b6fae91ac3a1726b3ef175695c04d2f4f5baf34ef806c0d79e5b5f873e7340 |
| sources/PR-6835/qualification/hcsn_training/population_generator.py | 50 | 2726 | a41e840088282586545b4f84cccbbf0fe22471dd158b45283cda8002fc25d876 |
| sources/PR-6835/qualification/hcsn_adaptive/batched_flow.py | 320 | 18721 | 3727fb51eebf0ca014a1f8c34900ef02e1e2e11ba57d6bf4401725ee7f20c277 |

上游 Git blob：
- population_generator.py：fc0322aa90a51c4c5a491d30dc8d1bd2dd7a0957。
- batched_flow.py：82b0c21bf34e3520a4db2ce043dc5d33adf1a85c。

按仓库内研究包布局保留 experiments/ 与 sources/ 为同级目录；脚本的 ROOT=Path(__file__).parents[1] 指向研究包根。自仓库根运行：

```text
python qualification/pft-fbsde-inverse-20261205/experiments/native_finite_first_hit.py --output qualification/pft-fbsde-inverse-20261205/experiments/native_finite_first_hit_results.json
```

需要已安装 NumPy、SciPy、Torch；不需下载模型或运行时服务。本次实际环境为 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0、Torch 2.15.0+cpu，CPU、Torch线程数1。最后一次完整实验计时 2.815042 秒，不含解释器/import启动；这不是跨硬件速度承诺。

## 2. Observer 真实调用与数学定义

直接使用原文件 finite_volume_generator；它返回 row generator G，active bins 后两列/行为 lower hit 和 upper escape，最后两行吸收。BatchedFlow._generator 的第三返回值才是该 spatial first-exit generator；第一返回值还包含 phase/reset，本实验没有混用。

取 Q=G_active,active、r=G_active,lower。对仅含 active mass 的初始分布 alpha：

\[
h_\lambda=(\lambda I-Q)^{-1}r,\qquad q_\lambda=\alpha h_\lambda.
\]

代码用线性求解而非显式求逆；检查 row sums、非对角非负、吸收行、alpha subprobability、discount>0、q范围和残差。本轮初始active质量均为1，没有初始refractory或即时边界跳跃。q是在固定上下边界、固定输入/漂移下首次lower hit的discounted transform，上侧escape贡献0；没有在首次hit之后重入reset计算该q。

数据生成的真实原生路径是：BatchedFlow.step 得到实际 diagnostics["drift"]，再调用其 _generator 的第三返回值。不是把一个自写 toy generator 命名成原生后端。

## 3. 独立指数时钟和 semigroup 验证

另一条计算路线新增一个独立 Exp(lambda) killing 吸收态：active block 为 Q-lambda I，原 hit/escape rates 保留，新增 killing rate lambda。SciPy expm(K*T) 给出 T 前hit而尚未被kill的质量。取 T=-log(1e-11)/lambda，精确算术下未计尾项不超过 alpha_mass*exp(-lambda*T)。

这与 resolvent 使用不同的数值算法，并明确保留有限时间尾界和浮点余量；不是形式化浮点外包证明。测试了native drift=-.35、0、+.35与lambda=.2、.8、1.6的9组组合，并另检验held-out候选。

- 主observer最大resolvent/指数时钟差：3.352873534367973e-14。
- 最大 semigroup 组合误差：1.0547118733938987e-15。
- held-out候选指数时钟最大差：3.7164715749327115e-14。
- 9组主observer均通过尾界加5e-10浮点余量的预设检查。

独立数学/源码审查见同目录 native_finite_first_hit_review.md。该审查是只读检查，不是第二位作者在独立环境重新运行整个实验。

## 4. 实际 step risk 与 q 的区别已有数值证据

在9个输入context、dt=.1、新鲜active reset distribution下：

- 实际 BatchedFlow.step risk 范围约为 0.000769 至 0.005236。
- risk 与相同dt的无折现首击概率 alpha*expm(G*dt)[:,lower] 最大差仅 9.540979117872439e-18。
- risk 与无限时域discounted q 在lambda=.2、.8、1.6时最大差分别为 **0.8115630205、0.5035261606、0.3098633060**。
- 实际 call 是原模型带running reward/spike cost的continuation value；本轮数值约0.420至1.938，未被当成q。

因此本轮确实构造了一个新观测接口。把原step risk直接喂给Brownian逆公式，在这些真实后端fixture上已经不符合观测定义。

## 5. 连续单边公式的偏差：网格、有限domain、reset mixture分别报告

固定native drift=.35、variance=.45、point reference distance=.8。Native事件是lower hit，故半线参考使用正确的相反方向符号。有限区间连续解析参考为：

\[
h_\lambda(x)=e^{-(m+\sqrt{m^2+2\lambda s})x/s}
\frac{1-e^{-2k(L-x)}}{1-e^{-2kL}},\quad
k=\sqrt{m^2+2\lambda s}/s.
\]

该参考再对相同alpha网格混合积分，避免把mixture误差当成transport误差。所有网格都满足实际FlowConfig bins<=64。

### 固定 L=4 的网格细化

下表最后两列故意把native q错误当成连续point-start半线q，再做旧线性逆；真实参数是m=.35、s=.45。

| bins | h | native与相同mixture连续有限域q最大差 | 错套半线后m | 错套半线后s |
|---:|---:|---:|---:|---:|
| 8 | 0.5 | 6.202130e-2 | 0.343770635 | 0.569482943 |
| 16 | 0.25 | 3.961697e-2 | 0.368335640 | 0.551449203 |
| 32 | 0.125 | 2.267060e-2 | 0.351022844 | 0.491614250 |
| 64 | 0.0625 | 1.205956e-2 | 0.351251943 | 0.472545366 |

网格误差从约.0620下降到.0121；不能描述为64格已经消除离散误差。原上风stencil在内部节点的瞬时方差率为s+|m|h；64格时为.471875，与错套半线推得的.472545相近。这是由实际stencil导出的偏差解释，不是新的任务性能指标。

### 固定 h=1/16 的domain变化

| L | bins | 连续有限域与连续半线的最大差 | native网格误差 |
|---:|---:|---:|---:|
| 1 | 16 | 1.163863e-1 | 3.744545e-3 |
| 1.5 | 24 | 3.213079e-2 | 8.549472e-3 |
| 2 | 32 | 9.292957e-3 | 1.066738e-2 |
| 3 | 48 | 8.008414e-4 | 1.188702e-2 |
| 4 | 64 | 6.945101e-5 | 1.205956e-2 |

扩大domain使上侧escape的边界影响下降，但固定h时仍有网格误差。初始reset是网格分布，不是精确point；其单独误差也在JSON中记录。两类误差不能通过把q重命名为“physical”而消失。

## 6. Scalar-q 下恢复真实 native 参数族：诚实记录 NLS

固定base_drift、drift_scale=.8、grid/domain/reset和输入basis，未知坐标为：
drive.bias、drive.weight[0,0]、drive.weight[0,1]、log(FlowConfig.sigma)。

真值为[-.2,.45,-.3,log(.65)]，variance=.4225。9个context各观测3个discounted q，共27个标量。优化器每次调用真实finite_volume_generator；held-out再实例化实际BatchedFlow.step验证。

- 三个初始化均收敛到此fixture真值；最大坐标误差2.609024107869118e-15。
- 三个数值Jacobian均rank4，condition约4.2333。
- 含finite-difference calls的总前向评估110次；这是迭代NLS，不是one-shot inverse。
- 12个新context上实际native q最大差3.1086244689504383e-15。
- sigma是FlowConfig配置，并非新发现的生产nn.Parameter写入能力。

三初始化成功仅是这个有限精确synthetic fixture的局部实验证据，不证明一般全局唯一性、噪声稳健性或未知架构可恢复。

## 7. 更强 full-response 观测下的直接线性条件子类

额外观测每个active起点的h_lambda，而非只有一项alpha*h。在9个context、24个active起点和3个lambda下，共648个标量，是scalar-q方案27个标量的24倍。数据由精确native有限过程生成；真实采集这些额外起点响应的成本和可达性并未获得解决。

从真实backend计算D=G(0,sigma=1)、A_plus=G(+1,1)-D、A_minus=G(-1,1)-D。此上风生成元恰满足
\[
G(m,\sqrt{s})=|m|A_{\operatorname{sign}(m)}+sD.
\]
令z_lambda=[h_lambda,1,0]，每个active行满足
\[
|m|(A_{\rm sign}z_\lambda)_i+s(Dz_\lambda)_i=\lambda h_{\lambda,i}.
\]

每个context对两个sign分支分别线性求解，要求rank2、|m|>=0、s>0、线性残差和真实backend回代通过；保留全部不同物理解，不能按best residual丢弃ambiguity。零漂移专例两个sign都有效，但去重后只有一个物理解。

接着必须通过native映射hard gates：共同variance spread<=1e-9；drift_scale>0；atanh参数严格在(-1,1)且不clip；drive设计rank3、atanh后的affine residual<=1e-9。失败时performed=False，不会默默平均不兼容variance或把不支持的drift投影后宣称精确映射。

实际结果：

- 9个context均得到单一物理解。
- 四个native坐标最大误差 **8.881784197001252e-16**。
- 恢复sigma=0.6499999999999995。
- 共同variance spread=3.608224830031759e-15。
- drive affine residual=3.1086244689504383e-15。
- 12个held-out输入在实际native前向上的q最大差 **2.3314683517128287e-15**。
- 参数优化迭代数为0；逆步骤是sign分支线性求解、atanh和affine线性求解。
- work明确记录：30次观测resolvent solves（含零漂移对照）、20个分支线性solve、33次候选full-response前向solve、1次drive线性solve、72次held-out observer solve。此为指定类别计数，不声称逐条统计所有Torch底层运算。

这关闭了一个具体、有明确观测和参数族假设的直接逆子类。它没有给出与scalar-q NLS相同信息预算下的无迭代优势，更没有将普通prompt/answer端点变成full-response数据。

## 8. 本次关闭与仍未关闭

已实现/验证：真实pinned finite generator observer；独立指数时钟/semigroup核对；step risk不可替换q的数值反例；grid/domain/mixture误差分解；已知native drive family+sigma的scalar-q NLS回收；full-response下的条件直接逆与hard mapping gates。

仍未关闭：真实观测/噪声/censoring采集；高维或未知参数族全局识别；writer/readout与native多cell最终任务学习；不同/移动boundary、初始refractory及任意reset history推广；主线source/loader兼容；NDU注册bridge；跨主机训练/owner publication；production adoption。现有主线shadow loader仍冻结flow并绑定另一source hash，本轮没有改变它。

两上游源与observer代码、完整/compact结果、独立review及本说明应一并保留。研究包不新增生产wire，不改变authority，不声称采集器或运行时已经激活。
