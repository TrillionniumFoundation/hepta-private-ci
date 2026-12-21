# 真实整数 actor B 组：独立静态审阅

## 结论与身份

对 `native_loader.py`、`qualify_native.py` 共 277 行逐行审阅，并读取 A 组身份、生成 Core、构建代码及协议作为依赖。在指定静态范围内，未发现确定的功能错误。B 候选清单 SHA256 为 `6b26055ee29682a0ec91d21d0f68c8a8de4ccbdacbf22a1c3b967ce9abd95f30`；A 清单为 `03fc7dc18be49ba19473b725da6c60a7263d6138b607b4ef50f61bbc43209103`。

loader SHA256 为 `e5fe1dc5877e50324cbf848f3df324dde3665bf6d653661d96cc909ebc622a29`，integer worker 为 `7a38db064128bf5bbab74b3bab4c732b203963209859ad33c2f18d6baa770d2f`，共同协议为 `3e2e73683f2602212abda60b7ff99475a65bb2f3a10094fe4289f256b4da44fc`。完整原字节保存在本目录 `reviewed_sources/`。

本次仅运行自己编写的标准库身份记录程序和 AST 解析，没有导入候选、生成 Core、编译、运行 native 或模型，没有读取权重、样本或 targets 数组，也未修改候选。`AUDIT.json` 的 passed 表示本项静态审阅完成，不能替代真实 profile 的运行资格。

## 原生返回值、字节序和缓冲区

固定 Hepta `a2bc7dd6d479ca667098b83bc4c9fcce87e92580` 的 borrowed-byte wrapper 返回 u64，高 32 位是 ABI 状态，低 32 位是 Core u32。loader 使用 `ctypes.c_uint64` 接收完整值，先要求整值为 0，再允许成功；没有截掉 extent/null/alias 的高位错误。

输入通过 `<96q` 写成 768 个 little-endian 字节，Core 逐项 load u64 后 wrap 为 i64，负数保留原二进制位模式。输出先 wrap 为 u64 再写，worker 以 `<3q` 还原三路有号分数；这与 profile 的有号整数点积相符。

adapter 每次创建并持有 source/destination，普通调用互不重叠。input 或 output 长度 769 的 fixture 实际分配了至少相应长度，随后由 wrapper 的 extent=768 拒绝。null、overlap 和 adjacent 都是明确的 owned-buffer fixture，并固定为 768/24 的长度；不接收调用方任意 native 地址。

相邻成功把 output 放在 source 768B 之后，两个半开区间不重叠。成功要求输入和指定输出 24B 之外的全部已分配字节不变；拒绝要求 source 与 destination 的完整 raw bytes 都不变，含 guard 及实际分配的尾零。overlap 拒绝时仍检查整个 source，所以不会因 output 指向 source 而漏掉已观察字节的变化。这些检查只适用于适配器持有的实际分配，并非任意指针真实性判断。

## 拒绝顺序和固定调用清单

foreign wrapper 在进入 Core 前检查 extent、非空长度的 null、地址加法和可变区间交叠。Core 随后检查 input 恰为 768B、output 恰为 24B、全部 96 个整数域，最后才点积，且三路算完才写输出。故短 input 对应 10，错误 output 对应 11，整数域越界对应 12；foreign extent/null/alias 对应 `1<<32`、`2<<32`、`4<<32`。B 中各 fixture 的预期状态与该顺序一致。

每个 profile 的固定清单是：零、全正界、全负界共 3；96 个坐标各两符号共 192；两交替符号共 2；合计 197 个数学箱向量，再加 1 个相邻成功。拒绝包含 3 个短 input、5 个错误 output、2 个 extent、2 个 null、2 个 overlap、4 个坐标各 4 个越界值，共 30。因此每项 198 正常 + 30 拒绝 = 228 次；18 项计划 4,104 次，其中正常 3,564、拒绝 540。

零界坐标可能产生相同数学向量，但清单仍分别覆盖坐标槽位，未把它们称为独立样本。箱向量覆盖输入界，并不声称是生成器可达状态。域外 fixture 全部仍可安全编码为有号 i64；坐标 92 使用该 profile 实际的预算域界，而非旧 int16 合成范围。

正常输出由独立 Python 整数循环计算 96×3 点积，逐前缀核对已给定绝对界。原生成功与该整数结果逐项相等，同时检查字节保持。拒绝在 dot 前发生；其点积 MAC 为 0，但仍有真实输入及域检查成本。这里记录的是资格诊断工作，不能提升为部署性能结论。

## 装载前后的证据绑定

在 CDLL 之前，loader 核对预先给定 SHA 的完整 build manifest、成功 build RESULT、固定 Hepta/linker 前后身份、最终七源 freeze、复制输入身份及完整 profile。生成 Core 的 JSON 必须等于同一完整 profile 重新构造的结果；shared/core 文件身份与 build RESULT 相符。

A 组 build 已用完整 v2 manifest 核对 overall/driver 同为 0、output_complete、ECHILD、observed=[] 及 inner 437 次；B 再检查复制的成功 v2 outer 字段，拒绝以 v1 的 inner pass 替代整体通过。profile 从预先固定的成功 prepared manifest 和原量化 freeze 绑定，当前旧五源及父源也纳入身份门。

`path_qualification` 模式还要求该 build/profile 对应的 integer RESULT 与其完整 manifest，要求 calls_completed=calls_verified=228、normal=198、refused=30、末尾身份不变。对象装载后及 worker 收尾再次核对 build、native freeze、profile/父源和 integer manifest；读取或身份失败不会产出 passed。

预期 SHA 必须由后续已冻结的正式执行计划给出；这些函数不负责认证任意外部传入的 SHA。build/integer 的 inner RESULT 仍不能单独替代正式外层的真实进程退出、deadline 与生命周期收尾。协议已经明确后续这一门，当前不据静态审阅宣布整体执行完成。

## 失败保留和剩余执行边界

worker 在每次 native 前先写 before_call 并 flush；只有调用实际返回后才增 calls_completed、写返回字节，验证通过才增 calls_verified。abort 不会被补写成完成；外层必须保存其退出码与已刷新 stream。普通异常保留 traceback，已有 loader 时再尝试末尾身份核对；构造失败也保持整体失败。

CPU 60 秒、地址空间 512MiB、禁 core dump 是 worker 的限制，不能代替墙钟 deadline 或进程收尾。C 组真实路径、统一 18 项调度、外层和最终全源 freeze 仍需各自闭合；本次未审定其未交付部分，也没有旧 F64 softmax 全域动作等价、NDU regret、质量或加速结论。

没有提出必须修改 B 组的确定问题。本目录完成清单后封存；候选以后变化须以新摘要重新界定审核。
