# C6 最终源码 Linux 门槛的独立核对

指定 Agentd `decision_replay_binding` 门槛实际完成 **85 PASS、0 FAIL、4 个默认忽略的 helper**。root 重新读取 H 作业 `1a29cdc026e-d253-8e43`：exit 0，未取消、未超时；逐例重核原生日志与原生 JUnit 的全部名称，均一致。6 个 C6 detached-fit 案例均在这一次正常门槛中通过；原有 1 个 slow 标记保留。

输入 whole tree 为 `978a4f1e6a9b3b2cfeb49ce4326472493fb66f04`，codex tree 为 `41ad1330a70f779c4076d122af4e04ab439872fb`。完整清单为 13,632 路径、216,286,214 B，SHA256 `468e5d4c84e6046337aaa1333aae0b006b5042d2e3e9140fcf7b9259fae1d7d8`。本次从清单重构 Git tree；全量源码字节沿用此前 root C6 核验的同一清单，并由 Linux runner 在门槛前后逐路径核对，`source_changes=[]`。

原生 JUnit 为 23,186 B，SHA256 `6b0ea538e81b2de5b564de68727b6564df2f4870b4a7f48d7d26f2a72654a4e3`，UUID `cdc48269-3111-4cb2-8925-ba4bb46a4063` 与日志一致。runner elapsed 517.736199 s 包含启动、构建、测试和末尾 JUnit/源码回读；Nextest 自身为 116.935 s。这些不是训练或跨平台性能比较。

[ROOT_C6_LINUX_CHECK_V2.json](ROOT_C6_LINUX_CHECK_V2.json) 与 [check_c6_linux_qualification_v2.py](check_c6_linux_qualification_v2.py) 记录逐字节、tree、锁、命令和逐例检查。root 检查作业 `1a29d08b54d-d253-9214` exit 0，没有重跑 Rust 功能测试。

两项 root 元数据错误保留：初次解包后误用 `PACKAGE_MANIFEST.json`，实际为 `MANIFEST.json`；checker v1 随后误把总 tar 条目数当成普通文件数，实际 **42 条＝39 个文件＋3 个目录**。v2 显式分类并拒绝链接/特殊条目，按原始带进度计数的 Nextest 格式解析日志。[原检查器](check_c6_linux_qualification_v1.py) 与 [文件名恢复记录](INSPECTION_RECOVERED.json) 均保留。原计算和源码没有变化。

原 package 另保留 Linux 源码 index、Cargo 缓存准备失败和 Colab 只读不可用记录。本项闭合 C6 精确最终代码的指定原生 Linux 门槛；C7 按自身实际组合树和门槛单独记录。
