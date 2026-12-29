# HIA FP64 三叶算子：实际执行结果

本目录保存三项研究态原生算子的实际资格结果：残差、隐式根斜率、七项偏导缩放。固定 96 项原生案例全部通过，另有 5 项接口合同检查通过。原始结果与完整失败检查均保留；运行没有调用完整 NDU 求解器或模型。

## 实际结果

| 观察 | 数量或结果 |
|---|---:|
| 残差 / 斜率 / scale7 原生案例 | 42 / 32 / 22 |
| 原生通过 / 完整保存输入不变 / MXCSR 恢复 | 96 / 96 / 96 |
| 独立整数参考调用 | 63 |
| 参考二进制运算 / 舍入 | 165 / 161 |
| 编译 / assemble / emit / verify | 3 / 4 / 6 / 10 |
| 链接叶 / MXCSR helper 编译 | 3 / 1 |
| 完整 JSONL 日志行 | 369 |
| 本次科学入口用时 | 1.0345598679996328 秒 |

时间仅描述本次冻结菜单，不能作为跨实现性能结论。实际载入四个 ELF，使进程 maps 变化；65 个部署文件、129 个预检文件和 31 个已记录运行库文件的前后物理身份一致。运行库身份范围是本次已记录文件，不是整个操作系统的读取闭包。

## 接口与适用范围

R08 / V04 检查保存 fixture 的身份拒绝；它们没有建立真实模型的同一次前向 tape。S05 由实际残差返回驱动提前接受，并核对该分支没有斜率调用。A04 保留完整 u64 返回值，P01 核对私有 v9 对研究指令的拒绝。O01 的原生返回先于 fixture 拒绝写入日志；它不代表实际 EpisodeCounter 已接通。

现有残差与斜率叶接受 caller 提供的 logcosh/tanh 数值，scale7 接受 caller 偏导与缩放因子。数值资格适用于声明的 RNE 字语义、输入域和 MXCSR 条件。sqrt/hypot、稳定超越函数、完整非线性 root、同前向模型绑定及正式 profile 集成仍须分别实现与验证。

## 可复核原件

- `RESULT.original.json` 是 328270 字节原件，SHA256 `03502baee7d0c67de51658a836c9f695dcea3c8f7e17583358caeb815908b169`。
- `RUN_SUMMARY.json` 从该原件与完整收取记录生成，保留原 job/request/source 身份。
- 代码与入口位于 `experiments/multimodal_output_portfolio/hia_fp64_leaves_v1/`。52 文件研究编译器闭包连同原请求、65 件部署源码和全部原生输出保存在完整证据包；官方 profile 未改变。
- [Hepta_NDU_HIA_FP64_Leaves_Evidence_R342.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-ca4f694b00408191868632521da06ddd_8da960a3c0b48191a74898256d846263&account_id=personal)：845599 字节，SHA256 `c4f69c9bb5e48e3c4f6b16ce6819c2f1d506bbfda3124a0bfc2ec42b35526b8a`。

完整 tar 含 37 件原始运行文件、收取计划和索引，共 39 成员；原始运行文件合计 6545580 字节，包括 4965493 字节全量日志。远端和本地均完成整包、单 gzip 成员、CRC、成员尺寸与 SHA 核对。收取阶段新科学调用为零。
