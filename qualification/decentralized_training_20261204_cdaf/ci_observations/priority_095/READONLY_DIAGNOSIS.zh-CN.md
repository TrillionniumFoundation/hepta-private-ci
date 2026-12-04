# 两项原 priority CI 失败：已保留运行的只读诊断

本包诊断 Trillionnium-Chain commit `0952922ecb156c402fcbe12b502f814e95596b95` 的 workflow `47285912190`。**没有重跑原生测试、训练、模型推理或 CI。两项均保留为未解决的活性／性能 blocker。** 后续 Darwin/PQ 修补不能追认本次失败为成功。

## 1. 长历史：服务原寿命耗尽，未完成 4105 页

Job `144882411124` 的真实 Rust 进程退出 101。最终 `Connection refused (os error 111)` 的直接前因已有原始服务退出记录：配置寿命 1800 秒，服务循环在 `1800072846515 ns` 判断寿命已到，`reason=lifetime_expired`，当时 `stop_requested_before_shutdown=false`；服务退出本身成功。清理后 stop 为 true 不能改写为外部提前取消。

原固定试验要求 4105 个单 packet History 页。退出记录显示 **3221 次导入成功返回、还差 884 次**，随后下一次 History RPC 被拒绝。该次数不是额外认证的 durable commit 数；原 `durable_committed_blocks=null` 保持未知。最终激活、冷重开和 corrupt-index 拒绝阶段尚未到达，不能由前缀成功推定其通过。

500 至 3000 页间每 500 页约需 278–280 秒，即约 1.79 页／秒；完整 4105 页在 1800 秒服务期内所需平均速率约 2.28 页／秒。`4105 / 3221 - 1 = 27.45%` 只是维持相同速率模型下的缺口描述，不是某项优化可达到的承诺。原总测试约 3127 秒包含服务启动前的造链时间，不能全部记在服务 1800 秒期限内。

GNU time 原记录为 user 263.56 秒、system 514.94 秒、CPU 24%、wall 52:07.09、最大 RSS 16980 KiB、swap 0。它们不构成 OOM 证据。本次失败不得以延长 1800 秒、减少 4105 页、少验签或跳过重开／腐坏校验解决。

## 2. 压力确认：五个命名测试通过，真实业务目标未通过

Job `144882411257` 的五个计划原生测试均返回 exit 0 且未 timeout；service/sustained 两项报告通过验证。**唯一拒绝项为 `CONFIRMATION_TARGET`**：确认报告 `finite_target_met=false`。原 manifest 的 `execution_finished=false` 是顺序执行及报告验收未到成功末尾，不表示子进程仍在运行。外层 controller 的 `failure=null`、`final_host_errors=[]` 仅说明控制器／Host 准备未记错误，不能覆盖业务失败。

| 同一组七个签名诚实包 | 无攻击 baseline | 原 from-zero pressure |
|---|---:|---:|
| 原业务窗口 | 4 秒 | 4 秒 |
| 七次提交 | 全部成功，最后结束于 0.203355037 秒 | 全部成功，最后结束于 1.386114288 秒 |
| 独立导入 | 七页均成功 | 前两页成功，第三页失败 |
| 确认延迟 | 1.901117714 秒 | null，未完成 |
| 独立确认交易数 | 1 | 0 |
| finite business target | true | false |

表中提交结束时间使用各 phase 原 clock epoch；确认延迟使用 business start 为起点，两者不可直接混同。压力第三页 History RPC 在 3.590516766 秒已成功结束；独立导入从 3.590544903 秒开始，到 4.089363024 秒返回 `PUBLIC_REQUEST_DEADLINE`。错误位于该 packet 的 **work 验证阶段**，尚未完成第三页，更未完成所要求的六层确认。所有攻击包均未被接受，诚实接收前缀仍有效；这项失败不等于账本状态被攻击者破坏。

## 3. 原有观测限定了下一项优化应调查的位置

压力第三页整段导入 wall 498.818121 ms，调用线程 CPU 16.951922 ms。其 `cpu_wait` 仅 0.313403 ms；`history_epoch_open` wall 95.694166 ms、调用线程 CPU 0.401314 ms；packet work 区间约 399.34–399.57 ms。第三页因此不能笼统归因为 CPU reserve 自旋等待。

同一 work 区间的固定 Host parent `cpu.stat` 增量为 usage 96417 µs、4 个 period 全部发生 throttling、`throttled_usec` 增加 1255447。前两页 work 区间各约 0.50 秒，均为 5／5 个 period throttled。原 parent 配额为 25000／100000 µs，即 0.25 核。**这些是整个 parent 及后代的累计观测，包含攻击、诚实和其他工作；不能当成独立导入线程 CPU，也不能把 throttled_usec 加到 wall 或证明单一因果。**

成功页的 work 标签下各有 1099 次 Host checkpoint；第三页失败前已有 373 次。它们是应继续核查的具体开销，不构成删除 checkpoint、缓存 Host 判决或稀释 W1 边界的授权。phase CPU 不包含所有 scoped worker，Host 测量覆盖各实际调用线程；这些嵌套量不可任意相加或相除产生“开销占比”。

目前可确定的是原期限下的实际吞吐不足。还不能从这些 trace 断言某一全前缀重放、索引重写、持久化、签名或锁占用是主要原因；这些需继续沿同源调用链检查。保留原 4105、1800 秒、4 秒、六层确认、CPU 配额及全部验证语义。

## 4. 来源和复核

- 历史 artifact `15821016719`：55961920 bytes，SHA256 `29c2e1389ae35d89fcde63cd17bfe3e23861a939485a1eeeef86b8f58fb908cd`。
- 服务 artifact `15818842470`：9686143 bytes，SHA256 `83c8bd163372a7a5536603ac864ab99d3af0a7fffbf58e9170157f5469e8924d`。
- 两个原 archive 均与原 job 上传日志中的 hash 一致。原 archive 保留在工作目录，本紧凑包只包含诊断实际使用的原成员；不展开历史数据库。
- `INPUT_PROVENANCE.json` 给出完整 archive 身份、原成员路径／bytes／SHA，以及 job 原日志和同源源码的身份。`PACKAGE_MANIFEST.json` 覆盖包内每一文件。
- 两原 job 日志为 UTF-8：history 64527 bytes，service 2117451 bytes；64525／2117041 是 Unicode 字符数，不是文件 bytes。
- `project_diagnostics.py` 只解析原 JSON／日志并产生 `DIAGNOSTIC_PROJECTION.json`。在解压目录执行 `python3 project_diagnostics.py --output replay_projection.json`，再 `cmp replay_projection.json DIAGNOSTIC_PROJECTION.json` 即可复核投影。它不执行 native binary，也不获取网络资源。

本包记录的是**结果已存在后的诊断及可复核投影**，不是新的盲测、复现原 native 运行或原目标已闭合的证据。
