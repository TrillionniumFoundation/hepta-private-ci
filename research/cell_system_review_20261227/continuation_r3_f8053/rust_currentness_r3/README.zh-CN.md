# R3：真实 canonical Cell 接线与 admission 清理

本增量交付 44 个源码文件（26 个既有文件、18 个新文件），基于已经发布的 Rust f6bad9860b4fb6d182ca0d941f5cfab87c325d6e。其余 38 个已验证源码文件沿用前一增量，形成 82 文件的核对集合。根审阅逐项验证了 44 文件长度、SHA256、Git blob 身份、封存源码字节，以及当前远端 26 个既有文件的修改前 blob。

## 实际行为

canonical pipeline 可在异步神经计算前保留原有拥有者和已完成前缀，在完成后恢复同一轮请求；恢复时再次验证原截止时间、oracle 与前缀身份。Cell/worker 路径读取原 run writer 的已提交状态，并保留模型、请求、授权和来源绑定。该增量尚未默认安装部署方选择的 neural binding；后续 R4/R5 继续处理强制安装映射和当前提交读锁。

admission 在新 run 已进入 Admitted 后发生后续失败时，清理该 run、保留原失败原因及已提交 policy receipt，并报告清理本身的失败。已有幂等 run 的状态不因重试失败而被撤销。超时和取消沿用原始起点与截止时间。

## 标准门禁与源码核对

直接解析原 JUnit 后确认 993 个实际通过用例：

| 范围 | 通过数 |
| --- | ---: |
| codex-hepta-neuron | 324 |
| codex-hepta-intelligence | 107 |
| codex-hepta-agentd | 368 |
| codex-hepta-infer-worker-host | 193 |
| 既有 qualification-legacy-learning-write 真实 owner 专项 | 1 |

Agentd 原有 6 个默认跳过用例未计为通过。Neuron 与 Intelligence 的结果从此前相同源码/依赖输入的成功阶段沿用；只有 Agentd timeout 测试夹具的签名期限随后变更，CARRIED_GATES.json 保存逐项来源和输入身份。没有重复运行这两套用例来增加计数。

执行命令为工作区既有 just test -p ... --locked --retries 0 --cargo-profile dev-small。四个 crate 的 just fix、格式化和 diff 检查也已完成。格式化后的六文件剩余差异已人工核对：测试模块 import 整理、一个未使用 glob 删除及 cfg(test) 等价短路 let-chain；生产行为未因此改变。未修改 Cargo.lock 或工作区依赖清单。

最终输入审计核对 10,802 个固定构建输入，其中 10,766 个未改；另 617 个原克隆非构建路径与固定 archival HEAD 的 blob 和 mode 全部一致。源码无缺失、无未声明修改、无模式漂移。当前 main 与固定 a09f6a410113eea200c5d4651d1c61d8dc7e0fea 再比较仍完全相同。

## 保留失败及范围

完整归档保留 v1–v4 编译/测试失败、JUnit、修复、格式化、输入审计失败及纠正记录。两项 retry 测试改为复用原签名评价；timeout 测试的签名期限修正为 1 秒以触达真正的原 2 秒传输超时，生产验证和超时均未放宽。

依赖 CLI 在成功测试前后被实际记录为存在，随后两次在同一绝对路径缺失，原因尚未确认。一次补建恢复为相同 385,046,688 字节及 SHA256 3c375f909ffbf4eed1abdd60833e3d2010e226cf9ba92760958614155dfeadbe。该产物的执行后生命周期稳定性仍开放；不把当前临时文件存在等同于部署稳定性。

归档 combined-r3-verified-export.tar.gz 包含全部 284 项、5,564,512 字节解压内容；压缩原件 1,047,204 字节，SHA256 23507c0daff4169879536e2b60437e3b34bdedb6225657ae3c48bf051bc043ce。它保留完整源码集合和失败历史，目录中的 JSON 为直接审阅摘要，完整原始 JUnit 位于归档内。全仓所有测试、默认生产学习、全部七类细胞能力和 RSI 均不由本门禁证明。
