# V1 源说明的接口补充：非法 query 与准备状态

本补充不修改 tree 56233fd2302f09c82da7ea53c86855517c73748b 的 Core 或历史说明。原规则 4d408add4bf6764dd6daeea5272c6fe1ca68f3900f3ee6f39b815ea152acad01 要求非法 query 采用 parent route0 并留诊断。Core 返回2是诊断类别，外层必须显式映射为 route0+invalid-query；3/4仍为body/分配失败并拒绝。原说明将2/3/4一概称错误不可作route0，需以此更精确区分。u32 ABI不回传first-invalid-word位置，不能宣称完整逐词诊断已由本门提供。

本次140真实输入全部沿既有合法记录，预计值只允许0/1。本补充没有执行无效路径，也不把源级证明扩大成实际覆盖。真实raw前76的缺口现已由原capsule按字节解决；新64原始hidden也已逐行绑定。源说明中8个toy fixture保持未执行历史，本次不混入。
