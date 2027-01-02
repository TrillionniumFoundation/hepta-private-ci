# 有限 DAG 价值桥：可实现接口与失败语义

本文件规定数学输入及输出。它不发起执行，不发行真实任务资格，不授予 owner 接受权；还没有对应的已运行 verifier。完整定理在 THEOREM_ZH.md，原来源固定在 SOURCE_BINDINGS.json。

## 1. 先区分三张图

| 图 | 节点及边的含义 | 本接口允许得到的结论 |
| --- | --- | --- |
| STATE_LAW_DAG | 完整合法信息状态；边是联合后继、费用、质量、时间和 reset 的 mark | 完整 G 的 law 同一性或 L2 耦合误差 |
| RECURSIVE_NDU_DAG | 声明 profile 下的隐式节点；边是净 continuation 输入 | 指定嵌套值的误差、动作 gap 与局部分支保持 |
| PARAMETER_DATAFLOW_DAG | encoder/状态/PRICE/ACT/logits/rate/内容/费用的函数依赖 | 给统一扰动管道提供 Jacobian 或 Lipschitz 输入 |

一个节点名相同，不说明它在三张图里具有同一语义。实现必须用明确的 crosswalk 把实际函数、张量视图、状态字段和策略输入连接起来。crosswalk 缺失即 UNKNOWN，不能拿缓存矩阵索引替代状态法则。

## 2. STATE_LAW_DAG 的最小记录

入口至少绑定：

- parent/candidate 的完整容器字节身份、共同 epoch、所用参数块写集、允许参数管道；
- 固定 beta/Delta、完整 G 的逐项定义、单位、费用时点、未完成/失败处理、终止与 reset 规则；
- 根分布及父子初态耦合；
- 有限完整状态列表、节点的合法信息与动作、拓扑次序、每条正概率 mark 的全部字段；
- 候选在新增支持上的可达闭包；原零概率、缺失记录与未知概率须分开；
- 条件联合 kernel 的两个边际及耦合表，事件/费用相关性保留；
- 对实际 kernel/支付的来源论证，以及数字运输、舍入或正规化引入的额外误差。

节点对 z 的一行格式可以是：

{
  "node_pair_id": "z",
  "parent_state_binding": {"sha256": "...", "semantic_scope": "..."},
  "candidate_state_binding": {"sha256": "...", "semantic_scope": "..."},
  "topological_rank": 7,
  "policy_actions": {"parent": "...", "candidate": "..."},
  "terminal": false,
  "joint_marks": [
    {
      "mark_pair_id": "...",
      "probability": {"numerator_hex": "...", "denominator_hex": "..."},
      "next_pair_id": "...",
      "immediate_net_difference_abs_upper": {"numerator_hex": "...", "denominator_hex": "..."},
      "kernel_and_cost_binding": {"sha256": "...", "scope": "..."}
    }
  ]
}

示意省略的 ... 不是可执行输入。整数使用符号加十六进制/十进制字符串，拒绝 bool 冒 int，也不经 JavaScript Number 运输大整数。概率必须非负、约分语义明确且精确和为 1；每个耦合边际逐项等于原绑定 kernel。概率为 0 的边可保留来源，但不作为当前支持；若参数族允许其变为正，族域仍须覆盖该边。

terminal 节点必须提供两端完整终值差界。非 terminal 不接受空 joint_marks。每条后继在严格较低剩余深度，reset 也消耗明确的时钟/预算层；不能用 reset 制造一个伪装为 DAG 的循环。终值读取若依赖累计成本/路径，必须把这些量包含在完整状态，或保留历史。

## 3. 完整收益递推的操作顺序

数学上的执行顺序为：

1. 验原始身份、拓扑、完整性、条件概率与耦合边际。
2. 不运行策略来“补”缺失节点；缺失就返回 UNKNOWN，保留已完成前缀。
3. 从所有终端的可靠差界开始，反向应用定理 (4)；根混合也用同一 L2 规则。
4. 向上取根时保存输入有理数、向外区间、所用精度和界的方向；不得把本机 sqrt 的单值当严格上界。
5. 最后乘可靠 kappa 上界，给 conditional_delta_J 区间。
6. 若请求 actual_accept，另需真实完整支付与 law、数值和统计选择误差的独立资格。此 source-only 包没有这项能力。

不允许在步骤 3 先逐 mark 平均费用再计算二阶量。若采用较松的逐层 Minkowski 形式，报告所选公式；不得在输出中冒称已保留精确协方差。

## 4. 动作保持接口

每个可达节点和每个可比动作都提供同一量纲的统一 score 区间。可来自精确有理、向外浮点区间或在整个参数/输入管道上有效的扰动界。将 original/candidate 两侧的额外算术误差分别纳入。

允许状态：

- STRICT_SAME_ACTION：父动作与所有竞争动作的下界/上界严格分离，且合法动作域一致。
- EXACT_TIE_RULE_PRESERVED：有原字 tie-rule 和精确同值论证；不能仅用近似相等或重叠区间触发。
- MAY_CHANGE：存在已证明可行的跨界，不表示必定收益提高。
- UNKNOWN：覆盖、法则、数值或可实现性缺失。

