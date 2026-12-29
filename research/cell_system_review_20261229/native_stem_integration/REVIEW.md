# Native phase 持久接入审计与验收

本次在基线 `c39d5c4022d39977373ea16ccf35cc6c37a7f375` 的 HIA Q24 phase 上新增本地持久消费驱动，原始 Core、ELF、table、profile、wrapper 与原证明证据不变。实现和范围说明见 `tools/hcsn/native_stem_20261229/README.md`。

## 审计结论

原 `tools/hcsn/foundation_20261227/hia_phase_operator.py` 已经执行真实 native 前向。它的 `step_words` 接受三态或八输出字，但只读取 x/v/b；所有本次恢复保存和消费都保持这些精确整数，不经浮点往返。

原 `tools/hcsn/direct_stem_20261227/session_state_v1.py` 已有严谨的 create-only 本地 snapshot，但其状态是 float32 `b`、`ready` 张量，数值契约包含 Torch/device/scan 等字段。`editing_continuation_20261228/session.py`、`session_v2.py` 和 `native_bridge/produce.py` 消费同一 Torch direct-stem。这些持久机制不等于 HIA Q24 x/v/b 的持久路径，因此没有再写一套 F32 session；新增的是具体缺失的 Q24 驱动。

新驱动的边界是研究本地对象。它没有创建 CellStateOwner、注册 writer、授予 generation fencing 权限或改变运行时 slot。分支代次只是本地 lineage 元数据，内容 SHA 只是调用方持有引用中的身份，不是认证签名。

## 独立审查发现与修复

初版把已加载 table 的身份检查放在整批计算后。独立审阅者安全复现了具体问题：先翻转 table 的一个字节，再把 FFI 函数替换成只抛异常的拦截器；合法控制会先触达拦截器，说明拒绝顺序过晚。实验没有把坏 table 交给原生代码。

最终 `state.py` 在首次 FFI 前、每次 wrapper 调用的 `finally` 中以及检查点发布前检查 table。出现变化立即关闭本地 session，并保留原已提交状态。后续 advance/checkpoint 都拒绝该对象。独立审阅者重跑的两项故障回归均通过：预先坏表导致 0 native calls；一次真实 native step 后注入变化导致恰好 1 native call，停止余下批次。

最终被独立复核的状态源码 SHA-256：`844cfc64faf24a5df92d8874875d7e8c30ad2b8604bcc76c1666de9ecc521f0d`。最终轨迹全部在该源码身份下重新执行。初版的本地探索证据保留在 `/tmp/hepta_rsi_1596/native_stem_before_review`，没有替换或伪称最终源身份。

## 最终执行证据

| 结果 | 记录 |
| --- | --- |
| 12 项测试通过，0 failures/errors/skips | `TEST_RESULT.json`、`TEST_STDERR.log` |
| 26 个独立进程、4,499 次真实 HIA phase 调用 | `RESULT.json`、`RUNS.json` |
| 4 条完整基准轨迹及所有恢复、分叉输入 | `requests/` |
| 每个事件的全部 8 个输出字、最终状态与回执 | `runs/*/TRACE.json`、`CHECKPOINT.json`、`RECEIPT.json` |
| 数值源码、artifact 与验收代码身份 | `SOURCE_MANIFEST.json` |

四个场景分别有 256、256、256、512 个事件，均在事件 1、73、192 后重启进程。完整输出逐字一致，最终 checkpoint 全字节一致。同控制分叉一致；修改控制的随机分叉与独立从初态完整 native 重放一致，并确实不同于原分支。所有祖先文件保持原样。

恢复测试还真实终止了一个已经完成 5 次 native 调用、尚未发布新检查点的子进程，观测退出信号 `SIGKILL`，随后从原成功检查点恢复，得到与不中断路径完全相同的输出。发布失败测试在独立子进程中设置 `RLIMIT_FSIZE=128`，得到 `EFBIG=27` 和退出码 73；最终 checkpoint 路径不存在，临时文件清理完成。它们验证进程终止与受限写失败，不是断电、磁盘控制器或所有文件系统的完整故障模型证明。

总 worker 墙钟 15.447126784914872 秒，包含进程启动和最后回执 fsync；子进程 CPU 11.551129999999999 秒。完整测试框架 0.956 秒、测试子进程墙钟 1.2837825390015496 秒。所有数值为本机实际记录；没有云资源申请和计费证据，货币成本为 null。

## 明确未闭合

这些结果只增加持久消费与恢复一致性证据。原独立 native refinement 对 signed/borrowed-buffer/loop profile 的缺口保持；没有新增统一误差或无限时稳定性证明，没有替换原物理参考资格，没有训练或执行完整 stem/角色 head，没有生产 owner/adoption 接入，没有 RSI 增益或资源净收益结论。
