# Hepta Weight-Space Programming：实际检查点、权重编辑与全局价值研究

## V96：完整四臂、共同决策缺陷和 HIA 原生事务的实际结果

### 已完成的主要结果

同一父模型下固定 parent、Q147、B49、Q147+B49 四臂，完成原177开发世界、76,984状态、两law的全部原Actor与完整收益分布。B49单臂在两law下均为23世界收益提高、154不变、0下降，逐世界CVaR也无恶化。联合编辑有更高合并收益和更低混合风险，但引入5/4个收益退化世界；两种结果必须同时保留。

独立HIA V13r3实际接通了原生整数预检、参数页写入、新鲜质量评价、失败自动inverse和租约释放。合格RN32通过质量门，naive RN32真实失败并自动恢复；两份完整父checkpoint逐字恢复。它解决实际事务接合缺口，宿主owner/Actor/PMF仍为Python。

新Colab64世界G已完成并正常收集/释放，E/V尚待冻结源码恢复与实际评测。最新main另有512世界证据，说明一个不同固定B49精确点的开发收益不能无条件外推到新世界风险。本轮未将这些不同模型或世界合并为同一实验。

### 1. 实验与原件

原事件：stage 1a29f3c03e1-d253-c594，science 1a29f3c81d3-d253-c59d，均权威exit0。完整307,936次Actor、额外represent/hidden各76,984次、1,416份新根PMF；保存Adam完整分布用于对照，未重训。父动作、Q单臂全Q6及动作、父/Q原PMF均逐字复现；48隐藏字与正交输出通道全部相同。

完整科学RESULT为30,932 B，SHA256 8c7efe13b5d081cb3955bde67dd30424a6277161f01cc34c3f3e1493579ce285；最终through-fsync CPU19.957225023秒、wall20.216486312秒。该时间不包含历史教师、QP、梯度、研究、运输与格式化成本，不冒充研究总时长或GPU时间。

197原文件已在ROG完整核验并封存，ZIP6,884,966 B，SHA25685664b84c8f3bf915b8cd9125e8621b9ad9835bebd57848611ee7ec6d586dd85。选定workspace此时offline，完整ZIP没有下载至该工作区；公开原RESULT、源码及原件索引。原始世界、稠密分数、完整参数正文保留私有。

独立保存结果审计重新核全部307,936动作、76,984行交互及1,770份保存端点/世界PMF。CPU0.654652824秒、wall0.669577502秒；0新Actor/hidden/graph/PMF传播。首次审计因读前后atime比较退出，原失败与唯一谓词修正完整保留，不能记成科学重跑。详见[审计修正](../wsp_research_continuation_20261220_v96_6016/full_policy_four_arm/AUDIT_CORRECTION_ZH.md)。

### 2. 编辑与冻结Adam的完整质量比较

以下是均匀177世界、先混合完整收益分布后计算的CVaR95。收益已包含原任务fee，c只表示另行声明的附加调用成本，不能重复扣同一费用。

| law | 固定端点 | 平均收益 | pooled loss CVaR95 | 期望调用 |
|---|---|---:|---:|---:|
| learned | parent | 0.204138300136 | 1.217711218550 | 4.435873961072 |
| learned | Q147 | 0.210308836253 | 1.214773091521 | 4.386549431811 |
| learned | B49 | 0.215054499926 | 1.215773249782 | 4.320743072515 |
| learned | Q147+B49 | 0.217301992827 | 1.212237878270 | 4.262490550997 |
| learned | Adam | 0.211770382631 | 1.218183938307 | 4.466825034721 |
| independent | parent | 0.212457411494 | 1.217000434377 | 4.435783277695 |
| independent | Q147 | 0.218585689913 | 1.214117528473 | 4.386482976873 |
| independent | B49 | 0.225920703034 | 1.215068297434 | 4.320650774069 |
| independent | Q147+B49 | 0.227975571565 | 1.211484141134 | 4.262484150944 |
| independent | Adam | 0.219927236852 | 1.217587579135 | 4.466786760485 |

U=mean−κCVaR−cCalls，κ,c≥0。联合相对Adam：
- learned：ΔU=0.005531610196+0.005946060037κ+0.204334483724c；
- independent：ΔU=0.008048334714+0.006103438001κ+0.204302609541c。

三个系数都有独立精确有理包围的严格正下界，所以在这两个有限合并分布上，对全部非负κ/c均胜出。B单臂也同样胜出。这里没有选择有利系数，亦没有证明总体、逐世界或生产优势。直接法与Adam所用历史信息、优化预算不同，不能称严格等成本胜过传统训练。

逐世界负例完整保留：
| law | 编辑 | 对parent收益下降/提高/相同 | 对parent CVaR恶化世界 | 对Adam收益下降世界 |
|---|---|---:|---:|---:|
| learned | Q147 | 0/11/166 | 2 | 9 |
| learned | B49 | 0/23/154 | 0 | 11 |
| learned | Q147+B49 | 5/28/144 | 3 | 13 |
| independent | Q147 | 0/11/166 | 2 | 9 |
| independent | B49 | 0/23/154 | 0 | 11 |
| independent | Q147+B49 | 4/29/144 | 3 | 12 |

联合相对父最差世界为development_165，learned/independent分别−0.186769522912/−0.226254456417；最大逐世界CVaR增加0.06。对Adam最差联合世界为development_067，约−0.479289488606/−0.478564553200。所有精确包围与全部比较保存在[独立审计](../wsp_research_continuation_20261220_v96_6016/full_policy_four_arm/SAVED_FULL_FOUR_ARM_ROOT_AUDIT.json)。

### 3. 缺陷已定位到共同决策面

两编辑的参数支持互不相交，联合平方改动0.32670439432仍在原两个球内；实际所有隐藏和正交通道逐字一致。但完整状态轴的父动作变化数为Q389、B3982、联合4198，其中213为只在合并后新出现的改变，182为单臂改变被合并抵消。仅检查被编辑通道或参数预算无法发现这种行为缺陷。

全局均值交互J11−J10−J01+J00为learned−0.003923043215、independent−0.004073409888。联合收益虽然最好，两个编辑的收益不可简单相加。两单臂均改变而联合返回父动作的模式，在原共同mask/tie规则下有不可能性证明，全部76,984行实际核验零违例。

对全部五个联合负世界执行保存图的精确因果诊断，不按方向截取：
| 世界 | learned Δmean | independent Δmean | 原因 |
|---|---:|---:|---|
| development_018 | −0.003584267368 | +0.009198455064 | 一个新联合动作；环境law改变价值符号 |
| development_033 | −0.064727014060 | −0.066626889611 | 根部共同决策边界 |
| development_086 | −0.106258538599 | −0.104240836185 | 一个可达新联合动作 |
| development_165 | −0.186769522912 | −0.226254456417 | 根部共同决策边界 |
| development_172 | −0.060000000000 | −0.060000000000 | 根部继续费−0.03，加新可达状态继续费−0.03 |

这些世界里，两单臂根价值各自等于父。前四个的交互完全由同状态动作竞争解释；172另有B占用迁移项。172根部B的terminal4分数约0.07906489725，父continuation1约0.07906482754，单独B仍会终止；Q将continuation1抬到约0.07934871809，合并就变为继续。下游B单臂从未访问的坏状态因而进入路径。这是具体权重、电路输出、动作与价值之间的因果链。

诊断使用40次backward policy-DP、40次occupancy、30次首次分歧传播，CPU0.220086688秒、wall0.226566266秒，0新Actor/参数/PMF传播。完整RESULT100,731 B，SHA758658b993c17cd35b51ebc87ba116a3b2545446f140fa4a3ed3123b973ec593。它是曝光开发集上的诊断，不是新验证集。

共同决策约束、动作0特殊面、固定标签凸规划、占用恒等式和全局NDU阈值表示已写成[完整推导](../wsp_research_continuation_20261220_v96_6016/JOINT_DECISION_AND_NDU_MATH_ZH.md)。后继固定B仅缩放Q差分的解析修复正在另立提案，尚无新候选质量结果。

### 4. HIA生命周期实际通过

V13r3先正常编译/admission，再在首个参数页写入前运行HIA原生精确整数预检，执行原生参数修改、fresh Actor/PMF质量和inverse。原live 1a29f3d88a9-d253-c5b6权威exit0。

| 端点 | 原生预检 | 两law mean/CVaR/calls质量 | inverse原因 | 完整父恢复 |
|---|---|---|---|---|
| guard RN32 | 通过，等于独立宿主整数 | 全部通过 | 合格隔离试验结束清理 | 172222B原SHA相同 |
| naive RN32 | 通过，等于独立宿主整数 | mean和CVaR真实失败 | QUALITY_FAILED_AUTOMATIC_INVERSE | 172222B原SHA相同 |

合格清理不算失败回滚。真实失败端点自动inverse、两lease释放均有原始记录。共4 admission VM、4 admission native，另2实际预检native及4参数native；实际事务native共6，wall335539051ns、CPU320425997ns。fresh Actor307,936、PMF1,416是本事务另外实际运行的成本，不能与四臂事件混为同一批。

原父SHA da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d。完整RESULT81647B/396fbed9…49f16，wall31.098382238秒，父CPU3.772283742秒、子user25.276131/system0.370347秒。622原件24,184,639B封存在11,069,355B私包，完整固定区间与整包校验已完成；原件仍在ROG。

此次修复使用现有允许目录的固定path来源，保留65,536字符内联schema上限，未扩大权限、替换生产指针或放松原中心。V13和r2失败、已发费用、六host接口资格与最终helper原字都保留于[native_hia_v13r3](../wsp_research_continuation_20261220_v96_6016/native_hia_v13r3/index.json)。

整数预检及参数字操作为HIA/native；完整浮点推理、质量owner、全局优化规划仍在宿主。当前没有证明全套HIA原生WSP或Agent全局最优编辑已经完成。

### 5. 最新main：新512世界同时给出收益与风险反例

固定main f3f73e2a24371ddea2d72e50733649bb4c50d298新增Fresh512五臂研究；本轮完整读取README、18项主表、独审和动作/Brier相容性推导。它使用另一份exact_active F64头，正文SHA471acc6f…f9f33，不等于本轮RN32 B49，不能互换结果。

该研究报告1,185,515次完整Actor、5,120根PMF；all/learned exact-parent均值差+0.009016003418，pooled CVaR差+0.008410956892；independent分别+0.010415864184/+0.007942947724。all/IID/OOD×两law的六组风险均回退。相对两固定梯度端点，12个主均值描述区间全部包含零，IID下mean更低且pooled风险更高。

IID learned平均逐世界CVaR差−0.000266619274，却有pooled CVaR差+0.001500037376，明确显示两种统计不能混用。开发域动作/预算通过不等于新域风险通过。本文引用的是该固定提交的保存研究，未宣称root重算其全部512图、Actor或统计；原生产者目录日期保留作来源，不替代用户当前日期。

[完整五臂报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3f73e2a24371ddea2d72e50733649bb4c50d298/research/wsp_b49_fresh512_confirmation_20261222_0b80/README.zh.md)

### 6. 继续执行中的实际blocker

新64世界G在正常tomas自有Colab运行时生成完成并COLLECTED/released：64世界、55,398 law-states、60,088 edges，唯一131072B熵，0Actor/DP/训练；最终CPU21.505629397秒、child wall26.755932347秒。原3端点E/V保持冻结，不能把G成功记成模型确认通过。另B/Q+B补充假设在G启动后、读取其世界前单独固定，仍未执行，不借用原28事件统计保证。最新512与该64的public-signature交集尚待独立核对，不重抽补样。

GPT E3/Adam新32实体的原H2模型执行成功，但原runtime在完整收集前消失，只有12/32原件可得；不能从清单补造质量。后继H3保持原三端点/32实体/六格式/224forward预算，增加正常collect单一完整归档；这是证据完整性复现，不能再叫未见新实体确认。源码与八项有限封装资格仍按来源审阅推进，不扩权限或手工核销旧任务。

Pocket4沿用本分支V95最近完整只读观察：114完成、2失败、0训练运行；adapter未变，训练/前瞻窗口及memory PSI阻塞，采集0报价/连接失败。这不是当前持续训练中的新快照。没有修改生产权重、发单或宣称真实交易收益。

选定共享exec workspace现在offline；ROG原件、HeptaRuntime与GitHub连接器仍可用，本轮继续通过正常接口研究并发布。Library旧版本82保留，正常Library上传助手依赖该workspace，不能伪称已替换成功。已完成内容先推Git，不以环境等待代替科学进度。

