# R18 gate 性能任务的无损紧凑运输

## 已完成的结果

原冻结入口为 293995 字节，超过 Colab 的 262144 字节源码上限。本包生成的
`built/gate_compact_task.py` 为 **258986 字节**，余量 **3158 字节**，SHA-256 为
`600ff85faa811e4cfa874870ce632a4c1cc6aabc6a6235c245597dca2c560134`。
该文件恢复并核验原入口全部 293995 字节后才允许执行它。原入口 SHA 为
`bc3b589a84a633083547a0da369a922dce57c50087df58376ea95a2bbea577de`。

原始 383420 字节输入包完整恢复，SHA 为
`cfb43a719be9122aceb727c644d78f7a2e8aa9f856f3eaafe6455141cc1198a4`。
全部 32 个成员保留，其中 3 个 NPZ 含 12 个 ZIP 内成员。没有删除未使用的
历史输入、测试、协议或 manifest。模型 JSON 为 2318503 字节，LZMA 编码后为
198912 字节。原始超限入口、原 builder 以及失败 capture 均未修改。

源码冻结 manifest 是 `SOURCE_MANIFEST.json`，SHA 为
`8236073135c2b9cd499c09c86be1be62f5d4361f616054098e4e7e9499a87fe1`。
它在首次构建前冻结 7 个源/协议文件。`INPUTS.json` 固定 9 个外部输入身份。
从 R17 复用的 8 个 ZIP 编解码辅助函数与原冻结函数文本完全一致；R18 新增
pack 层、原 preset-6 LZMA 恢复层和独立入口 wrapper。

## 为什么可以减小体积而不改变实验

直接压缩 NPZ 中已经压缩的数组，难以利用不同数组间的重复内容。本包保存
每个 NPZ 的 literal header、directory 和 trailer，取出各内部成员原始字节，
按能逐字节重建原 deflate 流的级别记录编码。整个结构再作为一份 JSON 统一
压缩。执行端依次核验 plain SHA、stored SHA、完整 NPZ SHA、包中成员 SHA、
完整包 SHA、原 preset-6 压缩包 SHA、完整原入口 SHA。

这条链要求受信任的冻结源码及其 digest；它不是用户、Cell owner 或 generation
的认证机制。跨 zlib/liblzma 环境若生成不同压缩字节，会在原入口执行前拒绝。
本次真实环境的 zlib runtime 是 1.3.2。损坏流测试模拟了这种不兼容的拒绝，
没有声称已在另一个库版本或云环境执行成功。

## 验证结果及边界

`built/validation_report.json` 记录首次完整验证通过：

- 全输入包、全原入口与固定原件直接字节比较一致。
- 32 个 pack 成员、3 个 NPZ、12 个内部 ZIP 成员检查通过。
- 生成入口在独立进程以 `--compact-verify-only` 退出 0。
- 该模式完全不执行原入口，目录内只产生新运输收据，随后验证器另存 stdout/stderr。
- packed model、NPZ plain、deflate stored、ZIP directory、pack header、普通成员、
  原 LZMA 流、原入口 suffix 共 8 类破坏全部拒绝。
- 另执行一次真实的损坏生成入口，退出 1；其 finally 收据保留，原入口未执行。

本次独立验证的重建 CPU 为 0.302497488 秒，wall 为 0.30524142700232915 秒；
外层观察 wall 为 0.30524445800256217 秒。这是这一次本地运输检查的记录，
不构成模型、训练、数值门或云性能加速结论。源码构建、存储和重新压缩也有成本。
正常云任务仍需把外层重建成本与原实验成本分别记录。

外层时钟从 wrapper 的第一处计时到 finally 收据序列化之前，排除解释器启动、
源码编译和最终收据写入；self CPU 不含子进程 CPU。整个 provider 进程 wall
需读取 provider 实际回执。原任务的 child CPU、wall 和 12 次运行结果仍由
原入口原样输出。

本包没有执行数值资格流、12 次性能实验、provider plan/execute 或 adoption。
原数据、12-run 顺序、550 秒子进程时限、guard 和所有原源码字节均不变。
静态核对表明原入口只按 argv 中的验证标志分支，不依赖原脚本文件路径；
正常执行使用独立 globals，`__file__` 为 `r18_gate_cloud_task.py`。

## 使用与输出契约

先核验交付的 compact source SHA，再在空目录进行仅运输验证：

```bash
python -B /absolute/path/gate_compact_task.py --compact-verify-only
```

此标志不同于原入口的 `--verify-only`。不带 compact 标志时，原 `--verify-only`
会原样传递给已核验的原入口；正常性能执行则不带任一验证标志。外层收据的
`original_executed` 仅表示开始执行原入口，`original_benchmark_requested` 仅表示
请求正常模式；12 次任务是否完整完成须读原 `gate_perf_execution.json` 与 artifact。

正常任务的输出是原来的三个文件，加上独立第四个文件：

| 输出 | 责任 |
| --- | --- |
| `gate_perf_artifacts.zip` | 原性能任务产物 |
| `gate_perf_execution.json` | 原任务完成、退出与 child 成本 |
| `gate_perf_transport.json` | 原入口的解包记录 |
| `gate_compact_transport.json` | 本外层的身份核验、重建和外层时钟 |

第四个输出在原入口退出后单独写入，不会进入原任务已经形成的 ZIP；provider
需单独收集它。所有输出使用 create-only。若原入口失败，错误/退出状态继续传播，
外层也尽力在 finally 留下收据。

若需从原件重建，可在工作区根目录使用全新的输出目录：

```bash
python -B r18_gate_transport/build_transport.py --output r18_gate_transport/rebuilt
python -B r18_gate_transport/validate_transport.py --built r18_gate_transport/rebuilt
```

构建器先核验冻结源和所有原件，不执行原 builder 或原入口。重建时若库版本标签
改变，新的 compact 编码自身 SHA 可能改变，即使原包仍精确恢复；已交付任务应使用
这里固定的 compact 源码，不能将另一次构建无说明地替换进已冻结的 provider 身份。
