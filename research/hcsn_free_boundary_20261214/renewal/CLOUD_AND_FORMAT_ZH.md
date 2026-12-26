# 云算力现状与真实格式化调用

日期：2026-12-14（America/New_York）。原始回执保留 UTC 时间。完整命令、退出码、输出、输入文件摘要与范围判断见 [cloud_and_format_evidence.json](cloud_and_format_evidence.json)。

本次实际执行了隔离的 `just fmt`，退出码为 0；默认配方没有为研究目录选择 formatter。当前官方云资源检查的六个候选均不就绪，本次没有新的 Colab/Kaggle 科学运行。两个事实分别记录，不能由控制器退出成功推导云任务成功，也不能由格式化命令成功推导 Python 已被格式化。

## 1. 既有云运行与当前认证状态

此前本目录记录了三次科学 Colab 运行。本轮重新读取固定提交 `b2c9d384a75dda5609b3a30f698412ed85ebc8f9` 中的 [tensor 执行回执](../colab_tensor_gpu_20261214.receipt.json) 和 [vectorized 执行回执](../colab_vectorized_gpu_20261214.receipt.json)，两者均保存 `COLLECTED`、确认的 release effect 与 `released` 资源状态。它们的控制主机都是 HeptaRuntime 的 `rog` 别名；这是历史科学执行和释放证据。

本轮已找到同一部署入口。实际 `hepta-compute` launcher 的 SHA-256 为：

```text
66213676630370f9c65caec2d73aff3bc5083fe8ef6249939a9fea36a30cf4ef
```

该值与历史 tensor 回执一致。历史实际 router 版本为 `0.1.6-live-capacity+private-inputs-review-v2+exact-mount-layout-v1+adoption-v1`；没有把公开源码 README 的旧版本号当作本次部署的完整身份。

在 2026-12-15 04:47:58 UTC（纽约 12 月 14 日 23:47:58）完成的官方只读命令是：

```sh
hepta-compute evaluate --accelerator cpu --timeout 120 --json
```

控制 job `1a278074a94-10ced-1c6ac` 退出码为 0，输出完整、持久；六个候选都返回 `authenticated=false` 与 `ready=false`：

| Provider | 候选数量 | 官方 blocker |
| --- | ---: | --- |
| Colab | 3 | `AUTH_KEYRING_UNAVAILABLE` |
| Kaggle | 1 | `HTTP_ERROR` |
| Kaggle | 2 | `AUTH_INVALID` |

这里的 `HTTP_ERROR` 没有提供更具体原因，不推断为配额不足。Colab 的 keyring 不可用也不等于没有 GPU。历史成功不消除当前认证阻塞。本阶段没有重试认证、读取 keyring 内容、创建订阅、更改账户、绕过资源所有权检查，或执行 `plan/execute`。这份 renewal 增量没有新增云端数值、GPU 性能或能耗结论。

## 2. 格式化使用的隔离环境与来源

在 `desktop` 主机上，使用已有本地对象库建立 `git clone --shared --no-checkout --local` 的一次性 checkout，再用 Git 自身的 sparse-checkout 只取格式化配方、shell adapter、原有 Rust 配置和目标研究路径。没有从网络获取大型历史，也没有在原工作树上运行格式化。

隔离 checkout 的基点是：

```text
96d83e44e3336090e0fd050609bc7080cecb50c0
```

它与研究参考提交 `b2c9d384...` 不同。实际调用前逐字节核对了关键文件；其中 `justfile` 和 `scripts/format.py` 与该研究参考完全相同：

| 文件 | 实际 Git blob SHA-1 |
| --- | --- |
| `justfile` | `a215a76cf407ace9715bca39c20497014e7dd4dc` |
| `scripts/format.py` | `4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb` |
| `scripts/just-shell.py`（同时固定身份） | `bb2db6ebc4312a301ee39d2793fde16289d046d8` |

实际 just 版本为 1.51.0。Rust 1.96.0 与 rustfmt 已在主机上存在；本次没有选择 Rust formatter，因此其安装状态不被写成 Rust 格式化验收。

## 3. 实际命令、输入范围和结果

最新一次调用的 HeptaRuntime job 为 `1a2780d9100-10ced-1c710`。它将当时实际存在的 15 个 renewal 文件逐一按长度和 SHA-256 校验、复制并 stage；这些包括 8 个 Python 文件、4 个 Markdown 文件和 3 个 JSON 文件。随后使用未修改的格式化脚本计算 changed paths，并验证它们恰好等于该文件清单。

在隔离 checkout 的 `codex-rs` 目录实际执行：

```sh
just fmt
```

结果为：

```text
exit_code: 0
stdout: No changed files need formatting. Use --all for a full repository check.
stderr: <empty>
selected_formatter_groups: []
```

这不是用空 diff 制造成功：15 个变更路径都存在于回执。默认配方按所属语言目录选择工具，其 Python 范围为 `sdk/python` 和 `scripts/.github`，不包含 `research/hcsn_free_boundary_20261214/renewal`。因此这次完成了仓库要求的实际 `just fmt` 调用，同时揭示了研究 Python 不在该配方覆盖范围内。

所有输入文件在命令前后的字节摘要一致；原工作树未被修改；本次创建的临时 checkout 已删除。没有执行 `--all`，没有将结果描述成全仓格式化、研究 Python 风格验收或全仓 CI 通过。这里也没有重新运行科学测试来重复计数。

## 4. 准备失败与更新后的复查

第一次准备阶段的诊断导入生成了一个 `__pycache__` 文件，精确路径断言在调用 `just fmt` 前拒绝了这项意外输入，controller 退出 1；它的临时目录已清理。修复仅是在诊断 driver 使用 Python `-B` 和 `sys.dont_write_bytecode=True`，没有修改仓库 formatter 或配置。

随后对最初 11 文件快照的真实调用退出 0。协作中的数值修订更新了内核、测试和理论并加入新文件，因此又对上述 15 文件快照执行一次独立调用，仍退出 0。一次只读日志获取遇到传输失败，随后用原 job ID 成功取回；没有重放该次执行。失败、旧快照和新快照的身份均保留在 JSON 中。

本报告及其证据 JSON 在格式化调用后生成，不属于那 15 个输入文件。后续新增或修改文件应以其实际摘要和所需检查单独记录，不能继承未执行的验收。

交付前的本地摘要复核发现 README.md 随后更新；8 个 Python 文件均与执行快照一致。该后续文档修订不在本次记录的输入摘要内。
