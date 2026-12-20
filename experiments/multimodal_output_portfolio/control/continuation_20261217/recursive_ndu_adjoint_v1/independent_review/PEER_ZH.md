# 有限事件递归 NDU 伴随：修后独立数学与静态 peer

## 结论与范围

最终所读 229 行数值库、118 行验证源、87 行理论稿，在本稿明示的固定有限图、实数微分及双精度功能参考范围内，未发现剩余阻断。首次两个数值问题均已针对性修复；旧源码和首次验证保留，不被后续成功覆盖。本审阅没有导入或运行候选库、验证程序、模型、优化器、AST、H/CI，也未修改作者文件或 Git ref。ROOT 报告修前正常 chunk 2e5c88 与修后 chunk 504454 均 exit 0；本 peer 不冒称独立取得两次原始终态日志。

## 1. 精确身份及阅读范围

| 项目 | 行数 / 字节 | Git 内容身份 | SHA256 |
|---|---:|---|---|
| 首次数值库 | 195 / 7595 | 258fca370aaff1d25c67a1b7a2171e7db66b2bcc | 1259910708acad1a3a667177bc125ea4de7950a98ddd8616b0403888b538c1bc |
| 首次验证源 | 95 / 5336 | 49766290976c27c77ea3a68abcd3c075d55df00a | 583f093a530eb3a39cecc8152bfaab89351a9a217d9f815efe85c593591881fa |
| 首次 VALIDATION.json | 204 / 4720 | bfda92f503bf8960ccc2f1e7d97e160b6c35e5dd | 01c45fb42297691b1f95c2d196dcb28f40087dd204accde8d070c0ae9e43d56b |
| 修后数值库 | 229 / 8999 | 12d44ff17840810bf24348e1d89343cb5563cf9f | 25d681e27beee037425d150c673ba8d55958024747765be8e7d212cdb7737b71 |
| 修后验证源 | 118 / 6885 | 4853f6b4fd6ee89c31b2bfc00c041d5cb4ecc2b2 | d503ed223ae5d05d07b457c91bd2d951fcf095aa98425c48f2c89a2f6391e8f8 |
| VALIDATION_AFTER_NUMERIC_REPAIR.json | 213 / 5074 | 00c8d535c7fc8959a29728b829c21fdf3fa04897 | 36c1368febdb827c8ba44e5dc2502f47dca0e9343f85c1db5f2047ecf00a5b29 |
| THEORY_AND_TRAINING_ZH.md | 87 / 5314 | aeb8d4138c60654e17a82b7ddb59134a1b1385b9 | 873cb67568565e0bf25db5578f6f57cd9177a24f16966f183e384d533d2e8223 |

全部当前文件均完整读取，读前后 stat 一致；首次三件另经正常 Git 全文读回与原快照相等。修后四件表列 Git 先由完整本地原字计算；首轮查询返回工具 isError，原因未保存，不将其算作成功读取。随后环境 offline，本地 review 写入失败；为保全已读原件，将此前完整内存快照经正常 Git create 保存到相同内容身份，再逐件完整读回相等。没有重试本地写入或执行。文件 SHA 与两个验证报告的绑定已独立核对，首轮查询和本地写入失败均保留。正文第 6 节明确记载首次运行，仍属历史原件；修后结果由本 peer 和另一个 JSON 单列。

## 2. 实数局部公式

令 \(W=\sum_iw_i>0,\ q_i=w_i/W,\ m=\sum_iq_ix_i,\ v=\sum_iq_ix_i^2-m^2\)，以及
\[
a=1+\Delta\beta,\quad b=\Delta c,\quad aY+bY^3=m-\alpha v,\quad D=a+3bY^2.
\]
在 \(x_i\in[0,1],\,0\le\alpha\le1/2,\,\beta,c,\Delta\ge0\) 下，\(0\le v\le m(1-m)\)，因此右端非负且不超过 \(m\)。\(h\) 严格递增，唯一 \(0\le Y\le m\le1\)，且 \(D\ge1\)。隐函数定理得到
\[
Y_{x_i}=\frac{q_i[1-2\alpha(x_i-m)]}{D},\qquad
t_i=x_i-\alpha x_i^2+2\alpha m x_i,\quad \bar t=\sum_iq_it_i,
\]
\[
Y_{w_i}=\frac{t_i-\bar t}{WD},\qquad
Y_{\ell_i}=\frac{q_i(t_i-\bar t)}D
=\frac{q_i[(x_i-m)-\alpha((x_i-m)^2-v)]}D.
\]
这些与源码一致。各 child 导数非负且总和为 \(1/D\)，故固定 law/profile 的 sup-norm Lipschitz 常数不超过 \(1/(1+\beta\Delta)\)。此界不含 law、状态或信息结构变化。归一化消去了共同 weight 缩放：\(\sum_iw_iY_{w_i}=0\)，且 \(\sum_iY_{\ell_i}=0\)。
四个 profile 导数分别为 \(-v/D,-\Delta Y/D,-\Delta Y^3/D,-(\beta Y+cY^3)/D\)，源码与理论稿一致。边界参数只作可行单侧解释。零 weight 的 raw-weight 导数可作单侧延拓；有限理想 logit 不产生零 softmax 概率，浮点下溢为零时不可据此声称原机器 softmax 的精确导数。

## 3. DAG 与共享参数

