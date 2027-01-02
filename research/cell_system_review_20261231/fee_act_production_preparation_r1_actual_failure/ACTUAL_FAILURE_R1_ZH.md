# ACT preparation R1 原次失败与完整保管

本次 preparation-only 任务在完整环境冻结阶段失败，正式 B3、Rust 构建与测试均未开始。**整体资格不接受。** 原次失败、完整日志和归档保留；没有重跑原任务，也没有执行 ACT 或 forecast。

## 已完成范围与首个失败

固定输入来自提交 `d1a7deae5b5f58eca774312c1516089a1336ea5e`。前 14 个工作流阶段成功，涵盖实际触发父与变更路径核对、固定生产父像、23 个候选源的完整覆盖、3546 个官方编译器文件、V8 与 Cargo 准备。准备后的源码清单为 58,215 项；声明的 194 模块与 2 平台只是输入元数据，不能当成 B3 产品通过。

第 15 阶段 `Freeze actual complete environment` 的原异常为 `ValueError: bounded ordinary file`。调用链为 `prepare.environment → prepare.stdlib_inventory → qualification_common.stream_pin`，当时拒绝的合取条件为：

```python
stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= (192*MiB-total)
```

该条件同时检查普通文件类型与剩余总字节额度。原实现没有在拒绝前保存触发路径、lstat、已用额度或部分完整清单，因此现有原件不能进一步确定是哪一项为假，也不能确定文件名、文件大小或文件类型。不能据此声称某个静态库过大、某个符号链接触发，或 stdlib 总额必然超限。

第 16 阶段 B3 / scoped fix / fmt 被跳过。本次实际计数为环境冻结调用 1；官方编译器函数、B3、Rust 候选构建、Rust 测试、ACT、forecast 和 owner 调用均为 0。

## Collector 的退出与证据完整性

Collector 完成了原证据封装，原结果中的 `failure` 与 `custody_error` 都为 `null`，并给出了已闭合 ZIP 的完整身份。它同时如实保留 `accepted=false`：没有 worker、outer、保存件 reader 或 B3 成功证据，因而最终资格谓词不能通过。Collector 的退出 1 是此资格拒绝，不应描述成归档丢失或归档实现失败。

原外层 artifact 为 15,346,003 字节，SHA-256 `15120163c6acae7fd9a53697c5b44145ce22c5366c4353b69c90c6d7d4b401eb`，含 6 个成员。内层原 `CLOSED_RAW.zip` 为 15,338,789 字节，SHA-256 `678b3ba451d77e28e960a9d7add12649911626ffd3e8021952fe1c3f2d75b303`，含 151 个成员，其中 150 个 payload 的原始总量为 60,731,096 字节。

本次只读保管已逐项核对 150 个 payload 的完整 SHA-256 与 CRC，并核对 77 个已发布载荷及完整 manifest。原日志、原工作流与 job API、artifact API、转移回执、源码、内外层 ZIP 均已存入私密归档；公开材料仅包含去操作标识的状态、计数及内容身份。该复核没有导入或调用科学候选。

## 后继修订的边界

现有普通文件、O_NOFOLLOW、稳定文件身份、精确 EOF、4096 项与 192 MiB 总额检查保持。独立后继只补诊断：在拒绝前保存触发路径、lstat 类型和大小、已用与剩余额度、已经完整核验的清单前缀，以及可区分的错误类型。初次盘点与后续冻结环境复核都必须覆盖。

新的诊断源码和机械回归应有独立版本与实际回执；当前原次失败不改写，未来结果不倒填到本记录。本记录不授予任何新的 B3、Rust、ACT、forecast 或 owner 执行资格。
