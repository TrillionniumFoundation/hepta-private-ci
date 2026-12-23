# VJP 第二次资格验证的云端封装

本封装仅运行已公开的 `qualify_vjp.py` 默认资格流程，不传 `--benchmark`。16 个科学文件及 `VJP_SOURCE_MANIFEST.json` 原字节保持不变；外部固定 manifest SHA 为 `77edeaf235a9b55945ba211c856de9d51f74cc8cb16c05f6e19c5f9ae98e109e`。

## 为什么标记第二次

第一次本地运行曾观察到生产者 PASS、26,059,656 字节 ZIP 及其 SHA，但基础设施回滚删除了原始数组、完整日志与待审原包。可见工具消息被单独重建为见证，不能代替原件或独立数值验收。本次是明确编号为 2 的重新资格验证；不得用新产物冒充丢失的第一包。

科学输入、12 份快照、所有用例、目标、差分步长和容差都沿用原冻结协议。云端环境可能产生不同的末位浮点数和 CAS 去重数，因此核对完整逻辑覆盖及冻结容差，不要求与丢失原包的字节相同。

## 静态构建与离线测试

在本目录执行：

```sh
PYTHONDONTWRITEBYTECODE=1 python build_vjp_cloud.py
PYTHONDONTWRITEBYTECODE=1 python test_vjp_cloud_wrapper.py
```

构建器只读取、校验摘要和解析源码 AST，不导入科学实现。离线测试以合成 JSON 回执和微小字节串替代下载与科学入口，明确不执行候选导数、数值差分、训练或网络请求。生成：

- `vjp_cloud_entry.py`：确定性、单文件、标准库封装入口。
- `VJP_CLOUD_BUILD_RECEIPT.json`：入口、嵌入源包与全部源字节身份。
- `VJP_CLOUD_OFFLINE_TESTS.json`：真实离线测试结果。
- `VJP_CLOUD_FREEZE_MANIFEST.json`：供发布前逐文件复核的清单，不包含自身。

正式执行必须先公开准确 closure/payload，并取得 root 的单次执行 GO。构建或测试成功本身不授权 provider 请求。

## 输入与执行

两个归档 URL 和 SHA 固定在 `VJP_CLOUD_PROTOCOL.json`。下载要求精确字节数与 SHA，HTTPS 重定向只能留在固定的公开原站。源包先校验再下载；随后以同进程 `runpy` 调用：

```text
qualify_vjp.py --training-archive TRAINING.zip --original-archive ORIGINAL.zip
  --output NEW_DIRECTORY --source-manifest-sha256 77edeaf235a9b55945ba211c856de9d51f74cc8cb16c05f6e19c5f9ae98e109e
```

固定三个线程环境变量为 1。只使用 provider 已有依赖；本封装不安装依赖、不改科学源、不重选用例、不自动重派。

门槛要求 48 个真实 kernel、16 个 synthetic kernel、48 个完整 bridge 比较，12 个结构模型的 84 项比较及 252 项非法输入拒绝，204 个差分方向与 816 个目标观测，以及完整 lossless retention 的 1901 个逻辑 case。禁止出现 benchmark 结果。封装核验 ZIP/manifest、用例覆盖、各节通过状态与源码/输入/物理配置保持；它不替代独立逐数组读取器。

## 四个显式产物与失败保留

`vectorized_vjp_results.zip`、`execution_status.json`、`runner_stdout.txt`、`runner_stderr.txt` 都是声明输出。两个日志文件在下载前创建，科学输出逐字写入并同步到 provider 日志；外 ZIP 再保留同样的完整日志，便于单包审阅。

外 ZIP 包含原科学 ZIP 的逐字拷贝、科学归档回执、嵌入源、云配置与封装回执。若科学入口未产生 ZIP，则保留已生成的全部 partial 文件。非零 SystemExit、数值门槛失败、缺失覆盖与源码变化均为失败，不能被包装成通过。若外归档写入失败，最初的声明 ZIP 与独立日志仍存在，状态明确记作归档失败；不声称此时已保存完整科学包。

总容量门槛计算全部四个声明文件，仍为 32 MiB。科学入口本身的 32 MiB 门槛也保留。超限必须明确失败并保留原件；不得删字段、删慢结果、减精度或忽略科学入口退出码。第一次丢失包大小仅提供资格流程的容量依据，不构成新环境或完整 benchmark 的压缩上界。

provider 的四文件声明及既定资源 profile 需在派发前由执行方核实。持久收集、下载和发布是封装外的执行步骤：先持久收齐原外包及两日志，固定整体 SHA、传输分片身份、双层 CRC/manifest 后再释放，不能只依赖会被回滚的本地目录。完整原件到位后运行已公开的独立读取器，所有正负结果原样保存。

## 范围

本阶段只验证固定物理参数、固定 RK4/sample-and-hold 调度的一阶离散 VJP 及现有 encoder/body/head 链。没有 backward 性能测量、优化器更新、新训练、四模态 NDU/RL 联合训练或 BP-free 结论。
