# 原始 HCSN producer 的失败与完整分片原件

本次科学实验失败。Colab 传输包装器成功返回证据，但它记录的 `experiment_exit_code` 为 `1`；不能用包装器的退出码把原 backend 宣称为通过。

## 执行身份

- 固定协议：上一提交的 `REPLAY_PROTOCOL.json`；原始 producer 为 PR #7149 的 `8b538954e3db0763b9eb24b6159d17b80f286f26` 源码。
- `backend.py` SHA256：`da220cea8c907d041c86c001e56f4404a74d8121e089685661e7db8167735940`。
- Colab / sunfo / CPU，request：`hepta-hcsn-epoch-cpu-4379-v1`。托管流程已经 `COLLECTED`，运行时释放有回执。
- 输入归档：34416 B，SHA256 `94eef94baeebac2098456b63ed8b1bfc91ac8f1cc28653d7a8777eeac7706261`。所有 13 个固定输入文件与云端归档逐字节一致；未改旧源码。
- 原云端归档：`ORIGINAL_CLOUD_EVIDENCE.tar.xz`，78808 B，SHA256 `0eea66f83440f63f3838f5dc48521782b5c1022b062ea9ce3f78bf6a7212539d`，含每个逻辑文件的完整清单、SHA256、原日志、原状态和原始位模式。

## 实际失败

CPU FP64 环境是 Python 3.13.18、Torch 2.14.1+cpu、Numpy 2.4.6，单 Torch 线程。baseline 在第一批两个样本的 `observe` 后，已保存的 8×8 Gram 中 `[1,6]` / `[6,1]` 和 `[2,6]` / `[6,2]` 分别相差一个相邻 FP64 表示。原 `snapshot()` 调用的 `validate_statistics` 使用严格 `torch.equal(gram, gram.T)`，因此抛出 `invalid ridge sufficient-statistic matrix`。这是真实原 producer 的批量浮点累加与自身检查之间的缺口。

baseline 的第一次 observe 已成功结束并结算；失败发生在随后 snapshot，没有可用的 baseline proposal。两组单样本 episode 分片各自从原配置初态重置、完成两步 observe、一次 propose 和末尾 snapshot。控制器保留这两组结果，但因 baseline 子进程失败而在合并前停止。没有执行合并求解、重复源拒绝或 epoch 不匹配拒绝，不能将这些门记为通过。

| 实际执行 | 数量 |
|---|---:|
| 原 observe 调用 | 5 |
| 原 forward examples | 6 |
| 原 propose 调用 | 2 |
| 合并求解 | 0 |
| duplicate / epoch rejection 尝试 | 0 / 0 |
| 原有 unit rows | 4 |
| 新 task episodes / backward calls | 0 / 0 |

完整内层墙钟为 32.076999492 秒；它包含 Python 导入、多个冷进程、检查和归档前工作，不等于训练耗时。各原成本日志、子进程墙钟、平台回执与先前 Linux 因缺失 Torch 而在导入前失败的尝试都保留在两个归档中。后者未执行任何模型或求解。

## 可复核的部分输出

`FLOAT64_PARTIAL_CASES.json` 只有两个实际 local proposals 和两个分片返回的完整四行 features / targets 原始 FP64 bits。它明确不是原预期的四候选完整实验；缺失的 baseline / pooled 候选没有重建。每个 local proposal 仅拟合自己的两行，在共同四行上分析它不等于把它宣称为全数据最优解。

`BASELINE_PARTIAL_OBSERVE0.json` 单独保存失败前实际返回的两行及 Gram / cross / prediction。`PARTIAL_BITS_MAP.json` 把派生 JSON 映射到不可变归档中的原字段。`FAILURE_REVIEW.json` 保存成本、位模式不对称和两种执行方式已重合行的逐位比较。这些映射只读取既有数据，没有额外模型调用或求解。

下一步对累加规则的修复必须使用新 producer source、规则和 epoch 身份。原严格验证不会删除或放宽，旧失败仍然保留。无论修复是否成功，这组 unit fixture 都不能证明真实用户效用、源认证 owner、跨物理主机原子合并、主干接纳或 Foundation Model 泛化。
