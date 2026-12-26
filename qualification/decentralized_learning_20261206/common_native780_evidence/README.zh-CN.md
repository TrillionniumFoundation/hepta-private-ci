# Common780 原生资格与首次真实 Hepta 接入

本提交仅封存证据；受测产品源仍为 `780177fcc42ea65f4410d14116d9c342ab3dc871`，tree `ddf853e51f8ec459b81dc8c7804b140f361fc3da`。后续 formatter、candidate predictor、provider-failure diagnostic 和即时 Memory 接收修复各有自己的源码与资格身份，不能倒算成本次已执行版本。

## 已执行结果

- Mac：真正的 detached worktree，12,413 个 tracked entries 按 content/mode 校验；operator 2/2、launcher 6/6。原失败的准备、依赖缓存问题、后续 Clippy scope guard 以及格式修正都保留。按仓库要求 fix/fmt 后未重跑测试。普通 production operator 与 integration-test feature-union binary 的 SHA 不同，归档明确区分。
- Desktop：实际 `just bazel-lock-update`，Bazel 9.0.0；命令 49.722351 秒，外层 244.906859 秒。11,476 个非 qualification build inputs 的前后身份一致，`CHANGED_INPUTS=[]`，MODULE.bazel.lock 与两份 Cargo.lock 未改变。937 个 qualification paths 明确未投影；不是完整 Bazel build/test。
- 真实 Hepta：两个批次合计 4 次实际请求。第一次模型不在当前账户 catalog，0 paired；使用实际 catalog 默认模型后 3 次请求得到 2 条 training paired capture，第三次为账户 usage limit，5 条预定任务未尝试。0 retention、0 fit、0 candidate adoption、0 usefulness/PoUW。没有继续请求、换模型、换账户或购买配额。
- 独立审计 02 对两条原输出完成内容、14D Q24、线程/轮次、来源摘要与最终答案摘要的一致性核对；审计 01 的 tuple 字段误读失败也原样保留。未导出的完整事件流摘要仍是 opaque commitment，不能从 JSON 恢复原私有 capture 或 Memory authority。
- 原专属 launcher 已通过精确身份绑定的 wrapper 正常停止；子进程 exit 0 与外层 cancelled/exit 0 分开记录。没有停止用户其他 Hepta 进程。

## 原始归档

| 路径 | 范围 |
|---|---|
| `../common_mac_780_qualification/mac-common-780-qualification.tar.gz` | 61 members，完整 Mac 原生资格 |
| `../live_native_780_evidence/live-native-safe-evidence.tar.gz` | 86 members，公开结构化任务、有限真实结果、原失败、独立审计及生命周期 |
| `../../common780_bazel_lock_20261206_dcd2/common780-bazel-lock-qualification.tar.xz` | 27 members，实际 Bazel gate、两次失败准备及前后锁文件 |

归档排除凭据、私钥、custody、registry/final-use 状态、Memory agent storage 与 inference journal。真实两条 paired JSON 不构成可重新签发的 capability。当前旧批处理在第三次 provider failure 时没有进入稍后的 Memory/training 阶段，这一数据持久性缺口由独立新实现继续解决。

两项大归档仅以精确路径加入既有 intentional-asset allowlist。512,000-byte 阈值及 checker 均未更改。所有有限资格都不等价于跨用户泛化、真实持续训练、Foundation Model 或区块链安全证明。
