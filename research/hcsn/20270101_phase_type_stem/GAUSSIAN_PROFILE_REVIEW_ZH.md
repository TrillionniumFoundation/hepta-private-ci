# Gaussian node profile：固定快照的独立只读审计

固定仓库 `TrillionniumFoundation/hepta-private-ci`，提交
`e4b0a90fe020a11c50a956b187c18189f4ea4692`。三份 Python 源码及所列理论、交付、
两个 EXACT_RESULT、HIA 设计/审阅共13个原文件均已保存，重算 Git blob 与 SHA256。
交付清单列出的12项 bytes/SHA256/blob全部吻合。原件保存在审计证据包；本目录
[原件清单](GAUSSIAN_PROFILE_SOURCE_MANIFEST.json)列出固定GitHub来源，核查记录另存AUDIT_RECEIPT.json。本审不导入候选、不运行
filter/checker、不改源、不推送。

## 1. 算法源码与真实执行应分开记账

gaussian_node_filter.py 是具体的 Python Bayes consumer：保留 sign、可靠度p、
hazard h 的2×33×33=2178个F64联合质量槽。p/h是流内固定潜在参数；h为观察间
离散翻转概率，不是连续物理时间rate。初态只对两规则权重的笛卡尔积作一次
math.fsum归一化，再给两个sign各半；首个观察没有hazard，后续再混合和更新。

step.forecast_plus 是更新前对该次正观察的预测；summary.posterior_plus 是潜在
sign后验。evidence只是一时步因子，累计似然需前缀乘积。三个协方差使用联合
分布的交叉矩，未用边缘均值乘积替代。原count状态与节点状态也不能逐槽等同。

该固定工具目录只有consumer和两个checker，本次交付没有实际filter资格的结果
与完整状态原件。独立审阅提及的R1 driver、两个算法各768步、84×9参考比较、
12终态预测、48拒绝例和1560条状态，是另一个冻结协议的目标，不能据计划数字
宣称已执行。这里只界定此交付，未把未读取的其它历史实验判为不存在。

| 已保存记录 | 输出前检查 | horizon行 | candidate forward | runtime资格 |
|---|---:|---:|---:|---|
| F64_ROUNDOFF_EXACT_RESULT_R0 | 2453 | 65（0..64） | 0 | false |
| PAIRWISE_ROUNDOFF_EXACT_RESULT_R0 | 2459 | 65（0..64） | 0 | false |

两份结果的source SHA均匹配对应checker，六条rule SHA与其代码常量一致。
pairwise另明确 implemented=false、HIA_calls=0、native_calls=0；交付中的
candidate imports、Gaussian构造及owner调用也是0。本审只核原件一致性，没有
重演数千条断言，亦未获取它们的私有运维执行回执。

checker以Fraction核原F64字面值的整数比、正系数/权重下界、正常数余量和有理
误差表达式，并向外舍入到2^-128网格。float.fromhex解码不是模型forward；65行
是误差界随horizon的表，不是65条预测轨迹。约数秒的算术执行不是模型测速。

## 2. fsum条件与pairwise γ12的边界

R1将同一批F64节点/权重视为精确实数，使用u=2^-53和显式σ=2u的fsum假设。
正和用相对误差；符号和用σ倍绝对项和及次正常余量。Python确实调用math.fsum，
但函数名、解释器版本和有限实测不自动证明该平台全输入条件；结果明确
platform_fsum_all_input_proof=false。

共同归一化推导把所有槽共享的每步除数纳入同一个因子，再按总质量消去。
K0=2，Kt=5t−1；没有对公共除数逐槽重复累计。接近零的符号量/协方差使用绝对
误差。2^-749状态、2^-774正中间量、2^-706累计evidence的余量，仅属于固定规则、
初态后合法生成轨迹、T≤64及所列算术前提，不是任意外来state的性质。

