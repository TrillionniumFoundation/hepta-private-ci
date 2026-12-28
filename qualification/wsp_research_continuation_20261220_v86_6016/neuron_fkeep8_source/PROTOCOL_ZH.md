# V85：固定 R3/F64 的八槽单点方案与实际策略桥接

源码准备；A/B 均未派发，客户端日期 2026-12-20。旧文件名中的 20261221 保留其来源身份。本轮只使用已暴露的177世界，不读 Fresh6。

## 1. 两个依赖明确的科学任务

A 一次正式 private-cpu-process-60-v1 子进程：原件绑定 → 原99行固定对偶必要界 → 至多一次 LP → 唯一 F32 八槽端点 → 原比较/域/存储范数精确验证。A 没有 body、Actor、DP、训练、SVD、rank 或对偶搜索。

B 算法与数据集合在 A 结果前冻结，只有输入中唯一候选/实际回执依赖 A。收齐 A 原件后才冻结具体 B CLOUD/请求，再交 root 审；prepare_B_from_A 不授权派发。B 一次完整 R3 实际返回位型与177世界两臂评价，不重新求解、修复或挑点。A 原比较失败但储存/域/范数合法时，B 必须标 diagnostic_only。

没有纯 metadata 任务。各 job 内观测实际 NumPy/SciPy、模块/映像字节与 fenv，末端重核同一环境；不声称与以前云映像逐字相同。正式 child 的资源在源码导入前设置。运行时不符保留失败，不自动重试或换资源档。

## 2. 父、变量与原16范数

唯一父是原 R3 gzip，162023 B，SHA256 90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff。三份原执行源由 artifact_binding.PARENT_SOURCES 固定，整个 body/B49/Q147 原 F64 字保持。旧 pre_solver 的196个R3头字检查、49个B字等式及非Q相等是继承证据；不等于原 Actor/BLAS 返回已与保存线性矩阵一致。

V84 实际表明147个原Q全部不能逐字表示为F32。因此本轮是 F_keep，不是全Q统一RN32的 F_round。原 R3/P196 平方距离 D 为 15249260435687853145423550098062515737 / 1361129467683753853853498429727072845824。

新增零父侧车 F32[2,5]，flat7/8为正零；自由位置固定0,1,2,3,4,5,6,9。结果前声明八槽绝对盒 h=1，不调 tap 尺度；D+Σz²≤D+8<16。实际 stored 范数仍逐项验证。该盒是剩余球内子域，其不可行不能直接排除整个剩余球。零扩展只是研究合同，native owner 未批准新增槽注册或全局预算，不称生产门通过。

## 3. 原比较与新精确列

18,545条原约束已经包含294条Q盒：13,165条旧active+5,086条root+294。固定Q后LP为18,251行、八槽+tau共9列；不重复增加294条。原17,116条固定标量比较及16,404条B信赖域不等式保持核验。

V82 的177世界/10,740状态/53,700个Fraction tap完整绑定，五列在6,455旧组内均常值，所以状态成员可共用新列；不代表所有动作分数相同。expanded比较24,122=19,036旧成员+5,086root；包含盒才为24,416。

保存约束为 A_i q≥b_i，指定root strict行要求严格大于。目标w/对手u给d_a=1[w=a]−1[u=a]，八维 C_i 为 d1·(t0,t1,t2,t3,t4), d2·(t0,t1,t4)。C可能非dyadic，始终先用Fraction构成。

原b不变。旧矩阵[-A,strict]、ceil64(b+E_Q)及其前驱字都复核。E_Q是将来量化147个Q的储存reserve；固定R3不量化，不继续扣它，也不把它误称原Actor运行误差。

## 4. 原99行对偶必要界

原独立证明55,512 B/SHA256 9845fd9b942071799dd7066bd286703db48e787fb4112c84c395527d760d6e67，配原99个正权重。全部support origin/root身份、方向、strict、归一化核对。继承 lambdaᵀA=0、lambda>0、Σlambda=1；不新算adjoint/rank。

本轮计算 r=Σlambda_i b_i、g=Σlambda_i C_i，并核r等于原O层gap。有正strict mass则可行点需g·z>r；h=1给g·z≤Σ|g_j|。r≥盒上界时严格证明该盒不可行并跳过LP；无strict mass则用r>上界。g=0且r>0自动覆盖。r>0、g≠0另保留r²/Σg²的平方范数必要下界，有正strict时为严格界。该范数仅为原始八tap槽单位；通过必要界不推出整体可行。此推导不需要另继承rank98。

## 5. 唯一提案与实际储存检查

一次 HiGHS dual-simplex：min−tau；z∈[-1,1]^8，tau∈[0,1]；presolve=True，20s/1000iterations、threads1/random_seed0、两feasibility tolerance=1e−9。保留完整实际问题和全部OptimizeResult字段/warnings，无clip、warm-start搜索或第二点。

