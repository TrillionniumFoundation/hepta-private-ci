# 估值、训练梯度和可复现边界

## 状态与决策目标

原版模型取 width=32、depth=1、dual、direct、full_public、CPU float64。一次 encode 输出 context、四个 slots、shared、持续电压、适应量、事件与内容，以及不可变的掩码输入。还要保留预算、已执行步数和核验新鲜度。首个 shared 是规定动作。其余动作根据原模型 policy 和 ServiceBudget 掩码抽样。每个 episode 用不同本地随机流驱动控制、Hepta 创新与交付。每次反馈核验只用已公开输入上的一致性。它能进入后续状态和动作概率的梯度。

令 $e_i,e_a,e_v$ 为读回并按码格缩放后，对完整目标的均方误差。$e_s$ 是生成图片与视频首帧的均方差，$p_j$ 是实际目标标签在第 $j$ 个分类头下的概率，$m_j$ 是交付标签判错指示量，$c$ 是整条路径已扣 credits。本研究自行选择的损失和风险参数为

$$L=.75(e_i+e_a+e_v)+.2e_s-.05\sum_j\log p_j+.2\sum_j m_j+.0006c,\qquad \eta=1.25.$$

训练最小化 $E[e^{\eta L}]$，与最大化 $-\eta^{-1}\log E[e^{\eta L}]$ 等序。给定部署时可见历史 $\mathcal F_t$，终端不含费用的损失为 $\ell$，单步费用为 $c_t$。固定模型下的风险敏感 Bellman 递推可写成

$$W_T=E[e^{\eta\ell}\mid\mathcal F_T],\qquad
W_t=\min_{a\in A_t}\ e^{\eta\lambda c_t(a)}
       E[W_{t+1}\mid\mathcal F_t,a],\qquad \lambda=.0006.$$

取负对数再除以 $\eta$，得到确定性费用加条件指数效用。证明只需每个历史先选择后续可行政策，使内层条件矩最小，再由正乘子、条件期望单调性和塔式法则逐层回代。有限动作和有限期使逐点最小可选。若真实目标在部署时不可见，需对目标条件分布积分或保留相应信念状态。用事后的真实标签选路径会违反信息约束。这里的 actor 用轨迹梯度训练，未精确求出上述全部条件期望，也没有求一般非线性 NDU 生成元。

## 为什么不对量化器直接求导

给定 STOP 历史，两项文字分类抽样互相独立，并与三种连续介质的高斯噪声独立。把文字精确积分可得乘子

$$T=e^{\eta(-.05\sum_j\log p_j+\lambda c)}
\prod_j[1+(e^{.2\eta}-1)(1-p_j)].$$

令 $Z=\mu+\sigma\epsilon$ 为原模型变换前的连续潜变量。$Q$ 为按原采样变换、原量化器和实际读回得到的媒体指数损失，$S$ 为同一噪声下通过平滑变换、尚未量化的媒体指数损失，均只含前三路误差及首帧耦合。$g$ 为固定潜变量所算的高斯对数密度。原程序返回总对数概率，减去已采样两项文字的对数概率即得 $g$。记 $\mathrm{sg}$ 表示停止梯度。送入原门的媒体项是

$$TQ+\mathrm{sg}(T)(S-\mathrm{sg}(S))
 +\mathrm{sg}(T)\,\mathrm{sg}(Q-S)(g-\mathrm{sg}(g)).$$

其数值等于 $TQ$。在给定历史、光滑参数化、可积且允许求导与积分交换的理想连续律下，取梯度期望可得

$$E[Q]\nabla T+T\{\nabla E[S]+E[(Q-S)\nabla g]\}=\nabla(T E[Q]).$$

理由是 $S$ 有路径导数，且把 $Z$ 固定时 $Q$ 与 $S$ 仅通过密度依赖参数。两者之差使用似然比分数。直接删掉差值校正只剩平滑近似。原始交付仍来自无梯度前向，训练所用的平滑路径只是控制变量。测试以一维高斯阈值量化为例，在跳点两侧分别作数值积分，与闭式正态 CDF 导数比对，同时穷举 1,071 个文字组合的值和导数。

## 决策、随机核与三个训练头

令 $H=TQ$。给每个可选动作的对数概率和每个实际随机 Hepta 核的全局事件对数质量 $s_t$ 加入下式。必须动作没有策略分数，仍有核分数。

$$\mathrm{sg}(H-b_t)(s_t-\mathrm{sg}(s_t)).$$

核通过上游 v5 实现同时传播给定离散事件后的连续状态路径导数。对离散条件质量求和时，权重导数给上式中的分数项，条件函数导数给经状态、反馈与后续 logits 传播的项。对同一历史下全部事件或合法动作求和，$\sum_i p_i\nabla\log p_i=\nabla 1=0$。因此在固定训练对上，任何不读本次及未来抽样结果的基线都可消去。这里 $b_t$ 使用抽样前状态下立即停止、未量化均值媒体的指数损失，加上有界的两项估值残差。它可用训练标签，但不会决定点击哪项动作。代码先从共同前向采样，再仅用采样前状态算基线。

