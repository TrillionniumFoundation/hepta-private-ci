# Stage A 原始测试、最终源码与完整证据包

Stage A 的原始完整 Worker + Neuron 测试于同一次 Nextest 运行通过 583/583，0 skipped、0 retries，14 个 binaries。UUID：125ed14d-1618-4b88-bc90-82a9f25a661d；h 原始作业：1a2a7195a3f-d253-19c80。583 已包括 6 项新增库测试。较此前仅 --lib 的 545 项，差额为 6 项新增库测试和 32 项原已存在的 integration/bin 测试；不能把 583 写成新增 38 项测试。

原测试之后执行了仓库要求的 scoped just fix 与 just fmt。自动修复曾越界修改 Agentd 的两个文件；该事件、原差分和只恢复这两个父版本文件的实际作业完整保留。最终 12 个源码文件已作为 commit 39d15a87b7b075578e1f837be9cbe26edb4d3055（tree 52a4c1e1ffc10b2ad22efabcde5d3fc1589cb5d6；parent 0344d651807de6ec41f0d91bec474e8bea93b807）推到 feat/cell-mem-credit-fcf2-20261224，draft PR #8795。最终格式化字节与原测试字节均保留，并有完整差分；没有声称格式化后的字节又经过复测。

## 完整归档

- archive：13,925,358 bytes，SHA256 297361fc77ccdf855a42feac14434470519b5501c4154be294429ad07c1da4f1。
- 715 个成员已逐一验证；27 个二进制 part 按 TRANSFER_INDEX_V2.json 的明确顺序连接即可还原原归档。
- DELIVERY_INDEX_V2.json 与 MEMBER_MANIFEST_V2.json 含原文件、保留副本和成员的完整校验信息。
- 原始成功测试的全部日志、JUnit、tested source、完整前后源码清单；错读共享 target JUnit 的失败收集尝试；修复、越界观察、精确恢复、格式化、最终观察的八个原作业证据；最终源码和完整差分，均包含在归档中。
- 更早的 E0631 编译失败已独立发布于 commit 57b55ce4；本包保留该归档的精确引用。失败不会被成功结果覆盖，也不会计入本次 583 个通过测试。

打包作业 1a2a74bfcfa-d253-1a317 实际退出 0，仅读取保留证据并建立归档，没有新增 build、test、模型或 HIA native 调用。缺失的 CPU、峰值内存和完整主动运行时间保留为 null；作业墙钟、测试、编译、收集与打包各层成本不得相加重复计费。打包最后写出阶段明确未计入已有测量。

本结果证明该版本的参数与源码适配功能测试通过。owner 的 17 项普通测试、21 次真实 HIA 垂直链、受控持续学习效用与 RSI 属于后续独立门槛，不能由本包代替。
