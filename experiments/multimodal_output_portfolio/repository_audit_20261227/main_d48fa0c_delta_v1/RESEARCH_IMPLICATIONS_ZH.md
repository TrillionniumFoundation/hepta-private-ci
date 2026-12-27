# main 新进展与输出组合研究的衔接

固定 main 为 [d48fa0c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d48fa0ccdf1179ba5b8764d9f3af64588e0cd7fa)。相对已审 fa24ba1，它只增加一个提交：89 个新增文件、3 个修改文件、0 删除，均在 WSP 研究目录。

本次完整读取并校验全部 92 个变更文件的 Git blob 身份，当前该研究目录的 352 个 blob 均与已取原件对应。将新子树与此前完整 main 清单组合后，重新计算全部 2,886 个目录对象，得到与 GitHub 完全一致的根树 `50102cb50ecd485b53e8b232bbdd3f3733d4e459`。当前 main 有 20,938 个 blob、2,885 个非根 tree，共 23,823 项。其它顶层与 research 子树未变。完整目录身份覆盖不等于对两万多个文件逐行完成语义审计。

## 需要吸收的三项结果

第一，新增九臂比较的预定总体联合条件仍未建立。根代理用公开的精确有理数重新检查 216 组、864 个最终下界，严格条件通过数确为 0。该复核只覆盖保存下界的计算与结论一致性，没有独立重跑采样、18,432 个条件收益分布或全部 Actor 调用。0/216 不表示每个候选在每个总体上都已被证明退化；报告中的 pooled 改善与各分组问题应分别保留。

第二，Direct 对冻结的 49 维软二次目标已近乎精确最优，却仍改变 17 个受保护训练动作。本次重新计算

\[
 \lambda(1-\|d\|^2)+\frac{\|(G+\lambda I)d-b\|^2}{\rho+\lambda}
\]

的保存有理数，逐项匹配公布的全局差距上界，并严格小于 `5.52e-16`。目标分解、单位球准入、Direct 与 Adam 目标差和对偶下界均一致。该结论针对实际存储词所定义的凸二次问题；它并非全网络或完整 NDU 的最优性。这进一步要求把关键离散动作、停止时机与费用直接写进训练验收，而不是反复优化同一个不充分的软保护项。

第三，新增文件再次明确了不同模型的边界：E6 有限环境、Pocket4 Laya 实际 checkpoint 与 HCSN QVI 并不是同一模型。WSP 的 `J = mean - 0.25 CVaR95 - 0.01 calls` 也不是本分支的完整随机递归 NDU。不能将其数值、调用成本、HIA 参数操作资格或总体统计直接当作当前多模态输出组合实验的结论。

来源：[第七批报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d48fa0ccdf1179ba5b8764d9f3af64588e0cd7fa/research/wsp_continuation_20261226_29b5/SEVENTH_BATCH_FINDINGS.zh.md)、[六模块现状](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d48fa0ccdf1179ba5b8764d9f3af64588e0cd7fa/research/wsp_continuation_20261226_29b5/SIX_MODULE_STATUS_20261227_ZH.md)、[软目标精确差距](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d48fa0ccdf1179ba5b8764d9f3af64588e0cd7fa/research/wsp_continuation_20261226_29b5/soft_objective/SOFT_OBJECTIVE_GLOBAL_GAP.zh.md)。

## 本分支下一步据此调整

T 的严格盒边界修复继续使用全部 exact margin 和真实输出，不放宽行为验收，也不把原零回退当作公平 Direct。当前一层生成树的精确停止证明已经解释固定 actor 的劣势：模型训练应先创造有用的增量质量/信息，再学习同一净 NDU 下的动态选择。

推理时不能读取目标质量表。保存开发树可监督 critic，但前瞻执行必须冻结生成参数、停止规则与费用；测试目标在全部固定模式的输出封存后才开放。HIA 继续承担已经确认的资源与参数接口，新增浮点内核或其它模型的资格只有完成独立 ABI 与真实数值链绑定后，才能用于本分支。

本次没有改动 main、HIA 分支、已冻结候选或他人的研究结果；新的 main 证据作为审计输入保留。
