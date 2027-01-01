# 七臂固定联合门过滤：未执行研究提案

## 预先固定的控制器

原七臂为direct_q147、direct_belief49、direct_joint196、pgd20/100/500/2000。每臂每状态只实施一条规则：如果原保存joint gate允许旧动作，则保留；否则使用原E6父动作。不选择其他安全动作，不重新argmax，不把父回退替换成STOP，不改变阈值或选择赢家。所有177个已曝光世界、所有状态和七个方向都保留。

这将产生7个显式状态动作过滤控制器，可能使用完整有限图动作表。它没有修改147/49/196权重，不等于神经权重已经修复。在线若无法直接索引该有限状态，需要状态识别与门查表；若父动作没有缓存，回退可能需要额外父头调用。新增控制容量和成本不能隐去。

## 保证范围

记父策略为pi0，A(s,a)为同一规范own law的父期望支付优势，b(s,f,a)为累计费用f下的固定eta hinge优势，B(s,a)为保存的整个允许前缀费用区间上的最大值。原joint gate规定A>=0且B<=0，父动作始终在门内。故过滤后全部状态都满足这两条。

对过滤策略的真实路径逐步望远镜，期望支付差等于E[sum A]>=0；固定eta的hinge差等于E[sum b]，不大于E[sum B]<=0。eta固定为84307385024375687/72057594037927936，tau=1/20，它是原177世界均匀父混合分布的最优阈值。因此候选混合CVaR95 <= eta+20 H(candidate) <= eta+20 H(parent) = 父混合CVaR95。

逐世界mean非降成立。共同eta未必是某个世界父分布的局部最优阈值，因此不保证逐世界CVaR非降；本事件必须实际报告每世界CVaR变化。过滤后也未必优于未过滤旧臂，严格改善必须来自新求值。所有保证均条件于stored own dynamics/decoder，不覆盖independent law、模型误差或实际市场。

## 新策略求值

评价父E6、7个未过滤旧臂、7个过滤臂，共15个固定策略。逐根展开正概率轨迹，显式保留(s,f)，f是保存边费用的Fraction精确和；相同s而不同f不能合并成一个owner浮点charges字。

STOP损失为f。SUBMIT_1以own posterior p取损失f-1，否则f+1；SUBMIT_0交换p和1-p。完整二元兑现支付分支均保留，不以条件期望终端支付代替尾部分布。每世界root PMF、mean、CVaR95、共同eta hinge精确计算。父root PMF必须逐原子等于已保存e6_learned_pmf。

原joint_task是deadline6、READ预算3、最多一个pending；completion至多failure/observation0/observation1三分支。确定策略每条路径至多6条continuation边、3次非平凡分支，因此完整前缀树至多121节点、27终点、54个损失原子。实际代码须显式检查这些界，失败时保留，不裁分支、近似质量或扩帽。

另外核mean(candidate)-V_parent(root)精确等于沿新路径加权A；hinge(candidate)-hinge(parent)不大于加权B。过滤臂应通过mean>=parent及hinge<=parent两条精确门；未过滤臂只报告，不借门失败删除。新计算属于固定策略分布/概率传播工作，不得写成0DP。

跨世界不用巨分母精确求和。复用原固定Q128质量与损失定向包络，报告15策略在同一177均匀混合下的mean/CVaR严格区间。若区间重叠就报告未分辨，不按结果提高精度。逐根mean非降且至少一根严格正，足以另证均匀mean严格正；共同eta证明与数值区间分别记录。

## 阶段隔离

先运行新固定合成资格，实际输入whitelist为空。随后构造阶段仅打开旧动作、已完成风险/支撑审计的FLAGS.u8及身份metadata。FLAGS第3位就是已验证的所选旧动作joint gate；第7位必须与旧/父动作是否相同一致。不得在此阶段打开own law或PMF。

全部177×7过滤动作写出、fsync并生成GLOBAL_FILTER_SEAL后，逐SHA复核并禁止改写。此后才开放原risk/own正文与原父PMF。评价阶段再次核过滤规则和所有状态joint gate，再算完整支付分布。任何实际结果都不得用来改候选。

## 费用与调用

保存每根期望决策次数、各动作次数、原图任务费用、过滤策略路径上回退次数。决策次数是概率加权路径访问数，回退次数是潜在额外父动作查询需求，不是已实际运行这些神经前向。费用既按末端累计f，也按边质量乘费用核验。

运行时价格未注册。令D_f/D_o/D_p分别是过滤/旧臂/父的期望决策数，F_f是过滤路径上的潜在额外父查询数。相对父，明确假设旧臂价c_old、父价c_parent、每次门价c_gate时，净变化为DeltaMean-c_old D_f-c_parent F_f+c_parent D_p-c_gate D_f。相对旧臂则为DeltaMean-c_old(D_f-D_o)-c_parent F_f-c_gate D_f。只有两模型每调用同价c_A时，简写DeltaCalls=D_f+F_f-D_p才给出DeltaMean-c_A DeltaCalls-c_G D_f；这个DeltaCalls已经包括潜在父回退调用。若父结果缓存，或执行完整动作查表，成本模型需另列。零收益且增加检查的世界不能被平均正收益掩盖；所有输出保持production_NDU=false。

成功终末stdout之前，所有输出文件及output/ROOT两个目录均调用fsync；该目录读取许可只在终末同步阶段开放。只声称观察到操作系统同步调用成功，不保证远端存储硬件或临时卷永久保存。

## 范围、上限与排重

只使用原177开发世界，不碰64/1024确认。0新Actor/头/argmax/梯度/优化/world/independent law。15×177=2655次根策略展开，最多321255个前缀节点和143370个损失原子贡献；另计输入解析、过滤验证和Q128汇总。即使两个臂动作相同，首版也分别求值并保留完整身份，不事后跳过。

拟议1CPU nice15、CPU45/46秒、AS512MiB；工作42CPU/53wall停止，alarm60秒、外GNU KILL65秒、H75秒/640MiB；总输出64MiB含锁，单件4MiB、终末预留2MiB。ROG已有原件数据超过已记录Colab私有单任务8MiB/16文件限制；不使用历史UNKNOWN runtime。仍须完整source/参照/输入manifest与协议审阅后才能执行。

与已核当前链不重复：旧风险支撑审计只读旧动作，未构造新策略或求PMF；fixed-C retention锁定C采集/停止，仅提交或STOP；risk-safe ray限制同一参数alpha射线的真实头赢家，而本提案是逐状态显式回父过滤。不存在由这些工作直接得到本次15策略新PMF的证据。排重范围仅限取得并逐源核过的研究链，不声称穷尽未知实验。

当前状态：仅数学、接口和source准备；0新合成资格、过滤动作构造、真实路径展开或收益结果。
