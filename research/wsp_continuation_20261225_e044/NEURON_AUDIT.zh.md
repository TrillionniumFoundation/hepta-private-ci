# 真实 E6 权重审计与新 LS159 同目标对照

## 结论

真实 E6 checkpoint 的32个新训练世界、16个选择世界、64个冻结后新IID世界双law精确评估，以及预注册4,000次配对世界bootstrap均执行成功。直接法在同一159维、同一球、同一编译二次目标下，获得精确有理最优性界最优差距上界5.7481271943119684e-15；4,096步Adam至同一下界的差距0.001861749135784307。

**二次目标更精确没有带来端到端质量提高。** 两法所有选择候选都未通过调用预算，按冻结协议回退E6。独立law上raw direct的J低于E6及固定Adam。全部失败臂与零编辑消融保留。已闭合的是“真实checkpoint上的无优化梯度同目标求解与严格比较”；端到端NDU提升仍未闭合。

本轮使用E6 frozen encoder上的159个continuation残差参数；没有改写原4,324个网络参数，没有生产采用、新市场数据或当前Pocket4 Laya能力提升声明。

## 身份与六模块

核验的hepta-private-ci/main HEAD：5bb826a44b29a15edfb3edafcae25be5f0c24461；tree：4c696ed78b521aad14691f7a21c6ce391191eb27。远程元信息在GITHUB_RESEARCH_METADATA.json；最新研究报告和六模块合同的副本在upstream/research/wsp_continuation_20261225_3b67/。最新报告16.5节留下的新LS159同目标对照由本轮完成。谱分解solver已存在于历史源码，本轮不将复用称为新发明。

checkpoint路径：research/wsp_root_policy_edit_20261222_a467/confirmation_models/e6.json.gz；172,222bytes；SHA-256：da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d。完整审计：E6_CHECKPOINT_AUDIT.json。

| 模块 | 实际证据及边界 |
|---|---|
| 状态表示 | public43+mass33+bank9→85→48tanh→4，4,324参数全有限。唯一全零输入列w1[:,3]对应累计fee。159头加入fee、remaining、risk shift/scale；新增特征不自动证明NDU提高。 |
| First-Passage/Reset | forward消费导出的12张33×33表；最大行和误差8.104628079763643e-14，最小元素2.126724440713587e-08。只改raw不重绑表不改变forward。REPAIR、物理reset、GRU reset合同不同，本轮未发现可称已修复的物理reset bug。 |
| Call/Put | bank为3阈值×3horizon上尾概率，SUBMIT_0/1是数字终端收益一对。Laya ACT/ESCALATE为回答正确性分类，未证明等同金融Call/Put或交易权限。 |
| Belief | 原sigmoid head不等于learned解析posterior；完整mass在输入中。belief_only在learned平均收益改善，在independent降低，不能把自洽posterior当市场真值。 |
| Continuation Q | 三头WAIT/READ/REPAIR，mask、首个argmax、fee与终端decoder绑定。teacher限制为实际F64固定终端动作，仍是任意状态continuation oracle，不保证159线性头可表达。 |
| NDU | J=mean−pooled CVaR95(loss)/4−inclusive_calls/100，另要求mean/CVaR/calls均不劣于E6。LS最优不等于预算可行；下一步需把调用影子价格与占用/动作目标进入规划。 |

接口来源：[六模块合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bb826a44b29a15edfb3edafcae25be5f0c24461/research/wsp_continuation_20261225_3b67/research_contract/SIX_MODULE_INTERFACE_BOUNDARY.zh.md)、checkpoint审计和ls159/source/绑定的执行源码。Pocket4当前生产身份由根任务的只读现场证据负责。

## 协议与数学

新声明product distribution随机化duration、drive、reliability、read_price、read_delay、latency_price、repair_price、failure_probability、prior_distance。它不是旧177/512世界的再生，未用旧测试blacklist，重复抽样保留。32训练、16选择；候选和选择seal后才产生64测试世界seed并加载independent nominal CTMC。训练模型移除nominal_raw，外评侧独立持有。源码身份在PROTOCOL.json。

候选seal：53ebbce47d218e9763f670469168bd39fcc79eb1bc2b68c8f790150c3742931c。每个实际世界对first/middle/last三行调用原Actor做F64位级对照，共336次；模型encoder处理54,137行。表概率从原F64 Oracle取词后在有理数域按行精确归一化，累计费为原F64边费的精确和。这是新明确数值合同，不冒称旧实现全部字节行为。外评同图重绑law，策略只看learned信息。

每头53特征为hidden48+bias+fee+remaining/6+risk shift+scale。三个块在同一159维欧氏球中最小化q=c+Σ(x_aᵀG_ax_a−2b_aᵀx_a)，R=708199901541993/1125899906842624，ridge=1/65536。直接法谱分解加共享非负乘子μ求(G_a+μI)x_a=b_a，二分满足共同球，优化梯度调用0。Adam同Gram/RHS/球、固定4096步，不是全网络BP或所有Adam调参的最优对照。

精确LDL证明冻结F64矩阵G>(1/131072)I。用q*≥q(x)+μ(‖x‖²−R²)−‖(G+μI)x−b‖²/(m+μ)给出严格下界；实际F64参数留有微小球余量，故报告最优性界gap，不称exact minimizer。证明只覆盖冻结二次目标，不证明NDU一致性。