这些证据支持继续“结构定位→解析约束→真实参数→独立质量→自动恢复”的迭代。仍未闭合的是跨域收益/风险、共同Q/B修复、新64三臂结果、GPT新32完整复现、完整HIA浮点与规划、Pocket4有效数据及真实前瞻。研究总时长须以实际记录为准，不把单个长任务或控制等待充作20小时推导。


## V95：修复实际 F32 存储缺陷，并给出停止继续优化的数学界

本轮新增一个可复现的权重级故障及修复：原来已成功的 Belief49 F64 修改，直接存成 F32 后出现 11 个实际教师动作错误；沿原解析方向加入舍入余量后，全部 1,236 个支持动作恢复正确。无需重训，也没有重新求方向。HIA 的 B49 原生范数内核另完成 26 VM＋26 native 验证。最新 main 的精确最小改动结果和两臂梯度对照已接合，进一步给当前 RN32 点提供了明确的目标差距上界。

### 权重级定位：存储字跨过了实际动作边界

同一原父、同一 49 字支持、147 字保护集及原修改球下，实际结果为：

| 固定端点 | 精确约束失败 / 1,977 | 教师动作错误 / 1,236 | 相对原父动作变化 |
|---|---:|---:|---:|
| 原父 | 本轮不重新优化 | 24 | 0 |
| V94 F64 修复，原结果 | 0 | 0 | 24 |
| 本轮直接 RN32 | 11 | 11 | 29 |
| 本轮解析 RN32 | 0 | 0 | 24 |

直接量化修正了原父 21 个错误、保留 3 个，并在原父原本正确的位置引入 8 个错误。保存原件的独立审计确认：11 条失败数学行对应的支持状态，正好是 11 个实际错误状态。解析修复的 1,236 字节动作表与 V94 成功表逐字一致；两候选的全部 Q0–Q3 输出、147 个保护参数都保持原字。[完整实际结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v95_6016/b49_storage32/RESULT_REPORT_ZH.md)

方法针对存储后的参数推导，而不只检查实数解。用 `u=2^-24`、`λ=2^-150` 保留 RN32 正常数与次正规数误差；对原射线 β+t·v 的全部约束形成下界、上界及障碍条件，选唯一最小可行 `2^-48` 网格点。实际 t 为 `41376253/281474976710656`。98 个量化字分别由整数／有理数执行 RN32 并核相邻字中点，避免 F64 中转造成双重舍入。

最终平方范数约 0.1720091498，小于原上限约 0.3956508997；存储后的最小精确内向余量约 `1.3056421e-7`。A 的 CPU/wall 为 11.412001/11.488415 秒；B 在原数值环境重现父 Q6，再执行两候选，共 3,708 次 cached head，CPU/wall 为 0.148142/0.242525 秒。14 件原输出共 631,259 字节已完整回收。这是 49 个 F32 可表示值扩大到 F64、配合原 F64 推理的结果；完整 F32 算术仍是另一项验证。

### 主分支接合：最小改动已接近最优，训练预算应转向尚未验证的目标

main 已更新到 `165ac3ef22db5f4d60fed6b3eede3c0c153dc70e`。相对上一轮的 28 个提交、191 个变化路径中，本轮完整读取并核 Git blob 的重点材料为 11 件、89,552 字节。新增精确活动面方法产生另一个成功 F64 点，主分支还用保存非负乘子给出原连续投影问题的下界；该 F64 点的目标差距小于 `9.780894e-14`。[最新接合与来源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v95_6016/latest_main_165/INTEGRATION_FINDINGS_ZH.md)

本轮确认原父、H48 与原 1,977 行系统身份完全一致后，将同一下界用于当前 RN32 点。对原目标 `P=½‖β−β0‖²`，得到

\[
0\le P(\widehat\beta)-P(\beta_{\rm opt})<1.145055\times10^{-6},
\qquad
\|\widehat\beta-\beta_{\rm opt}\|\le0.001513310570.
\]

RN32 约束族是原连续可行集的子集，所以同一目标差距上界也适用于该域内最优 RN32 点。这给 Agent 一个停止继续细化相同最小改动子问题的依据；它不替代新世界、校准、全局 NDU 或生产收益。[精确数、证明与实际保存结果分析](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v95_6016/b49_storage32/STORAGE32_OPTIMALITY_ZH.md)

主分支两条各 8,192 步的解析对偶梯度均完整结束，仍各有 11 个原行失败和 11 个教师动作不符；没有新 PMF，因此不能由此断言收益变差。直接活动面路径使用此前 QP 找到的活动集合，梯度路径未读取它，历史信息取得成本需保留；这些事件也不是等 CPU 的比较。该一阶末层投影对照与已有全网／局部 Adam 对照分别报告，不把其中之一泛化为训练方法普遍失败。

### 全局 NDU 的下一步：Q 与 Belief 的联合消融具有原预算可行性

本轮逐字确认完整 E6 的 196 字读出头就是 B49 的原父。Q147 与 B49 支持不重叠，故相对同一原父的联合平方范数严格等于两者之和：`0.1546952444901931+0.1720091498297909≈0.326704394319984`，同时通过原 Q、原 B 两个精确半径上界，使用较小平方预算的约 82.5739%。没有构造或运行联合候选。

预算可加不推出动作和收益可加。B 教师原先以父 Q0–Q3 为比较对象，Q 修改会改变其实际终止／继续边界。后续固定原父、仅 Q、仅 B、Q+B 四臂，完整报告两 law 的均值、混合 CVaR、调用以及 `U11−U10−U01+U00` 交互项。各 NDU 差值对风险系数和调用价格为仿射式，可直接给出胜出区域，而不选一个有利系数宣布全面优胜。[完整原父与组合推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v95_6016/Q147_B49_COMPOSITION_ZH.md)

### HIA 实际进展：原生 B49 算术通过，事务接合定位了接口缺陷

B49 专用精确整数内核已经经过正常 HIA 编译和原生执行。13 个固定案例各运行两次，26 VM 与26 native的完整640字节输出摘要均与固定预期一致；覆盖49字scatter、正负零、次正规数、非有限值、保护字143/192/194、错误magic、短输入、最大相反数及预算边界。原生工作区8,192字节，范数累加使用66个64位limb。实际wall为5.488310秒；父CPU为2.562340秒，子进程user/system为2.249992/0.074399秒。这是算术与接口资格，没有运行模型或改变生产参数。[原始实际结果复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v95_6016/HIA_B49_NATIVE_ACTUAL_ROOT_REVIEW.json)

Q147 的V13接合将原生整数预检放到首个参数页写入前，并把预检、参数写入、质量评价及逆操作纳入同一owner的有限预算。12/12 host回归已实际通过，但其中的fixture不能计成native运行。后继首次实际live在正常代码admission阶段退出2：合成的全零样本误用了要求原始E6中心的 `pack_original_center_image`。该次完成2 VM＋2 native admission后即拒绝，预检／参数intents为空，Actor/PMF为0，wall为2.261480秒。完整124,728字节trace及原失败保留，修订只把这条合成构造调用改为既有 `pack_fixture_image`，生产中心校验保留。该修订单接口资格已单独执行一次并通过；不能据此记成新live成功。

后继V13r2已按该修订实际运行，第二次在 `Session.freeze` 退出2：141,225字节workload以 `utf8` 内联提交，超过正式schema的65,536字符上限。完整285,728字节错误结果私下保留，公开投影剔除嵌入源码。该次同样只完成2 VM＋2 native代码admission，权重预检与参数intents为空，fresh Actor/PMF为0；wall为2.693135秒，父CPU为1.330730秒，子进程user/system为0.392489/0.064790秒。既有正式 `path` 来源支持固定文件与摘要；下一修订须按现有允许根目录和原限额核完整调用链，不能把单接口资格写成生命周期通过。[第二次实际失败](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v95_6016/HIA_V13_R2_LIVE_FAILURE_PUBLIC.json)

这里的原生边界必须明确：精确整数核和参数页使用HIA/native，来源与中心绑定、持久成本owner、完整Actor和PMF仍由Python执行。当前结果没有证明整套规划、NDU优化与故障恢复已经全部HIA化。

### 独立新世界：统计协议已冻结，修复真实运行映像检查后进入生成

新64世界采用固定的E6、解析RN32、Adam三臂；两域各32个独立世界，排除已知5,520个曝光签名，保留两law的完整路径分布。根节点已核31件冻结来源、20件原物理接口来源和5件实际输入，完整读取新的PMF、性能差分、首次动作分歧及统计代码。状态数和PMF原子不充当独立样本。总错误率0.05分给12个W1事件、8个配对均值事件和8个调用事件；在n=32时，CVaR95的分布无关总体界预先已知没有信息，因此有限样本通过也不能写成总体风险闭合。[完整来源复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v95_6016/NEURON_V100_FULL_SOURCE_ROOT_REVIEW.json)

此前云端入口拒绝源自实际文件映像身份检查。V99完整记录590条文件映射，发现路径stat与maps设备号不同。后继V101通过正常内核文件描述符检查取得16个完整逐字一致且元数据稳定的配对；15个map_files成功对象的inode吻合，但真实FD设备仍与maps不同。另一个零补齐地址请求返回ENOENT，原失败未重试或删去。该独立诊断正常收集并释放，18件原件1,512,533字节全部核对，最终CPU/wall为1.150077/1.607750秒。它尚未覆盖全部运行库，不能直接豁免旧门；下一版显式合同须覆盖所有实际文件映射，并保留真实FD、完整内容、前后范围集合及元数据检查。[实际映像诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v95_6016/neuron_v101/RESULT_REPORT_ZH.md)

### Pocket4 本次直接读取：检查点未变，训练与输入问题分别存在

本次完整读取control、evaluation、input三个状态文件并取得adapter完整SHA。训练为114完成、2失败、0运行；adapter仍为9,988字节、`94a8a227…80ee0`。可用内存13,218,459,648字节高于8GiB门槛，但状态同时报告主机full-memory PSI压力和训练／前瞻窗口无法容纳。采集进程虽运行，当前片段215次均为连接失败、0报价，数据仍不可用。三个文件分开读取，不称跨文件原子快照，也不将设备生产时钟用作用户日期或研究时长。[本次完整安全投影与分析](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v95_6016/pocket4_readonly_v95/READONLY_FINDINGS_ZH.md)

这一实际状态支持继续以冻结检查点在独立资源研究。它不能支持“Pocket4正持续训练且收益未增”的描述；历史完成job之间会重置optimizer，当前没有运行中的训练worker。权重修复、合格行情恢复、前瞻窗口和真实收益验证分别记账，避免把输入或调度问题归因于神经元数学。

### GPT编辑新32实体：原云执行成功，恢复既有输出

原Colab H2任务经正式retained status确认已成功退出、进程组停止、提交次数仍为1，清单包含30科学工件、2日志，科学工件4,498,414字节。随后首次正式collect退出2，返回 `COLAB_ADAPTER_OPERATION_FAILED`，尚未确认完整收集或释放。质量与实际forward计数未读，不能从云端exit0判定E3优于Adam，也不能把收集故障视为科学失败。[新终态、原清单与收集失败](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v95_6016/new32_H2/CLOUD_TERMINAL_COLLECTION_UPDATE_ZH.md)

已固定的三臂、32实体和六种格式保持；正在恢复原任务输出，不重新执行模型。云端171.674秒是进程收据区间，execute、inspect与collect的管理时间另列，不冒充GPU活跃时间。后处理独审源码在原任务启动后、任何H2质量读取前冻结；恢复原件后才实际执行，原超时、未知阶段及失败费用保持。

### 本增量的结论与继续执行的边界

