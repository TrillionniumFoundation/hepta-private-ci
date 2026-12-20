# 递归NDU上界、实际forward和源码审计增量

状态快照：2026-12-17，用户时区America/New_York。运行原件保留执行机器的实际时间，不据文件日期推断累计工作时长。父提交为`24600500d868feb7aaae23cec26204487dee7b69`，发布结果由ROOT正常Git回读确认。

## 1. 新的严格上界

保持原677d生成核、8输入等权、32条质量门κ、费用和公开信息结构，研究box4精确实数共享头。采用本实验的`h(y)=ay+by³`、`a=9/8,b=1/64`及递增凹逆函数`g`。有理切点`t`给出

\[
g(m)\leq T_t(m)=\frac{m+2bt^3}{a+3bt^2},\qquad
T_t(h(y))-y=\frac{b(y-t)^2(y+2t)}{a+3bt^2}.
\]

对公开group的到达质量`W`、加权收益`S`，perspective约束为`(a+3bt²)z≤S+2bt³W`。固定`t=j/16,j=0,…,16`，保留原232等式、2112不等式及全部κ，新增1088切线和424单位上界。唯一一次LP后把dual转回原有理尺度，逐424列检查，并用已有单位上界修复负slack，总修复约`5.12e−15`。有效性来自有理weak duality；不是solver flag。理想网格误差`17/221184`只作用于去方差occupancy松弛，不能当原NDU gap。

| 主implicit NDU项目 | 近似值 |
|---|---:|
| Hamilton16参考 | 0.5935079128068688 |
| index3精确实数初值 | 0.6196145336001708 |
| v2 mean训练候选 | 0.6262406213905028 |
| v2 NDU训练候选 | 0.6233118889699965 |
| v3精确前缀候选 | 0.6269311477944751 |
| 原线性上界 | 0.6489738154286343 |
| Jensen上界 | 0.6452427158919136 |
| 新K16上界 | 0.6442542103922975 |

新界降低`0.000988505499616096`，当前最优性gap为`[0,0.017323062597822386…]`，未证明最优。mean/MV上界`0.7577288734572907`及三profile全部候选分别保留，原负排序和较弱上界不删除。该类不自动包含Hamilton16、F32/fine64或新encoder/decoder。

producer `d59df6→6857→7031c2 exit0`：8件598164B，222010检查，CPU3.809925774秒。独立checker `d46eff exit0`：8件132621B，263324检查，CPU0.780778181秒；从原ZIP重建矩阵，以整数重建binary64舍入，用有理数检查dual和9组gap，无LP、模型或新R求值。ROOT全字节与终态已核验。[producer](../continuous_policy_recursive_cubic_tangent_v1/ROOT_NORMAL.json)、[独立核验](../continuous_policy_recursive_cubic_tangent_independent_v1/ROOT_NORMAL.json)。

## 2. 实际T接线已运行

原冻结T包完成纯数据stage并核107文件、22旧图及环境身份后，唯一科学job`1a293377fff-774e-c30e`正常exit0，unit停止。已收到carrier两件和science五件主要记录：22棵条件树、1672次实际生成解码、990次列策略act、198次reference-policy、64次输入/目标解码、2794条事件；公开视图、私有承诺和物理结果比较完成。CPU52.261908207秒、wall54.0621342976秒；RSS峰值470003712B、cgroup memory.peak575213568B，口径分别保留。原100秒依赖guard未放宽。

范围是单一hidden_J/unknown_preaction_error_rate视图、固定incumbent、既有4×768 embedding和实际小adapter/head/advance/codec。固定列控制器决定动作，神经policy仅reference；无大encoder重跑、权重更新、在线策略优化或随机源独立性验证。部分列可能不满足seed条件质量门，不能整体认作部署候选。44件17987471B原始产物仍在逐版本接收；摘要成功不能代替22新gzip图的完整回读。[实际结果](../recursive_event_promise_real_tree_v1/actual_run_01/RESULT.json)、[运行记录](../recursive_event_promise_real_tree_v1/actual_run_01/process_receipt.json)。

## 3. F32验证仍需正常科学结果

原c1b8保留FAILED exit1、37590检查、0policy、0科学产物，unit已停止；历史定位区间不足以断定import、mkdir或OOM原因。新import-only job约6.562秒返回Torch2.14.1+cpu并正常退出，未验证index3。

observable-v2只增加22个阶段标记、总限16KiB；原28科学函数、115个候选word、144次policy、三law/三profile、κ和预算不变。完整执行包准备中，本批未运行该新版本。[原失败](../continuous_policy_two_stage_torch_v1/ROOT_FAILURE_RECEPTION.json)、[导入诊断](../torch_import_only_profile_v1/ROOT_NORMAL.json)、[精确差异说明](../torch_index3_observability_proposal_v2/REVIEW_ZH.md)。

## 4. 全仓审计与产品修复

固定main`9b849ab60cb26677831b3fcac409317093e9585e`共有12636文件。四批新增192路径后全文语义覆盖494；原分类Hepta实现余511、测试/支持余579。固定树覆盖不能当作整个仓库或并发新代码已审完。

Cell BP/Adam、tabular Bellman、artifact owner、prompt registry恢复、IPS/SNIPS/DR及provider生命周期都有实际代码。MiniLM operation router、Cell Q24读出、prompt子集与本研究生成状态仍是不同执行路径。batch10的resource portfolio含方差/协方差和token/latency/CPU/GPU/memory/IO预算，实际是静态0/1贪心，不含连续比例、跨时间资源动态或HJB。默认App Server未注入Hepta prompt host；显式host的policy已接物理请求。Core有encoded-body observer安装点，已审默认链尚未安装。[batch10](../main_bbe2_remaining_source_audit_v1/batch_10_prompt_optimizer_provider_consumer_9b849/REPORT.md)、[覆盖](../main_bbe2_remaining_source_audit_v1/batch_10_prompt_optimizer_provider_consumer_9b849/CURRENT_COVERAGE.json)。

路由修复已推`24600500`：先按原资格门筛选再排名，全不合格则失败，重载决策一致性通过后才发布selected。三个真实train()控制流/文件系统测试通过；encoder/classifier/corpus是确定性doubles，不冒充真实encoder重训。`just fmt`因缺just未完成，未声称Rust CI通过。batch09/10另两项Rust一致性修复仍为未应用静态提案。[路由验证](../router_release_gate_fix_v1/ROOT_VALIDATION.json)。

## 5. 原目标和HIA

encoder初值加全局递归NDU可构成受约束随机控制问题；状态须包含生成前缀、剩余资源、可见信息及模态内部状态。Merton提供动态选择思路，实际收益和受控转移必须从模型与数据定义。下一步要把raw四模态encoder、生成状态、controller、decoder、NDU、权重更新和重载接成同一执行链，并保持同目标/预算的基线。

HIA可承担state/action/resource合同、内存所有权、整数sampler、状态推进和直接机器码；应以同输入同参数的真实生成和成本对照证明价值。语言不直接提供效用模型或全局解。原HIA和Colab未知任务仍追踪原身份，未重复提交；本批使用可用HeptaRuntime CPU，未声称云GPU结果。

后续验收分别为：收紧原类gap；实际F32/fine64正常结果及随机源成本；44件原产物完整接收；raw四模态联合训练闭环；明确动态预算、停时尺度和时间一致递归目标；剩余源码和默认入口修复验证。持续按实质结果推进，未建立每小时续研任务，也未用预设运行时长冒充研究完成。
