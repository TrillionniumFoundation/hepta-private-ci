# 资源发现补充：已存在的官方 Colab 路由

本补充不修改已封存的 desktop 包，不启动云任务、不恢复 ROG target、不改变 launcher、锁或 registry。ROG 第二次取消后，后续门槛保持停止。

## 局部负观察不代表 Colab 全不可用

先前检查范围是可见工具/插件目录，以及选定主机 PATH 中列举的 h、hepta、hepta-runtime、HeptaRuntime、kaggle、gcloud、colab、jupyter 等可执行名和选定 Python 的对应包。它没有枚举全部账户、虚拟环境或 launcher 别名，也没有覆盖具体的 hepta-colab-account 名称。不能从这些局部负结果推断 Colab 全不可用。原包已经保留此范围限制；本补充加入后来获得的具体历史证据。

## 固定来源与实际只读范围

本任务完整读取了 hepta-private-ci main 固定 commit `dc6deeb06c42da6d304a80c97817fe3ef43f577a` 中以下三份文档的本地固定副本，没有重新提交、收集或释放其中的云任务，也没有重新核当前 installed runner。

源目录：[tools/hcsn/reflected_comparison_20261221](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/dc6deeb06c42da6d304a80c97817fe3ef43f577a/tools/hcsn/reflected_comparison_20261221)。

| 文件 | bytes | SHA256 |
| --- | ---: | --- |
| HOST_CONTRACT_REVIEW.md | 5,976 | d5ee684107b05340ff53144b4f71c160aadc04331d822178d3b4838c8c2d48a0 |
| CLOUD_METADATA_REPORT.md | 2,943 | 143b6580c0d6a93f87ebfeae9959d73807a1333478d078ea0a77574d779c86b9 |
| CLOUD_METADATA_RECEIPT.json | 2,241 | 316e6faeb66e0ce04d26db996b38d2f5f3abdd4dcfb42be5cc0af7623ddbc87b |

HOST_CONTRACT_REVIEW 记录：ROG 官方 hepta-colab-account launcher 指向 private-inputs-process-dispatch-v1/release_dispatcher.py，dispatcher SHA256 为 `e9b28803bd7a83dcbc9524fb98dbdc5c586c0d9c7f84a8ff9bffe1f3f471dbba`。原审阅者实际读了安装的 dispatcher；compute-router 标签为 v17。dispatcher/标签本身不是固定科学 runner release 身份，该报告未声称完整 installed runner 已逐字核验。

CLOUD_METADATA_REPORT/RECEIPT 记录一次真实 Colab CPU metadata probe：submit_attempts=1、compute_succeeded=true、cloud_execution_stopped=true；998 B 原产物取回且验证。记录机器为 x86_64、Intel Xeon 2.20 GHz、Python 3.13.18、glibc 2.39，那个 runtime 未装 Rust。此 probe 为零模型调用、零训练更新，窄计时不是训练时间或本次 Rust 门槛成本。

同一生命周期虽然取回输出，但 release/reconcile 返回 FIXED_RUNTIME_NOT_FOUND，cleanup.state=unknown，fully_collected_lifecycle_confirmed=false；先前两次 collection 为 ACCOUNT_OR_REQUEST_BUSY。这证明官方路由存在并曾完成真实 metadata 执行，不证明资源释放完成，也不证明当前 runtime 可立即运行本大型 Rust 门槛。

## 后续边界

如后续另行启动资源任务，应通过官方 launcher 的新任务流程，核查原 job 生命周期、实际 runner 身份和实际限制。不能修改 registry、账户锁或绕过已发生的取消/生成产物清理。此次仍是唯一 ROG worker job cancelled/−15；49 PASS、1 TERM、另 7 项仅从冻结源确定且未观察到 START，不产生第三次构建或验收。
