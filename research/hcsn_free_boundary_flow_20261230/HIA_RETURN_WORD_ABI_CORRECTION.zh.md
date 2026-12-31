# HIA pair-edit 外部返回字 ABI 勘误

2026-12-30。本勘误修正冻结包 `hia_pair_edit_v1/README.zh.md` 中的外部 C 原型和返回码范围说明。原包作为此前实验的固定证据保持原字节；新的调用者应采用本页的返回约定。

## 1. 需要修正的说明

原说明给出的 `uint32_t replace_pair(...)` 混淆了 Core 的逻辑返回型与原生借用缓冲区 wrapper 的外部返回型。Core 的确返回一个 `u32`，但实际导出的 wrapper 返回一个 **64 位字**：

```c
uint64_t replace_pair(uint8_t *buffer, size_t length,
                      uint64_t expected0, uint64_t expected1,
                      uint64_t replacement0, uint64_t replacement1);
```

其六个 SysV AMD64 实参依次为 pointer、length、两个 expected 字和两个 replacement 字。实际返回字应按以下规则解释：

| 部分 | 含义 |
| --- | --- |
| 高 32 位为 0 | wrapper 成功进入并完成 Core，可解释低 32 位 |
| 高 32 位非 0 | wrapper 层拒绝；低 32 位不作为 Core 返回码 |
| 高 32 位为 0、低 32 位为 0 | Core 完成两个字的条件替换 |
| 高 32 位为 0、低 32 位为 1 | 16 字节跨度内，原字不匹配，缓冲区不变 |
| 高 32 位为 0、低 32 位为 2 | 已通过 wrapper 的跨度限制，但长度不是 16，缓冲区不变 |

冻结发射配置的外部跨度上限是 **32 字节**。因此原表格中的“长度不等于16均返回Core码2”需要限于通过 wrapper 的输入。长度超过32时，wrapper 先行拒绝。

## 2. 静态证据

本轮重新对已公布的 base64 载体解码并核对完整 ELF：13,720 字节，SHA-256 为

`88336b8b505219feb498f0f7d08d9eefd6e9f7a19a922a0957571bc4ca0055cd`。

该 ELF 的 `replace_pair` 导出入口将六个寄存器实参保存在 wrapper 帧中。静态反汇编显示：

- `length > 32` 时返回 `0x100000000`，即高 32 位错误码1；
- 正常 Core 返回路径显式清除高 32 位，只保留其逻辑 `u32` 结果；
- 其他 wrapper 输入检查也使用高 32 位报告错误。

如果使用 `ctypes.c_uint32` 读取 `0x100000000`，调用者会只看到0，丢失 wrapper 拒绝信息。新 `drift_weight_program_20261230/native.py` 因此使用 `ctypes.c_uint64`，保留完整 `raw_return_word`，先检查高位，再解释 Core 返回码。

这项结论来自完整字节身份和独立静态反汇编。静态检查本身没有加载或执行 ELF。新资格包含实际分配33字节、声明33字节的有界控制；其运行结果须由新的独立实测记录提供，本页不预先宣称该控制已运行。

## 3. 对既有实验的影响

冻结旧工作负载的长度均在0至32之间，16个案例中没有覆盖长度33的 wrapper 上限拒绝。因此既有案例的低位返回0/1/2和全缓冲区哈希观测仍保留原记录；本勘误不把过去没有执行的 wrapper 控制补算为已执行。

旧说明中“六字 ABI 已审”的范围不足以支持它给出的32位外部返回原型。本轮补足的是实际返回字约定，并明确修正这个文档错误；没有据此宣称完成任意借用缓冲区后端的普遍精化。

调用者仍须提供声明范围内存活的内存，并在整个同步调用期间独占可变范围。实际分配33字节的上限控制满足内存存活条件；本实验不通过伪造指针或提供小于声明长度的分配来测试 wrapper。该函数没有并发 CAS、锁、崩溃原子性或真实 checkpoint 激活合同。

## 4. 固定来源

- 原始逻辑程序与发射证据：`hia_pair_edit_v1/ADMITTED_CORE.json`、`hia_pair_edit_v1/BUILD_EVIDENCE.json`。
- 原始载体：`hia_pair_edit_v1/pair_edit.so.base64`。
- 本轮四源独审：`DRIFT_WEIGHT_PROGRAM_SOURCE_REVIEW.zh.md`。
- 新外部绑定：`../../tools/hcsn/drift_weight_program_20261230/native.py`。

原冻结24件包未被重写；新勘误与后续执行记录由新的发布清单单独标识。
