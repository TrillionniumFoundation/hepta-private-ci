# 完整 Source Memory 原生产物读取：阶段一

代码提交：`c1d7baa`，4 个文件、418 行新增。该阶段把原本只在 Python 中完整保存的普通计数 Memory 产物接入 Rust 的有界读取合同。它没有把计数 Memory 填入 Qwen 的 1024 维向量、StemV1 的量化权重或一个伪造的 neural encoder。

## 本次真正闭合的内容

`SourceMemoryArtifactV1::from_original_bytes` 读取完整 POLICY、DOMAIN 和原 53d checkpoint，校验三个原文件的完整 SHA256，逐项连接全部记忆状态、全部校准映射、TRAIN/DEV 来源、父 checkpoint/protocol、递归 Python source manifest、运行时身份、估计器 descriptor 及原 domain binding。每个 mode 的 60 条原训练记录全部保留；没有追加训练标签。

嵌套原始 JSON 数字按原字节保留，哈希不经过 JSON→f64→JSON 转换。重复字段被拒绝。`qualified_risk` 必须仍为 null，旧域必须 UNBOUND；将 null 改成 0.0、把 native 权限改成 true、修改一个校准数字后重新计算外层哈希、改变保留记录数或伪装学习来源，都不能通过本合同。

该结构只验证调用方提供的完整内容承诺及其内部一致性。它不是当前 Artifact/Memory 所有者颁发的凭证，没有执行、训练、采用或风险认证权限。DatasetDerived 的标记也没有替代原始 dataset 的当前准入。

## 实际验证

| 门禁 | 原记录 | 结果与范围 |
| --- | --- | --- |
| 完整 Agentd 项目 | Desktop job `1a25477b090-e37d-1aee1`；nextest `c4b2091e-6435-442f-87b3-881722c96f09` | 394/394，通过；30 binaries，14 skipped；包含原生多进程、所有者和恢复集成测试 |
| 新原件只读测试 | 同 job 的第二个命令；nextest `d5c093ab-239c-440e-b73b-61d33245bf80` | 1/1，通过；读取原八个进程的 16 个完整策略产物；96 个重新计算哈希的变异全部拒绝 |
| 冻结源码检查 | archive 中 SOURCE-BEFORE 与 SOURCE-AFTER | 1,924 个 Hepta 源码、fixture 和配置/运行脚本文件逐 SHA 相同 |
| scoped Clippy | `1a2547f096c-e37d-1af8f` | 退出 0；本次 fix 没有改变源码内容 |
| 共同格式化 | `1a254811f9b-e37d-1afb9` | 退出 0；保存前后完整 SHA 清单；未在 fix/fmt 后重跑本阶段测试 |

完整项目命令 wall 为 347.939360513 秒，其中测试执行 67.420 秒。新增只读命令 wall 为 10.400354517 秒，其中测试执行 4.434 秒。构建、项目门禁和只读恢复成本与实际任务推理成本分开记录，不能把它们算成候选在持续任务上的胜率或吞吐优势。

原 gate driver 的 `new_model_forwards/new_program_executions/new_training=0` 字段范围过宽。原 RESULT 和 driver 均保留；`COUNTER_SCOPE.json` 明确纠正：这些零值仅适用于新增的只读 Memory 测试。完整项目含原有数值学习、进程和控制器 fixture，它们的操作次数未逐项统计，整体计数应为 unknown，而不能宣布为零。没有产生新的科学独立确认样本。

## 原始证据

`original-gate.tar.gz` 为 417,852 字节，SHA256 `88e90d99313023a5fbc6c0d4b32f4804170e97fe528ebfa9ce7467b85350e57d`。其中 23 份原文件加 MEMBERS 清单共 24 个成员，已独立逐成员读回验证。它包含实际测试 stdout/stderr、四次源码清单、as-tested 的四个新源码文件和 post-format 的对应完整文件。

输入沿用 `qualification/cell-continuation-20261208/source-memory-service-v2` 已保存的完整 269 原文件归档。原 53d checkpoint SHA256 为 `53d73457b8365511452e2a642221e3b2f474a452606572d35dd64203244c5f99`。本阶段仅复制并读取其中 33 个原文件，不重执行八个旧进程，也不重生成旧任务或模型输出。

联合门禁同时覆盖了另外两条开发线的已冻结代码：历史来源读取与新的数值 activation 许可分离，以及完整 population capsule 载荷。各条线保持独立的源码提交、实验来源与结论；本次联合通过只证明这些接口在该快照中兼容。

## 紧接着的实现

下一阶段将核验完整 PLAN/REQUEST/ATTEMPT、四个实际 EVAL 回执、最终 selection 与两个实际策略分布，并由原生入口启动一次隔离的真实 Memory 查询。随后接现有 Artifact 和 Memory 当前所有者及撤回检查。旧域缺失仍不允许被回填成今天的目标协议；解析成功不构成模型采用或系统收益。