设 Ctilde=RN64(C)。逐行附加三项不同reserve：E32=2^−24Σ|C|；E_C=Σ|Ctilde−C|h；E64为比较中每个被修改动作a∈{1,2}的 2^−53(M_a+T_a)+2^−1075 之和，M_a=原49个Q绝对值和，T_a=对应tap绝对值和乘h。

LP行为 −Ctilde_i z+strict_i tau≤−ceil64(b_i−A_iq_R3+E32_i+E_C_i+E64_i)。ceil64用精确包含/前驱关系检查。E64仅界住保存理想tanh/bias头+精确残差后一次RN64，不包含原Actor全部浮点执行，也不覆盖未修改Q3/终端的实际误差；B单独记录实际差异。

唯一有限9维返回向量保留原字，八次整数RN32并独立nearest-even验证，flat7/8为正零。实际F32点逐行检查原b/strict，另列E64与正tau条件，并核h=1、原Q域和D+实际Σz²≤16。原比较、参考数值余量、实际策略质量分开报告。无有限点、时限/错误或负LP状态都不冒称完整F32不可行。

## 6. B 实际桥接与评价

packet_readback逐件/逐帧核A的28parts、INDEX、RESULT与实际source/PID绑定。B只接实际SOLE_SIDECAR、72个seed行页、A原结果/回执，以及已固定177世界。没有caller摘要自证或新增点。

B构造原R3一次，对76,984状态调用原predict一次，并做一次参考残差变换。每状态保留全部50个父返回F64字（q6/belief/logit/mass33/bank9）和新q6。Q0/Q3/Call/Put原字不变，其他返回对象同一；零残差保留原q字包括负零，非零只做精确残差+整数RN64。Python参考不是HIA/native owner。

返回数据原字总30,793,600 B+3,695,232 B，按固定64状态块八byteplanes+gzip无损编码，头含原size/SHA。不丢字段或按结果筛选；压缩率不足触发既定证据cap时保留真实失败，不扩量或重跑。

全部24,122 expanded行保留 actual parent variable part−saved Aq_R3 精确差、新实际分数差与原first-legal动作顺序判定；实际顺序通过不冒称原分析margin等价。

independent/learned两个固定law×parent_R3/sole_sidecar两臂×177世界，共708次DP/307,936状态更新。用同一 frozen_value_core，保存行概率精确归一，费用扣一次；完整值、root/state增益、正负零和最差状态均保留。已暴露集合不称OOS；不推断Fresh6、CVaR、实盘收益或生产NDU全局批准。

## 7. 固定工作量与资源

| 项目 | 边界 |
|---|---|
| A原输入 | 607选中原件/34,736,862原字；压缩5,747,805 B、两件 |
| A解码 | 38,483原Fraction，53,700已存tap；0重算tap |
| A对偶 | 99个固定权重，792个C乘积和99个b乘积 |
| A固定Q | 2,682,897系数word扫描，915,173精确Q乘积 |
| A新行 | 18,251×8坐标构造/转换/储存验证；0rank/solver搜索 |
| A提案 | 至多1LP/1点/8RN32/1sidecar，0模型/DP |
| B | 1实例、76,984原predict+同数侧车，每侧车Counts≤128；354law/708DP/307,936更新 |
| 正式每job | CPU45/46s，wall60s，AS1GiB，FSIZE4MiB，NOFILE64，nice15、affinity1 |
| 自设合作门 | process CPU40s，实际child wall55s，alarm约child58s；收尾CPU44s |
| 实际runtime | ≤8192文件、单件256MiB、合计768MiB，科学前后同字 |
| 输入 | ≤16件，单件4MiB、合计8MiB，transport≤9MiB |

wall取/proc实际start_ticks与CLOCK_BOOTTIME，含bootstrap且保留SC_CLK_TCK（向下量化带来至多一tick保守差）；同时留CLOUD入口monotonic计时。官方60s仍可硬终止，不承诺收尾完成。resource/source gate、sink创建或BOOT首写前失败可能只有官方日志/回执；后续尽力保留完整/部分帧，无重试。

28parts+INDEX+RESULT=30工件，加2官方=32。单part3,932,160 B；logical≤24MiB；≤4608帧×(64B header+120B name)，流≤26,013,696 B；INDEX≤2MiB、RESULT≤128KiB、两official各预留64KiB，总≤28,372,992 B<自设32MiB。collect显式max-bytes33,554,432。正式legacy的max_artifact_bytes=32MiB是单件，非aggregate；Router.collect max_bytes限制申报工件总量，含official、不含独立校验的两logs。私有FSIZE4MiB始终保留。

## 8. 派发及发布

root先读完整源码/请求，再核实际正式plan的账号、资源、manifest、source，批准唯一execute。B依赖实际A及再次字节绑定，不因提案已写就自动派发。unknown仅观察原identity；正常terminal后collect/release，全失败/混合结果保存。

root sole Git发布；公开源码/方法/汇总可列白名单，private输入、world/state/参数原字和完整返回矩阵不上公开仓库。Library已不足，不重复上传父归档；独立/tmp保留待root统一持久化。