二元或多阈值 ACT 应把所有实际边界单独列入，包括 confidence、ESCALATE、budget/stop 和输入裁剪。只保证某个 score 的正负不变，未必保证最终多分支动作不变。判阈值时使用实际完整输入函数：ACT 权重不变而 PRICE 输入改变，是正常的依赖边，不应被删去。

只有当全部可达节点动作保持且同动作非决策效应也满足定理 1 时，才能输出条件完整 payoff 不变。对保存的 72 个上下文只能发 SUPPORT_ONLY，除非另有全可达覆盖论证。

## 5. 指定递归 NDU 的额外字段

必须指定 risk_scale 与 H_step 是否为同一冻结字段。marked-event 的 risk_scale=1；implicit-v3 的 risk_scale=H_step=profile.delta。所有 profile 的单位和合法值域保持原源定义。

每个节点/动作记录：

- 完整净原子而非仅 continuation 的共同值域；
- 单调门与盒保持门的来源，尤其事件费用第二矩；
- 父子完整 joint law 差界和确定运行费差界；
- 真实实数 RHS/residual 向外界；单个 float residual 仅记诊断；
- 最大后继误差或已审逐边上界，另说明这些逐边上界的行和是否真正得到共同界；
- 所有动作的 branch 界，以及共享参数族的实现限制。
- 使用 (11) 时，(8) 必须覆盖整个共同参数管道；参数块范数与对偶范数必须明确，logits 的 B_ell 必须逐坐标支配块导数的同一对偶范数，rate 和 child 的 B 也使用该对偶范数。

如果 law/支持/profile/合法动作集合改变，而当前递推只绑定原固定集合，应拒绝套用原公式。不能将未知实现 gap 设 0 后把完整反馈 Bellman 上界当神经族实际值。

## 6. 参数块优先级输出

对每个允许块 b 保留以下结构：

{
  "block_id": "...",
  "source_and_word_bindings": {},
  "uniform_parameter_tube": {},
  "affects": {
    "initial_state": "KNOWN_OR_UNKNOWN",
    "policy_scores": "KNOWN_OR_UNKNOWN",
    "joint_successor_law": "KNOWN_OR_UNKNOWN",
    "content_or_terminal_quality": "KNOWN_OR_UNKNOWN",
    "fees_duration_failure": "KNOWN_OR_UNKNOWN",
    "reset_or_stop": "KNOWN_OR_UNKNOWN"
  },
  "reachable_scope": "SUPPORT_ONLY_OR_FULL_DECLARED_DOMAIN",
  "all_action_gates": "PASSED_OR_UNKNOWN_OR_MAY_CHANGE",
  "complete_return_l2_upper": null,
  "conditional_value_change_upper": null,
  "realizability_gap_upper": null,
  "measured_or_proved_research_cost_lower": null,
  "priority_reason": "...",
  "actual_payoff_qualification": false,
  "production_adoption_admitted": false
}

null 表示未知，不表示 0。归因图中没有路径须由实际源码/完整副作用论证支持；不根据变量名或 None 梯度判断。一个块改变法则与费用时，两者都进入同一完整 return 界。

候选顺序建议：先处理可减少 UNKNOWN 的契约/合法数据缺口，再处理有统一 action-margin 机会且能影响完整支付的块，最后才比较条件价值上界与研究成本。记录“仅支持上界、尚无可实现改善见证”的区别。若价值上界小于固定最小接受增益，可在声明域内停止该块的即时改善搜索；这个停止结论不能扩展到域外或未来能力积累任务。

## 7. 预算和未来实现边界

本包没有 runner 或预签执行请求。未来实现必须先冻结具体有限输入、节点/动作/mark/有理数总量、工作位数上限、记录上限和真实资源预算；不能只限制单个有理数而允许无界笛卡尔积。方根向外求值、图遍历与源身份验证都应单列计数。共享参数可实现性和真实 law 资格不是算术计数可以代替的。

现有 HIA 精确整数比较、同图像范数和 AlwaysRestore 事务可以消费这些事实的已绑定输入身份；它们没有由此获得新的正向采用权。若未来接入原 owner，应维持当前 epoch、parent anchor、原字写集、原 CAS 和原恢复逻辑，并把此数学输出作为外部事实。本文不建立新的名义 native 层，不调用现有 SDK/store。

## 8. 与源文本的逐项对照

- marked_event THEOREM 的联合费用二阶矩、beta(M+K) 有限步门、盒容量及固定策略误差仍原样作为前提。
- model.py 的 joint_law、Model、admit_step 和 solve 是声明的有限 Euler 模型；本包不把它们当真实 Pocket kernel。
- implicit_ndu.py 的 continuation/logits/rate 三路径及固定 Profile 规则仍保持。
- implicit 的 gradient_error_proof 的共享参数和 e/q 递推仍限定固定分支/支持与可靠残差；本文不代填缺少的 Jacobian 或算术项。
- 主干 README_ORIGINAL_GOAL 已区分 full-feedback 单调 Bellman 与有限可达集合方案；本包进一步显式保留受保护共享族的可实现性 gap。
