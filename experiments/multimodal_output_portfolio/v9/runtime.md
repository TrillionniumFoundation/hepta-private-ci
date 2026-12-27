# HeptaRuntime 执行记录与原生复核

## Rust 与 Python

在 HeptaRuntime 的 Linux 工作机上，使用独立目录、缓存依赖和 Rust 1.96.0，对 [主线快照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/98a3f57d140d50f3c5d6f75b666c196f5c54443a) 的 MP1 执行路径做复核。离线构建以本机 [2b1e941e](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2b1e941e1fd4570b469ace4c824a092e01ba327d) 的 Git 归档为输入。构建前逐项比较两个版本的对象标识，以下七项完全一致。两次提交的全仓差异见 [audit.json](audit.json)。

| codex-rs 下的路径 | Git 对象 |
| --- | --- |
| hepta-ndu | `f56c38e97c31f0805b108b6077b387d11994b23f` |
| hepta-types | `b2228e0a216790cd8701840d8a72494db271a6d7` |
| hepta-contracts | `90886c74c21e738f6e4173b1507c287922debf48` |
| Cargo.toml | `7dce4790c11fdbfdf8ab858e47c93ab71f06c9f8` |
| Cargo.lock | `f6e76802cbc4c30923a7324a28086d9860588155` |
| .cargo | `a3f7c485d1e6fd65ea0faf8bd03ea66a491ca67a` |
| rust-toolchain.toml | `917d2492264a35bc9c0feaef41878d8825870866` |

- `just test --locked -p codex-hepta-ndu` 通过 **151 项**，跳过 0 项，包括 MP1 二进制的 6 项。运行时使用现有 cargo-nextest 0.9.103。此数字只覆盖该包。研究分支与主线的测试集不同。
- [Python 桥](mp1.py) 的 [5 项测试](test_mp1.py) 均通过，包括调用编译出的 [Rust 程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-ndu/src/bin/ndu-modality-portfolio.rs)。本次可执行文件的 SHA-256 为 `aaee756639c87fb7c3b39d482f20c4ba4d3e92381118fd5556cd0b5377630895`，构建目录和链接环境可能影响该值。
- [穷举协议复核](check_mp1_native.py) 覆盖 8 种偏好索引，每种有立即交付、单次更新和两次更新共 $1+4+4^2=21$ 条动作序列，包括连续两次更新同一头。将候选表倒序，以负分测试强制交付。168 个会话中，1,080 条有效命令的所有响应均与 Python 逐字段匹配。另有 1,952 次故意给出的错误命令，均按预期被拒绝。随后正确命令仍成功，说明这些拒绝未改变下一条命令可见的状态。六类错误与输入输出摘要见 [mp1_native.json](mp1_native.json)。
- [HIA 到 MP1 的回放](hia_results.json) 使用同一 Rust 程序，128 个会话共 261 次决策，650 行响应。这里的回放检验动作选择与记账。测试使用给定效用和构造的摘要，不能据此判断实际模型质量或成本。

在包含本目录的工作区内，从本目录执行下列命令。环境需能定位 just 和 cargo-nextest，并缓存依赖。若尚未缓存，可在获准联网的构建环境预先解析锁定依赖。

```sh
set -eu
repo=$(git rev-parse --show-toplevel)
export CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=2 CARGO_INCREMENTAL=0
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export CARGO_TARGET_DIR="$(mktemp -d)"
(
  cd "$repo/codex-rs"
  cargo build --offline --locked -p codex-hepta-ndu --bin ndu-modality-portfolio
  just test --locked -p codex-hepta-ndu
)
export MP1_BINARY="$CARGO_TARGET_DIR/debug/ndu-modality-portfolio"
python3 -B -m unittest -v test_mp1
python3 -B check_mp1_native.py "$MP1_BINARY" > "$CARGO_TARGET_DIR/actual.json"
diff -u mp1_native.json "$CARGO_TARGET_DIR/actual.json"
```

## 计算入口与历史回执

