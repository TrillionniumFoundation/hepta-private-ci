# 多噪声 native 首轮实际资格：消费已编译产物

这是独立资格执行 profile 的源码。它不改变 `runtime_hia_multinoise_native_reference_v1` 中的任何 Rust 或编译源码，也不重新编译。当前没有 START、候选导入、Rust 测试、模型、目标或科学运行。实际编译 normal/ELF 身份尚未取得；模板中的未知值必须保持空缺，不能凭预期填成成功。

## 已有测试的覆盖与真正的剩余接口

冻结的 Q14 用 `Cursor/Vec` 调 `protocol::run`，Q15 在测试进程内直接调 `Session`；Q16 覆盖多个格式、handle、source、EOF 与失败会话拒绝。它们能检查协议代码，但没有执行独立的 worker ELF、OS stdin/stdout 管道或真实编译时 source/profile handshake。

新执行器先运行同一个已编译 test ELF 的原 16 组，保留完整 test harness 两流，再做两条真实进程会话，分别为 component 和 radial。输入直接取本次已成功测试的 Q07/Q08 基准 request 原词，不增加数学参数点、FD 方向、目标或模型数据。

每条新会话固定七个请求：

1. HELLO。
2. 第一次 C0_STEP，输入为已保存基准词。
3. 相同输入的第二次 C0_STEP，形成第二个真正发出的上下文。
4. 对第二个上下文做 C0_VJP。
5. MAX_SELECT 两个上下文；相同根并列，选择第一个。
6. 对第一个上下文做 MAX_VJP。
7. QUIT，完整 EOF 和正常退出。

两个上下文是必要的：原协议规定每个 primal 最多反传一次。所有 handle 均从实际原返回读取，不能预猜或沿用测试进程 handle。这样以每风险两次 forward、两次 VJP 同时验证两种反传命令及 MAX，避免添加第三个 primal。

## 调用数明确分开

| 范围 | forward 完整返回 | 成功 VJP 返回 | 其他 |
|---|---:|---:|---|
| 冻结 16 组 test ELF | 88 | 17 | 另 3 次非法 seed 拒绝；32 个原 FD 对照 |
| 新真实管道，两会话 | 4 | 4 | 14 个协议请求，2 个 MAX_SELECT |
| 新资格整轮全部成功时 | 92 | 21 | 无重新编译、无新 FD 方向 |

其中 test 的 88 次 forward 分为 80 个直接保存返回和 8 个内存协议返回；17 次 VJP 分为 14 个直接返回和 3 个内存协议返回。不能把它们称作 88/17 次外部 wire 调用。

外部会话属于显式新增的 `native-qualification-v1.external-pipes.v1` 执行范围。虽然复用已有输入，其四次 forward、四次 VJP 仍是真正的新计算，绝不记成零成本重读。

## 完整消费链

`qbuild.py` 先核实际 compile normal 的 job、完整 offset/EOF/hex 两流、退出及 durable 状态；核 compile RESULT/receipt、三个编译子进程完整输出、全部 15 个原 source/executor 身份、源码后验、归档全部成员 SHA/CRC/EOF。它把实际 ELF 原字复制到新 owned 输出，检查 ELF64/小端/x86-64 和原 SHA，再执行副本；原编译目录保持只读。

`qtests.py` 完整保存并读取 libtest stdout 中的每条结构化原件、16 个测试名、完整成功汇总和固定计数。32 个保存 FD 报告按原 F64 bound 词作精确有理比较，不重新求根、计算 tanh 或重跑 FD，不更换原阈值。

`qwire.py` 在发给子进程前先保存每条请求；每个 stdout chunk 先落盘并同步，再解析完整响应。C0 原数值字段、直接 VJP 以及 MAX 选中 VJP 与本次 test ELF 已保存的原词逐字比较。未选中动作的完整梯度形状和零值也检查。请求完成、完整响应已保留、读回字节数、失败/unknown 前缀分别记录；stdout flush 不单独充当整个作业成功。

两个会话还记录 HELLO 后及最后数学返回后实际映射文件的身份。这是实际观察的已映射 regular files，仍不构成全部浮点运行图的数学误差证明。跨两个 ELF 的逐词一致性是本执行 profile 的明确门；若实际不同，保留原返回并失败，不用误差容忍悄悄改写成运输成功。

## 仍须准确保留的缺口

冻结 Q16 中五次“已失败会话再次调用”只断言 `is_err()`，没有打印这五个错误字符串。执行器会记录这个范围，不根据源码补造实际错误原件。其余实际 stdout/stderr、全部已打印原件照常完整保存。该限制不影响 88 个 primal 和 17 个成功 VJP 的原数值字段覆盖。

本首轮外部会话只覆盖成功的两风险路径和并列 MAX；真实进程层的任意 I/O 故障注入、全部超界组合、独立 real-root winner 证明均不是本轮通过结论。旧 16 组中的唯一 max、近并列和错误路径仍属于测试进程内证据。

## 预算与启动

normal 固定 240 s、1 CPU、1 GiB、nice 15，内部全局 work 180 s。test 子进程最多 60 s wall、45/60 CPU s、512 MiB；每个 worker 会话最多 30 s wall、20/25 CPU s、128 MiB，严格串行。outer CPU 为 40/120 s，子 hard 上限不超过父 hard 120。raw 输出上限 256 MiB，归档上限 384 MiB，起始空闲至少 1 GiB。上限不保证必然完成。

root 审阅发布后，必须填入真实 compile job、normal 原件、archive 与两个 ELF 的 SHA，再填本资格 publication/authorization 和固定请求。当前仅准备源码；不因模板存在而自动执行，也不补跑失败前缀。成功需全部原结果、源码后验、完整归档、最终 receipt 和本资格 normal 的完整终态共同成立。
