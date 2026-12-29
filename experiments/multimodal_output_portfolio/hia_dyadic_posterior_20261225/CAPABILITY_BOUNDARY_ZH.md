# 当前能力、历史 F32 证据与后续边界

## 当前工具实际返回的边界

本次只读 `hia_describe` 与精确 artifact read 得到 catalog
`61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`。
所有 15 份原文逐字节保存，SHA 对账见 [DISCOVERY_BINDING.json](DISCOVERY_BINDING.json)。
读取没有创建 candidate、context、native image 或执行任务。

| 层 | 当前可用合同 | 本候选的使用 |
| --- | --- | --- |
| 直接后端 | primitive Core v1–v8；整数/bool scalar ABI；最多一个返回值 | v6，两个 u8，一个 u32 |
| 运算清单 | 50 个明确 opcode；没有 F32/F64 或向量浮点 opcode | 常量、比较、位操作、布尔、cast、select、整数加减 |
| 对象/共享库 | 内置 direct object emission，GNU ld 链接 Linux x86-64；无 LLVM fallback | 只申请 canonical shared output |
| 独立 native 证明 | 1 函数、6 ABI words、16 blocks、64 operations；unsigned acyclic scalar | 作者预计 1/2/3/56，实际资格待验证 |
| 证明不支持的算术 | 当前独立模型没有整数乘法、除法或移位 | 显式加法与位选择替代；不改变部署 profile |
| workload | 最大 512 cases；每组最多 128 参数；单返回值 | 345 组、2 参数、1 返回，warmup=0/repetitions=1 |
| artifact | inline 最多 65536 字符，路径输入有独立授权边界 | 短 assembly 与 compact workload，均走正常 inline |
| 目标内存 | 当前 target 声明 64 MiB 至 4 GiB | 申请 256 MiB，仍需实际资源准入 |

这些事实分别来自 [backend](discovery_exact/backend.txt)、
[machine validation](discovery_exact/machine_validation.txt)、
[workload schema](discovery_exact/workload_schema.txt)、
[artifact profile](discovery_exact/artifact.txt) 和 [target](discovery_exact/target.txt)。
`int.mul` 在直接后端存在，并不代表独立证明接受它。
同样，位模式比较或字节缓冲区读写不等于原生浮点算术。

当前 compiler/worker/source 身份与研究 Git commit 是不同对象；
[CONTEXT_PROFILE.json](CONTEXT_PROFILE.json) 固定前者，未来 publication receipt 固定后者。
不把研究源码已发布说成宿主整个 Git 工作树或服务已升级。

## 资源事实与尚未获得的准入

本次没有查询或解锁云账户，没有申请 Colab/Kaggle，没有申请 HIA context。
已读 target 与 tool schema 容许提出单 candidate、256 MiB、native 30000 ms、
总 180000 ms 的请求；这只是请求合同，不是剩余额度、CPU 预约或执行授权。

完整源码发布后，先核对当前 catalog/profile，再走服务的正常 context、emit、
verify 和 evaluate 检查。context 自身也不是执行授权。
若当前服务拒绝额度、能力、超时或独立证明范围，保留首次拒绝并停止；
不提高预算、不换 profile、不用本地编译器绕过，不拿历史成功代替本次结果。
精确回执必须标明实际 host/target/environment，公开派生件按范围脱敏。

## 旧 Runtime 42f 档案证明了什么

只读查看了固定 Git
`d6fe5ded0b7c7e4f018f4d1b359e344b790a3783` 的
`research/wsp_continuation_20261225_3b67/f32_mcp_independent_audit/`
三份公开审计原文；路径与 SHA 绑定见 [HISTORICAL_F32_SCOPE.json](HISTORICAL_F32_SCOPE.json)。
没有重新读取其私有模型档案，也没有重放旧 MCP 调用。

该审计针对 Runtime `42f0acd040eaf28a955191a08ad109d1625fe28c` 的历史保留记录：
两次完成的 native `patch_f32` patch/inverse，仅改变 F32 字存储的第 64/65 项；
逆变换恢复完整 9988 字节 checkpoint，头部与其余 2377 个字保持原样。
它还核对了 lease/owner 生命周期及重复请求恢复。

这是存储字修改和原件恢复证据。它没有运行概率归一化、F32/F64 加减乘除、
后验或神经向量算术，也不能证明当前 catalog 已公开这些 opcode。
本候选不复用旧 patch 的数学或权限结论。

## 将来若需要一个真正浮点节点

这是未实现、不可执行的后续接口说明，不能列入本次成功项。
最小浮点扩展可以只覆盖已拒绝 d=0 后的 `u32_to_f64(n)/u32_to_f64(d)`；
在本小域里整数转换精确，除法仍必须明确 IEEE binary64 的舍入。
它不需要先声称整个 400 维模型已迁移，但至少需要：

1. 新版本语言 opcode、类型、ABI 与转换/除零规则；精确定义舍入模式、状态位以及 loader 的 FP 环境。
2. 直接后端真实指令实现，以及独立语义模型中的浮点转换/除法和相应负控制；
   单纯整数位模式读写或 encoding rederivation 不够。
3. 保留正常值、0/1、极端比值的精确输入/输出位与首次失败，分别报告独立证明和有限原生测试范围。

当前 source 没有实现、导入、编译或申请这项扩展。
现有交付仅是 HIA 整数有理 Bayes 原语与 host `Fraction` 解码。
