# 第二轮 Colab CPU：恢复模块的独立环境资格

本轮完成五个资格入口：时间规范、特征规范、相位反馈、漂移防护与配对输出防护。五项均成功，25 个冻结源文件保持原字节。收集后的运行器状态为 COLLECTED，release effect 为 confirmed，释放回执 phase 为 released。

完整原始 JSON 是 NEW_MODULES_CLOUD_RESULTS.json；它保留每个入口的原始 UTF-8 JSON、对应 SHA-256、解析结果及 stdout/stderr。NEW_MODULES_CLOUD_STDOUT.txt 是运行器完整收集的外层 stdout。NEW_MODULES_CLOUD_RECEIPT.json 仅摘录执行、资源合同、产物身份与释放证据，省略账户和连接信息。既有第一轮文件未被修改。

## 固定源与范围

| 功能 | 固定提交 |
|---|---|
| parameter_gauge | a7430ad202cbb165f573c4e0222a1b762e05a747 |
| phase_feedback | 46d6e0d5ef0d36689d3b014daa58ee415be698bb |
| feature_gauge | 95d0b96aa01d78d0d142867d5c96055a515f913b |
| drift_and_paired_guards | 98e82fe03800f1fcfeaec8b9ed11dff49a4345a1 |
| original_stem_dependencies | 6d341283fb8c4eda5b147f77b4c8fb09c7e305ef |

全部文件、Git blob、SHA-256 和字节数见 NEW_MODULES_SOURCE_MANIFEST.json。原 stem 依赖由既有载荷的 FILES 字典经 ast.literal_eval 提取并校验，旧包主程序没有执行。本轮不重跑第一轮 parameter_flow 的 12 项实验或旧编辑单测。

新七坐标接口在计划冻结前加入；原八坐标接口继续单独验证。相位模块沿其固定续存域和默认参数运行。防护模块执行已知故障诊断与当前数值输出预算验证。这些结果证明所列固定源码能在独立 Colab CPU 环境完成声明的资格，不建立剩余参数的全局可辨识性、一般金融最优停止结论、全域周期定理、语义学习能力或训练速度优势。

## 实际运行

环境：python=3.13.18, numpy=2.4.6, scipy=1.16.3, mpmath=1.3.0, matplotlib=3.10.0, provider=Colab CPU crosscheck。

| 资格入口 | 结果 | 本次运行秒数 | 入口 stderr 字节 |
|---|---:|---:|---:|
| parameter_gauge | 10/10 | 2.546955 | 0 |
| feature_gauge | 12/12 | 3.266710 | 0 |
| phase_feedback | acceptance=true; 6 cycle solutions | 9.657758 | 0 |
| drift_guard | 10/10 | 2.619189 | 0 |
| paired_guard | 9/9 | 0.704905 | 0 |

总载荷记录耗时 19.455362 秒。这里的耗时是执行证据，不用于跨机器或模型性能比较。所有入口通过同一固定载荷中的 runpy 执行；报告所列 equivalent_command 是相应命令行入口，没有启动资格子进程。

任务 intent timeout 为 180 秒；所用 public-ml-600s-work1g-art32m-v1 合同的独立硬上限为 600 秒、1 GiB 工作文件、32 MiB 产物和 8 MiB 输出。实际计算完成后由 collect 自动释放资源。

## 重建本次单文件载荷

在包含所列固定源的仓库 checkout 根目录执行：

~~~sh
python3 research/hcsn_free_boundary_audit_20261230/build_new_modules_cloud_payload.py --output hcsn_newmodules_replay.py --expect-sha256 b361bd43eff4039a1f3e328fa0373f67265466332a0a791b9a2e8db1d2476268
~~~

构建脚本检查 25 个文件的 SHA-256 和 Git blob，按固定顺序嵌入 new_modules_cloud_entry.template.py。输出文件必须尚不存在，避免无意覆盖。它只构建载荷，不启动云任务。

本次运行所用 HeptaRuntime 命令如下，source 路径以重建文件名表示：

~~~sh
hepta-compute plan --provider colab --accelerator cpu --timeout 180 --request-id hcsn-3c210-crosscheck-newmodules-20261230-v1 --source hcsn_newmodules_replay.py --artifact hcsn_newmodules_cloud_results.json --colab-resource-profile public-ml-600s-work1g-art32m-v1
hepta-compute execute --request-id hcsn-3c210-crosscheck-newmodules-20261230-v1
hepta-compute collect --request-id hcsn-3c210-crosscheck-newmodules-20261230-v1 --max-bytes 1048576
~~~

上述 request-id 已绑定完成的历史任务，不应把同一 id 的重复调用当作新实验。要另跑新实验，应分配新的任务标识并记录新的运行器 receipt；如果修改载荷内的固定资格标识或源码，也必须重新绑定 source SHA。此处构建脚本用于精确重建本次已完成载荷。

## 关键身份

- 单文件载荷 SHA-256：b361bd43eff4039a1f3e328fa0373f67265466332a0a791b9a2e8db1d2476268
- 源清单 SHA-256：d6b8d3ece857f6532a9a2ada8b22dd98055c8656307ff21e5c541a1e1e0a20ef
- Colab JSON 产物 SHA-256：d0e3d7064d32a6a7263150726f55112c994f33e581090e489fa4dfcbe99f7f79
- 完整外层 stdout SHA-256：87f856eaeb5adb6086797788a9f049b2b0592699711fe70b47ef76aaff84a5af
- 单次请求：hcsn-3c210-crosscheck-newmodules-20261230-v1

本轮原始账户/连接回执只保留在操作者运行环境，未写入仓库。没有复制 theta-theory 的私有研究全文。
