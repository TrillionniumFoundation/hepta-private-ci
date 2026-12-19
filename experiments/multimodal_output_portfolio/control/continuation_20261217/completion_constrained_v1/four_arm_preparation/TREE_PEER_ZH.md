# A+B 完成约束与固定 μ 内容门：独立静态审阅
## 1. 身份、范围与结论
本审阅绑定最终准备包 89840edd4723c23ea34cce53ff6cd0f3a5d5903d；未运行候选、AST/import、模型、RNG、oracle、H 或 Git ref 操作。
完整阅读 tree a7a224d1490d709f61f760cd1213bbcb05403793（359 行／18,204 B）、worker 0060823f7dfd25f9e9af89a942f0e983f0ba6d45（478 行／24,859 B）、50 行合同 e52b94b529adc54d12bb1786e21e0be55c67a593、预算 6c8639b4b3b3b320f4c4d9069cadad35aca83e4f 与五科学源 manifest 54c39e6cf8e066530d71a90f7e403100a1ac86f4。
新 codec 1e6ede5207f0a41ab642e5d551460e025e1b5f97 沿本人已封 7a2467192fcd683d90aeeffc193372c477a4c95f；本轮再读调用、feedback/quality/fee。模型91620b4及严格参考e51a06原字重新取回核身份，未声称重新审查所有旧数学实现。
对旧 tree15d0c6b38aeb922751cbaf5d9e2ab8a167adfa16 的4块、旧 worker f6e0d6c34c785af1c5bcb9ad8aa2d7ff1f9f60cb 的13替换逐处唯一、正反逐字相同；oracle9个窄替换也独立恢复完整新主体。
本范围未发现静态阻断。父门、stage、正常请求及资源接口的主审由 repo_audit_v2 另交；本报告不替代其完整父进程/运行环境审阅，不声明新阶段已准入或完成。
## 2. 合法动作、失败概率与实际公开信息
legal_actions 仅由请求mask、当前已解码payload完成位和remaining构造；target、视频ID、split、隐藏innovation不入菜单。请求固定四个1；remaining为真实整数0..2，非终端空菜单拒绝。
integer_policy 在合法A内对实际F32概率精确Fraction归一。先给每个合法动作1，再分配16−|A|的largest remainder；非法动作0、合法至少1、总和16，平局最小动作ID。余量非负且小于|A|，故取order前left项足够。
叶质量不参与行动。初始4次实际emit/decode之后确定STOP资格；refine后只把实际bytes解码feedback、旧h、公开action/预算/mask交advance。whole-head finite门保留，UTF8行访问是lazy，没有以target补输出。
每树仍有1+8+64=73条规范路径、76份实际payload、9节点。STOP计数64k，单refine后STOP为2kℓ，两refine为kℓ；各层count和16给总1024，八context混合总8192。
未完成H=2叶保留原count，net reward固定−1；fee仍另列，不能再从−1二次扣费。提前非法STOP只允许count0。strict_batch仅去零count，全部正质量失败留在8192总质量内。
Q32 reward仍在[−1,1]；失败−1在oracle共同指数中心−1下给u=0，未绕开exp定义域。代码中的同公开history检查同时比较实际h、policy词、counts、合法菜单和完成位。
这证明静态分布记账，不表示新执行中已观察到正概率失败。固定有限heads与合法codec正常输出时可全部完成；泛化到任意缺模态或任意外部decoder不由本次固定bank推出。
## 3. T_(16,A) 与固定生成器界
对非空合法A，写n_a=1+m_a，m_a≥0且Σm=16−|A|。线性最小值将余量全置最小Q，故T=(Σ_A Q+(16−|A|)min_A Q)/16。该映射坐标单调，分别代入有序上下Q得到有序上下界。
代码按实际完整bytes history分组，同history必须同A；同初始公开组内context等权，两次innovation各等权。条件成员数/(2×初始成员数)恰是给定第一动作后的观察概率；初始group权重成员数/8。
零概率反事实分支仍构造并供固定μ使用，根与下一节点的T只消费各自合法A；不能把非法动作的低Q计入最小值。
最终lower是合法dyadic全公开history放松的partition下界，upper是实际候选counts的partition上界。0<lower≤upper≤1检查、log方向及2^-32对两次Q32误差的补偿沿原定义正确。
该oracle允许完整bytes历史而共享NN只看到压缩h，故是上界用途的策略类放松；并非共享网络最优、生成器外层全局最优、有限bank之外总体保证。
## 4. B 与真实 worker 接线
μ事前固定8 train contexts×73规范路径均匀权重1/584。content_summary 遍历全部末端四payload的实际decoded quality，非法/零count路径不删、policy counts不进均值，检查相同规范路径SHA与四请求。
worker仅在batch构造及评价结束后附context_ids；old/new gate核同cohort顺序、路径、分母和schema。四项quality都是Fraction，阈值实际固定0且各gain严格>0，不声称已配置正数δ_m的最小改善。
候选全部584规范路径须结构完成；三个gated臂以原严格CE门与B之交commit。joint_ungated仍无条件commit并保存两门结果，合同已明确不把该控制臂当内容门通过。
hold保留旧checkpoint与旧content，所有16提案在实际评价前保存完整权重。相同确定性提案在后续hold轮可能重复，代码不额外换样本/步长/随机数或自动续轮。
若仅改policy独占参数而全部shared-state/head/codec/path输入不变，各路径actual bytes与固定μ四均值相同，所以严格四增量门必失败。共享参数改变h/heads不满足此前提。
8 eval在训练选择结束之后做同μ报告、CE与oracle，未回流选checkpoint。代表媒体仍按最高count/源序选，不能用代表成功替代全部路径质量。
结构UTF8非空允许NUL/空白/无意义内容，不证明自然语义。原soft surrogate、model/propose未改；离散byte/计数边界仍不具本文未证明的精确可微梯度，可能所有gated proposal都hold。
## 5. 成本、原件与验收边界
独立核静态整数：224树、17,024头/解码、2,016policy、16,352规范叶、17完整checkpoint共56,244,364B；新增28内容摘要与16门、65,408模态加法。这些只涵盖已列结构，不把surrogate反传等算成零。
合同保原600s外层/576子窗、CPU480/481、1GiB、单CPU、96MiB；485子文件加5父件成功490。100,104,332B子cap和加524,288B父reserve共100,628,620B，距96MiB余34,676B。
新content_gate≤4096 B嵌原decision/verification，tree新增字段也受原单件cap；不添加文件、截断原件或扩大上限。有限循环计数不证明600s或内存足够；精确单件大小和实际资源仍须真实运行核。
17,024份counterfactual bytes未全保存，只保tree的SHA/feedback/质量及128代表原件，故外部收件不能独立重评分全部路径；梯度仅摘要而非完整数组。
以上61项纯文本/身份/结构计数核对单独归档，不是科学执行检查；ROOT已有UTF8微性质事实也不能代替新整阶段。
