# 根审：真实 TRAIN 捕获阶段 A

根已逐读五份执行源码和协议 `c6055b79fff56cf5afbe214bb8620dff2baab5e1a91ae09197cd04445119dd1e`，并阅读独立源审 `f6430f4b3c18340676d08c6eed33e66d1ae41d1dc911515942e21ba45c176d71`。未发现当前静态阻断。

审查重点为四CURRENT的weights_only加载、44/48全参数与6 accepted/generation绑定、原TRAIN int16→F32除32768→F64字节、同代imageYi复用、原Predictor/terminal，以及只观察不替换返回值的Linear/Tanh hooks。32 batch8上限、无额外Tanh/求根/backward/编辑、参数与RNG前后身份均保留。

逐有效z的A64整数交叉乘准入及尾区间拒绝正确；域拒绝可完成纯捕获，但不能获得后续求解资格。完整成功还依赖最后全部原身份、五源码、协议和输入声明不变。六字段rawLE布局每臂2655360字节，原始h/z/目标留私有目录。捕获z代理与实际缩放参数后的浮点图继续区分。

可以按冻结协议执行一次阶段A：ROG原CPU环境，2GiB、单CPU、nice15、内150秒/外180秒。执行前远端字节核验、实际cgroup和create-only门必须通过；失败保留，不扩矩阵、阈值、资源或换loader重试。此处为执行前审查，不是模型结果。
