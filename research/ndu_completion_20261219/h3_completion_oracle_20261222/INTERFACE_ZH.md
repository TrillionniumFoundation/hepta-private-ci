# H=3有限oracle接口与资格设计

仅接口设计；不导入/运行模型，不新增fit。实现前须固定以下菜单/费用/停止合同，不能从旧三路线代码猜出新动作。

## 1．冻结合同

`Profile`包含H=3、原Ψ和flow/discount、body/readout/formation身份、有限action specs、receipt schema、硬预算单位、失败/提交结果、可见状态版本、target的可见性或belief、完整planning/lookup费用。

旧H=2、joint立即commit、续步只补缺失输出保持历史。新H=3须明确：完成后能否精修；同次生成两模态是否强制commit；精修耗几格；STOP评估是否耗时/预算；未完成耗尽如何记失败；形成控制在哪个公开观察之后计算。

`State`保留history_id、remaining_h/B、paid_cost、wall/deadline、u、completed_mask、committed、visible_outputs、visible_body_state/cache、belief、version。当前tensor值不能单独作为有梯度的DAG key。

`ActionSpec`含名称、前置条件、控制函数身份、公开receipt核、每结果持时/费用上界、实际收费。若先付body调用再用after-feature形成ν，该内部函数须事前冻结；不能在oracle见到未来结果后另换控制。

## 2．建议接口（尚无实现）

```python
def legal_candidates(profile, state): ...
def kernel(profile, state, action): ...  # (p, receipt, charge, duration, next_state)
def settlement(profile, state, stop_action): ...
def aggregate(profile, state, action, outcome_values): ...  # original A
def completion_safe(profile, state): ...
def solve(profile, root_state): ...  # value plus one full feasible policy witness
def replay_witness(profile, root_state, witness): ...
```

`kernel`只暴露receipt决定的下一信息状态；隐藏原子同receipt时先条件化belief，后续同receipt选同一动作。概率非负和1，所有正概率结果完整覆盖；非有限或未证明的费用/完成结果不得删掉。

`completion_safe`先做布尔可行性；`solve`对空菜单返回infeasible而非0。非STOP严格减少h，STOP直接吸收。最优动作按固定顺序打破完全平局，同时保存所有同值动作。

affine允许纯动作max；一般A须有顶点性质或有限μ库。库项连同真实μ、同一receipt的子见证评价，不能把adjoint当概率。

数值版分开exact Fraction、保存F64和区间包围。政策值区间不重叠才宣称严格排序；重叠则保留候选集/最优差界，不按微差调整容差。

## 3．下一阶段资格计划（本稿不执行）

1. O6两u状态：精确31/40、21/40、1/2；u-blind最优13/20，保留信息削弱负差。
2. 末步只本次可付却不能完成：拒绝单模态和付不起的joint，明确infeasible，不伪STOP。
3. 同receipt隐藏bit：可测oracle1/2；错误hidden-dependent参照1，证明信息泄漏。
4. 非零STOP结算费用/持时；提前吸收后u冻结/终端H统一折扣；规划1/4+完成1>预算1反例。
5. H=3有限生成/精修小核：Bellman与独立全公开政策枚举对照，同一见证逐路径重放预算/完成/目标。
6. 原A单调的有限库保持子值最优替换；非单调反例及μ0μ1混合bonus1/4，避免把纯动作max推广到一般A。
7. 当前数值相同而u/版本/未决费用不同不得合并；梯度共享另要求同数学函数及AD边。

具体counts在小核源码和输入域固定后静态推导，不提前虚报通过数。第一资格不调用HCSN；后续模型资格固定输入/权重，不按oracle差值挑输入或改菜单。

## 4．部署和训练边界

离线oracle是固定核对照，不是免费planner。部署须证明预计算key覆盖当前公开状态且lookup/版本核验可负担；在线全展开则先作为新paid action准入并记录全部候选生成费用。

actor只读合法State，隐藏target/未揭示receipt不得成为特征。oracle监督或优势损失是另一训练方法，不能冒称原NDU完整梯度；argmax切换处也不能直接套唯一分支导数。

第一有意义比较是同一H=3/菜单/目标/预算下root-only承诺策略与允许中间决策策略；旧H=2六fit只作历史，不能直接相减归因于动态决策。
