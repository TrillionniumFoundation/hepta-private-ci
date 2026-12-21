# 最小修正及作者 v2 的实际对齐

原包六件保持原字；本次不在其目录修改文件。author v1 DEL：
3aac94cc8522e1f5103e81f055ddb6c6b4309976。

作者已把以下六点作为独立补充冻结，DEL：
8bb93ee33eb21577928655a89e910c0341cf4903。
本审已完整读取 v2 接口331行、v2计划和勘误，确认它们与六点意见对齐。v2仍没有thetaF、实际训练请求或已执行实现。

| 项目 | v1应补紧之处 | 已核的v2处理 |
|---|---|---|
| Reference计费 | capture(seed)不能从head SHA得到新seed未量化soft参考，也不能额外forward却继续报16图 | ArchiveAnchors仅数据；8次已计费quality build返回detached refs，8次objective build复用 |
| 全局平均 | context-root cotangent与whole-cohort mean根不可重复乘1/8 | bundle标unaveraged_context_root，adjoint/native标未平均；只有目标按臂F64累加/8一次，quality不平均 |
| 概率梯度坐标 | continuous law、实际F32程序、formal logits是不同层 | 勘误明确(11/16)p中心化式仅实数/lift，模型tanh和共享θ链未因此验过 |
| Cold依赖 | 仅独立返回一个cold Pin，不能保证selection实际消费 | ActualCandidate、FrozenSelection、receive_all和select均显式携带完整cold收据 |
| 文本导数范围 | “text class导数0”容易误删自由flow/policy路径 | 仅feedback和保护c/head0为零；后继flow/policy/非文字head路径保留 |
| 名称与tie | cold_three_role与九候选合同不一致；min超梯度不等于所有方向真导数 | 名称改完整九候选；FD应unique-min、保持tie方向或按min一侧方向导数核对 |

## 精确差分边界

接口的完整文本比较为12个编辑段、41新增/7删除，正反都重建出完整原/新文本；不是AST或运行验证。计划只有七条JSON路径变化：

- schema；
- shared_proxy.reference_capture；
- shared_proxy.objective_gradient_scaling；
- shared_proxy.text_zero_derivative_scope；
- comparisons.cold_receipt_must_be_explicit_selection_input；
- unimplemented[6] 的cold验证器名称；
- predecessor_plan_git。

原模型、primary、三臂、96门、保护块、原theta0总半径、48列、72 VJP、2448收缩、三次LP、九warm/九cold、heldout与历史保留、未绑定资源状态均未变。该精确文本/JSON对照在 STATIC_METADATA.json 中，合计83项静态身份和计数检查通过；它不是新的科学接收器执行或质量门通过。

## 未来实现仍须落实的具体条件

quality捕获到的常量须真正detach并在同seed/context绑定；objective不得递归引用quality autograd graph而绕过原每图callback上限。canonical alias若先收集八个首refine head，再处理各后继，必须按原payload index对完整76个head作一次性映射并核字节，不能把“76次总数相等”当成路径一致证明。

cold Pin须核checkpoint、train packet、全部九候选/重复角色、warm/cold承诺及实际终态；类型里多一个Pin不意味着其内容已验证。真实Q32/Hamilton/codec和公共分组变化仍按原实际门验收；数据层formal-logit检查只认证其声明层。

目标LP原点可行并不使数值solver自动正确；需完整96行、F64保存系数的精确L1、原单位primal/upper bound与失败零回退。不得复用恢复min-t的目标和dual单位。无真实可行seed、无joint-bundle功能验证、无完整源/预算，继续保持ready_for_dispatch=false。

以上是对已冻v2的静态接受，没有另造v3或修改作者原件。
