# Kaggle 只读 readiness 与独立输入通道核对

日期：2026-12-18。此项只调用当前安装的 hepta-compute 能力评估，未创建 dataset、未提交科学任务、未用虚构输入创建 plan。

## 实际回执

通过 rog 的标准入口执行：

```
/home/qian-qi/.local/bin/hepta-compute evaluate --provider kaggle --accelerator cpu --timeout 300 --json
```

进程于 2026-12-18 08:28:12.011080 UTC 启动，08:28:16.482536 UTC 完成（纽约时间 03:28:12–03:28:16），exit 0、wall 4.471484696 秒、stderr 为空。CLI 自身报告 observed_at 08:28:16.424780 UTC。这里的 exit 0 表示评估命令完成，不表示资源可用。

| 账号 | authenticated | ready | blockers |
|---|---:|---:|---|
| qiqian | false | false | HTTP_ERROR |
| sunfo | false | false | HTTP_ERROR |
| tomas | false | false | HTTP_ERROR |

原始 CLI stdout 为 926 字节，SHA256 `602e3b06a9bcc9518c2506a1c5ef3e43f66cbcd8662cda17bb6c7fea2c0d3f85`；完整本地回执 `READINESS_RECEIPT.json` SHA256 `5d21fc108b0d7c0c6e3690c92b331a2d5e19502729787591317e226fa8289122`。原始工具回执、第一次读取失败和随后实际终态均保留。不能从 HTTP_ERROR 推断口令失效、额度耗尽或整个 Kaggle 服务故障。

唯一会话为 `dpty-73a066cf980525093bd58731524b3f5815110a8ee0b2ea6c32ef924e2e820744`，稳定 key 为 `wsp601614-kaggle-input-readiness-20261218-v1`。远端原件在 `/tmp/wsp601614-kaggle-input-readiness-20261218-v1`。

## 当前标准输入契约

以下契约来自实际安装版本 `v13-colab-collection-decoupled-7201` 的源码和 CLI 帮助；它们是实现能力，不能替代一次真实任务的准入或成功上传。

| 路由 | 独立输入能力 | 约束与当前结论 |
|---|---|---|
| Colab 标准路由 | 不支持独立 input artifact | 显式 input refs / private manifest 被 `COLAB_EXPLICIT_NETWORK_OR_INPUT_REFS_UNSUPPORTED` 拒绝；source 上限 262,144 B，wall 上限 600 s |
| Kaggle 普通路由 | 支持 `--private-input-manifest` | `hepta-private-input-manifest-v1`，1–32 文件、总计最多 67,108,864 B，私有 dataset snapshot / upload / mount 及执行前 SHA 核验 |
| 特殊 signed completed-target adoption 路由 | 不支持扩展输入 | 单独的 `ADOPTION_EXPLICIT_NETWORK_OR_INPUT_REFS_UNSUPPORTED` 限制，不能把普通路由能力套到该入口 |

`plan --artifact NAME` 声明输出文件，不是给 Colab 上传 H/NPZ 输入。base 模块的通用 2 MiB source 常量也不能覆盖 Colab 的 262,144 B 专用上限。普通 Kaggle manifest 需要真实任务所有者/私有性/许可、每个文件的 name、path、bytes、SHA256 及总字节数，不能用占位 manifest 获得有效准入。

源码身份：`hepta_compute_base.py` SHA256 `bd9096289d9e1a8612488f96fb0c91c984e504fef07c0a77d5e7c3050c5ee5e9`；`hepta_compute_adoption.py` SHA256 `b4251002dccb3721c02baed34bf8308fe78b8bb88e8fb594ca2ea0ca619d86e3`。原始契约证据在先前 Colab 核验的 `COMPUTE_INPUT_CONTRACT.md` 与 `INPUT_CONTRACT_*.json`，本批私有归档包含副本。

## 对下一项 1,387-state 修复的明确路由结论

在这次实际观察时，没有已证实可用的 Kaggle CPU 账号；当前 Colab 独立输入接口也不能接收超 source cap 的保护输入。普通 Kaggle 的 64 MiB manifest 路径是合法的候选通道，但尚未被本任务实际 plan / 上传 / mount 验证。当前结论不能写成“Kaggle 已就绪”或“Colab 已接受该输入”。

本项计数为 readiness 1 次、plan 0 次、dataset creation 0 次、scientific dispatch 0 次。没有操作凭证、修改上限、改用外部 URL、隐藏预载或拆分实验绕过 source cap。本结论不影响已经完成的 Colab stdlib 数学核验；该次任务使用已准入的 251,476 B 单一源载荷。