| 目标 | 已取得的可核验证据 | 仍需完成 |
| --- | --- | --- |
| 直接修复B49权重缺陷 | 原F64成功点直接量化产生11个动作错误；解析RN32点恢复全部1,236动作，147保护字及Q0–Q3逐字保持 | 新世界、独立law、完整encoder与校准；当前支持结果不等于生产收益 |
| 节省重复优化成本 | RN32在原充分约束投影域的目标差距小于1.145055e−6；已有F64点小于9.780894e−14 | 全局NDU与Q/B联合策略评价，不能继续把同一投影精度当主要能力缺口 |
| 与传统训练比较 | 已有Adam三臂与系数区域；最新两条各8,192步对偶梯度结果完整接合 | 区分全网BP、局部Adam、末层对偶投影的任务、先验信息和费用口径 |
| HIA原生权重编辑 | B49精确整数核26 VM＋26 native；Q147 host12项、两次真实接合失败及修订单接口资格保全 | 完整原生预检—写入—fresh质量—inverse实际链；需修复正式来源输入尺寸接合，host owner/Actor/PMF仍为Python |
| 独立新64世界 | 三端点、已知5,520历史排除、完整两law与世界级统计源冻结 | 新全映像FD合同实际通过后生成；n32总体CVaR界无信息，不能因此宣称总体闭合 |
| GPT编辑新32实体 | 原唯一云执行已确认成功结束，submit1，30科学工件与2日志清单 | 原正常collect返回操作失败，尚未确认完整收集／释放；继续恢复原结果，不重跑模型 |
| Pocket4当前检查点 | 完整adapter身份未变；114完成、2失败、0运行 | 训练／前瞻窗口、主机压力、有效报价恢复及真实前瞻比较 |

本增量没有设置每小时续研任务，没有以一个长时作业代替推导与研究，也没有将设备时间或等待网络的时间记为持续研究时长。已经确认失败的接口会保留来源和费用并作明确修订；未知外部状态优先恢复原任务证据，避免重复消耗同一实验预算。

新四臂Q/B联合动作交互检查在单独的后继目录准备，尚未在此V95结果中计成执行。新HIA修订的实际生命周期、Colab输出恢复以及新映像合同推进时形成后继事件；本目录不预写它们的成功结果。

## V94 历史结果与当时判断（当前状态见 V95）

本轮完成了两个新的实际环节：把固定过滤教师实现为同一组 49 个共享权重，以及在 HIA 的 VM/机器码两条路径中执行精确参数范数预检。另一个解析结果排除了既有两个策略在根部随机混合后提高最佳固定-law NDU 的可能性。新实体对照完成 tokenizer 资格；联合 Q＋状态槽的 Colab 作业实际停在运行时映像身份检查，尚无新的求解结果。

### B49：贴近动作边界的缺陷已经实际修复

主分支 `8455623b8101e9f020da609f739656f8edd58899` 的原 B49 共享头候选保持 147 个保护字和原半径，但有 10 条精确内向行违规，以及 1/1,236 个实际教师动作不符。本轮完整回收同一私有档案，绑定原 23 个活动约束，只求一条精确内移方向，再执行一次 binary64 最近偶数序列化。

最终正文 SHA256 为 `f00327feb67700f1e622edec8669a3c83f2e61447f80358788212c07e89b67bd`。存储后全部 1,977 条约束通过，最小内向余量约 \(2.32832315\times10^{-10}\)；147 个保护字不变；相对真正原父的平方范数约 0.1720068633，小于原上限约 0.3956508997。没有梯度、优化器重启、第二候选或新世界。

原生产者检查随后实际成功：完整重现 1,236 个父 Q6，再检查 1,236 个候选 Q6。全部教师动作一致，固定 Q0–Q3 逐字不变，候选相对原父改变 24 个支持动作。A 的精确线性求解 CPU/wall 为 20.652866/20.791068 秒，B 的来源＋cached-head 检查为 0.130424/0.296493 秒；这些是各程序 fsync 后的测量，不是研究总成本。[算法、原实际结果和完整范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v94_6016/b49_boundary_repair/RESULT_REPORT_ZH.md)

这补上了“固定过滤教师能否压回原 49 参数族”的实现条件。教师是先前封存的 `filtered_direct_belief49`；所有 177 个既有世界已经通过全阈值止损顺序检查，154 个世界的完整分布与父相同，23 个不同。在相同初态、own-law、合法动作、费用与终止规则下，支持动作一致通过路径归纳给出相同路径分布，因此可以继承原教师的平均损失不增及所有尾部水平的 CVaR 不增。这里没有重新生成 PMF，也没有把 23 个分布不同写成 23 个均值严格提升。[路径继承证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v94_6016/b49_boundary_repair/PATH_INHERITANCE_ZH.md)

此结论使用已曝光开发世界和原冻结 H48。新鲜 encoder、独立 law 额外支持、新行情、Belief 校准、真实推理费用及生产收益分别需要后续证据。原被拒绝候选保持其原结果，不借本次成功重标。

### 为什么解析算子正确，改了权重仍可能没有端到端收益

新增的固定表示动作区域推导把这件事写成可检查条件：在共同转移、费用和终止规则下，只要实际 argmax 在原策略正概率可达状态上不变，完整路径收益、调用及风险都不变。优化不可达状态的 margin，或只在同一动作区域里降低代理损失，不能因此改善这些路径指标。后继需要跨过可达的实际获胜边界，并核新续路径的全局 NDU。

仿射 Q147＋八槽族可用原父中心的对偶范数给出跨面必要半径；保护子空间、严格 tie 和原预算交叉项都保留。成对等分面不一定让某动作赢过其它所有动作，RN32 存储跳跃也不必恰好落在可存储的等分点。这些条件把状态表示、Reset/First-Passage、Continuation Q 与真正收益联系起来；当前 sidecar 是 WAIT/READ 的八槽补偿，不能称为 Call/Put。[完整动作区域推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v94_6016/neuron_reduced_joint_v98/AFFINE_CELLS_AND_REACHABLE_FACES_ZH.md)

### HIA：精确预算预检进入真实机器码

V12 正常 HIA 资格已实际完成 25 个案例，包含 23 个边界案例和两个保留的真实端点。asm 与 Core 两个入口各执行 VM 和 native，总计 50 VM＋50 native；96 个完整 640 字节输出及 4 个刻意 639 字节边界输出均与独立参考相符。三 loan 实际 ABI 不重叠、输入只读保护、VM 三个不同外部根均通过。

原生内核把 F64 原字表示为整数单位，完成有限性、受保护参数、原中心与修改平方范数检查；本次不依赖机器浮点乘加来判断半径。真实 wall 为 19.623607 秒，父 CPU 4.423721 秒，子进程 user/system 为 14.408073/0.078545 秒。目标 Actor、PMF、优化器及参数事务次数均为 0。[根节点独立实际结果复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v94_6016/HIA_V12_ROOT_ACTUAL_RESULT_REVIEW.json)

此前 V11 已完成同一 owner 内“原生正编辑—新鲜质量—失败自动 inverse”，本轮补上其原先仍在宿主中的精确范数核心。中心身份、输入身份、费用 owner、Actor/PMF 及最终质量判断仍由宿主绑定；两件成果尚需通过同一事务入口接合，才能报告完整连接通过。原生范数通过本身不能替代模型收益检查。

V11 的原件回收已补齐：固定版本 ZIP 的 149 个区间、502 份原始文件及全部原始 RPC 可无损核对，两个实际恢复件均与完整父 checkpoint 逐字一致。独立 after-only 审计正常 exit 0；这只补保存证据，不新增模型、原生调用或质量样本。[完整回收报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v94_6016/native_hia/fresh_quality_v11/recovery_v94/README_COMPLETE_RECOVERY_ZH.md)

### 全局 NDU：一个可以停止搜索的策略族

对固定 law，运行前以概率 \(\lambda\) 选择策略 A、其余选择 B，并执行完整条轨迹，得到 law 混合 \(P_\lambda=\lambda P_A+(1-\lambda)P_B\)。损失 CVaR 对这种概率分布混合是凹的，因此

\[
U(P_\lambda)\le\lambda U(P_A)+(1-\lambda)U(P_B)
\le\max\{U(P_A),U(P_B)\},
\]

其中 \(U=\mathbb ER-\kappa\operatorname{CVaR}_{95}(-R)-c\mathbb EC\)，\(\kappa,c\ge0\)，且没有附加硬约束。对已有 guard RN32 与 Adam 两端点，两个 law 下的最优 CVaR 阈值分别为 1.17 和 1.17625，没有交集，所以任意内部混合及 \(\kappa>0\) 都严格低于最佳纯端点。

实际保存分布诊断读取 708 个 PMF、2,008 个原子，12 个原 aggregate 对照全部通过；六个预定混合比例／law 组合的风险额外量均严格为正。CPU/wall 为 0.417331/0.471049 秒，没有 Actor、DP、梯度、候选或新世界。整个内部区间的结论来自阈值集合证明，六个数值点不是连续区间证明。[完整理论与精确保存结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v94_6016/policy_mixture/RESULT_REPORT_ZH.md)

这个结论不排除状态依赖的选择、跨 law 最坏目标、额外完成率／风险约束、非线性权重插值或同一联合场景下同时持有的 Call/Put 组合。它关闭的是一个明确的无效搜索分支。

直接编辑与 Adam 的原质量排序继续依赖 NDU 系数。guard RN32 相对 Adam 在 learned law 下为

\[
\Delta U=-0.0014615463783+0.0034108467862\kappa+0.0802756029096c.
\]

两 law 同时不劣的绑定边界为 \(c\ge0.0182066073038-0.0424892079613\kappa\)。在零额外调用成本时，需要 \(\kappa\ge0.4284995691\)。下图只展示已保存固定端点，不增加独立质量样本。

![固定端点的 NDU 排序](https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v94_6016/policy_mixture/figures/NDU_Edit_Adam_Frontier.svg)

### 新对照与运行失败的实际状态

新 32 实体的六格式 tokenizer 合同实际完成 462/462 次调用，未丢行、改问法、改别名或修改 E3/Adam 端点。完整 13 份原件已回收。此前下载失败和两次夹具均计入成本：累计 17 GET started、31,039,176 字节 body，记录准备进程 CPU 合计 11.991963 秒。实际成功 admission 已绑定到三臂质量 worker；本节冻结时 GPU 质量尚未执行，不能报新泛化通过。[实际资格与累计成本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v94_6016/new32_tokenizer_r2r1/RESULT_REPORT_ZH.md)

Q147＋八槽的约简问题已正常提交 Colab，但实际停在映像 inode/device 检查，尚未进入 `worker.run`；LP、Actor、候选和训练次数都是 0。32 件工件＋2 日志完整收集并释放。它不改变 V97 的精确行约简，也不能判断原问题可行或不可行。原拒绝只保存联合谓词，当前新增诊断保留原检查并记录真实映像行，尚无因果归因或科学重跑。[Colab 实际失败与完整回收](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v94_6016/neuron_reduced_joint_v98/COLAB_RESULT_REPORT_ZH.md)

### Pocket4 与最新主分支的接合

本轮读取固定 main 8455623 相对 f916 的全部 154 件新增路径，并逐字核对 13 份重点源码／原报告。新保存的 Pocket4 观察仍是 114 completed、2 failed、0 running／admitted，采集 FAILURE 249、QUOTE 0；adapter 仍为 9,988 B、SHA94a8a227…80ee0。它是另一个 producer 的保存观察，与 V93 根独立现场分开，未新全文哈希 643.8 MB 基座。[主分支接合与出处](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v94_6016/latest_main_845/INTEGRATION_FINDINGS_ZH.md)

Pocket4 真实任务仍为 ACT/ESCALATE，不能把该双分类头等同于 Neuron 的 Call/Put。已完成的 0.5%末层半径不可翻转证明、完整父子 144 次前向及 20/40 ACT 结果继续成立。B49 成功没有修改 Pocket4 的生产模型，行情链路和端到端模型质量问题仍保留。

文献方面已重新打开 ASPIRE 官方版本记录，仍是 2026-12-18 的 v1；作者文章、REA 方法与主分支审阅分别标记来源，未把论文局部固定特征补偿当作全局 NDU 最优或纯无梯度总训练。来源自报 2026-12-21/22 的记录保留为 producer metadata，不倒填客户端 2026-12-20 的“最新已发表”时间线。

### 当前 blocker 的具体变化

| 问题 | 本轮状态 | 剩余实质工作 |
|---|---|---|
| 固定过滤 B49 是否可由原 49 参数同时实现 | 已在原 H48/producer 的 1,236 支持状态闭合 | 完整 encoder、另一 law、新世界与部署 profile |
| HIA 原生精确范数预检 | VM/native 实际资格通过 | 接入同一 owner 的候选事务；B49 profile 复用 |
| 既有两个端点的根随机混合是否增 NDU | 固定 law、无额外硬约束时由证明排除 | 状态依赖策略与真正联合组合保留 |
| 新 32 实体输入合同 | 462/462 已完成 | 固定 parent/E3/Adam 三臂 GPU 质量 |
| 联合 Q147＋八槽求解 | 原科学入口未进入 | 定位真实环境拒绝，保持原数学和预算后执行 |
| Pocket4 状态表示与实际任务 | 末层不足的必要界已有；模型与采集未改善 | 上游可实现表示修复、可用行情与全成本质量 |
| 端到端原生 WSP 系统 | 编辑、逆编辑、实际质量、原生范数分别有证据 | 统一事务连接、生产故障原子性、泛化及 NDU 成本 |