固定pairwise是另一个profile：相邻二叉归约，奇数末项复制，原次序固定。
1089项是1088次加法/11层；2178项是2177次加法/12层。每条加法满足binary64 RNE、
渐进下溢、有限中间值、无重结合时，σ=γ12=12u/(1−12u)给出
|S_hat−S|≤γ12Σ|x_i|，不要求舍入独立或无偏。

两个checker的源码差异只是σ、固定树计数/符号双向界检查及结果身份，没有实现
pairwise filter。设计稿的“尚未执行代入”是早先冻结时点；后来的EXACT_RESULT
关闭了这次有理代入，不同时关闭实现/编译/滤波执行。64步表中7.37e-14等是条件
上界，不是实测预测误差。连续先验→节点字面模型的投影误差仍需另层组合。

## 3. 有限时域与状态合同

step在cursor=64拒绝第65次观察；forecast_plus允许对该终态只读预测，不推进
cursor。此读出积分次数(p:65,h:64)与原有限阶投影合同相容。model_id绑定原规则
bytes、horizon和配置，不认证Python实际执行身份。validate检查同id、形状、
cursor、正有限质量和质量和；调用者仍能构造结构通过的外来State，故不证明
历史来自initial/step，也不认证owner、真实观察、物理deadline或lease。

固定有限节点无法对正密度连续先验的所有次数多项式精确：节点平方消去
多项式在节点积分为0，连续积分却严格正。这只限制固定节点的无限次数精确性，
不是对所有有限状态学习系统的不可能定理。跨T64须证明真实历史重放、高阶充分
状态迁移或明示误差的近似；不能清零cursor、重用先验并冒充原后验。

## 4. 既有HIA与“缺少除法”的准确时点

原HIA审阅限定于Hepta 4959d900...与1fe82d43...。本审以809f3523缓存进一步核对：
17个引用条目中13项逐blob一致，9个独立源已另存，详见EXISTING_BACKEND_CROSSCHECK。

- 通用Core仍为整数/bool/unit；u64 bits不会自动获得浮点加法语义。
- r50-scalar-rne-canonical-v1 已有真正的软件add/mul与显式SSE2叶子，但只导出
  add64/mul64且要求完整固定图相等，不能直接接扩展Gaussian图。
- r50-gemm2x128-f32lifted-rne-v1 有真实原生及借用buffer，但几何、顺序、有限F32
  精确提升域均不能改名当作一般F64 Gaussian节点和2178槽后验。
- 与4959逐字相同的HIAAgentService._compile未转发binary64_sse2。库级入口
  已有实现不等于原服务、code owner与OwnedSlotLeases已接入该新profile。

原稿“需要除法”准确指上述封闭profile无可直接加入的归一化div，以及当时
Gaussian完整图尚未编写。不能扩大成“HIA现在完全没有除法”：本轮四相
phase_step.hepta已提供并实际资格有限域divide_positive64，完整四相步也已通过
软件binary64单borrowed调用。其非负有限numerator≤正denominator域，可作为
后续正归一化的候选组件，无须先扩通用类型系统。

但该组件没有执行Gaussian固定树、2178槽状态、F64规则消费或owner链。四相接口
17个F32权重域不等于Gaussian一般F64规则；四相179例、旧GEMM或整数count的调用
不得移记为Gaussian资格。新的完整图/运行身份、状态合同、数值与成本门仍需独立。

## 未闭合项

1. 此交付之外的真实Gaussian filter资格终态及完整状态原件仍需取得。
2. 保留fsum则平台条件未闭合；改固定树则源码与实际执行资格尚未完成。
3. Gaussian自己的完整HIA图、归一化/树次序、frame/拒绝语义、服务/owner采用链
   未由本次算术交付闭合。
4. T64后真实历史迁移、实际任务采用与收益没有在这些材料中完成。

当前进展属于一个明确的连续未知参数预测组件及其分层数值合同，不能据此宣称
已实现基础语言模型、全模态控制器或RSI闭环。
