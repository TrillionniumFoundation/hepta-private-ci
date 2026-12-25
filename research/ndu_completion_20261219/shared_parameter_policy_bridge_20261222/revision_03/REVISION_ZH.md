# revision_03：同一收益坐标下的 TV 与正概率支持

本修订只统一 rare_general 的概率律、收益坐标和效用比较；revision_02 的节点 rank 修订完整保留。原 source_v1、revision_02、全部既有归档和已成功记录不改写。

## 唯一科学代码差异

原14例中的 rare_event_general_utility_gap 仍是同一个有限反例，p=1/1024、原算术上限不变。现在显式采用同一固定 payoff=(0,-1)：
- original_law=(1,0)，正概率支持为[0]，最坏值0；
- changed_law=(1-p,p)，正概率支持为[0,1]，最坏值-1；
- TV=半L1=p，效用变化为-1。

同时保留原 bad-event 耦合解释：同一 physical=(1-p,p) 下，旧 payoff=(0,0)、新 payoff=(0,-1)，分别得到0与-1，物理期望变化为-p。两种解释各自的概率坐标与效用值明确返回，不再依赖隐含的 payoff-support 排列。

只改 shared_policy_examples.py::rare_general；同文件其他函数逐字相同。其余两正文、原rank差异文件、SOURCE_MAP、SOURCE_BINDINGS、EXAMPLE_PLAN逐字相同。没有新增案例，没有改变旧14例的名称、目标含义、256bit/100000检查上限或旧helper20秒限制。

## 身份与范围

R2_TO_REVISION_03.patch 保存上述函数的完整差异；原 V1_TO_REVISION_02.patch 保留原字节。新 manifest 绑定 revision_02 的完整 manifest/archive。FREEZE_WRITER、STATIC_REVIEW、GROUPS 与本说明属于本次 create-only 身份记录。

本次只做 AST、JSON、源文件字节及归档回读；0 import、0例执行、0模型/LP/梯度/诊断/Git。六失败实际诊断数据另作只读分析，不在本修订中重新求值。