[HeptaRuntime 的路由器](https://github.com/TrillionniumFoundation/hepta-runtime/blob/13867ae583a924c8b969216fb89fe423967b6cda/tools/cloud-compute/router/README.md) 运行在配有 provider launcher 的 Linux 工作机上。[离线工作流](https://github.com/TrillionniumFoundation/hepta-runtime/blob/13867ae583a924c8b969216fb89fe423967b6cda/.github/workflows/cloud-compute.yml) 仅测试适配器。本轮实际查询 `hepta-compute evaluate --accelerator cpu --timeout 500 --json` 时，两家各有三个候选返回就绪。完成计算需另有绑定到源码和结果的回执。

**本轮新增的两个 CPU 作业均成功收取。** [原始日志与结果](cloud.json) 记录 Colab 的 robust 任务 4,119 字节，Kaggle 的 transfer 任务 1,848 字节。两份输入源码和结果的 SHA-256 均与日志一致，Colab 另有释放确认。对照本地保存的两份 JSON，键、列表顺序、整数字段均相同，逐项浮点最大绝对差分别为 $8.21\times10^{-13}$ 和 $3.33\times10^{-16}$。在本目录运行 `python3 -B -m unittest -v test_cloud_receipts` 可[离线检查](test_cloud_receipts.py)。这些比较检验收取的文件与代码和本地结果的一致性。

[研究快照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/54d88766abcdf72399b77e1e2dcf93a24a2adacf/experiments/multimodal_output_portfolio/v8/results) 保存了历史试验。逐字节重算同目录中四个 `*_cloud.json` 的 SHA-256 和长度，均与各自 Colab CPU 回执匹配，且四次都记录了计算成功和释放确认。下表为历史证据，和本轮云任务分开计数。

| 任务 | 结果字节数 | 历史回执 |
| --- | ---: | --- |
| analytic | 1,589 | [已收取](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54d88766abcdf72399b77e1e2dcf93a24a2adacf/experiments/multimodal_output_portfolio/v8/results/analytic_colab.json) |
| prices | 4,104 | [已收取](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54d88766abcdf72399b77e1e2dcf93a24a2adacf/experiments/multimodal_output_portfolio/v8/results/prices_colab.json) |
| recursive | 951 | [已收取](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54d88766abcdf72399b77e1e2dcf93a24a2adacf/experiments/multimodal_output_portfolio/v8/results/recursive_colab.json) |
| sweep | 1,928 | [已收取](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54d88766abcdf72399b77e1e2dcf93a24a2adacf/experiments/multimodal_output_portfolio/v8/results/sweep_colab.json) |

同一快照的 [Kaggle prices 记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54d88766abcdf72399b77e1e2dcf93a24a2adacf/experiments/multimodal_output_portfolio/v8/results/prices_kaggle.json) 最后状态为 `RECONCILIATION_REQUIRED`，无法由该记录确认完成。

[单文件入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54d88766abcdf72399b77e1e2dcf93a24a2adacf/experiments/multimodal_output_portfolio/v7/runtime/cloud.py) 接受 `colab` 或 `kaggle`、`start` 或 `resume`、`cpu` 或 `T4`。该脚本要求标准输入为不超过 262,144 字节的 UTF-8 Python 源码，超时设为 300 秒，输出文件为当前目录的 `result.json`。请求标识绑定供应商、设备和源码摘要。任务状态不明时以同一源码、同一供应商和设备执行 `resume`，由原请求查询和收取结果。已保存的媒体、权重和用户输入无需随合成试验发送。

在配置过的 Linux 工作机上，下面命令可重建 [合成任务](build_cloud.py) 和检查历史请求。将 `CLOUD` 指向上文固定版本的 `cloud.py`。首次提交独立任务用 `start`。检查和重建不产生新的云计算申请。

```sh
work=$(mktemp -d)
python3 -B build_cloud.py robust > "$work/robust.py"
python3 -B build_cloud.py transfer > "$work/transfer.py"
sha256sum "$work/robust.py" "$work/transfer.py"
```

查询时把对应任务的真实供应商和设备分开传入，如 `python3 "$CLOUD" "$PROVIDER" resume "$DEVICE" < "$work/robust.py"`。只有源码摘要与回执一致时才是同一请求。收取后逐项比较 JSON 数值，跨平台浮点可有舍入差异。
