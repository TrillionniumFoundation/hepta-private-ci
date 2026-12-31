# 原生 QVI L1 完整 Z0 / resume — SOURCE_ONLY

交付对象是特定166参数/8cell/400state原生QVI。完整自有context保留所有输入帧、cursor、finalN和完整Model；随后step只读自己的cache。完整状态还保留4累计readout、8事件、两个diagnostics、TraceMode和历史trace。

生产增量：一个新Rust模块＋当前main lib.rs一行导出。原hcsn_qvi/capture不变。当前main31c70c2的QVI整字与旧父件相同；lib不同，补丁用新main精确before。其它Torch/owner/durable线路不修改，不声称项目首次forward/resume。

checkpoint仅为同进程opaque完整对象，不是未验证的跨进程wire格式。最后只以最终N归一化，再原bias-first的8项乘加；resume不重算初态或历史步。Euler/FIFO/原state容差和诊断范围保持。

未来固定回归：6原输入×2TraceMode×(original whole/typed whole/typed segmented)=36完整路径、2112原step；104checkpoint/resume，另5前置负例。分段0/1/7/8/9/中点/末前/末点。初始化后poison外部输入副本，完整Output及trace逐word比较。预期438checks/1,389,776word比较，12组原证据16,577,568B；没有实际执行。

建议审阅顺序：
1. MAIN_BINDING、THEORY、source/hcsn_qvi_full_z0_v1.rs。
2. integration最小diff与full before/after。
3. qualification两个源、PROTOCOL、WORD_LAYOUT、STATIC_MENU_BUDGET。
4. RESOURCE、INPUT_PINS、BUILD_PLAN、SOURCE_FREEZE。

SOURCE_FREEZE冻结运行四源及全部源码身份；private模型/input只封metadata，不把字节推Git。compiler/binary未来pin保持null。Root独占任何构建、科学/provider派发及ordinary ref。此前body未知请求不重放。
