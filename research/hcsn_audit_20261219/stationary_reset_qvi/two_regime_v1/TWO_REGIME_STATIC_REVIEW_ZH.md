# 两种重置状态 QVI：冻结前独立静态审查

**结论：声明面板的静态阻断已消除。** 已读 core、MP reference、driver、protocol、scope 和最后的 legacy 保存/运行时身份修复。全部最终文件符合 manifest。本审阅未导入生产模块，未调用模型、求根、MP参考、FD或科学driver；以下是静态资格，不是数值通过结果。

## 公式与接口

八参数顺序 μ,σ,ρ,r,H,c,a,K 一致。dλ、dq、dδ、固定δ的Y_q及db=dH−dY/λ+Ydλ/λ²均核对正确。统一 A=[qkF(Y+)−K]/ε 的全链式包含H移动；循环支正确退化为−K/ε。旧源码只复用稳定F求值，旧intercept不进入新值实现。linear intercept、实际HJB/value-matching仍单独保存诊断。

原始U/C/P在状态边界与制度面使用C1拼接；inactive C/P为0/1，其一阶导数为0，U仍保留A的参数导数。event R使用正部margin，N=R/D；远离两面时inactive event J可用。制度带内D的J为None；联合event J先拒绝制度带、再拒绝状态带，交点原因明确，不返回伪唯一梯度。

## 参考与固定资格

MP文件不导入native core；以同一binary64参数和状态提升，正支用principal Lambert W及χ方程微分，负支直接微分cyclic b，值基底采用高精度linear intercept。workdps(100)覆盖计算与100位字符串序列化；没有替换成符号ln2或强制MP δ=0。native/物理MP的δ及分支分别保存，仅在native不确定带外要求同支。

四个固定主点含两循环内部点、一独立新positive点和computed seam；每点6个状态位置包含inactive、阈值、active和原H。八参数FD的两个步长均保持这些保存状态固定，以实际plus-minus参数差为分母。跨C1面的门不假定O(h²)；更紧的MP解析J是主参考。

两侧c扰动保持λ/q/H和保存状态不变，N差商分别使用x>H、x=H、x<H的正确单侧极限；不声称binary64物理基点存在唯一event J。还检查b_K、A_K、U_K、C_K成本恒等式、cyclic H点N_K=0，两拒绝面、半状态带、近制度非零δ及交点均有明确控制。

显式API计数逐项手算一致：boundary135、evaluate134、event_forward138、event_jacobian14、diagnostics6、MP6、FD pairs64、主点4、邻点2、旧模块新positive比较1。14次event J中5次预期有效、9次预期拒绝。嵌套helper不重复计时；这些均为预期计数，当前未运行。

## 保全、修复与范围

每次native/MP调用前写原输入，返回后保存原输出或异常，JSON/NPZ均create-only且禁object数组。MP失败仍计时间。legacy现已在旧boundary成功后立即保存，再独立计时/保存旧evaluate；SciPy实际加载版本及lambertw模块也进入运行记录。源前后hash、失败检查、预期计数和非零退出逻辑闭合。初始括区残差字段已明确改名initial_endpoint_residuals。

四个moderate基点不资格全部极端浮点范围。64eps带、括区宽度和residual/ε属于工程检查；q+ε−1舍入为0不证明操作数精确互补。raw值的C1不使inactive logC/logitP有限，也不使全部事件统计C1或C2。没有新增ν接口、历史positive面板重跑、Torch/GPU训练、BP替代或速度优势结论。本审阅不替代正式运行与独立原数组审核。

## 最终来源身份

Manifest SHA256: 017332d0e3559291112a1a9d42e686f55809d9ddacdfafcc3abda44c9149e89e

| 文件 | 字节 | SHA256 |
|---|---:|---|
| stationary_reset_qvi.py | 9004 | 34e394e63b1c1d91d8aa43d244ffa23d115abdc337e96dd99cc408f12798fead |
| two_regime.py | 13557 | 2ec03b120dd68adecea24982c7c10ac9d4f37f5b3d9910ddb829495c2739d8a6 |
| mp_reference.py | 5095 | 0051c97046df218d7c5e21a070707c81fc18661864ef6515ab8580c1fc5ce264 |
| qualify_two_regime.py | 28563 | 8a236a95fd95395b09611a8e3c95a751651b6362214be92e2a5891bb8106b4cb |
| protocol.json | 6165 | 1ca03c7bf90f9c202e0b0f568c8a43e46f4dcd49e1700608f8a73dc68ed3d10e |
| IMPLEMENTATION_SCOPE_ZH.md | 5131 | 33f6b3be0f5ae67f6785550dd3f5d128614d27eac9264cffc2e183ecf9f4ed70 |
| STATIC_PREPARATION.json | 1806 | c7aef527b4b43081ff3501d3e5087767297395f51f40bd9ea5e1d6085ffebaeb |
