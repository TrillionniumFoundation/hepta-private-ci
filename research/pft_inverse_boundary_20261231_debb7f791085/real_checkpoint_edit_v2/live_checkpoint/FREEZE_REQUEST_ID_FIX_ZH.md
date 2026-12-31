# CPU600 私有输入任务归属修复

## 问题与修复

正常 v24 runtime 在 private declaration 检查 manifest.owning_task == task_id；router 将实际 request_id 传入 plan_contract。旧 freezer 将 owning_task 写成固定旧任务名，因此新的正常请求会在 manifest 身份检查被拒绝。该问题属于冻结清单的归属绑定，未涉及模型计算或数值方法。

freeze_cloud_run.py 现在强制要求 --request-id，并把同一个值直接写入 manifest.owning_task，同时记录进冻结摘要。缺少该参数时 argparse 拒绝启动；函数入口按已有 runtime SAFE_ID 语法校验：

```python
re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
```

该语法允许 1–64 个字符，首字符为字母或数字，其余可为字母、数字、下划线、点或连字符。未增加新的授权或绕过 runtime 校验。调用方必须把即将提交正常 plan 的同一个 request ID 传给 freezer。

## 本次验证结果

已重新冻结到新目录，并保留旧冻结目录的全部 8 个文件。按完整 bytes 比较确认四个私有输入和 cloud_source.py 完全不变：

| 文件 | 字节 | SHA256 |
| --- | ---: | --- |
| cloud_source.py | 64,059 | d165f1a5a7cfe1ec21893f5f5a7dfcc19732f2b71436ef5c3e74bf579d8289f7 |
| configured_parent.features.private.npz | 2,209,173 | 71a79fd8f8c56c5127c59f29964d8c4275e49453319a107669e860e32fc859a2 |
| latest_retained.features.private.npz | 2,209,187 | a0a8155f6782415d4b25e9e5ebb84b360d63600be843330af080897a46c17080 |
| head_weights.private.npz | 506,815 | b953dcddc847f4d3e8ac6f8e78e02ce6b9cd91c46a3b7498324a83369c808a73 |
| experiment_protocol.json | 3,342 | 7f8e9cc3c615cf63086088a2b1a9fc9b780e6fc0e64c94757fc703d931c7d567 |

manifest 的唯一语义变化是 owning_task；源码身份文件只更新 builder_sha256，冻结摘要相应记录新 request ID、manifest 和运输大小身份。没有改动六个云端科学模块、四份科学输入、数值目标或资源限制。

新 manifest 为 1,160 字节，SHA256 为 10619d528249d151a781c215a7ba5d5a95babbedc77a6f235fbaa2f3e690fb2d。它通过正常 binary_write 的 create-only 写入，远端 mode 为 0600；随后以返回版本 pin 作完整 binary_read，逐字节与本地一致。该 manifest 和远端路径、写入/回读回执保持私有，不进入公共 Git。

四输入总量仍为 4,928,517 字节，最大文件 2,209,187 字节，等效 ZIP_STORED 包为 4,930,349 字节，均处于既定合同内。没有新增模型加载、encoder 前向、候选求解或训练。云执行线程已收到新归属 manifest 的确切 bytes/SHA，可以沿既有授权执行正常 plan 流程。

## 发布范围

公开发布修复后的 freezer 源码、本说明和不含私有内容的验证摘要。旧冻结包、新私有输入、manifest、完整传输回执保留在私有证据包。此修复只闭合已确认的请求归属不一致，不能作为云端科学结果成功或候选通过的证据。

修复后 freezer：25,946 字节，SHA256 8bb3849ae655d66e41772f0376cbfd4d04ba5b086f7a518aaf8c36d408ce5487。