critic 拟合 $H$ 相对当前立即停止代理值的残差，使用 $.1\tanh(v)$。delivery critic 拟合相同目标相对最终停止代理值的残差，使用 $.01\tanh(d)$。这两个平方损失的输入特征与目标均截断梯度。两个头用于控制变量，不假定其价值一致。三头消融从同一计算图去掉指定项，其余项保留。一次 on-policy 样本中，完整图 67 块可达、66 块非零。单独删掉三个头中的任一项，各剩 63 块可达。一起删掉剩 55 块。只删核分数仍有 67 块可达，梯度差的二范数为 14.9144。接图不能证明梯度正确。固定动作的反事实路径仅做计算图检查，没有混入 on-policy 更新。

代码不重抽失败样本，原路径门拒绝即中止。给定相同模型与输入，改动训练标签并关闭梯度重放，样本动作和四文件哈希保持；交付后篡改合法文本，门拒绝。有限核近似、浮点舍入、有限 PRNG、拒绝域和更新裁剪均不在前述理想导数证明之内。真实成本还包含落盘、读回和哈希。逻辑 credits 既非 CPU 预算，也非硬时延保证。

## 哪些最优性有证据

158 条路径来自 shared 后最多再做三次更新。包括至多一次连续 verify、所有预算可达前缀和停止。每条路径按生成次数共用相同的独立创新序列。固定外生抽样后，路径质量是沿途合法动作概率之积。因各节点局部归一，所有叶子质量之和为 1。各动作求期望时可以共用随机数；对单例逐路径取最优则使用了全知信息。

固定分组器，把训练样本分至四组，$h_{ip}$ 为第 $i$ 例走计划 $p$ 所得文字积分后的指数损失。则有

$$\min_{p_1,\ldots,p_4}\sum_g\sum_{i\in g}h_{i,p_g}
=\sum_g\min_p\sum_{i\in g}h_{ip}.$$

每组各选一条使其内部求和最小的计划即可取等。预算按单例约束，各组之间没有共享容量。这等价于在 $158^4=623{,}201{,}296$ 个固定分组映射中求经验最优，仅须评估 $96\times158$ 条训练路径。分组器和生成模型未由这个等式全局优化。部分观测历史上的继续决策也未包含在该政策类内。

## 交付投影的误差边界

视频按已知方向逆向平移。单个底图坐标的归一权重为图片 $1/2$、各帧 $1/8$。预测 $z_j$ 的加权均值为 $\bar z$，真值为 $x$。当没有观测时，令所有路使用共同均值，平方误差减少 $\sum w_j(z_j-\bar z)^2$。当有观测时，真值已知，取真值最近码格点，对每一路均不劣于原来的码格输出。无观测时再量化均值，若 $\delta=1/510$，每个坐标的加权误差至多额外增加 $2\delta+\delta^2$。故在图片 MSE 加视频 MSE 的原始尺度，最坏增量为 $2(1-r)(2\delta+\delta^2)$，$r$ 为至少一次可见的坐标比例。可见音频坐标写最近 PCM 码格，未知音频保持原值，该步也不会增加音频平方误差。以上边界对全部 60 个单例逐一检查。

附加音频修复用训练集中不可见位置为回归行，输入是原掩码波形中左右各八个邻点，不含中心，边缘补零。解 $(X^\top X+10^{-3}I)w=X^\top y$，只在未知位置用截断到 $[-1,1]$ 的预测。它可改善经验风险，超出前述不增界的适用范围。该修复不改文字文件，不涉及重新训练。


## 复现

实际运行环境是 Python 3.12.16、Torch 2.9.1+cpu、NumPy 2.3.5、Pillow 13.0.0、SciPy 1.17.0、scikit-learn 1.8.0。下列命令在本目录执行，要求本仓对象库已有对应分支并可访问公开录音仓。原生成器源包的 SHA-256 在解包前固定，验证器使用给定目录中的归档。工作目录选一个新临时目录。两个权重文件由各自训练过程产生，未另存入仓。

~~~sh
D="$(mktemp -d)"
R=1b589b66b4e342200ef595b4c49cd1fad2de4e63
P=research/ndu-portfolio-control/20261209/observable-control-f5db/compute
git fetch origin refs/heads/research/ndu-observable-control-20261209-f5db
git show "$R:$P/joint-generator-v1/FROZEN_SOURCE.tar.xz" > "$D/original.tar.xz"
git show "$R:$P/joint-generator-v1/original-output/RESULT.json" > "$D/old.json"
for f in FROZEN_SOURCE.tar.xz OBSERVATIONS_AND_TERMINAL.tar.xz ORIGINAL_INVENTORY.tar.xz ARCHIVE_MANIFEST.json verify_layered_archives.py
do
  git show "$R:$P/primary-joint-gate-v1/$f" > "$D/$f"
