# Pocket4 状态追加快照：2026-12-17 13:10–13:14 EST

本次在纽约时间 **13:10:14** 读取现场状态，并于 **13:14:26** 完成候选 artifact 的定向补读。它追加到上午 08:31–09:12 的已有审计，不替换此前原始回执。

## 结论

**最新完成模型没有更新，训练仍处于等待。** 最新 adapter 的完整 SHA 仍为 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`，configured parent 仍为 `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73`。当前控制状态仍为 `HOLD_NEW_TRAINING_FORWARD_WINDOW`；除了时间窗口不够，当前资源 blocker 明确是 `HOST_AVAILABLE_MEMORY_BELOW_8GIB`。这是本次新读到的状态，不能沿用上午的内存 PSI 描述代替。

控制状态文件本次 SHA 为 `1d6de6d2878a771c92cef2d076280b6dfb151baf1577ef297b13b6b0444b7837`，数据就绪状态文件为 `6975533ba0da3385650309dce02dd4eb5bbac44ee519dda25c68781b53368319`。完整字段、来源身份与边界见 [REFRESH_SUMMARY.json](REFRESH_SUMMARY.json)。

## 服务与真实训练进度

| 项目 | 本次观察 |
|---|---|
| Trainer | active/running，PID 3298；进程 sleeping，无子进程，无 libtorch/HIP 映射 |
| Evaluator | active/running，PID 3209；进程 sleeping，无子进程，无 libtorch/HIP 映射 |
| Feed | active/running，PID 2111034，有采集子进程 |
| Source health | active/running，PID 3214 |
| 作业累计计数 | COMPLETED 114、FAILED 2、RUNNING 0、ADMITTED 0 |
| GPU | 单次 sysfs busy=0；这只是一瞬时观测 |
| 当前等待阶段 | NEW_TRAINING_FORWARD_WINDOW_PREFLIGHT |
| 控制状态原因 | TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT |
| 当前额外资源限制 | HOST_AVAILABLE_MEMORY_BELOW_8GIB |
| 下一日历资格时刻 | 2026-12-17 17:15 EST；日历资格不等于 worker 或数据准入 |
| 本轮训练数据刷新 | false |

Trainer/evaluator 配置原文件 SHA 与上午一致，release 路径仍为 `08082d837b9c3d27ed2dc8dd1c87250536880120abec26a9861f983e7c08e223`。本次没有逐份重新哈希运行源码，因此这里只陈述配置字节与进程路径未变。服务存活不能写成持续进行了梯度训练；114 个完成 job 的非累计更新语义仍见前一份 lineage 附录。

## Checkpoint 身份

候选根目录共有 116 个 job 目录；其中 114 份实际候选记录位于 job 的 artifact 子目录。最新记录仍属于 job `c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286`：

- 内部 candidate ID：`8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`。
- `artifact/candidate.json` 完整 SHA：`4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9`，219,353 字节。
- `artifact/adapter.safetensors`：9,988 字节，6 个 F32 因子 tensor、2,379 个因子标量；完整 SHA 与上午及历史 source94a8 一致。
- 状态仍为 `REQUIRES_INDEPENDENT_FUTURE_EVALUATION`。该记录没有生产切换证明。
- Parent 磁盘 adapter 为 9,572 字节、4 个 tensor、2,313 个因子标量；本次完整 SHA 再次确认 52adec。不能将训练运行时补入的 ACT 初态当成 parent 文件原有的六个 tensor。

首次刷新脚本只找 job 根层的 `candidate.json`，得到 0；随后定向核对 `artifact/candidate.json` 得到实际 114 份。两个原始输出都保留。先前的 0 是扫描层级不全，不能解释为 checkpoint 消失或任务数重置。

大型 base 仍为 643,835,514 字节，其 mtime 与上午原回执相同；本次只读取 17,504 字节 header，SHA 仍为 `22ab94329063133fdd2944997b906bb6076d2cfd3e43eb05d7ea92187e9c3984`。**没有重新读取整个 base 计算 SHA。** 上午全文件摘要 `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` 仅作为原身份来源保存，不能表述为本次重算。

Header 仍有 170 个 tensor、321,908,998 个存储标量，其中 temperature 是 3 元素 buffer；扣除已知该 buffer 是 321,908,995 个标量。本次没有执行 runtime `named_parameters()` 枚举；参数与 buffer 的称谓边界继续沿用已发布的 PARAMETER_COUNT_ADDENDUM。

## 数据与网关

Source readiness 仍为 `HOLD_NEW_FUSION_WINDOW`，24 项 `INPUT_UNAVAILABLE`，usable=0、unusable=24。最后 authoritative quote 仍为 `1793768352990`，即 2026-11-03 23:59:12.990 EST；本次状态报告的 age 约 **43.549 天**。原因仍包含历史跨度不足、最新报价不新鲜、endpoint/path coverage 不足。

`tools.sock` 与 `supervisor.sock` 仍不存在。Execution 服务当时为 activating/auto-restart，退出状态 6；Gateway 进程为 active/running，但缺少 socket，不能据 service active 宣称报价入口已就绪。这些现象与上午完成证据缺失的 source-chain 诊断一致。本次没有重读 execution journal、没有向 broker 查询订单，也没有重新运行 catch-up，因此不把旧的精确拒绝分支冒充本次重新执行结果。

训练的日历/资源 preflight 与 source-readiness 是不同门禁。本次不把报价故障宣称为 trainer 没有 worker 的唯一原因。

## 只读范围与回执

现场操作只读取配置白名单、状态文件、systemd 属性、proc/sysfs 元数据、小 adapter 与 base header。两次 SSH 均实际返回 0；没有现场写入、服务重启、模型 forward、优化器、下单或取消操作。

状态刷新 Mac job 为 `1a285328c75-774e-2b43`；候选层级补读为 `1a285366b57-774e-2b5c`。前者的一次 `h_process_status` 请求发生 transport timeout，原失败保留；同一个 job 的完整 stdout 后续按 byte offset 分两页取得，包含实际 SSH returncode=0。没有因该读取超时换 key 重启状态快照。

原只读脚本见 [refresh_state_readonly.py](refresh_state_readonly.py) 和 [refresh_candidate_layout_readonly.py](refresh_candidate_layout_readonly.py)。完整原始工具回执及精确 stdout 在私有证据包内；Mac 另有独立副本。它们是新的运行状态证据，**不是新的模型效果样本**。
