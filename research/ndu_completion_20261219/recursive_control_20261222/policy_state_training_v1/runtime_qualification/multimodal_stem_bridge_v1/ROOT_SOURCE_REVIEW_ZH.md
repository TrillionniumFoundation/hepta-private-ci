# Stem 接合与 F32 输入合同：Root 当前审阅

Root已完整阅读三件原文：静态类型审阅76行、F32合同180行、逐词参考源码46行，全部pin与来源包相同。
原stem/shared Encoder/CellHead已全文读过，研究分支的三件原core也逐字复核与被审main相同。

## 已发布与待验证

bridge实际研究提交为aeef87d64aee3aa00d23697c81de41dad00dd40b；独立main候选为4840389aac7761332e76deed788116148dd393a2。
PR：https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8822
两个新增源完整读回；研究lib保留原25条额外HCSN exports，仅插3行，484行。
四个Rust测试尚未执行。现有原CI已创建，观察时尚未分配runner；未将静态审阅记为编译成功。

## 数值与布局核对

逐词参考只用u32/i64，finite/±8先验证，所有移位范围与符号恢复已逐分支核对；ties-to-even误差≤2^-25。
原stem/head保持checked i128向零截断。原合法参数下累计幅值<2^67；它不保证输出通过±8门，也不给未知Encoder的Lipschitz界。
768→768 dense identity需要589824权重，超出现有262144帽；4×768+4总宽合法不能消除这一局部拒绝。
当前只准备独立输入转换模块候选，未选择或伪造 learned projector、自然模型权重或driver布局。
原始F32身份与量化Q24 source身份必须分别保留；不同原词可量化成同值，原Q24摘要不能恢复丢失的区别。

## 公共语言定义核对

另读取Rust官方[f32文档](https://doc.rust-lang.org/std/primitive.f32.html)核binary32定义、原始位接口与字节序说明，
并读取[u32文档](https://doc.rust-lang.org/std/primitive.u32.html)核From<bool>接口。此为文档核对，不是Rust运行。

作者报告中的source-only与未执行均保留原文。本文件记录Root随后完成的阅读和已发布bridge，现有任务授权继续覆盖实际验证，无需再次申请。
