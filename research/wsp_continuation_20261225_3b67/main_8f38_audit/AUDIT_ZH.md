# main a2ec74e → 8f38e21：独立增量审读

## 结论和覆盖

可以原样保留本批研究源码与已保存结果；未发现会推翻其明确限定结论的数学或实现阻断。它们尚不能解释成实际模型已改善、所有风险法则下已全局最优或统一失败保全已经闭合。

固定比较 a2ec74eec54f9f2f5802e7535e8ba8601e2988ea → 8f38e21f94aad4998029ab62bdd93347d897daac，含 cdb7265d 与 8f38 两提交。全部73路径位于 research/wsp_continuation_20261225_3b67：72新增、README一处修改，共2,062,042 B。逐文件重算Git blob/SHA256/字节数，全部一致、mode100644。已完整静态审读17个Python（含重复reference计4490行）、19份Markdown；28JSON全解析，另读CSV/日志/许可、查看PNG。没有导入科学代码、打开私有数组/概率ZIP或重跑模型。

独立只读核算公开保存的276个eta分类、45方法/模型列的450类别计数、721点统计、90迁移配对差值，均一致；0bootstrap/LP/DP/PMF/模型。首次自己的eta读取器误将对象当字符串而exit1，原源/原结果保留；V2仅按{ordinal,eta}取值，未改科学源。完整覆盖与边界见REVIEW.json、READONLY_PUBLIC_RECONCILIATION_V2.json。

## 实质结果及尚未闭合的范围

| 分片 | 已保存证据支持的结论 | 不支持的推广 |
|---|---|---|
| ACT64无界响应 | 固定64特征、原非零反对称B、PRICE理想响应保持后仅4维ACT响应；三个系统各五行精确Farkas证书 | 不排除部分改善、不同可编辑支持或实际F32其他行为 |
| Full256 anchor | 原72×256缓存满秩72，保护PRICE32后ACT自由响应40；三个预定等式anchor有精确解 | 不等于原预算可行、实际F32采用或新输入泛化 |
| 双law eta1 LP | 原五个终端缺陷保留，公共Markov策略固定eta=(1,1)增益在[0,305463/2^64] | 不是精确零或全CVaR/all-eta不可能性 |
| All-eta只读映射 | primary仅eta1不能被排除，secondary仍192阈值 | 其余191个双law组合尚无本轮新证书 |
| Diagnosis记录复算 | 公开原计数、配对点值及bootstrap输出可核对 | 没有重新运行模型编辑、BP、训练或新holdout |

ACT64源码保留raw的弱/严格不等式，inner/outer阈值与覆盖；数值solver状态不充当证明，精确非负对偶、零stationarity与正RHS才接受。三次LP、93次支持小系统、六个点检查均有原记录。原坐标审计所给PRICE漂移是ACT logit-gap必要变化，不是价格预测损失或最小可行预算。公开投影不含私有完整五行见证，本次没有假称再次核完原数组证明。

Full256使用原已有隐藏特征，只扩大head编辑支持。正定整数Gram一次分解三RHS，独立残差、行空间与范数恒等式对应指定等式最小增量。三个anchor的head增量约59,673.72、32,918.42、77,438.72；三组两参考的六个理想距离都远超旧层门0.005。大anchor范数不证明所有分类解都必须这么大。123零/常数列仅属于72行缓存。截距仍是已舍入base logits之差；新256dot不能直接继承d≤64机器界或补零NOOP。没有新F32参数、原norm/global门或模型前向。

双law矩阵保留437边中的5个非零终端缺陷：1453占用、15分配与自由tau，401等式39不等式。L11的2D/40D/12D收紧符号正确；gain对偶归一严格处理自由列，非负列用sum(x,z)≤8修补。HiGHS两次各105迭代及70/80个小系数忽略警告均保留；精确矩阵复核与约1.6568e-14修补成本承担接受依据。唯一候选全396行SUBMIT0、两law实际增益0、root修补lambda1。实际图PMF各一次，final为解析混合。该混合保持公共Markov类依赖基线立即终止，不能推广到任意两持续策略。

