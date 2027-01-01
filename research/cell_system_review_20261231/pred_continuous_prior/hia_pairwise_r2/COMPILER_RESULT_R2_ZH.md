# Gaussian fixed-pairwise R2：官方编译门实际通过

本次原作业以退出码 **0** 结束。完整原 RESULT、CLOSED、源码前后校验、编译器调用轨迹和两条链接器记录均已取回，FAILURE 文件不存在。原 ZIP 的 CRC、12 个 payload 的完整字节与 SHA256 已再次核对。通过范围为 **官方解析、验证、机器码生成和链接**。VM、native 数值调用、模型执行、service、owner 和采用次数均为 0。

## 历史快照与实际结果

R1 在第 518 行被原汇编器拒绝：无返回值操作省略了赋值左侧。该次失败和原件保留。R2 在 60 条操作前加入 `_ =`，更新独立模块、profile 和完整源码身份；其他运算、控制流、SSA 值及操作顺序保持。

已冻结 R2 README、源码清单和静态结果记录的是**源码冻结时官方执行为 0**。本报告与 [PUBLIC_COMPILER_RESULT_R2.json](PUBLIC_COMPILER_RESULT_R2.json) 追加随后取得的实际编译结果，不覆盖原源码哈希清单。更早 R0 准备请求的 UNKNOWN 状态仍独立保留。

## 原方法与产物

| 原方法或进程 | 进入 | 成功返回 |
| --- | ---: | ---: |
| assemble_program | 6 | 6 |
| verify_program | 14 | 14 |
| emit_program_machine | 2 | 2 |
| compile_program_machine | 1 | 1 |
| 原 GNU ld 版本查询与链接 | 2 | 2 |

方法轨迹共 **46 条事件**，包含原调用链自身的重复验证。两个 ld 进程均退出 0，并保留原 Linux parent-death capture 记录。生成的共享库没有被加载或调用。

完整 ELF 为 **67,816 B**，SHA256 `ae8bb3b9e9fb3597aeb64a5063799e50e4d8ca1f030a19a0b942422d9d81d7c1`。

输入汇编源码 SHA256 为 `a43572787cc9d2d1830befbf4603941106e6ce673c6b0947a40eaa91d711a510`；规范 Core SHA256 为 `d71b8c398542838e644249282be1e51c214ea1b2d39def5912d8b59351458e44`。

原封闭输出 ZIP 为 **77,169 B／13 成员**，SHA256 `e06871a4df06930bc0deeca54691ae6d7ba84e53ec8f5fe8c404890781faa3a2`。

## 入口与验证范围

原规范 Core 没有显式 `exports` 字段。Verifier normalization 实际推导出 **8 个标量入口**；真实 ELF 动态导出只有 **gp_seed、gp_step** 两个同步借用字节入口，声明范围均为 17,584 B。Core 参考入口与 ELF 导出分别记录，本次均未执行。

原验证收据确认 typed closed SSA、线性资源与借用来源检查通过；backend refinement、whole-language soundness 和 native execution qualification 尚未成立。新浮点、除法、完整帧与业务 owner 资格仍需后续实际门。

图保持 **16 函数／147 基本块／1,159 指令及终结符**。Seed 2,606,801 与 step 7,328,998 是条件静态 tick 上界，不是实测 VM steps。除法保留 R1 的最小正规数 RNE 边界修复。状态 offset 136 仍是消费当前观测前的预测；它不提供消费 T=64 后的下一步预测。

## 来源与原件保管

来源为 [Hepta 固定 4959d900](https://github.com/TrillionniumFoundation/Hepta/tree/4959d90065628ef211531e7272e74d4f980d11b3)。原安装的 6,341 个文件未改；独立副本新增两个文件、修改显式 dispatcher，共 6,343 个文件。1,025 个存在依赖、47 个明确不存在路径，以及完整 source、tool、input 均完成编译前后校验。

源码后验校验在归档前完成；归档后另核封闭 runtime 产物树。原值 `elapsed_before_result_seconds=10.721110860000408` 只到最终结果写入之前，不是完整外层时长或数值推理性能。该门未提供临时状态重启耐久性、业务 owner 当前性、实际观察、权限或 RSI 接受证据。

下一步是独立冻结的小型数值面板：真实 Core 除法边界、seed／step、拒绝不写入与原缓冲区全量对照。现有两 ELF 导出不能被写成未暴露标量的 native 边界已经通过。
