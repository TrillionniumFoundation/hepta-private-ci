# TV104 与 P256 接口：已审数学和接线条件

当前状态为 MATHEMATICS_AND_INTERFACE_ACCEPTED_WITH_SCOPE；实现与实际资格仍为 0。
完整原稿、旧 consumer 源码依据、独立审阅与整数恒等式均保留原字节。
后继接受见 [ROOT_ACCEPTANCE_V1.json](ROOT_ACCEPTANCE_V1.json)，不追改冻结文件的历史状态。

已审结论包括共同分母的完整行准入、精确 TV 可行性、P256 向外包含及既有固定律核的接入条件。
精确共同分母行仍是概率模型；逐坐标区间端点不能分别当作归一化概率行。

两个最坏律端点求值得到的是 robust infimum 的上下界，
不保证给每个可行真实律提供同一个双侧包络。
固定可行 P0 可提供同一付费支持面上的凹上函数；
原 fixed-P0 lower/global_lower 不能重新标记为 robust lower。
完整实现还需名义类型、完整行检查、真实绑定和共享操作/时限计量。

## 原件

- [接口方法](basis/TV104_P256_INTERFACE_METHOD_V1_ZH.md)
- [独立审阅](INDEPENDENT_REVIEW_TV104_P256_V1_ZH.md)
- [完整身份范围](IDENTITY_AND_REVIEW_SCOPE_V1.json)
- [静态整数关系](STATIC_INTEGER_IDENTITIES_V1.json)

本次不修改 M20、TV24、Unsmoothed32 冻结科学，不增加模型或 native 调用。