这里目标mean−CVaR95/4−calls/100不是另一条隐式神经NDU/连续Merton问题。只读映射核出84项因eta>cap排除、191项因primary上界排除（其中184个数值未解决），仅ordinal184 eta1保留；268个继承Bellman上界、8个修补对偶来源清楚。显示1.05的风险预算保留其原精确分数，未替换成21/20。secondary仍192项，未来dual变换设计不算已执行。

## Diagnosis的分母、统计和成本

上游FabSchmeiss/FromDiagnosisToRepair固定76a4b00513e4d1abb55794efd6617ce3dbd22168：82文件13,082,061 B含47个checkpoint路径。原程序哈希但未反序列化；Apache-2.0许可与清单吻合。本审计未独立下载全部上游原件，只核现存公开记录。

原两入口exit0；4000次bootstrap、seed20261207和同图像跨方法/模型配对固定，721行点表与21行种子表逐字节相同。本次没有再次bootstrap，而是从公开类别计数核全部721点。629会话、147接受、133已记录held-out成功、220缺失字段不能混成同一分母；581已评估变化中571输出层，147接受中146输出层；共享source的会话不是独立新训练。

九模型BA平均增益为Astra3.594450pp、单行Adam3.600680pp、解析局部阻尼3.517586pp、约束阻尼3.347935pp。Astra−Adam配对95%区间含0；仅条件于已有checkpoint/图像，不覆盖训练种子、编辑会话或新分布。all-nine是3个MNIST+6个Fashion模型平均，非两个数据集等权。

迁移约束validation selector平均略高于Adam、13/15成功；同菜单repair-only却0/15验证通过、部署增益0。15source共享数据集/种子初始化，不能提供15独立试验的p值。约1.118秒是记录复算，不是编辑或BP成本；本增量没有新增LLM forward、编辑会话、训练或holdout。

## 保全缺口与原样集成

已完成原件不因此失效，但三处源码不足以保证所有已返回值立即持久化：

- act64_unbounded_response/SOURCE.py在内存SOLVER_RETURNS保留solver返回，最终RESULT才落盘，write无fsync；硬杀可丢已返回内容。
- act_full256_anchor/SOURCE.py全部anchor及guard之后才写ANCHORS，后续失败可丢先前完成见证。
- two_law_eta1_lp/run.py实际PMF返回后先算指标，final还先过恒等式/预算断言，再保存原子；会有完成计数与返回原件之间的窗口。

Diagnosis直接stdout/stderr文件保留了输出，不同于丢弃capture buffer；但timed_out/returncode=null不证明全部后代终态。原两个子进程均成功，不能用此扩大故障覆盖。若未来修补，应独立维护版本，不重跑旧成功实验覆盖原件。

本批公开ACT协议明确不可直接当原私有协议执行；原数组/证书和双law私有矩阵/Fraction字典没有在本审计打开。我们审源逻辑与公开记录，不冒称再次验证私有原实例。README新增pipe行被空行与原表分开，仅是展示问题。

GIT_OVERLAY_EXISTING_BLOBS.json含73个可复用现成blob。头tree b56640e74217db3e2916c16387f448171910fb01，WSP subtree f20b4bcc26fed1e204fe7c803d11401c3f83ea95。根应叠加路径并检查并发碰撞，不整棵替换而删除其它研究目录。README基线blob d61e57fe715fe8e407b10f7f81c05154ef9c0102、目标2beead81ff03b81efe23f465ec04976ba47144f7。575668 B公开点表应复用eb48ed18615554cb1ee3aa3f8c88c6f8223e72e5，而非再次走512000 B新blob门。

本次没有改被审源码、结果或远端ref，没有声明全仓CI或生产门通过。实际全模态质量、159网络可实现性、全法则最优性和生产采用仍需各自证据。

## 固定来源

全部源与结果：[8f38e21不可变目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8f38e21f94aad4998029ab62bdd93347d897daac/research/wsp_continuation_20261225_3b67)。各结论分别对应act64_unbounded_response、act_full256_anchor、two_law_eta1_lp、all_eta_readonly_screen、diagnosis_record_replay五目录。完整逐文件SHA、审读方式、只读计算和限制均在同包REVIEW.json与BLOB_MANIFEST.json；源报告与本审计意见分开保存。