保留e6、belief_only、zero159、direct_raw、adam_raw、direct49_raw、selected_direct、selected_adam。direct49_raw是3×49=147个自由参数，其余12为零。zero159已改变原E6的终端decoder和风险归一化，须独立对照。两方法使用同[0.25,0.5,1]幅度菜单、三预算和J选择。全部候选calls失败；direct三幅度mean也失败；Adam0.5的mean/risk通过但calls失败。所有选择在外评前完成。

## 结果

| solver | 二次目标 | 至共同已证下界gap | CPU秒 | 梯度调用 |
|---|---:|---:|---:|---:|
| Direct | 0.013330698114776201 | ≤5.7481271943119684e-15 | 0.003166653 | 0 |
| Adam4096 | 0.015192447250554759 | ≤0.001861749135784307 | 0.129105213 | 4096 |

共有精确LDL2.758174960CPU秒，最优性界0.085987467秒。图/teacher/编译/solver/证明及147消融合计11.035998660秒；加选择为15.617188871秒，外评16.565209127秒，统计0.464193857秒；三阶段内部CPU合计32.646591855秒，不含导入启动、前序资格、云网络恢复。solver计时差不能当整个工程倍数收益。

| law | 方法 | mean | pooled CVaR95 | calls | J |
|---|---|---:|---:|---:|---:|
| learned | E6 | .1678738833 | 1.1816398562 | 3.3582266189 | −.1611183469 |
| learned | belief_only | .1962493411 | 1.1876733407 | 3.4908792760 | −.1355777868 |
| learned | zero159 | .1762347445 | 1.1617934889 | 4.0847973290 | −.1550616010 |
| learned | direct147 | .1678892722 | 1.1852571134 | 5.0091069513 | −.1785160757 |
| learned | direct159 | .1690837435 | 1.1848129371 | 5.3932929953 | −.1810524207 |
| learned | Adam159 | .1963137511 | 1.1871073737 | 5.3079018097 | −.1535421104 |
| independent | E6 | .0727387927 | 1.1850841436 | 3.3541088310 | −.2570733315 |
| independent | belief_only | .0580468391 | 1.1920706852 | 3.4903389625 | −.2748742218 |
| independent | zero159 | .0513934270 | 1.1732625677 | 4.0804454156 | −.2827266690 |
| independent | direct147 | .0445035754 | 1.1921476851 | 5.0152934347 | −.3036862802 |
| independent | direct159 | .0579781976 | 1.1926650977 | 5.3970823446 | −.2941589003 |
| independent | Adam159 | .0832632825 | 1.1930338961 | 5.3088147322 | −.2680833389 |

selected_direct和selected_adam精确等于E6。点值来自64个world完整条件PMF的等权精确混合；有理值和向外F64包围见RESULT.json，摘要见RESULT.public.json。独立law是nominal CTMC且共享learned confusion，不是市场真值。

32训练世界的restricted/unrestricted teacher根值逐个完全相等。这排除这些样本上固定终端限制造成根价值损失的解释；不保证159可表达teacher，也不保证任意世界都无损。

预注册配对bootstrap先混合PMF后求CVaR，各law/arm共用世界重采样。independent direct−Adam J点差−.0260755614，pointwise95%区间[−.0586837154,.0045641876]；direct−E6点差−.0370855687，区间[−.0850207200,.0105212239]，均不支持总体优越声明。independent direct−E6 calls点差+2.0429735136，区间[1.2899109435,2.7463801222]。这些近似区间条件于已冻结模型和选择，不含训练随机性，也不是多重同时推断；STATISTICS.json另保留mean/calls分布无关Hoeffding界。

## 解释与交付

LS对所有合法continuation状态均匀拟合，但策略质量取决于占用路径、动作边界及风险尾部。它未将E6的调用预算显式编入teacher；精确surrogate最优仍可能增加低价值调用。独立代理正重放原32训练世界做精确Bellman/占用归因，无新训练、无测试调参。

下一步先检查已有占用/dual研究，再独立预注册调用预算影子价格方案。v1测试已曝光，不能调参后再次当盲测。上游某固定secondary law相对其自身root SUBMIT_0的容量[0,0]不意味着E6最优、所有世界无容量；root STOP虽低调用，却可能违反E6 mean预算，不能将不交易退化冒充能力提升。

工件：ls159/为冻结源码；ls159_run_v1/下PROTOCOL.json、CANDIDATES_SEALED.json、RESULT.json、RESULT.public.json、STATISTICS.json为主要证据；COMPILED_QUADRATIC.npz、FIT_DETAILS.private.json.gz、三份f64le为求解证据；FIRST_TRAIN_WORLD.private.json.gz供只读独立归因；LS159_ARTIFACT_MANIFEST.json记录文件身份。日志ls159_train.*、ls159_evaluate.*、ls159_statistics.*均保留，三阶段进程exit0。

本地Python3.12.16、NumPy2.3.5、单线程。科学运行前官方Colab readiness尚未确认，经协调用本地短CPU完成；后续恢复的云readiness不追溯改变本轮执行归属。HIA原生修改/质量门/rollback整合由运行时任务负责，本轮未称NumPy实验已是HIA原生。