源码迭代 DFS 对可达图作后序，反向遍历时按每条边累加 child adjoint，因此同一 child 被同父重复引用或由多个父引用均保留全部贡献；循环与缺失 child 拒绝。Leaf 起的后缀源码本次原字未变。局部 law/profile 梯度在 TreeValue 中已乘节点伴随，caller 不应重复乘。
共享 \(\theta\) 的完整收缩须同时包含所有终端值、所有节点的 law（weight 或 logit 两种参数化择一）、所有 profile 的 Jacobian；同一参数多处出现必须累加。若参数同时影响状态转移、encoder、费用或 \(\alpha,\Delta\)，仍须额外穿过这些实际接口。
可复用的节点须在所研究参数邻域内表示同一可观察继续问题，不是仅在一个参数点值相同或 embedding 相同。图合并、可见性、mask/support 或路由若随参数变化，本固定图链式证明不自动适用。

## 4. 隐藏列与物理概率

隐藏 \(J\) 时应使用完整 joint 权重，例如 \(w_{j,\ell}=\rho_jP(h,\ell\mid j)\)，在同一公开历史的正 reach 上归一化。其微分包含分子和分母变化；父节点 reach 概率也须按同一参数链求导。冻结后验、漏掉父 reach，或为求导把私有 \(J\) 改成可观察变量，均改变目标。
ROOT 的同首 reach 两列特例不能替代一般后验求导。零 reach 的条件问题未由此唯一确定；当前库的总 mass 为零时拒绝。质量约束与 promise 仍在原 physical law 下使用普通条件期望，不套递归风险权重。节点复用的信息等价性由 caller 证明，本功能验证明确未认证它。

## 5. 首次缺陷与修复核

N1：首次固定 high=max(1,rhs/a)，在一个 child 为 \(2^{-200}\)、weight=1、alpha=beta=0、c=Delta=1 的合法输入上，96 次中点都大于真根，返回 \(2^{-97}\)，而真根严格小于 \(2^{-200}\)。此反例仅手推，未另执行。修后以 rhs/a 建尺度、必要时 nextafter，上下端点浮点残差择值，并对已表示的 rhs>0 而 y=0 明确报错。理想算术中，初始 high/真根 \(=1+(b/a)Y^2\le1+10^{12}<2^{40}\)，96 次分裂已足够消除旧固定尺度问题；这不是对浮点比较误差的区间证明。
N2：children=(0,1)、两个 weight 均 \(2^{-1074}\) 时，真 raw-weight 导数为 \(\pm2^{1072}\)，不属于有限 binary64；另一端大 mass 与大 slope 可能在分母相乘时溢出而最终导数可表示。修后 frexp 将非零数拆成尾数和指数，两个正分母尾数乘积位于 [1/4,1)，中间商有限，ldexp 承担最终尺度并将真正 overflow 映射为 ArithmeticError。fsum mass overflow 明确拒绝，本地返回值和各导数另检查 finite。
这解决所指出的两类缺陷。低端舍入仍可产生零或精度损失；rhs=0 分支是对已经计算出的浮点 rhs 为零的处理，不是对所有正实数输入都无下溢的证明。相邻端点残差选择也不证明 correctly rounded、outward enclosure、统一相对误差或所有合法浮点输入均成功。理论稿已明确有限迭代功能参考的范围。

## 6. 已保存结果的独立读取

36 项字节/文本/JSON 核全通过，包括旧三身份、修后源与验证源 SHA、旧 VALIDATION 原字不变、12 cases 与 24 个差分误差的计划相同、8 原拒绝加 3 新拒绝、原 DAG 后缀未变、以及修复分支确实被调用。
首次保存最大差 \(2.923651945541117\times10^{-11}\)；修后保存最大差 \(2.983954749957718\times10^{-11}\)，最大保存隐式残差 \(1.1102230246251565\times10^{-16}\)。本 reviewer 仅读取既有数字，未再次求差分、求根或算 exp。修后保存的 tiny root 为 \(2^{-200}\)，最小 subnormal root 为 \(2^{-1074}\)，大 mass/slope 导数与保存的独立 Decimal80 参考同为 2.5e-313。
新增拒绝名分别是 unrepresentable_weight_derivative、unrepresentable_positive_implicit_root、overflowing_weight_mass。原 12 cases 的 theta 收缩覆盖终端值、多个 logit 及 root alpha；它们不等于对 beta/c/Delta 各偏导或所有边界作了全域数值验证。数学偏导的本 peer 来自手推。
自有 saved-text checker 曾误写 JavaScript string.index，导致 TypeError 并在存报告/取新 Git 前停止；改为 indexOf 后 36 项完成。该 reader 负记录保留，无原件变更或候选执行。

## 7. 训练与执行边界

最大化 \(Y+\sum_m\lambda_m C_m,\ C_m=E[Q_m]-\kappa_m\ge0\) 时，\(\lambda\ge0\) 的下降更新在违反 floor 时增大惩罚，理论稿符号正确；这不赋予非凸共享网络全局最优。逐输入、逐模态 floor 不能替换成总体平均门。
硬 Hamilton counts、u64 threshold、离散 codec/FAIL、可观察历史分区及量化边界均未被此连续 reference 微分。机器舍入程序的字面导数也不是这里的解析导数。节点/边数界仅是已构造图的验收范围，不是外部进程 CPU/内存预算。已有叶净费用不再重扣，\(\Delta\) 的 profile 导数不等于运行墙时或随机源费用导数。
本次结论为修后固定图连续参考的数学/静态无剩余阻断；没有新模型训练、真实控制器梯度、部署、adopt 或一般 HJB/shared-NN 最优结论。
