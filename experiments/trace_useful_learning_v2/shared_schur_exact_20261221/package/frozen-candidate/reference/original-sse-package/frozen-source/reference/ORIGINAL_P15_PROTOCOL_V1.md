# P15 可观测特征增广：候选实验协议 v1

状态：设计冻结候选，尚未执行。仅准备了固定来源；科学实现与 launcher 尚未编写。本文不是执行授权。后续须先固定实现、环境和完整数组预算，独立静读后再决定唯一执行。不得据此重跑旧 native/Colab 观测或训练轮次。

## 1. 固定问题、范围与输入

预定唯一身份为 hepta-p15-saved-collocation-d01ae8c518bc-v1。只读原 round 0 的四个 upper Cell 4/5/6/7，各全部 32×80=2,560 行，四套 X/y 分开。不假定四个 Cell 共用设计，不挑结果、种子、轮次或样本。

原行按 example、time、upper Cell 排列，宽度 9；八列为 1、self、lower0–3、negative_Call、Risk，第九列 drive。原文件 737,280 B，SHA 114e1a3d463bbc22ec95525809fc8b919e971f01bf1e4689994c8096de8fa928。

旧空间精确下界沿用 root collocation v2 的原分数；FREEZE 为 4f5d1d8bcdd82b35f1ff3b86638061bd12f3f3ac64368f4026b42dc52cf09077，CELL_RESULTS 为 586a60679ca256cfa10cd6969bba10879b59f334b07baf84fd5f7b1b302d662e。不把浮点 L/U=1 当作精确相等，也不把原负 gain 的无约束 U 当物理可行上界。

全部源和数据以 SOURCE_BINDINGS.json 固定。本批已用于开发，不能输出“独立验证通过”。

## 2. 先固定可观测混叠检查

每个 Cell 单独分组。key 是八个原 binary64 输入按原顺序连接的 64 字节，不改位模式，+0/−0 不合并；非有限输入直接失败。不用近似相等、距离、tolerance、四舍五入或跨 Cell 合并。

实现用固定 bottom-up stable mergesort，对 64-byte key 作字典序完整比较；相同 key 保持原行序。组记录以最小原行号排序，保存每个成员及完整 key。共 10,240 个 key、655,360 字节，四套排序均 12 层，保守上限 122,880 次完整 key 比较；每次最多比较 64 字节。实际语义比较次数单列，不声称是 CPU 指令数。

每组用目标 binary64 的精确有理数算均值和
$$
B_g=\sum_{i\in g}y_i^2-\frac{(\sum_{i\in g}y_i)^2}{n_g}.
$$
保存全部组、精确 B_g、各 Cell 的 B_alias 与 B_alias/2560。最多 10,240 组；计划 10,240 target square、10,240 target 累加、每组一次除法，其他分数运算实际计数。

正 B_alias 说明仅依赖同一观察字节的确定性 h(X) 无法零残差；零 B_alias 不证明 P15 足够。即使混叠为正，后续固定 P15 诊断仍照做，不切换新特征族。另一个 Cell 若用额外状态/历史，属于扩大观察集合，需新输入/来源合同，不能被这个检验冒充已经验证。

## 3. 唯一特征族

只取原 x[1]–x[5] 五个 pre-step normalized boundary。定义
$$
s_i=\min(1,\max(-1,x_i)),\qquad z_{ij}=s_is_j,\quad1\le i\le j\le5.
$$
按字典序固定 15 列，新增设计 [X,Z] 共 23 列。不改变旧 X。每项用一次 binary64 乘法，保存实际位模式与 clipping 计数。严格记录级比较把保存的新 Z 解释为精确 dyadic 数据，不偷换成未舍入实数乘积。

不加入常数乘旧列、Call/Risk 新非线性、drive、标签、desired boundary、未来输出、样本编号、查表、拟合残差或 y 的函数。不根据 y 删除或增补项；结果不好也不增加三次项或其他 Cell 输出。

当前 Network 固定 166 参数，没有 P15 与新增参数存储。未来 evaluator 需新 profile；不能把本设计矩阵查表当自由前向实现。

## 4. 固定数值 anchor、尺度和目标

只用原 REGRESSION.json 中四组 current_anchor 和 column_scales；文件 10,792 B，SHA f921fb8ba59ffb8e1eccbad725a218a1d3b9809207b0decac2befa5e0dab95a6。