done
python3 -B "$D/verify_layered_archives.py"
python3 -B ledger.py "$D/OBSERVATIONS_AND_TERMINAL.tar.xz" > "$D/ledger.json"
git clone https://github.com/Jakobovski/free-spoken-digit-dataset.git "$D/fsdd"
git -C "$D/fsdd" checkout --detach 26eb9aaf76e81b692f806f9140c2d2777410d7a1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
set -- --source "$D/original.tar.xz" --fsdd "$D/fsdd"
python3 -B probe.py "$@" --historical "$D/old.json" > "$D/probe.json"
python3 -B frontier.py "$@" --save "$D/main.pt" > "$D/main.json"
python3 -B frontier.py "$@" --freeze --save "$D/freeze.pt" > "$D/freeze.json"
set -- "$@" --checkpoint "$D/main.pt"
python3 -B enumerate_control.py "$@" > "$D/tree.json"
python3 -B route.py "$@" > "$D/route.json"
python3 -B consistency.py "$@" --route "$D/route.json" --emit "$D/repaired" > "$D/consistency.json"
python3 -B -m unittest discover -v
~~~

测试使用本目录的留存结果以及独立的数学例子，不会自动下载数据或重新训练。重跑可把新 JSON 与留存结果逐项比较。跨版本的算术末位及媒体压缩字节可能改变散列，程序内部的同一次执行仍要求合格的前向和媒体身份。

手写图来自 scikit-learn 的 [load_digits](https://scikit-learn.org/stable/modules/generated/sklearn.datasets.load_digits.html) 随包数组，使用 UCI 的光学手写数字数据。语音来自 Jakobovski 与贡献者的 [Free Spoken Digit Dataset 固定版本](https://github.com/Jakobovski/free-spoken-digit-dataset/tree/26eb9aaf76e81b692f806f9140c2d2777410d7a1)，按其第 0 至 4 号测试、其余训练的规则划分。原项目注明 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。脚本对原录音进行重采样、截长或补齐、峰值归一和掩码。可选本地示例含由其复原的音频，本仓未另行分发原录音。

## 同一输入下首次事件的价值

分组策略在两个面板只使用两条计划。为隔离“何时多做”和“总共多做多少”的差异，[分叉实验](information.py)固定这是可选集合。在同一公开输入 $x$ 下，交叉首次 shared 的 $P$ 份创新和后续 $F$ 份独立创新，各后续都供两种计划使用。文字仍精确积分。计算的是原始输出律，另行增加的投影修复不进入本节。

令 $Z_{xijc}$ 是该格的指数损失，$c$ 取 0 表示停，取 1 表示追加 text 和 audio 再停。令 $d_{xi}=F^{-1}\sum_j(Z_{xij1}-Z_{xij0})$。在训练集上按初始 context 分组，初态政策读组内平均差 $b_g$。首次事件政策再读 $u_{xi}=H_{xi}-p_x$，其中 $H$ 是原核 32 个二值事件，$p$ 是共同前向中的全局命中概率诊断。两者均可在动作选择前观测。仅以同一输入内的变化训练斜率

$$\theta_g=\arg\min_\theta\sum_{x\in g,i}
 [(d_{xi}-\bar d_x)-\theta^\top(u_{xi}-\bar u_x)]^2+\|\theta\|^2.$$

若 $b_g+\theta_g^\top u_{xi}<0$ 则继续。输入内均值只在训练斜率时使用，部署无需模拟其他创新或读标签。对照政策在相同 $x$ 下以实际继续比例 $\bar a_x$ 随机选择，同该次事件独立。该对照需要整个评测组的选择比例，仅作归因。每个输入下两种政策的平均费用完全相同，盲选相对观察事件多出的经验指数损失恰为

$$\widehat E[ (\bar a_x-a_{xi})d_{xi} ]
=-\widehat E_x[\operatorname{Cov}_i(a_{xi},d_{xi})].$$

因此观察事件的正效用差无法由平均多花预算解释。还比较三种诊断上界。先对所有 $i,j$ 求均值再逐输入取最优，得到 public 全知基准。先只对 $j$ 求均值再逐 $x,i$ 取最优，得到前缀上界。直接在每格取最优，得到全知上界。逐次把最小值移到均值内侧只会降低损失。上界已利用目标，只对这两条计划和给定样本成立。训练每例用 8×4，评测每例用 12×8。它们是交叉的重复观测，不能按相互独立的样本数构造置信区间。

使用前述复现命令中设置好 checkpoint 的位置参数，运行下列命令生成新结果。


~~~sh
python3 -B information.py "$@" > "$D/information.json"
~~~