本次增量按实际完成的证明、实验与失败交付；它不把累计 CPU 说成持续研究时长，也不把准备就绪写成所有问题已经解决。

## V93 历史结果与当时判断（当前状态见 V94）

本轮完成了三项直接影响后续路线的工作：Pocket4 ACT末层与上游表示的必要变化界、Neuron不可达动作差异的根分布等价证明、HIA原生改参后新鲜质量验收和自动逆编辑。联合Q＋八槽的精确化简也已完成；后继候选与独立泛化验证继续推进。

### Pocket4：当前瓶颈已经定位到具体约束

V93只读观察为114个完成job、2失败、0运行/准入；adapter仍为9,988 B、SHA94a8a227…80ee0。可用内存11,814,334,464 B，已超过8 GiB门，PSI为0；当前阻塞是 `TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT`。之后独立读取的input快照进程虽RUNNING，当前segment却有230条 `SOCKET_CONNECT_FAILED`、0条QUOTE。此前采集根因报告把链路收窄到execution恢复校验拒绝→gateway未就绪→tools.sock缺失；本次新状态只能确认采集仍失败，不把旧分支诊断冒充新的现场证明。

真实保存ACT40全部输出ACT0，20行目标为ESCALATE1。固定当前hidden和原父末层中心，在原0.5%层半径内，即使放开全部256列也无法改变任何一行动作。错误行各自到达零margin至少需要约45.9%的相对末层半径；原64列支持则需约91.6%，分别约为原预算的92倍与183倍。这些是每行必要界，不是共同可行补丁。

进一步允许上游hidden改变，并保留末层/表示的交叉项，仍得到全256列下改变当前分类至少需58.5781%的相对hidden L2漂移；64列下至少需58.8999%。二分类contrast本身可由rank-one实现，所以不能把这一问题单纯归为rank不足。实际F32路径、偏置或决策规则修改以及共同上游可实现性仍须分别检验。[完整ACT证明与三次实际计算](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v93_6016/pocket4_act_head/RESULT_REPORT_ZH.md)

主分支f916另有真父与当前子模型各72次、共144次完整前向：PRICE32均1/32、ACT40均20/40，两类top1变化均为0；NLL略降没有转化为动作改善。本轮核对其原结果，不重复模型运行。

### Neuron：局部差异、根收益与可实现性分别处理

旧成功F64点与新guard RN32候选仅有一个状态动作不同：development041的local23，5→3。该世界两个策略都在根动作5终止，全部626个非根状态占用为0；其他176世界的完整动作表相同。因此在原177世界、两law和固定根初始化下，完整路径/根收益分布相同。该结论不覆盖新Reset或任意新初始状态。[精确路径推导与保存结果验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v93_6016/terminal_reachability/RESULT_REPORT_ZH.md)

联合Q147＋八槽问题在固定tau=2^-20切片下，由18,561行精确化简到10,518行；6,707个正方向冗余和1,336个常真行被移除，原310个epigraph行保留。18,251条比较约束完成独立映回，原P196预算中心、方向盒和目标未改。37份原件、68个传输块及433帧已全部收齐验证，10,518条保留行逐原字对应；6,707个非零冗余中200个阈值相等、6,507个界更松。原HiGHS达到1000迭代、x=null的历史保持；化简本身没有产生可行点，也没有新Actor或梯度。[完整化简及独立原件验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v93_6016/neuron_lp_reduction_v97/RESULT_REPORT_ZH.md)

主分支另一个“固定教师＋固定原方向盒”问题已由23个正乘子的精确见证排除，零裕量仍无解；它和本联合问题的参数域不同。filtered_Belief49还在177个own-law世界通过全部父支点风险检查，属于外部安全mask控制器结果，未自动成为49字权重补丁。

### HIA：同一owner中的真实质量与自动恢复已通过

V11唯一实际双候选生命周期按冻结顺序运行guard RN32和naive RN32。两个子进程均 `FRESH_COMPLETE`，各153,968次Actor、708次完整PMF，总计307,936／1,416。guard在两law上均值严格提高、总体CVaR不增、调用不增；naive均值/风险门失败，触发 `QUALITY_FAILED_AUTOMATIC_INVERSE`。正候选另以研究收尾原因恢复，不把它计作失败回滚。

两者完整172,222 B父工件均恢复SHA da7e7701…20e3d，Q147逆件等于原父1683cd02…d38d；最终generation0/epoch3，code lease正常释放。4次参数native之外，代码准入另有2次native＋2次VM。实际wall22.830128秒，parent CPU1.606684秒，children user/system19.942873／.240559秒；216秒是两笔费用预留上限，不能当实际成本。

root按精确Fraction逐项比较新鲜结果与V92保留分布，24/24统计完全相同，四组质量判断亦一致。首次检查器把旧metric对象误当字符串，原失败保存，修正只读原exact字段后通过，没有重跑科学事件。[根独立复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v93_6016/HIA_V11_ROOT_STATISTICS_REVIEW.json)

这一结果关闭了“原生改参—新鲜实际质量—同owner自动inverse”的限定研究环节。HIA目前执行F64存储字、finite/CAS与正逆，完整范数、预算owner、Actor/PMF和聚合仍有Python宿主；整套规划及质量数学的HIA原生化、断电/并发生产原子性、未见世界和实际交易收益仍开放。[实际双候选运行、完整原结果与边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v93_6016/native_hia/fresh_quality_v11/README_HIA_FRESH_QUALITY_AUTO_INVERSE_ZH.md)

### 最新研究、严格对照与后续实验

f916相对781e41的完整树差分为503文件：502新增、1Rust修改；不是Git compare截断300件的清单。关键原结果已逐项读取。SCAN同257坐标强BP现已达到2526/2568、旧任务996/1000；WSP为2563/2568、996/1000，差37/2568。它修正旧“同257训练未完成”的状态，历史曝光及信息预算差异仍保留。

新ASPIRE强调解析补偿、释放可编程单元与真实部署精度验收，局部固定特征最优性不等于全局NDU最优；部分实验含AdamW蒸馏。REA上游模型接口只提供静态工件inspect，Hepta的编辑/恢复/质量子系统属于项目扩展。[主分支对齐、原论文与范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v93_6016/latest_main_f916/INTEGRATION_FINDINGS_ZH.md)

E3八子集消融的旧结果不变。下一对照已恢复原Adam C82的2688字端点，未新训练；新实体池排除原作者全部160实体，问法与评分先固定。它仍处于输入/token合同和候选身份验收阶段，不能写成新泛化质量已通过。新世界也必须完成已有曝光集合合并后才能抽取，不能把已见64/1024世界再称盲测。

本轮继续以明确的数学排除、真实修复和完整原件推进，没有创建小时续研任务，没有把22秒实验或累计CPU称作20小时连续研究，也没有宣称全部blocker已闭合。

## 研究方法与V92已完成结果

以下保留V92已完成的方法、实验和历史失败；最新执行状态与已闭合项以开头V93节为准。

用户日历采用2026-12-20 America/New_York。设备原回执中的日期原样保存；本研究持续推进推导、源码、实验及结果审查，没有设置每小时续研任务。本版不把累计计算时长当作已完成20小时持续研究，也不宣称所有blocker已闭合。

| 主线 | 已得到的实际结果 | 当前结论 |
|---|---|---|
| Pocket4 HeptaTrader | V93只读：114完成、2失败、0运行；adapter原字不变 | 内存门已通过，当前为训练/前向窗口不匹配；采集仍失败 |
| 新GPT E3与Adam32 | E3原模板102/114、Arrow2/114；Adam93/114、30/114 | E3综合门失败、Adam通过；不能只报原模板 |
| E3八子集消融 | Colab8/8、1,248 forward、478项独审通过 | 三片联合产生主要增益；Arrow双片退化仍存在 |
| 共享Q147存储修复 | 新RN32端点、153,968 Actor调用、354 PMF、双法则BAD=0 | 固定开发分布的精度缺陷已修复；并非整网F32推理 |
| 编辑与传统训练 | 修复均值低于既有Adam，但总体尾损、调用更少 | 已给出精确NDU风险／价格边界，未声称普遍优胜 |
| 状态／Q联合修复 | 旧两类精确见证；唯一新联合LP为status=1、nit=1000、x=null | 上限返回不是不可行证明；无后继Actor候选 |
| 全局NDU | 四硬约束参考问题及当前候选价值分界 | 固定分布的目标已可比较；共享最优性和未见世界另验 |
| HIA参数操作 | V9/V10完整原字正逆；V11实际双候选新鲜质量及恢复 | 实际研究质量连接通过；全套原生化和生产故障原子性仍开放 |

上一轮V91已发布于[0165888e](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0165888e00d3cd32848626a44a520ab24be93874)。早期原件、失败与负结果继续保留；本版替换过时执行状态，不重写历史结果。

## 一、Pocket4：训练来源、历史状态和参数语义

历史V90只读检查通过正常HeptaRuntime分别读取control、evaluation完整文件，并对adapter做完整file_info。控制状态仍为 `HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE`，队列114完成、2失败、0运行、0准入。可用内存7,189,209,088 B，低于8 GiB门槛；当前阻塞为 `HOST_AVAILABLE_MEMORY_BELOW_8GIB`，full-memory PSI avg10／avg60均为0.06。上一轮12,821,000,192 B及PSI压力原因已不是本次状态。文件未证明资源压力来自哪个具体工作负载。[本轮原只读摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v90_6016/pocket4_readonly_v90/READONLY_FINDINGS_ZH.md)

adapter大小9,988 B，完整SHA256为`94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`，与历史冻结对象一致。当前候选的controller登记仍为NO_FORWARD_TRIAL、future_observations=0；该旧字段不覆盖主分支另行封存的WATCH226 evaluation-only cohort。本轮没有重新读WATCH226逐行原件，因此也没有将其计入新的训练／选模数据。[主分支当前性范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a464d36b5caf5d6e3ac2f9697a2e714301f60ac4/research/wsp_pocket4_currentness_20261222_0b80/CURRENTNESS_RESULT_ZH.md)

114个完成job不是114次累计优化：每job从配置父模型起步并重置optimizer，epoch间才连续。price最多32个唯一样本、4个epoch、64步；辅助ACT为独立ACT-only AdamW，最多20对／40行／80步，不更新encoder或price。重复epoch不会增加独立样本数。自动交易、canonical agentd owner和promotion均为false。两状态文件与adapter分别读取，不构成跨文件原子快照。

本轮Pocket4检查是只读，没有加载模型、前向、启动训练、写参数、改服务或broker行为。实验在冻结副本与明确资源合同下进行，避免把生产训练队列当作无界探索环境。

### 真实参数语义与最小容量

当前六张量共2,379个F32因子参数：scorer.1为2×768／4×2，scorer.3为1×768／1×1，act_head.2为1×64／2×1。最后两个输出明确为ACT／ESCALATE，不能当成Call／Put或买卖权限。scorer经softmax产生的概率、差值和熵会进入ACT头；detach只切断梯度，不切断前向依赖。解析Neuron的147／49／196参数实验不能代替这份Laya adapter的语义映射。[固定源码与atlas](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016/checkpoint_rank/CHECKPOINT_SEMANTICS_AND_REPAIR_SCOPE_ZH.md)

新诊断在计算前固定第一条ACT和第一条PRICE的各两个marker，8个长度768的精确整数点积得到目标4×4子式非零。结合既有504列满秩结果，指定“恢复父ACT层响应、保留当前PRICE层响应”的最小实数适配秩恰为4；任意rank≤3即使同时修改A、B也无法精确满足。保守平方误差下界仅约1.036×10^-16，不能据此声称实用近似差距很大。一次执行wall约0.0171秒，0模型、梯度和候选。rank4对rank2增加1,544参数，比较必须计入容量差。[原结果及证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016/checkpoint_rank/RESULT_REPORT_ZH.md)

