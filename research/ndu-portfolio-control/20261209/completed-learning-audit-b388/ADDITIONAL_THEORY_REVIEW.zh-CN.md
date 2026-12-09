# 教师传递、嵌套梯度偏差与首层子树区间的独立只读复核

本记录由 `repo_core_audit` 在独立阅读代码、推导及指定一手定理后形成。没有修改任何候选封版，没有执行神经路径或新增优化器更新；它不替代实际 adapter/数据来源资格。

## 教师到 actor 的传递

复核 `ndu-actor-transfer-b388/actor_transfer.py` 及 `PROOF.zh-CN.md`。生成核、encoder、合法支持及偏好固定时，教师占用加权的逐层行动 KL 构成完整路径 KL。所用 `harmonic_grid.Model` 实际要求除根外每个节点只有一个父节点，因而叶地址代表完整历史，而不是把合并状态的边际 KL 错当路径 KL。

harmonic 递推的误差可先按教师行动传播后续误差，再加该层两行动分布的 TV 误差；逐层 Lipschitz 乘积与 continuation range 的系数正确。对每层占用 KL 用 Pinsker 与 Jensen 后，得到代码的逐层平方根界。proper-risk 的 4TV 界及 PSD 下风险差截到2也正确。成本包络函数虽然存于 `teacher_result`，实际上遍历所有合法行动，包括教师赋零概率的行动，因此是两策略共用的路径成本范围，而非过窄的教师支持范围。

占用加权 KL 的最优共享行确实是组内教师行的占用平均；零占用组取任意合法行不改变该目标。需要保留一项接口限定：`action_alignment` 只检查调用者给出的标签唯一性及组内同序，没有独立核对标签是否等于节点中实际 `action.name`，也不能自动认证语义相同。当前有限计算和误差检查成立于这个声明的对齐。若要将“不可消除表征误差”用于具体神经接口，必须同时固定并核验真实行动映射，不能借虚假相同标签隐藏额外历史信息。

未发现当前公式阻断；没有把有限教师的最优性扩为全神经网络的全局最优。

## 有限树值误差与梯度误差

复核 `ndu-recursive-tree-training-b388/PROOF.zh-CN.md` 第5–7节及 `error_bounds.py`。固定 time-only 收益/折现、统一正包络及条件独立子树给出的单边 Jensen 偏差递推方向正确。因为 `J_n≤W≤J_n+B`，同一真正可行参数集合上的有限树全局 ε 解只能推出 population 值 gap≤ε+B；源没有把若干 SGD 更新声称为这个全局 ε 证书。

值误差小本身不控制梯度误差，文中的振荡反例正确。若整个半径ρ邻域另有 `0≤e≤B` 及 Hessian 算子范数≤H，中心差分给出 `||∇e||≤B/(2h)+Hh/2`。代码选用向上平方根的 h 可能略大于精确最优点，但仍落在声明邻域内，返回的是合法的稍宽上界。H=0、B=0的分支也正确。

对新候选与旧端点的新独立整树差D，`W_new−W_old≤E D+B_new` 的单边修正正确，不需要额外加旧端点的正偏差上界。任何 fresh admission 都必须注册这个新 NDU 目标和范围，不能复用 proper-risk 目标身份。统一总性、可积性和全邻域 Hessian 界仍未由几个实际梯度样本证明。

## 首层子树 empirical Bernstein reader

复核 `ndu-prefix-subtree-eb-b388/subtree_eb.py` 及相应证明，并直接打开原始论文 [Maurer–Pontil, COLT 2009, Theorem 4](https://www.learningtheory.org/colt2009/papers/012.pdf) 的第二页核对常数。该单尾式使用样本方差、`log(2/δ)` 和 `7/[3(n−1)]`；对上下尾各分配α/2后，源的 `log(4/α)` 正确。

对数值包络中的真实子树值，中心化投影是 Euclidean contraction，故样本标准差上界为中点样本标准差加 `sqrt(Σradius²/(n−1))`。代码用有理向上平方根，并与有界样本的确定最大方差取较小值，两者都是上界。Q64 每个节点先精确平均端点再作单调 harmonic 变换，随后向外取整；这维持对同一有限树值的包含。

真实 population continuation 大于有限内层树的期望，差最多 B1。因此只给均值区间上端加 B1，再应用根 F0，方向正确。不能改成两端都平移，也不能把根层 B0 误用成该 continuation 修正。

八棵新8×4×4树可在同一固定 root/profile 下提供64个独立首层子树；每个子树内16叶仍相关。这个 pooled 值估计器不同于八个原根值的平均，代码正确保持梯度目标仍为每棵 `J_(8,4,4)`。三组各α=1/60的登记对应总α=1/20；后来新增可选look必须另有事前预算。

七个科学 binding、共同 root 哈希、唯一 innovation address 和固定形状是必要的数据结构门，但字符串本身不证明 IID、新鲜来源或完整数值 law。调用者仍必须排除旧观察和 parity 重放。只读审未发现该新 reader 的统计公式或区间方向阻断。
