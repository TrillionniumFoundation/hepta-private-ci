# Bundle repair：独立理论与来源审查

状态：SOURCE_ONLY_REVIEW。没有编译、公共控制、作者基准、Hepta 模型、私有数组或优化执行。审查对象是根稿 BUNDLE_REPAIR_THEORY_ZH.md，11346 B，SHA-256 fb1a37b93802bdba06a7da996800c47ce9abfeb2d8853e73e0ca7a3ab13d1ab8。

## 结论与三项限定

根稿的互补修复反例及“候选保留”和“活动模型恢复”分层成立。没有发现使该限定命题失效的 P0/P1。新实现采用以下三项明确化，不修改已完成 Runtime v2 方法或其资格：

1. 作者 solver prompt 的局部保留建议是行为指令，不能说成后端强制的得分门。固定版本 engine.save_edit 检查参数名、形状、类型、有限值、幅度和当前修改容量；它不要求正得分才保存。故 prompt 可能解释部分撤销行为，但没有随机化 prompt 消融就不能确定其因果贡献。
2. I_AB > 0 本身不保证组合优于 KEEP。严格条件是 I_AB > -(Delta_A + Delta_B)。四臂可以识别冻结干预在指定评价环境中的效应与交互；它不识别唯一故障位置、原始注错历史或模型是否理解了机制。
3. 本原型只处理同一冻结父参数上的不重叠、预先计算的 absolute word replacement。A 和 B 不得在对方结果上重新计算；重叠地址一律拒绝，即使两者写相同目标字也不例外。更一般的顺序、共享读依赖和结构修改留在后续独立协议中。

## 反例的精确范围

令 x > 0，target=x，f_ab(x)=ReLU(b ReLU(a x))，loss=(f_ab(x)-x)^2。父参数 a=b=-1，A 将 a 置为 +1，B 将 b 置为 +1。KEEP/A/B 的输出都为零而损失为 x^2；AB 输出 x，损失为零。

因此，只允许 A 或 B 单步，并要求每个保留单步立刻严格降低损失的搜索，在这个父点没有可接受首步。允许 neutral 探索或直接提出 AB 的算法不受反例排除。这里“正确修复”相对于预先声明的 a=b=1；单凭函数值也不能识别唯一参数，因为正参数 a,b 且 ab=1 同样实现恒等函数。本命题只在声明的正半轴上，不是关于所有真实输入或当前 H49 的缺陷定理。

以 J=-loss，I_AB=x^2。公共控制将只用预定 x=1,2；均值得分是 (-5/2,-5/2,-5/2,0)，I_AB=5/2。解析证明不依赖这两个样本；控制只核对实现，不能冒称 Hepta 或作者 42 题收益。

## 作者来源的实际可复现边界

官方论文及代码：
- https://arxiv.org/html/2611.37936v1
- https://github.com/Rhine-AI-Lab/BenchTheWeights/tree/57f94f81aa6e643b6c056830aef15ddcfc738403
- 同 ref 的 src/benchtheweights/prompts/solver.md、engine.py、submission.py、verifier.py 和 tests/test_harness.py。

本次独立取得完整 67-entry tree，truncated=false，缺 bug_injection/ 和 problems/。README 的计划发布日期不能当实际文件已发布。已读代码的预算是当前数值不等元素容量和成功请求数量；model=both 运行两组预测却计一个成功请求，部分计算失败不增该计数。工作钟扣除等待 forward 的时间；这些是作者合同，不是资源审计错误。比较真实成本需要另记模型调用、样本、部分工作、修改/恢复和完整 CPU/wall。

公开小测试自标签随机输入并恢复已知输出行交换，验证的是 harness；不能当盲定位未知缺陷。论文轨迹及“发现缺陷”统计不能替代随机化机制归因。没有下载或执行未发布问题，没有调用 oracle_restore 或使用其秘密令牌。

## 原 Runtime 能力边界

固定源：TrillionniumFoundation/hepta-runtime @ 72782bc224f14bf827adf6d6b06ae28bfe91282b。

- src/mcp/rea_model_session_renewal_fixed_b.rs：仅 Prepare(source)、Roundtrip(source,expected_attempt_id)、Recover(attempt_id)。
- src/mcp/weight_artifact_renewal_fixed_b.rs：原 semantic attempt 的 durable claim 先于 worker；相同身份协调原记录；候选映射先于发布，补偿独立于计算截止。
- src/mcp/weight_renewal_fixed_b_compile.rs：OwnedCertifiedFixedBCandidate 字段私有，只由 source-owned bridge 编译产生；不接受 caller H/score/matrix/candidate/proof。

这三件已完整逐字读取；并未据此声称全依赖/ELF或所有恢复分支被本次重新资格。研究 planner 完全不接入上述接口，不生成其证书类型，不改变 B49/Q147、原半径、认证、保护字或已有预算。

## 数学与事务不可混写

组合的正得分不是 byte admission；byte admission 也不是模型价值证明。保留 A 的隔离副本不意味着让 A 留在活动模型中。已知执行失败时可完整复制认证父字并检查；异常终止、进程死亡或设备失联时，普通函数的恢复逻辑不能证明已经运行。UNKNOWN 必须保持，后续只协调同身份。

本原型的 UNKNOWN 控制是源内状态机演示，不是 kill/crash、持久 journal 或远端协调资格。全局跨进程 once-only 门必须由后续单独审查的 owner 提供。当前仍是源码 DRAFT。
