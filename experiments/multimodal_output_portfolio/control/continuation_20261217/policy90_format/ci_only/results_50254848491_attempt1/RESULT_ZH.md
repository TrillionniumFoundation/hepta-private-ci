# 原格式检查的真实通过结果

GitHub Actions run `50254848491`、attempt 1、job `154998760536` 在固定提交 `29d14d2e3b87eca6930b56e57aa2a31d5ca806b3` 上成功。原始 helper 回执确认 `actual_just_fmt_invoked=true`、`passed=true`，12 个记录命令均 exit 0、完整结束，无 timeout 或日志溢出。

实际命令为 `just fmt --base c48dc9df0021443679094df8d0fbedfa1fdf134e`，cwd 是原 checkout 的 `codex-rs`。Git 2.56.1、CPython 3.12.16、just 1.51.0；完整 Git NUL 路径差分为 1,108 个路径，base 距离 126。格式工具拥有的变更路径数为 0，运行后 tracked diff 和 status 都为空。该结果落实了当时对 `just fmt` 的实际执行要求。

此前 run `50250701225` 的 threaded-lstat 资源错误及原始失败仍保留。修复只将 Git `core.preloadIndex=false`、`index.threads=1` 固定在子进程环境；未放宽原有资源限制、源绑定、全树差分或实际 formatter 调用。

`ORIGINAL.zip` 是平台下载的原 ZIP，89,571 B，SHA256 `f3788acd70888c42ff907248ff08e11303c14dd355c1546fadb2646f6ae626f4`，Git blob `8805945e1f6c939609192f280425da5716891aeb`。全部 57 个成员的 ZIP CRC 通过；内部清单的 53 个文件全部核对长度、SHA256 和 Git blob 哈希。精确集合为清单的 53 个文件，加清单自身及三份平台元数据。

helper 聚合 CPU 0.46670599999999995 秒，发布前墙钟 0.7419497789999951 秒。该数值属于格式检查，不是模型推理、训练或科学收益。实际回执在 ZIP 的 `execution_receipt.json`，SHA256 `4b0defcca4cf3a9ad873f1182c874b5c1e8f1dff2529aa3ae947208d607e1eff`；完整平台日志另外保留。

本结果只覆盖该固定提交。随后添加的 joint world model 与 count/N entropic Rust 模块由独立的实际 crate test → fmt 执行验证；本 CI 成功不能替代后续 Rust 的编译或测试。
