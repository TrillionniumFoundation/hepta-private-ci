# P50 完整 flow／alias 与五行 restricted-master 独立数学审阅

审阅者：control_theory。全文对象：e96401ed638b6f35183fbf2f5e0f81f72aa97a33，221 行、18,606 B，SHA256 23216ec0707b1625ba0165e2fb9627f6b30d11b456fbe8a2a791c0d8b5e448ce。原 local P 证明 36fa2be2b71dcc5d85cbaa61dbf46ff6872917d5 亦全文读回；原 mapping 65a2eaf2c33de1966550cf7c0e3637001e1339d6 和 operator 3b0171e0e2e7536327334c4da1776d69988c61f4 沿已独核固定实际来源。

**结论：在正文声明的固定 H2 拓扑、新 P50 连续松弛及精确算术条件内，未发现数学阻断，不要求修改这份正文。** 这不是新 solver 源码审阅、运行结论或旧无 guard F32 类的追认。尚待作者另交的接口或执行预算不在本结论范围内。

## 1. 完整行与局部 dual

- 每根 9 个节点确为 45 minimum、45 cap、180 ordered-pair 与 4 quality，共 274 条不等式。public/feature 分别为 14/29 个等式。根负 RHS 与子节点父动作系数 10/32、22/32 保持原概率 1/2；新增 225 行不能省略。
- A/B 两局部 cost 与稳定排序、分支差 w1−2w2+w3 的方向正确。两套 y/μ/ν/τ 代入五列与根 RHS 正确；允许负 cost 和零乘子，不依赖浮点容差。
- 子节点对父动作的贡献精确为 −(y+Σμ/16−10Σν/16−22Στ/16)/2=−t/2。根有效 cost 加回子 t 的均值后，原父列才还原；仅改旧 t 而沿用旧 minimum-only dual 不成立，正文已明确禁止。
- 对等 reach sibling 先平均五维 modified cost 再选 P50；alias 方向 u+−u− 下 β=(d+−d−)/2，减支列 dbar−β、加支列 dbar+β 的符号正确。复制局部乘子没有丢失 latent 两支成本差。
- 加回四维 λ≥0 后，原 45 列恰为 c⁻，完整 RHS 为 t_root+λ·κ。pricing 的单列只要求 P0/P50 可行，不以四条 floor 剪枝；其修改目标值由完整原解与对偶相等直接证明。

## 2. 凸包、五行 master 与初始基

- 当前每组沿轨迹至多访问一次，alias 只发生于同父互斥且等 chance 的 sibling。按每组独立预抽顶点的乘积分布可重建任意合法行为 occupancy；反向混合由于每个 whole-policy 内 sibling reach 都相等，后验混合权重仍一致，alias 不丢失。一般 feature 合并、跨根或祖先—后代 alias 不具备此证明。
- 每根 public 8 组、feature 5 组，有限顶点库上限分别为 50^8=39,062,500,000,000 与 50^5=312,500,000。有限库证明不暗含可在现有资源内枚举或终止。
- 额外加入合法但非极点的 baseline 列不扩大凸包。本人另对保存 mapping 的 72 节点/584 叶作纯数据核：2,624 项通过；实际 71 个 count 表为 [3,2,2,3,6]、1 个为 [3,2,3,2,6]，最大 count=6、最大 ordered 2n_i+n_j=15。原 32 κ 下的 q_baseline−κ 全非负。完整前门 51dd488f975c6243bbe23215d8705c9bfcc10572 已 Git 全字回读。它证明矩阵点可行，不认证原 F32 ratio guard。
- 四 slack 列 (0,−e_m) 的符号正确；dual λ≥0，reduced cost 正为 λ_m。B0=[[1,0],[q0,−I]] 自逆，因此 B0^-1 b=(1,q0−κ) 给出原 RHS 的可行基，零 slack 不需要伪造严格可行性或 Phase I。
- 已存策略列与四个 slack 都无负 reduced cost 后才 DP pricing，保证其 λ 符号可用于完整 lift。完整库最小值 t≤v：至少一条正权重 restricted 列具有零 reduced cost，而 baseline 也已位于顶点库凸包。故 t=v 闭合，t<v 加列；完整精确证据下 t>v 是绑定/定价矛盾，不能当成功。
- 最终最多五个正 basic 变量所对应的全占用量混合须独核全部 E/F/Q；逐列 dual 和原始目标相等才证明固定 c⁻ 的全多约束 LP 最优。未假设单活跃 floor，也未固定 λ 上限或删除 text 行。

## 3. Lex 反循环与有限预算

固定 b(ε)=b+B0(ε,…,ε^5) 后，初始各 basic 形式值严格 lex 正。B^-1 B0 可逆；两条正 d_i ratio 的六项向量若全相等，会使其两行成比例，故 leaving 唯一。每次严格负 reduced-cost entering 乘 lex 正步长使形式目标严格下降，不能重访同一基。有限全库与稳定列身份遂给理论有限终止；不要求 Bland entering，也不能将“最负定价”称为 Bland。

实际 b 的可行性取形式值常数项，不是修改原 κ。加列、换基或换活跃约束都不得重置 B0。无正 ratio 行所指的负成本无界方向与固定 norm、有限有界质量/成本列矛盾；完整 pricing 与算术异常须保留。预算截止、位长拒绝或不完整 pricing 只能 UNKNOWN，不能据有限性证明称已最优或不可行。

## 4. 位长、输出及总体范围

手核第 9 节计数与保守界：45 项列函数配合分母整除 512 的占用量可由 L=46K+20 覆盖；B(25)+b(5)+cB(5)+B0(25)+a(5) 共 65 项。统一分母乘积小于 2^(65L)，缩放整数小于 2^(66L)，5×5 determinant 小于 120·2^(330L)，H=330L+8 充分。Cramer 后 ratio 的 2H、交叉比较 4H 与六项 reduced cost 的 6(H+L)+4 都是保守界。

这只是有限精确问题的符号上界，绝不证明旧 512/2048/497 门适用于新的五行 master 和八根汇总。源码实施时仍需独立检查所有 normalized/scratch 整数及聚合分母，超过冻结资源须 UNKNOWN。445 个终态有理字段的加总与条件性字节公式正确；16 KiB 非数值结构、历史/目录和实际 publication cap 必须另行执行，正文未把它冒充异常路径硬磁盘保证。

八个 context 的四条底线分别保留，只有目标最终除 8；不能平均 CE 或把 32 行改成四总体行。固定 c⁻ LP 最优不等于真实指数恰为该有理值；需要正 cost 下端和严格 log 才转成 CE 上界。新 P50 连续混合也不保证一次 D16 输出或共享 115 词 NN 实现。本文审阅没有新 DP、LP、模型、exp/log、HIA、CI 或 ref 行为。
