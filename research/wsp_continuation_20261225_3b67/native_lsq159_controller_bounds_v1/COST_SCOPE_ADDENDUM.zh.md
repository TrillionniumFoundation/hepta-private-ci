# 成本口径补充：单遍 native 设计与双重内容规格复核

本件追加于原准备冻结之后；原9个文件和`FREEZE.json`均不改写。0算术规格、oracle、矩阵、solver、Core/native执行。数学、停止规则与48项菜单不变。

原协议的`integer_MAC_design_upper_per_point=204732`对应**一次**方向/gap计算及一次保留提议比较的拟议native算术路径：

`143748（方向）+21780（gap）+4356（可选epsilon）+34848（两个gap比较）`。

它不是把两个Python规格函数直接连续调用后的总成本。`bounds_spec.complete_bounds`先计算方向与gap；`controller_spec.verify_bound_content`为检查保存内容关系，会再次调用`direction_from_scaled`与`feasible_gap`。若未来tiny driver或wrapper按这两层原样连续使用，方向/gap的代数被做两次。对应同一schoolbook容量的保守设计数应为：

`2*(143748+21780+4356)+34848 = 374616`个32×32整数MAC项，

另计norm、clear/add/shift/compare、加载、状态验证与Python大整数实现的实际成本。没有epsilon时有部分项不执行，但不得据此把未测墙钟填成0或假设独立计时。

新HIA如采用已绑定实际packet的单个内部计算路径，且step在同一受信数据流中消费该路径刚计算的结果，可以按单遍204732设计；这仍需该新source的数据流证明、完整静态指令界和独立资格。若采用两个可被外部单独调用的组件，就不能仅为省计算而跳过内容/来源验证，也不能把单遍设计数冒称双组件实测成本。

因此两个数都不是已编译Core上界。原≤65个fixed-λ点、旧单点90911072静态ticks及无执行授权的结论不变。后续任何正式资格必须分别冻结算术计算、独立复核与数据搬运次数，累计计费。
