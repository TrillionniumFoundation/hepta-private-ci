# E6 147 机器包络：独立静审

全文只读审阅 `PROOF_AND_SCOPE.zh.md`（15,913 B，`a6a92a2e2d1cf6772be8130f0a7e7713fae6d9dc804500a3ec54ac11c5446e60`）及 `enclosure.py`（17,687 B，`34a6c733b746ba05168a89f25773230385d4aa899947ba15a9d61d61ed9563be`）。没有 import 模块、执行 RN、包络、fixture、模型、图、PMF、Core 或 native；未改冻结源，未核外部文献或现场 BLAS。

在指定的逐乘逐加 RN64 数学程序范围内，未发现阻断。

- F0/F1、基线 e0、实际保存差 D 均使用精确有理数。ν=e1−e0 及 [−E−e0,E−e0] 正确；计划响应与写回响应差另列，没有再次舍入的宿主相减。
- product、prefix 与 bias 的误差递推与证明一致，输入误差只计一次。对应操作前的 finite 门严格小于 2^1024−2^970；保守门失败返回未证，未声称实际 overflow。
- binary64 解码、整数格点定位、ties-to-even 商余数、normal/subnormal 交界及 overflow 中点一致。精确抵消、异号零加法、−0+−0 与乘法 XOR 符号处理正确。这仅为源码静审，不是新 RN 执行资格。
- argmax 的严格/弱比较及排除条件符合最低 index tie。竞争者 index 较小时，目标保证需正下界，排除可用上界≤0；竞争者较大时，保证允许等号，排除需负上界。未证明保证不等于模型失败。
- hidden48 同字、第四行/第四 bias 的保护切片、0/4/5 分数索引、3×49 planned layout 及实际 147 词差范数一致。signed zero 仍由字节门处理。
- actual scope、未知 profile 均不能激活实际资格；profile 严格类型比较，不把 0 当 false。所有 quality/adoption/actual 标志 false、decision null。head 同字也不把旧未知 backend 的 actual no-op 身份补成 true；e0 锚定不能证明实现等价。

给定记录和 source SHA 不认证来源。真实上游、mask、terminal producer、BLAS 算序和环境仍需独立证据；源码不继承旧 159 半径，只报告实际保存差 norm2。未来统一 coordinate envelope 仍是新规划工作，本轮没有构造它或求候选。

未审 test/qualification driver 的完整执行闭包，不能计为 12 方法已运行。291 是三行指定程序的条件 RN 操作数；检查器使用 Fraction 传播界，实际 RN reference 调用仍为 0。