在此事件中，把该初始参考 a 和尺度 s 固定，新增 anchor 为零：
$$
J(\theta,\gamma)=\frac1{2560}\|y-X\theta-Z\gamma\|_2^2
+\sum_{j=0}^7s_j^2(\theta_j-a_j)^2+\|\gamma\|_2^2.
$$
旧 baseline 取 gamma=0，同一 a/s/损失。旧尺度不重估，新增 Z 不 RMS 标准化。先累计数据矩，再加一次正则；不得移动 anchor。该研究 JSON 不是生产 g1 artifact/installed 能力，MSE 也不冒称可直接沿用生产 sum-loss 的 λ 合同。

原两 gain 的实际约束保留：theta[6]、theta[7] 不小于原 binary64 常量 1e-8。新增 15 个系数暂不另限，这是保存设计诊断，不具备生产参数范围或稳定性资格。不事后 clipping 参数；未来新增 Q24/l1/资源约束需独立协议与成本。

## 5. 全部算法与候选

### 5A. 子空间创新

每个 X 做一次无 pivot reduced QR，保存 Q/R。固定数值 full-rank 条件为所有 abs(diag(R)) 大于 64×epsilon×max(n,8)×max(abs(R))；否则保留失败，不换 pivot/算法。这里不用另一次分解得到阈值。

计算 r=(I−QQᵀ)y 和 Z_perp=(I−QQᵀ)Z；对 Z_perp 做一次 thin SVD，保存全部 15 个奇异值和薄 U/V。固定 rank 阈值 64×epsilon×max(n,15)×sigma_max；sigma_max=0 时 rank=0，不除零。不以数值 rank 或投影恒等式容差通过直接称严格改善。

用同一 SVD/rank mask 求 gamma，再解 R 得旧八维系数，构成一个 23 维无约束候选。共一次 SVD 伪逆 RHS 应用和一次八维三角回代。负 gain 允许作为松弛容量结果，但不得称物理可采用解。

### 5B. 受 gain 约束的 fixed-anchor ridge

固定枚举 active masks：无 active、6、7、6+7。active gain 等于原 binary64 floor，不剪裁其他参数。

每个 mask 对自由旧坐标构建 H/K/D/RHS：
1. H_free 一次 Cholesky；求 b_free 和 K_free 的 15 列，共 16 个 RHS。
2. 第一列解给旧 active-set baseline。
3. Schur S=D−KᵀH_free⁻¹K 一次 15 维 Cholesky，求 gamma 后回代旧坐标。
4. 分别保存 base/augmented 的完整系数、约束、stationarity、dual sign、目标和失败。

每个 Cell 保存全部 4 base + 4 augmented 记录。两类各选目标最小的 KKT-valid 候选，数值目标相同时取最小 mask。KKT 阈值固定为原 solver 的 1e-8×(1+max(abs(target))) 形式，target 为对应模型完整法方程 RHS；实际阈值写入记录。

非正 pivot、非有限值或无合法候选都保留。不能改 λ、加 jitter、换尺度、调容差或重试。Gram 上三角各积只形成一次并镜像，固定计算顺序；不事后修补不一致矩阵掩盖问题。

### 5C. 精确记录级比较

每个 Cell 对四类向量做精确 dyadic 目标核算：原 a（8 维）、无约束新候选（23 维）、选中旧 constrained ridge（8 维）、选中新 constrained ridge（23 维）。未产出某类时记录失败，不填零或仍称完整。

原 X、保存 Z、y、系数均解释为精确有理数；精确 floor 检查 gain。J 使用保存 s 的精确值平方、固定 a 和 1/2560；不重新精确求解模型。

分别报告无约束新 U<L_old、gain 可行新 U<L_old、固定正则目标改善、未正则 MSE、参数变化和新增系数范数。未满足充分条件不等于证明所有增广无效。B_alias 是另一种模型类下界，不能未经证明假定它必小于某个给定见证 L_old。


## 6. 全部计划成本

以下是计划计数，实际执行须逐项 attempted/completed、失败、CPU/wall 记账；目前没有发生这些计算。

| 项目 | 完整四 Cell 的计划数 |
|---|---:|
| 行 / bit-exact 分组 key | 10,240 / 10,240 |
| key 字节 / 八列位读取 | 655,360 / 81,920 |
| 分组完整 key 比较 | 最多 122,880，实际另计 |
| alias 精确 target squares / 累加 | 10,240 / 10,240 |
| alias 精确组均值除法 | 实际组数 G，G≤10,240 |
| clipping 标量输入 | 51,200 |
| 新特征乘法 | 153,600 |
| 旧 Gram 唯一上三角乘积项 | 368,640 |
| X-Z 交叉乘积项 | 1,228,800 |
| 新 Z Gram 唯一上三角乘积项 | 1,228,800 |
| 三块 Gram 项合计 | 2,826,240 |
| 完整 23 维 RHS / target square 项 | 235,520 / 10,240 |
| QR(X) / thin SVD(Z_perp) | 4 / 4 |
| SVD 伪逆 RHS 应用 / 投影 R 回代 | 4 / 4 |
| 旧 H_free Cholesky | 16，逐 Cell 维度 8/7/7/6 |
| Schur Cholesky | 16，全部 15 维 |
| Cholesky RHS 求解 | 272（256 旧块 + 16 Schur） |
| 对应单次三角 sweep | 544，另加 4 次投影 R 回代 |
| base + augmented active-set 记录 | 32 |
| 四类精确 residual 乘积项 | 634,880 |
| 精确 residual square 项 | 40,960 |