## 二、最新研究：可复用的是可检验方法，而非无条件替代训练

本轮继续搜索并读取原论文、作者项目与固定源码。原始WSP作者将它定义为“把权重当作程序读写”的研究概念，并未给出一个对所有模型优于训练的通用优化算法；本项目要求的无梯度路径还需单独约束候选生成、选择与验证成本。[原始作者说明](https://rikiyat.github.io/blog/weight-space-programming/)

| 来源 | 对本项目的实质用途 | 本项目已完成的层次 |
|---|---|---|
| [WeightCode](https://arxiv.org/abs/2611.25476) | 让程序依据当前权重重算修改，区分可迁移程序与固定补丁 | 固定作者源码与既有机制实验；本轮另做新GPT E3 |
| [WeightBench](https://arxiv.org/abs/2611.18553)、[CoreWSP](https://arxiv.org/abs/2612.01168) | 将读取、修改、能力提升与预算分别验收 | 固定来源与方法审查，未宣称跑完整榜单 |
| [WISP](https://arxiv.org/abs/2612.29333v1) | 结构化控制器与开发交互预算 | 原文／项目核对；作者代码仍未交付时不声称机器人复现 |
| [From Diagnosis to Repair](https://arxiv.org/abs/2612.14947v1) | 故障定位、读出修补、保护条件和微调对照 | 八源码、三原始记录绑定，629会话记录重新统计 |
| [WSP Toolkit](https://arxiv.org/abs/2612.22773v1) | 候选几何、静态取证、支持约束、参数预检 | 主分支实际官方小夹具、九CLI／九MCP和120行机制消融 |
| [WSP vs GRPO](https://arxiv.org/abs/2612.25872v1) | 区分格式／停止修复与内容能力 | 主分支公开边际与原实现审计，未重跑真实训练 |
| [OpenWSP](https://arxiv.org/abs/2611.36676v1) | 区分纯权重观察、一次闭式编辑、反馈搜索，使用功能等价置换 | 本轮原文与项目阅读，未执行其152任务 |
| [Tool Use and Reasoning](https://arxiv.org/abs/2612.27474v1) | 工具与推理预算作为实验因素 | 原文核对，不以单任务成功推断普遍能力 |

Diagnosis的原记录包含629会话、147个accepted，146个accepted只改输出层；133个作者heldout标签为true，另有220个缺失标签，不能擅自补false。首次记录审计误要求该列全为布尔而失败，原错误保存；v2只修复缺失字段处理，没有新模型评价或候选选择。作者固定提交早于预印本日期，这一版本差异保留。[完整记录重算](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/diagnosis_primary_v88/PRIMARY_SOURCE_AND_RECORD_REANALYSIS_ZH.md)

OpenWSP将手工设计、一次基于激活的编辑与反馈搜索分开，其小样本变体提示搜索贡献不能隐去。它还用功能保持的置换降低公开checkpoint匹配捷径。对Hepta的推论是：已知第14层第4234单元上的成功，应记作“已知支持编辑”；若要声称自主定位，还需要隐藏位置、无权重基线、功能等价置换以及未曝光任务上的定位实验。这里尚未提供这项新定位结果。

Toolkit的保护门可以被反向、损害目标的补丁通过，说明几何可行性不能代替能力改善。GRPO研究则要求将输出格式与内容分开。在本项目中，对应的错误归因是把局部解析算子正确、读出MSE变小或全状态动作一致率变高，直接叫作根分布NDU提升。[主分支研究整合与来源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/main_a464/INTEGRATION_FINDINGS_ZH.md)

新增原文核对继续区分方法：WISP在rollout之间由VLM写小控制器，其开发成本未包含全部最终评价；Theta的refinement使用梯度，权重重构不自动保能力；ALTER的闭式编辑接在梯度LoRA之后，整条方法不能称无训练。当前未新运行这些作者模型；WISP代码仍标Coming soon。[新增主要来源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016/literature/NEW_PRIMARY_DEVELOPMENTS_ZH.md)

V90进一步核对了[post-cutoff表格任务](https://arxiv.org/abs/2612.26234v1)、[HAR权重构造](https://arxiv.org/abs/2612.29121v1)、[Response Oracles](https://arxiv.org/abs/2612.26840v1)和[Physics-Guided天气编辑](https://arxiv.org/abs/2612.11187v1)。它们分别提示输入信息、表示等价和架构容量的混杂：表格论文的32例随机训练划分与每次50个无标签测试输入，不构成按时间外推的交易验证；HAR作者的传统训练仍优于三种LLM构造，能耗是估计量；Response Oracles讨论读取编码与功能等价，不是本项目已完成的对抗性实验。Tool Use的14模型与重复会话也不能当成相互独立的14次因果验证。[新增原论文与机制审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v90_6016/literature/NEW_PRIMARY_AND_MECHANISTIC_FINDINGS_ZH.md)

天气项目三个固定官方脚本已完整读取，两个提交返回空的原权重修改并新增残差模块，因此其质量不能直接归给固定参数支持内的编辑。SFNO脚本包含61次forward、两次ridge拟合；“无新增LLM”的组合器仍复用三个旧Agent候选及16个主成分，再作响应拟合。本文没有新跑天气模型，也不将后续组合器称作从零无LLM发现。[固定源码与范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v90_6016/literature/weather_source/PRIMARY_PROVENANCE.json)

对表格项目固定原记录的独立离线复核，197项已发表舍入数值全部匹配；14个配对比较经Holm校正后均未小于0.05。九个真实任务上，WSP命名输入相对匿名输入平均AUC增量0.046454，未校正p=0.0078125、校正p=0.0859375；同评价行上直接LLM相对WSP增量0.043302，校正p=0.0546875。未显著不等于等效，任务均值也不是1,918条记录相互独立。保留和被替换的付费调用均计入：WSP合计作者API等价成本38.643238美元、直接LLM16.889796美元，均非本项目账单或硬件实测。此次只重算保存数据，0模型／训练／LLM调用，CPU约0.0372秒。[14项完整检验与成本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v90_6016/tabular_saved_record_reanalysis/RESULT_REPORT_ZH.md)

此前ALTER、AgentMimic等来源和各自复现范围继续见[V87原始来源表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e17f2f1196207b942a70eac6adeda693497acac/qualification/wsp_research_continuation_20261220_v87_6016/LATEST_CONTROL_PRIMARY_SOURCES_ZH.md)。所有尚为预印本、摘要级阅读、作者计划或待公开代码的项目保持其原状态，未转写为已同行评议或本项目已复现。

新增阅读两项原始报告：WSP Doesn’t Need Transformers 将易编辑结构作为实验因素；Alan Turing Institute的复现区分程序编译为权重、输入布局读取与完整动力学理解。它们约束语义映射和自主定位的声明范围。此次没有重跑这两篇作者完整实验。[原文、阅读范围与方法论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v92_6016/literature/LATEST_PRIMARY_FINDINGS_ZH.md)

## 三、新GPT直接编辑与传统训练：实际完整对照

两臂使用同一Qwen2.5-0.5B固定revision `060db6499f32faf8b98477b0a26969ef7d8b9987`、494,032,768个F32参数。编辑支持均为第14层MLP第4234单元的gate行、up行、down列，每片896字，共2688坐标。训练支持16例与评价114例的国家不重叠，但114例已多次曝光，四种格式是同一批例子的问法变体，不是四个独立测试集。

E3是本轮新GPT提出的一个81节点程序：对18×896观测矩阵作正则闭式拟合，裁剪、缩放并RN32存储。程序产生唯一候选，执行一次DAG，评价后未修补。两次前置交付失败保留。该过程没有反向传播，但仍使用任务数据进行拟合；不能写作零数据或零优化。Adam对照使用同一支持和16例，固定32步、学习率0.01，不从中间端点择优。

两个实际端点都满足总平方范数≤4、逐坐标变化≤1/4。E3实际L2约1.2310，Adam约1.9995；相同接受域不等于相同实际范数或等算力。原完整参数目录与父生成记录已经配对核对。[直接候选原始证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/B_fresh_gpt/B_Fresh_GPT_Actual_Validation_ZH.md)

| 格式，每项114例 | 父作者分 | E3作者分 | Adam32作者分 | E3严格首行 | Adam严格首行 | E3严格全文 | Adam严格全文 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 原模板 | 3 | 102 | 93 | 100 | 93 | 0 | 0 |
| Q&A | 1 | 67 | 66 | 26 | 36 | 12 | 2 |
| Arrow | 4 | 2 | 30 | 0 | 6 | 0 | 0 |
| Word/answer | 1 | 90 | 61 | 90 | 61 | 0 | 0 |

作者规则允许答案别名后接空格／逗号继续输出；严格首行和全文要求对应文本完全等于答案。Q&A的排序随评分定义变化，不能只呈现较有利规则。Arrow中E3失去父模型原有2例，未新增正确例，所以预先固定的跨格式不退化门失败；其他格式提高不能抵销它。Adam六项综合门通过。

24窗PPL分别为父17.3425579071、E3 17.3999156952、Adam17.3815135956，增幅约0.3307%与0.2246%，都通过1.02倍门。E3的16行／41目标token监督损失从2.96618降至0.63303，但这种中间量改善没有消除Arrow退化。[完整对照与全部配对计数](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/comparison_recovery_v2/DIRECT_VS_TRAINING_ACTUAL_ZH.md)

![完整三套评分比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/comparison_recovery_v2/comparison_scores.png)

### 成本必须覆盖观察、编辑、验证与失败

| 实际范围 | wall秒 | own CPU秒 |
|---|---:|---:|
| A：前置观察worker | 95.4110 | 64.1372 |
| 唯一E3 DAG | 0.02018 | 0.02257 |
| B：直接候选完整验证 | 143.0760 | 98.7561 |
| C：Adam32完整训练与验证 | 144.8257 | 104.5171 |
| C内部32步训练与投影 | 7.5802 | 5.3766 |

A+B已知worker wall合计238.4870秒，另有GPT编辑、两次交付失败、DAG、控制与传输成本；C为144.8257秒。20毫秒程序求值与7.58秒训练阶段不覆盖同样工作，本轮没有端到端加速证据。B执行338次forward、0 backward，C为372次forward、32次backward；两者完整验证都远不止一次模型调用。全部下载、哈希、token、mask、GPU峰值及范围保存在成本报告中，不以预算上界冒充实际发生量。

E3的18个观测约束对896维方向最多秩18，至少留下878维零空间；正则与裁剪给出选定解，不赋予全局最优性或全部语义电路可识别性。平均背景保护也不等于逐点保护。[局部可观测性推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/math/E3_OBSERVABILITY_AND_SURROGATE_SCOPE_ZH.md)

### 已完成的八组参数干预

固定E3候选、原父模型和原114个已曝光国家，每片参数只在父字与原候选字之间选择，八个gate/up/down子集已在正常HeptaRuntime Colab T4全部运行并collect/release。没有新GPT、DAG、训练或事后候选修补。全部八臂均报告，不挑最好子集替换原失败候选。

| gate/up/down | 原模板 | Q&A | Arrow | Word/answer |
|---|---:|---:|---:|---:|
| 000 | 3 | 1 | 4 | 1 |
| 001 | 3 | 1 | 4 | 1 |
| 010 | 3 | 1 | 4 | 1 |
| 011 | 3 | 1 | 3 | 1 |
| 100 | 3 | 1 | 4 | 1 |
| 101 | 3 | 1 | 3 | 1 |
| 110 | 2 | 0 | 4 | 0 |
| 111 | 102 | 67 | 2 | 90 |

三片联合时，作者分原模板由3到102、Q&A由1到67、Word/answer由1到90。单片均未增加这些正确数；gate＋up反而各损失一例。保存计数的Möbius三阶项分别为+100、+67、+90，并与二阶−1共同组成净增益。Arrow的up＋down和gate＋down二阶项各−1，三阶项为0，合成4→2的原退化。这是固定候选、已知支持的有限干预结果，不是所有电路已被自主定位。

独立审计逐项核验原配置、32个工件身份、3,762行生成、全部评分、18次原完整参数测量、8次恢复及费用计数，478项通过；审计没有新模型调用。原模型forward恰为1,248次，worker wall312.474755秒、CPU256.342109秒；包装wall314.402015秒。作者分之外，严格首行与全文、全部PPL、词字预算和逐例交互同时保留。[全部结果与独立复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v92_6016/fresh_gpt_D8/RESULT_REPORT_ZH.md)

![八个固定参数子集的完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v92_6016/fresh_gpt_D8/actual_colab_retained/figures/D8_ALL_EIGHT_AUDITED.png)

先前Colab认证拒绝、Kaggle HTTP_ERROR及4060 v1/v2/v3环境准备失败仍保留。v3在2,979.201060秒、CPU22.238109秒后以exit2停止，新增下载324,534,524 B；未导入框架或运行模型。之后正常Colab可用，才执行原冻结云计划；失败成本没有计为0，也没有混入T4科学执行时长。[v3原失败与成本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v92_6016/D8_environment_recovery_v3/ACTUAL_V3_FAILURE_ZH.md)

另一次只读原B的后验描述已完成：至少一种格式作者分正确106/114，四格式同时正确1/114，严格首行四格式同时正确0/114。全部1,026条保存生成纳入，7,767项检查通过，0新模型调用。这项旧after-only交集不替换原门；本轮另行完成上面的八组实际干预。

## 四、Hepta Neuron：定位端到端收益缺口

上一轮核对主分支a464d36b及其58提交、500变更路径，逐字绑定14件重点结果。1,024世界确认已经完成，旧版“仍在准备”不再适用。预冻结直接端点相对E6均值点增量为0.001909／0.001964，两规律主比较区间仍跨0；相对E6 pooled损失CVaR增加0.002837／0.002958，41／42个根发生退化。最坏世界根动作相同，后续一个Continuation分岔却造成约0.55收益损失。[更新审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/main_a464/INTEGRATION_FINDINGS_ZH.md)

上一阶段固定主分支2ffcf440比a464新增32提交、292路径，已完整绑定11件重点原文与结果。七个旧方向经预冻结联合门过滤后，177开发根均无期望支付负回归，混合均值和损失CVaR均严格改善；direct_q147均值增量约0.01707、CVaR变化约−0.00692。它们是显式动作表与父回退控制器，没有修复共享权重，也未证明加入生产费用后的NDU或未见世界收益。另一路把旧方向缩到约3.168×10^-11，真实producer153,968次缓存头调用发现全部动作不变。[最新完整整合](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016/main_2ff/INTEGRATION_FINDINGS_ZH.md)

### 最新主分支已获得实际共享147权重改善

固定主分支`781e41f8f1dcfaf425004649ea9c114b1a8fdeca`相对2ff新增18提交。其QP V2有11个求解器成功候选，但真实F64 Actor各出现6至39个BAD，失败保留。V3只对同11个目标加入固定2^-30安全量，11个都通过76,984状态的Actor／缓存动作核对，并在177开发世界、两种法则下完成真实DP／PMF。它们修改Continuation三行及偏置共147个参数，已超出此前仅动作表过滤器的结果。[固定主分支原结果与合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v90_6016/latest_main_781e41/INTEGRATION_FINDINGS_ZH.md)

原开发规则选中的target_012相对E6，在learned／independent两种法则上，均值分别增加0.0061705361／0.0061282784，总体损失CVaR分别下降0.0029381270／0.0028829059，调用分别减少0.0493245293／0.0493003008；11根均值提高、166根不变、无负均值根。但每种法则仍各有2根CVaR上升，最大约0.03，且均值仍比旧Adam低0.0014615464／0.0013415469。因此这是实际共享权重的开发改善，不是逐根尾部无退化或胜过Adam的结论。对原冻结的均值−γ总体损失−c调用目标，三个分量的方向可推出所有γ,c≥0下相对E6改善；加入未知生产费用则须重新计账。[全部指标与选择限制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v90_6016/latest_main_781e41/INTEGRATION_FINDINGS_ZH.md)

V3实际消耗104次SLSQP、1,154,760次Actor forward和2430次唯一DP／PMF，CPU62.6930秒、wall64.3351秒；先前失败V2的CPU25.2640秒、wall26.5705秒另留。它使用额外的精确两法则信息，不能与Adam宣称同发现成本，也不能把此次E6父模型、F64、约0.629半径与本支R3／P196／八槽合同互换。

### 对真实checkpoint做原字正逆核验

本轮从固定原归档恢复1138件共12,315,092 B，全部原SHA一致，194个gzip记录在内存解析。147项原值／新值、完整模型正文及受保护字段都通过正逆重建；原改动平方范数约0.154283645257，低于该研究半径平方约0.395650899746。这里147个父Q值都可精确存为F32，147个新值均不能；与本分支原R3 Q没有一个精确F32是两份不同checkpoint的事实。另4177个受保护值只有48个精确F32，不能整网降精度后仍声称表示原字保持。[完整存储审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v90_6016/latest_main_781e41/qp_archive/STORAGE_AUDIT_FINDINGS_ZH.md)

V90的保存字审计先发现Q头存储差的保守界约1.75×10^-7至2.04×10^-7，超过原2^-30 guard，尚不能据此判定实际失败。V91随后固定原F64、只舍入Q147、舍入整网4324三个端点，保留原F64 Actor算术，完成全部230,952次真实前向。Q147舍入使45处动作变化、双法则BAD=45/44；整网舍入使44处变化、BAD=44/43。指定根仍正确，因此必须检查完整路径。两舍入端点有7处动作差异，但全部在两候选策略下不可达，177根分布和质量完全相同。[完整精度报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v91_6016/precision/PRECISION_CAUSAL_REPORT_ZH.md)

相对原F64编辑，舍入后learned／independent均值分别下降0.011998496313／0.011507998223，pooled CVaR95损失上升0.018388352679／0.017410039687；相对E6父的均值优势变成−0.005827960196／−0.005379719804。8根下降、169根不变、0根提高。精度阶段CPU10.866897426秒、wall11.468055950秒，新增132完整PMF，按全状态动作一致复用576份。实际4,471个舍入值另经独立整数最近偶数检查。没有新训练、世界或求解候选。[三端点原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v91_6016/precision/actual/outputs/RESULT.json)

因果阶段对两个33世界变化集合的35世界并集完成210个有理数DP、280条策略价值差分恒等式，并额外调用原Actor90次。45个原决策分差均为正，约9.31×10^-10至1.86×10^-9；3,528个精确权重乘隐藏值贡献解释全部翻转，最大F64算术残差1.46×10^-16。只有8个首次分歧状态可达且概率均为1：6个WAIT→READ、2个WAIT→终端。零基隐藏坐标43占主要代数项，但未以单坐标干预证明一个坐标足以修复全部约束。[完整路径分解](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v91_6016/precision/causal_actual/outputs/ALL35_EXACT_CAUSAL_SUMMARIES.json.gz)

固定效用U=μ−κ·pooled_CVaR95_loss−c·calls，其中c是原支付费用之外的额外调用惩罚。舍入相对原F64的无差异调用价格为learned的0.172585331015＋0.264496471160κ，以及independent的0.166075081143＋0.251249061541κ；c=0时，所有κ≥0下均严格退化。少调用本身不构成NDU改善。修复一方面保留原F64存储及producer合同，另一方面在求解前预留RN32误差，并以实际保存后的参数重新验收。[NDU价格线及修复推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v91_6016/precision/PRECISION_CAUSAL_REPORT_ZH.md)

![固定开发分布的存储精度消融](https://github.com/TrillionniumFoundation/hepta-private-ci/raw/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v91_6016/precision/figures/target012_storage_precision.png)

### V92：保存格式感知的 Q147 修复已实际通过

从同一E6、同一target_012目标和原半径出发，事前固定g=2^-18。依据H49的逐分量界及父行范数，RN32分数差扰动上界约1.333988119898×10^-6；加上有前提的F64运算界与筛查容差后，仍有约2.480702692725×10^-6余量。实际BLAS累加图尚未普遍证明，因此仍要求原Actor全状态验证。

12次SLSQP、24个内部迭代得到唯一最终端点，原安全比较未删除；147个RN32字经独立整数最近偶数核验。候选只改变Q147，保护其余4177个网络值；相对原E6中心平方范数0.1546952444901931，小于原半径平方。该方法使用显式二次目标解析梯度，没有神经网络反向传播，也没有全域最小范数证明。

原父与候选共153,968次实际Actor调用通过，两法则BAD=0；全部隐藏值原字匹配，缓存／实际分数最大差0。354个新完整PMF及调用期望逐世界精确等于旧F64成功候选。76,984状态中仍有1处动作不同，位于development_041；本次未计算其可达性，不能由根分布相同断言全策略相同。

修复相对E6的learned／independent均值增量为0.006170536116／0.006128278419，总体CVaR损失下降0.002938127029／0.002882905904，调用减少0.049324529261／0.049300300822。11根均值提高、166根不变；每法则仍有2根尾损增加，最大约0.03。开发门通过不等于逐根风险全通过或独立泛化。

对U=μ−κ·pooled_CVaR95_loss−c·calls，修复相对既有Adam的均值稍低、风险和调用更少。learned下修复不劣于Adam对应显示边界c≥0.018206607304−0.042489207961κ，independent下为c≥0.016705899504−0.043211546283κ。κ,c≥0的共同门由前一条决定；不能无条件宣布编辑优于训练。原PMF中的费用已包含，c仅为额外调用惩罚。

求解和验证实际进程CPU合计12.546241159秒，另有保存记录分析0.179908976秒。该边际成本不包含原父训练、世界／teacher、V2/V3与V91发现过程及GPT规划；与Adam没有同发现信息／计算预算的加速结论。实际使用原ROG精确运行时保留F64逐字比较；正常ColabCPU可用和Kaggle失败均如实记录。

[完整报告、源与221件原工件完整性记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v92_6016/quantization_repair/RESULT_REPORT_ZH.md)

![存储修复与既有训练对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v92_6016/quantization_repair/figures/endpoint_quality.png)

这解释了为什么解析算子正确并不充分：局部算子值要经过表示、动作解码、路径访问、终端支付和尾部聚合。原状态集合上平均误差小，不能保证候选实际访问的关键分岔正确。

| 模块 | 当前可检验的缺口 | 修复必须满足的条件 |
|---|---|---|
| 状态表示 | 旧语义增广特征在既有状态别名内不产生新分辨力；低维读出可能不可分 | 明确哪个观测／历史量区分反例，检查新特征的条件分辨力与实际数值 |
| First-Passage / Reset | 转移与访问次数改变会放大局部误差；只看父访问不足 | 重新验证候选诱导转移、吸收／横截条件、费用与截断余量 |
| Call / Put | 终端决策与Continuation三动作不是同一读出语义 | 保存真实动作映射和两通道支付，检查符号、排序及停止条件 |
| Belief | 冻结终端排序造成可量化的不可消除缺口 | 分别测终端排序、概率校准、两规律收益及外部一致性 |
| Continuation Q | 主分支已获147共享权重开发改善；本支固定原目标仍有精确可实现性障碍 | 保持父／目标／数值合同，联合Q与必要语义槽，真实argmax和完整PMF再验 |
| NDU价值控制 | 均值改善可能损害pooled尾部；某些价格本就偏好立即STOP | 固定全局η、费用只计一次，显式声明完成要求和计算价格 |

### 保持F64父权重的八槽尝试已经实际运行

原147个Q参数没有一个可由F32精确表示，因此本族保持原R3/F64，新增八个F32槽。单次实际计算检查旧99行正对偶的必要界，然后执行唯一一次HiGHS-ds。必要界没有排除h=1，但求解器返回status=2、x=null，没有生成候选，B_seed=null。按冻结规则未派发后续Actor／DP评价；没有为了拿到成功点更改容差、重复求解或扩大预算。

实际核心CPU4.3075秒、wall4.7518秒，包含915,173个固定Q精确乘积和2,682,897个原系数字扫描。32件原输出10,314,424 B及441帧已在原主机完成原字闭合，原归档身份单独保留；本地文件和远端归档不混称同一存储副本。两次正常Colab CPU评估遇到认证锁，Kaggle正常评估未就绪后，使用HeptaRuntime配置主机上的有界CPU执行，未伪称Colab产物。

数值infeasible本身没有给出精确证明。随后保存行审计发现286页18,251行中3,517行新增列全零，全部无原单行障碍；其余14,734行非零。这个0新点积、模型、求解器和候选的结果保留，排除的是单个零新增列直接矛盾的解释。[原零列诊断的后续接合](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v90_6016/neuron_dual_v91/RESULT_REPORT_ZH.md)

V91已从两个实际原行得到λ=(1/2,1/2)，新增列精确相消λᵀC=0，而原RHS加权和0.037878576237390195>0；两行都没有strict标记。因此，在固定原R3 Q和这八个语义槽的合同下，**任意实数幅度的z都不可能同时满足原目标**，不是只排除h=1或F32网格，也不是guard／tie造成的伪矛盾。一次数值寻找后以保存有理数核验，CPU约0.6384秒、wall0.8436秒；没有新模型或候选。这项限定族不可行结论不能推广成所有状态表示、Reset或全部网络架构都不可修复。[精确两行见证与范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v90_6016/neuron_dual_v91/RESULT_REPORT_ZH.md)

V92将相同两行绑定回原147维Q，d=A₁+A₂的96个非零项只落在WAIT和READ各48个权重，两个偏置及REPAIR块均为零。它们是任务动作，不是交易Call／Put；两状态五个tap相同不意味着完整原表示相同。仅改这些偏置或REPAIR不能解除这一见证，局部最小Q变化下界也不是完整可行解。[原行、支持与原中心边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v90_6016/neuron_two_row_v92/RESULT_REPORT_ZH.md)

V93进一步把旧99行见证与当前335输入、99原行和λ逐字绑定：旧见证消去A，z=0时任意q均不可能完成同一完整目标；新见证消去C，固定原q时任意z也不可能。后继必须联合修改Q与八槽，不能再派一个已知无法通过全部原目标的q-only实验。按真实P196中心、固定B49和共享平方预算16计算，两个见证给出的合并必要成本0.0011546722397541148<16；原Q盒在d方向的支持5.200935006586885高于2^-20。它们仅没有排除联合域，**不是联合可行点、实际候选成本或可花掉的余量**。其他原行、盒、F32可存值和Actor仍待验证。唯一预算运算CPU约0.0964秒，0模型／求解器／候选，失败的首版字节binder也完整保留。[联合必要界与两份见证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v90_6016/neuron_joint_v93/RESULT_REPORT_ZH.md)

### 联合 Q147＋八槽：真实上限返回仍未给出可行点

V94正常Colab执行在科学worker前的映像身份检查拒绝，0 LP／Actor，原任务正常收取并释放。独立V95配置主机载体保持同一科学定义，实际构造18,561行、311列，唯一HiGHS-ds调用达到原maxiter=1000，返回status=1、nit=1000、x=null。没有RN32候选、后继B或模型质量结果。这不是不可行证明，也没有追加迭代改写原返回。

核心CPU3.157432673秒、wall3.835993130秒；原子进程CPU3.58308681秒、wall4.319035394秒。37件完整原文件、32科学工件及全部帧已逐字取回；公开报告只投影源码与汇总，完整状态、矩阵及参数保留私包。下一步先做保持物理坐标和原P196中心预算的等价缩放、消元与初始化分析。该参数族与上面的E6量化修复不同，不能相互替代成功状态。[原结果、来源及静态后继](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v92_6016/neuron_joint_q8_v95/RESULT_REPORT_ZH.md)

### Belief与Continuation贡献应按上界分解

主分支177世界实验固定Belief终端排序，放宽Continuation至任意逐状态控制。总C−E6均值缺口为0.116499／0.122485；固定终端排序导致的必留缺口为0.006861／0.007630，占5.89%／6.23%；其余约0.109638／0.114855仍是Continuation放宽空间。只改Q不能消除全部缺口，但多数缺口也不能全推给Belief。该分解是策略空间上界，未证明147维头能实现它。[固定Belief结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a464d36b5caf5d6e3ac2f9697a2e714301f60ac4/research/wsp_frozen_belief_ceiling_20261222_a467/RESULT.zh.md)

全局hinge门在76,984状态上排除2280个仅均值安全、但尾部不安全的动作，仍保留30,012个非父动作。这给出了下一步可实现性问题的目标动作集；它本身不是一组已找到的权重。[原动作门结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a464d36b5caf5d6e3ac2f9697a2e714301f60ac4/research/wsp_global_hinge_action_gate_20261221_0b80/actual_development177/REPORT_ZH.md)

## 五、用解析结构给编辑规划建立正确的价值目标

### 联合表示／Reset修改不能只用父策略占用评价

在共同有限状态空间、适当吸收条件下，令父价值V满足V=r+PV，候选初始分布μ′、核P′、即时奖励r′，候选访问量d′=μ′(I−P′)⁻¹，则

\[
J′-J=(\mu′-\mu)V+d′(r′+P′V-V).
\]

它显式包含初始表示变化、候选访问和转移变化。若只用父d或删去(P′−P)V，Reset频率、状态路由和后续动作造成的影响会漏算。候选可能选择父策略未选过的动作，因此需要相应反事实价值定义，不能用缺失值当零。

无限状态时，“几乎必然停止且平均停止时间有限”仍不够。我们保留了一个严格反例：父在状态n立即支付2ⁿ；候选一半进入n+1、一半零支付退出。候选平均步数有限、局部残差为零，但跨核末项不消失，直接套用上述无限和恒等式会出错。足够条件包括横截项μ′P′^T|V|→0与绝对可积性；带权界|V|≤Cw、E[|真实单步支付Y′| |x]≤Mw、P′w≤βw、β<1、μ′w有限可保证它们。仅约束条件均值|r′|不能保证随机支付绝对可积，修订稿另给出正负2ⁿ终止支付的反例。[完整推导与独审修正](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/math/JOINT_STATE_RESET_NDU_DERIVATION_ZH.md)

截断预算也要由余项决定。两个精确几何Reset例子的最小合格T为40与1449，T−1均不合格；该差异来自持续概率，不是随意选择实验时长。[原始有理数资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/math/RESET_TRUNCATION_AND_VERIFICATION_BUDGET_ZH.md)

### pooled CVaR只使用一个全局阈值

净兑现支付R已经包含任务费用，调用价格c另计。对损失−R，定义

\[
F_\eta(\pi)=\mathbb E_\pi\left[R-\frac{\kappa}{1-\alpha}(-R-\eta)_+\right]-\kappa\eta-c\mathbb E_\pi C,
\qquad J(\pi)=\sup_\eta F_\eta(\pi).
\]

多个世界必须使用相同η再池化。固定父近优η时，可以用候选的F_η变化给J变化下界，但必须扣除父η误差以及近似／截断误差。逐世界分别优化CVaR后平均，得到的是另一目标。

305世界STOP包络已否定“提高κ即可挽救现有候选”。两世界精确oracle也显示若干冻结价格下立即STOP最优。因此，若业务要求完成任务，应事先声明完成率ρ与调用预算B，不能在看到候选失败后改变目标。

### 新结果：完成约束、全局η与影子价格的正确顺序

有限DAG上把时间和累计费用增广入状态，以x(z,a)表示动作访问量、y(t)表示终点概率；流守恒、完成率Σq_ty(t)≥ρ、调用预算Σk(z,a)x(z,a)≤B构成紧多面体。固定η后的F_η线性，故可枚举全部可达终点损失结点，每个结点解一个LP。共享权重和不可观察世界身份还会进一步限制可行域，策略LP只给相应上界。

正确对偶顺序是`max_η min_λ,ν`。新增精确反例显示，若先找统一预算对偶价格再最大化η，可能把真实最优1/2高估成1。另一个例子要求半数任务完成后，最优半STOP半SAFE得到J=−1/16，原无约束STOP仍为0；满足新完成要求不能被包装为提高了原目标。

一次冻结的纯Fraction资格覆盖324组合，216可行、108预算不可行，672个顶点hinge等式与253个网格点全部通过；0模型、0梯度、0外部求解器，CPU约0.298秒。这验证有限数学实例，没有改变真实模型的负结果。[完整推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/math/COVERAGE_CONSTRAINED_POOLED_NDU_ZH.md)、[实际资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/math/COVERAGE_QUALIFICATION_RESULT_ZH.md)

此前主分支12个三约束设置同时限制收益、完成率及调用，最大有理上下界差4.484×10^-17，但低风险系数的某些混合仍使CVaR高于父；这暴露了风险上限必须单列的具体缺口。[实际图参考解](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016/main_2ff/INTEGRATION_FINDINGS_ZH.md)

固定781e41已将总体CVaR上限加入第四个硬约束。两个开发世界、两种法则、κ∈{0,0.25,1}与c∈{0,0.01}的12个问题全部达到预先1e−9容差，最大上下界差约1.96646×10^-17。低风险learned实例均值从0.162340338升至0.223679826，调用从5.5降至1.497905024，完成率1，总体CVaR保持1.05；κ=1时可通过一次Call／Put终端完成，并非立即STOP。[四硬约束实际参考解](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v90_6016/latest_main_781e41/INTEGRATION_FINDINGS_ZH.md)

该算法含Phase I和完整定价，实际18,366次DP、151,390个精确基本方程，CPU188.6036秒、并行wall95.5327秒。它允许在有限策略轨迹层混合，基本解至多五个确定策略；平均网络权重不等于这种策略混合，两种法则分别求最优也不等于一组共享权重已通过两种法则。它闭合的是这组有限问题的风险上限，实际权重承载、不可观测法则身份与生产成本仍开放。

对过滤器压缩为权重，本轮进一步推导候选访问加权下界：父收益优势减候选运行费用残差，再减κ/尾质量乘共同阈值hinge残差。它计量近似承载误差，不以全状态动作准确率代替根价值。Reset、表示或法则改变须重新绑定核与值函数。[完整推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016/math/SAFE_POLICY_TO_WEIGHT_OBJECTIVE_ZH.md)

### 用反例决定结构增量，保留真实预算中心

对原线性比较Aq+Cz≥b，若λᵀC=0，所有候选必须满足dᵀδq≥ρ，d=Aᵀλ；固定对称正定度量H且d≠0时，单见证最小平方成本为max(0,ρ)²/(dᵀH⁻¹d)。受保护子空间还要把H⁻¹投影到允许方向，投影后分母为零且ρ>0时，该支持无法修复。这个计算用于排除无效支持和给出必要成本，不能替代全部约束求解。旧99行与新两行分别要求两个不相交块变化，预算必须统一记作‖q−p_Q‖²+‖B_R3−p_B‖²+‖z‖²，不能重新以R3为免费中心。联合点还需原有向盒、F32存储和真实Actor检验。[完整容量修复推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v90_6016/math/WITNESS_GUIDED_CAPACITY_REPAIR_ZH.md)

## 六、HeptaRuntime原生子系统：复用已有页核，闭合来源与质量链

REA在本项目中指Reverse Engineer Anything式的证据驱动逆向工作流：检查工件、提出可证伪假说、定位支持、执行干预、验证与恢复。它不是凭参数名字就能解释全部电路的保证。合适的WSP接口需要保留完整checkpoint身份、算子与tensor映射、实际观察、可实现性约束、参数原字、质量规则和原任务来源。

```mermaid
flowchart TD
  A[固定检查点与状态] --> B[算子和参数映射]
  B --> C[约束规划与可实现性]
  C --> D[隔离候选与完整写集]
  D --> E[实际模型及全局价值验证]
  E --> F{冻结质量门}
  F -->|通过| G[整体版本发布]
  F -->|失败| H[保留父版本及逆工件]
```

上图是目标闭环，各层当前状态必须分别看待。现有HIA scalar/page核已经能做原字、finite和页快照检查；Python整对象owner已有写集预留、候选隔离、完整head CAS与逆向机制。新Rust支线则接合完整safetensors容器与同一controller保留的正常HIA执行来源。[a467复用审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016/HIA_reuse/REUSE_REVIEW_ZH.md)

| 层次 | 已有实质能力 | 仍需闭合 |
|---|---|---|
| 原字与页核 | F32 scalar／V9页核及V10 typed F64，精确旧字、finite及完整页检查 | 同实际worker ABI、租约及模型质量继续接合 |
| 整写集owner | V9完成16364 B研究safetensors、3072字、3＋3原生页与整体费用预留 | 同一完整对象已通过正逆；生产条件采用与异常边界继续验证 |
| Rust来源接合 | V6构建与V8一字接合保留；V9在固定catalog新建正常代码租约 | 不复制旧owner；整笔页事务为HIA页核＋Python控制层 |
| 科学质量 | 已有冻结E3／Adam、Neuron原结果、解析预算与两规律价值工具 | 相同实际写回候选的模型及NDU验收 |
| 自动采用／恢复 | 不可变产物及逆工件已有分层资格 | live指针、未知状态和生产质量的完整联合资格 |

### 已发生的真实接合失败及修复方向

V4真实构建产物为123,485,424 B，18项测试通过，build wall464.068秒。随后原一字生命周期在CANDIDATE检查处以exit2停止：发生namespace1、artifact4、context1、candidate1，尚未verify、emit、evaluate或native patch，模型调用为0。旧来源与配置保持不变，失败没有重派。

实际worker canonical Core为2338 B，SHA `31afe1d55126f2d73348332b9592449cc01e994e70e9b83ea413c0fe23ee9f9d`；历史导出文件为2339 B，SHA `54c2d8e8d0d84e98e46b0a1ca93c6943fd6d67e8f82d2cadeb690882e1dd447d`。两者JSON相同，字节差恰为末尾LF。错误是把导出文件摘要当作执行Core身份。后继修订需显式绑定正确对象并拒绝错误身份，保留两个原对象；不能通过通用strip或接受任意双摘要绕过来源合同。

后继V5只修正canonical身份并完成构建，15/15针对性测试通过，build wall474.554秒。真实一字生命周期越过Core身份，在第一次hia_verify返回时被provider拒绝，wall34.8099秒、exit2；0emit、evaluate、patch和模型。原worker exit0、Core admission proved，完整4,481 B报告已取回。固定旧producer从不发native_selection_sha256，而新provider要求包括明确absence在内的精确摘要。后续准备以来源、完整profile和版本闭集限定旧协议适配；不删除现代校验、不填默认值、不改已装producer。[V5构建](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016/HIA_build_v5/README_ZH.md)、[V5实际失败](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016/HIA_failures/v5/FAILURE_REPORT_ZH.md)

V6沿固定来源限定旧proof适配，13/13测试通过。真实生命周期已经执行原HIA评价，但客户端未创建evidence父目录，写回失败，参数调用仍0；V7只续接同一owner，原measurements读取异步accepted，而客户端错误要求同步返回，再以exit 2停止，没有重评或patch。两个失败及其实际成本都保留。[V6构建与V7/V8沿革](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v90_6016/native_hia/owner_join_v7_v8/README_HIA_OWNER_JOIN_ZH.md)

V8只观察原read job并续接相同owner，正常返回完整measurement、原receipt和费用证据，完成1次inspect、1次patch、2次status和1次restore。父safetensors与候选／逆工件均16364 B，逐字核对只在936、937、938三个字节发生预期变化，完整逆文件等于原父。V8 wall9.637261秒，三段驱动活跃wall合计66.943965秒；这不是包含所有等待、研发和先前构建的总费用。整个链0模型调用，未进行新的evaluate或生产权重发布。[同owner一字与完整逆工件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v90_6016/native_hia/owner_join_v7_v8/README_HIA_OWNER_JOIN_ZH.md)

该成功绑定的是legacy_evaluation_entry_v1，并非selected-release lease；对应catalog、worker、backend与完整请求身份均核对，不能迁移别的catalog的owner。单一F32存储字的机械变更通过，不代表effective BA或行为质量通过。V8记录保留UNQUALIFIED_PARTIAL_EDIT、NO_SCIENTIFIC_EVALUATION，其本身没有完整3072资格或生产采用；下面V9是独立的完整写集后继。

### V9：完整3072写集已实际通过

唯一实际生命周期在同一新代码租约及累计费用合同下运行3页正向、3页逆向，每页1024字。原16,364 B父工件SHA为4b519b1b…99b306，候选等于冻结V80解析目标d13f6170…ae8ae，逆件逐字恢复父工件；头部、其他tensor及非目标区保持。host资格12/12通过，正式代码准入另有2次native＋2次VM，参数阶段为6次native；没有模型或训练调用。wall5.200061917秒，父CPU1.694504760秒、子user/system为1.256573/0.134378秒。[完整运行及范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v91_6016/native_hia/whole_container_v9/README_3072_WHOLE_TRANSACTION_ZH.md)

103件原运行工件共3,122,086 B已完整取回；保存字审查核验六页合计6,144个正逆输出字、完整候选、逆件、非编辑区、原租约与费用。部分文本批读超限和3件本地末字节保存错误从原RPC原字恢复，坏副本及更正保留，未重跑参数操作。storage-factor预算通过；effective BA预算及quality字段仍为false。活动父件没有被采纳替换；本次完成的是不可变候选、逆工件及owner状态恢复。[原字核验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v91_6016/native_hia/whole_container_v9/actual/RETENTION_BYTE_VERIFICATION.json)

### V10：完整147个F64参数原生正逆已通过

新的typed F64生命周期沿原target_012成功点处理147个Q参数，保持原E6半径和整件模型合同。唯一实际事务完成一次原生正向、一次原生逆向；完整候选等于原冻结F64模型，逆件逐字等于172,222 B原父工件，最终generation0／epoch2、租约释放。正式代码准入另有2次native＋2次VM，不与2次参数调用混计。

事务wall2.738549279秒，父CPU1.248551551秒，child user/system为0.459663／0.0755秒。原页测量的两次参数调用CPU合计98,170,999ns、wall101,918,284ns；2秒为保守native收费上限，不是实测耗时。97件原工件共2,720,203 B及294个正逆F64字已完整取回核验；after-only审查没有模型调用。

V10是旧F64候选的参数正逆资格，不是本轮新RN32候选的质量事务。精确范数、完整模型owner与累计费用控制仍由Python宿主承担；原生HIA执行原字、finite与CAS检查。实际quality字段和fresh_runtime_equivalence仍为false。V11已完成真实写回候选的新Actor／PMF与同owner失败inverse，见开头新结果。[源码、原终态与97件证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v92_6016/native_hia/f64_v10/README_F64_NATIVE_TRANSACTION_ZH.md)

### HIA原生化的准确边界

a467的页核与原字核为HIA；全对象owner仍有Python宿主，Rust支线提供容器和来源事务。`scalar_batch`在原实现中明确是prototype host extension，不能假装现成注册MCP。不同安装catalog、worker和backend之间不能复制旧lease或owner记录。

最终整体参数发布应一次绑定完整父文件、header、tensor偏移、唯一有序写集、页输入输出和目标全文件；全部页及非编辑区通过后才允许整体版本改变。实际quality validator必须读取同一候选的推理／PMF证据。当前storage-factor范数、effective BA预算、行为质量三个状态分别保留，任何一个未知都不能由Agent填写true来代替验证。

已实现的正常逆工件或Python finally恢复，不等于断电、kill、并发服务下的原子生产回滚。当前研究产物不自动改变Pocket4生产权重或交易控制。

## 七、Blocker沿革与后续路径（最新状态见V93节）

| Blocker／已闭合子项 | 实际证据与边界 | 当前具体推进 |
|---|---|---|
| E3八子集机制 | 全8臂完成、478项独审通过，三阶协同与Arrow二阶退化可复核 | 此项消融已闭合；新未曝光样本及等信息训练比较另行冻结 |
| E3跨格式质量 | 原候选Arrow4→2，未获采用 | 原失败不由诊断覆盖；下一候选需独立协议 |
| Q147存储缺陷 | 新RN32保存候选恢复354完整PMF、双法则BAD=0 | 固定开发分布下闭合；整网F32与未见世界另验 |
| 联合表示与Q | 互补精确见证仍在，唯一联合LP达到迭代上限 | 等价预处理、原中心预算和实际端点验证；尚无可行点 |
| 状态／Reset／Belief | Belief约6%策略上界缺口、候选路径敏感 | 按反例区分观测别名、终端排序和Continuation可实现性 |
| 全局NDU与训练对照 | 原PMF已给出双法则共同风险／价格线 | 真实费用、完成条件、共享权重最优性与泛化仍开放 |
| 完整F32/F64原生正逆 | V9完整3072字、V10完整147字均已实际通过 | 参数研究工件正逆闭合；宿主质量与全套HIA原生仍需继续 |
| 同事务实际质量及失败恢复 | V11新鲜Actor/PMF已执行，正/负质量及自动inverse通过 | 同owner限定研究环节闭合；全套数学原生化与生产故障条件继续 |
| 资源通路 | D8已在正常Colab完成；Kaggle失败、4060失败均保留 | 后继优先正常云资源，固定实际映像和费用 |
| Pocket4生产能力 | 最新只读状态为训练暂停，现有研究族语义不同 | 研究副本通过后才能评价真正前瞻质量；未改交易控制 |

“闭合”要求可核验的合格候选、限定范围的不可行证明或已修复实现缺陷。资源阻塞、计划和长作业本身不等于研究目标完成。

## 八、交付与复核入口

上一轮V92交付Q147余量修复与Actor／PMF结果公开投影、精确NDU对照、八子集Colab原记录和独立审计、HIA F64原生正逆、联合LP上限返回、最新原始论文阅读及全部失败费用。各支线以实际原件及SHA绑定，未用新运行替代丢失历史。[V92结果目录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v92_6016/README.md)

上一轮V91交付三端点精度消融、45状态完整权重分差、35世界两种价值差分分解、精确NDU费用阈值、独立整数舍入核验与图表；另交付HIA V9完整3072字原生正逆的源码、原终态、六页费用及逐字证据。精度199件与因果41件原工件均有完整归档。短暂工作区断连恢复后，原报告、派生结果和HIA清单仍匹配原身份，没有重跑模型来重建历史。[本轮精度报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v91_6016/precision/PRECISION_CAUSAL_REPORT_ZH.md) [本轮HIA报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v91_6016/native_hia/whole_container_v9/README_3072_WHOLE_TRANSACTION_ZH.md)

上一轮V90增量包含Pocket4最新只读摘要、主分支781e41的147共享权重／四约束NDU／新训练对照整合、1138件实际checkpoint存储审计、V91至V93的精确见证和联合必要界、容量修复推导、新主要来源和表格197项重算、HIA V6/V7失败与V8同owner成功，以及D8私有环境两次真实失败的最小公开投影。来源保留固定提交及原字节身份；没有新增D8完成臂或生产采用声明。[本版最新主分支证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v90_6016/latest_main_781e41/INTEGRATION_FINDINGS_ZH.md)

上一轮[V89增量](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v89_6016)包含真实保存响应最小秩结果、语义atlas、零列诊断、原B后验跨格式描述、D8未执行状态及固定源、最新主分支11件原件、两项新推导、新论文主要来源、V4/V5真实失败、V5构建及最终数学独审。它没有新增成功模型或生产采用声明。

主要原件集中在[V88交付目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v88_6016)：新GPT B的32件科学原输出与审计、直接对照的全部评分和成本、固定作者记录重算、Pocket4本轮公共摘要、联合Reset与完成约束推导、有限精确结果、主分支来源索引、HIA V3/V4最小构建复现包及失败沿革。C82完整原归档继续引用既有Git版本，不重复制造另一份“原始实验”；比较所需9件原输入另有精确字节投影。

临时环境重建造成的丢失已显式区分：B原科学工件由同一原ZIP逐字恢复；新离线审计标为v2；根比较恢复旧两项已观测耗时字段后匹配原完整SHA，新的重算计时另存；新生成SVG保留新身份。没有重新运行模型来冒充旧记录恢复，也没有删去失败或负结果。

公开SCAN历史五个强训练臂累计3000次更新、40个checkpoint选回父模型的结果保留。固定781e41新增2000条语法监督，两次各300步Adam、八次开发查询后选中学习率0.001的step300，组合集达到2556/2568，旧任务952/1000；原父分别0/2568和996/1000，旧257字WSP重放为2563/2568及996/1000。训练不再完全失败，但存在旧任务回退，且757,862个F32字改变；新数据、支持容量与已有测试曝光使它不构成同信息／同参数支持／同发现成本比较。684条训练／测试交集都正确，剩余1884条中1872条正确也已曝光，不能重命名为新盲测。新增训练CPU5875.2987秒、并行wall2948.0609秒；只用257支持训练的后继消融在该固定版本仍未完成；f916现已完成2526/2568且旧任务996/1000，见开头新结果。[新语法训练原结果及限制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v90_6016/latest_main_781e41/INTEGRATION_FINDINGS_ZH.md)

本研究当前支持的工程方向是：用解析结构和精确可实现性预检减少无效训练，让GPT生成可审查的局部编辑程序，并以真实行为、候选路径和全局价值来裁决。进一步的普遍能力提升、自主定位全部电路、最优共享权重及端到端成本优势，仍需要后续实际结果支持。
