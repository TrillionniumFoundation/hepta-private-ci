# Raw96 R2 保存字节独立审计：实际通过

固定科学 publication `569457c6228035d18fb0c4bfd80e0d13538eab03`，审计源码 publication `fa71c67c61f57515b15ff844db4c22d0ef4c49b4`。首次唯一实际审计 exit 0；HeptaRuntime 权威终态 succeeded，输出 complete、durable、terminal confirmed，无超时或重试。

## 保存结果的独立复算

实际通过 **4,305,026 项断言**，独立核验 **32,236 次调用、64,472 行记录**：8,496 次成功、23,740 次预声明拒绝。诊断入口调用 8,050 次，actor 入口调用 24,186 次；其中 6,372 次成功的 actor 点积对应 1,835,136 Linear MAC。完整分组与状态计数保留在 `AUDIT.json`。

审计独立使用 Fraction/RNE、有号整数点积、ABI 拒绝优先级和完整自有缓冲区 before/after 字节，没有导入原 oracle 或 case generator，没有重新编译、调用原生核、运行模型、读取 targets 或新增样本。

## 原件、身份与退出

严格核对 1,138 个归档成员、91,149,536 字节，原归档与成员前后身份保持不变。核对 99 个闭合科学 manifest 和 441 个 owner 事件。1,303 项既有身份记录一致；包内实际物化的 source/profile/compiler 文件为 48 项，不能表述为重新读取全部 1,303 个外部前置文件。

内核 WNOWAIT status 0 后，真实 Popen.wait 得到 0；最终 ECHILD，observed 为空，日志无错且关闭确认。原 HeptaRuntime stdout 223 字节到 EOF、stderr 0 字节；真实工具回包与完整私有命令保留在私有原件。

独立审计耗时 4.468401076039299 秒；含解包、检查及收尾的外层耗时 4.956081789918244 秒。这是保存结果审计耗时，不能用作推理加速或质量结果。

## 保留边界

R1 因 blind 不可达 reject_15 块构建失败的真实 exit 1、5,412 次已完成诊断调用及 0 actor 调用继续保留。本次审计没有覆盖或改写 R1。R2 组件有限用例通过不自动证明全输入旧 softmax 动作等同、整路径性能改善或新数值环境的资格；这些仍须独立协议与执行。