乘积项是声明的数据算术计数，不是硬件 FLOP/CPU 指令实测。Z_perp 的两次 Q 作用各 1,228,800 个乘积项；r 的两次 Q 作用各 81,920 项；SVD rank-mask 应用的实际项数按保存 rank 记录。Schur 构造、回代、梯度/KKT/目标、分组其他分数运算、精确正则项、输入核验和 IO 另计。实现冻结时必须列出循环/数组与实际计数逻辑，不能漏计 QR/SVD 或将“无 body BP”写成零总拟合成本。

计划单 CPU、BLAS 单线程；科学核心 180 CPU 秒/240 wall 秒、外层 265 秒、2 GiB 地址空间、32 MiB 总科学输出事后检查、启动盘至少 256 MiB。实现应区分硬限制与目录事后预算；任何超时/失败/partial 输出原样保留，不自动扩时续跑。Python/NumPy/SciPy 的精确版本和线程环境必须在实现冻结中固定，本文不把别的运行环境当作本事件实测。

相同 32×80×4 次 upper 推理，P15 在现有状态/场构建外增加 153,600 个特征乘法和 153,600 个系数乘法/相应加法，另有 clipping/domain/finite 检查。这只是算术计划，实际延迟、能耗和并发吞吐尚未测量。

## 7. 输出与完整性

保存全部分组和组内目标统计、完整 key/成员/精确 alias 下界；不能只报告存在重复的组。分组不按近似值扩张，零 alias 结果也保留。

每个 Cell 保存实际 Z 位模式、clipping、Q/R、Z_perp、薄 SVD、全部奇异值/rank mask、所有 8 个 active-set 记录、选中系数、完整预测/残差及精确目标。四个 Cell 按原序，不挑最优者替代全集。小矩阵复用须明示。

整体输出为 INPUT/FREEZE 前后身份、CANDIDATES、COUNTS、CHECKS、ERRORS、REPORT、逐文件 SHA manifest、真实 launcher 退出/超时/资源记录。科学脚本和完整 shape/字节预算尚未实现，须在运行前单独固定/复核；本协议不授权先计算 Z、分组结果、矩阵或目标来挑方案。

## 8. 分阶段解释与未闭合项

第一事件 native forward、native law、目标重新生成、body VJP/JVP、原模型安装和云科学请求均计划为零；但获批后全部回归/特征构造必须计为实际拟合与分析成本，不能概括为“零训练成本”。

它不验证 free-forward/CE、旧任务保护、BP matched comparison、真实新 profile 授权、采用或冷恢复。原开发批次重新划分也不是新确认集。同 schema g4 的数值连续训练不因此开放新列。

后续独立事件仍缺：

1. 真正计算 P15 的新 Cell/研究 profile、226 参数布局或另一明确架构，零新增系数时实际旧路径 parity，以及量化/归一化/状态顺序定义。
2. 真实旧任务保护集和新独立验证集的身份、来源、曝光记录、预算、阈值、候选总数与停止规则。当前包没有 fresh 集合。
3. 参数范围、反馈灵敏度和资源约束。若新增约束改变解，需另解约束问题，不能沿用松弛 Schur/SSE 的资格。
4. 授权新 feature/schema 的真实 owner 接口、旧新行重编译/撤回、注册/发布/冷读/采用和资源租约。旧 R4/g4 grant 不能自动扩域。
5. 若比较 BP，必须同一增广架构、可训练域和全部特征/验证成本，不把扩容效应算作算法优势。

若 B_alias>0，纯 h(X) 无法消除该冲突；可能需要额外合法状态/历史/任务条件或重新声明目标，但并不保证这样的充分信息实际存在。下一特征族仍需新协议，不能本次看完结果后即换观察域。

本阶段可以提供固定设计的容量或混叠证据，不能独自关闭 foundation model、在线新 Cell 自组织、旧任务安全或普遍 BP 优势的 blocker。
