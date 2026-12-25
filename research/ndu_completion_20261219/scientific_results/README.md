# S32 与纯监督对照：离线数据复算

`replay.py` 将三份已保存的原件归档恢复到一个全新目录，并调用
`independent_review/audit_s32.py` 完整重算已发表的数据审计。入口和审计只使用
Python 标准库；冻结的模型源码只作为文件参与 SHA256 核对。复算包括文件身份、
父子回执、正常终态、候选与选中 checkpoint 链、逐模态固定 μ、有限分布 CE
区间、门决策、实际计数，以及保存的 192 个代表媒体的独立解码和评分。

源码目录直接使用本仓库的 `persistent_s32/task` 与
`pure_supervised_control/task`，其固定实验提交分别为
`17c28d0dfea78ba8ad9a327ebbb569a525043a19` 和
`6c429d1bea22302e8fff67c7bb746d171682f005`。运行时可从任意工作目录启动；
入口通过自身文件位置定位仓库内的源码和证据。

## 三份输入归档

完整身份和保存位置以本目录 `BUNDLE_INDEX.json` 为准。将下面三个文件下载到
本机后，把各自的实际路径传给入口。复算本身只访问本地文件。

| 参数 | 已保存文件 | bytes | SHA256 |
|---|---|---:|---|
| `--s32-archive` | [ndu_persistent_s32_17c28d0_noncheckpoint_originals.tar.gz](https://chatgpt.com/library?file_id=libfile_fde3_f-acf63b9146e081919d437f1451eea2f2_8da960a3c0b48191a74898256d846263&account_id=personal) | 3,589,333 | `0b0e4f1e8fc980c2e13f4e3c512cda7a4b48a62d5d05e19fa377aadee55ef994` |
| `--pure-archive` | [ndu_pure_supervised_6c429d1_noncheckpoint_originals.tar.gz](https://chatgpt.com/library?file_id=libfile_fde3_f-77a63bc13a0081919c6fb1943e7e4da4_8da960a3c0b48191a74898256d846263&account_id=personal) | 1,801,746 | `30993b5503b178c45819703abccf6cf925ddc695f72c7ea832928aa79c598a36` |
| `--targets-archive` | [ndu_paired_audit_targets_20261219.tar.gz](https://chatgpt.com/library?file_id=libfile_fde3_f-b631bab436988191989f96a9bd34d2d0_8da960a3c0b48191a74898256d846263&account_id=personal) | 322,570 | `8e4ffedac4f5363e96063dacbc4403d90dec787b3ab78739fc08e6ad091164b1` |

目标归档含 40 个原 bank 目标文件：16 个文本，以及 8 个评估上下文的图片、
音频、视频各一份。另附 `AUDIT_TARGETS_MANIFEST.json` 和 `text_targets.json`。

## 一次完整复算

以下以仓库根目录为当前工作目录。替换三个输入路径；`--output` 必须尚不存在，
已有目录、文件或符号链接均会被拒绝。Python 3.12 标准库可执行本入口。

```bash
python3 research/ndu_completion_20261219/scientific_results/replay.py \
  --s32-archive /path/to/ndu_persistent_s32_17c28d0_noncheckpoint_originals.tar.gz \
  --pure-archive /path/to/ndu_pure_supervised_6c429d1_noncheckpoint_originals.tar.gz \
  --targets-archive /path/to/ndu_paired_audit_targets_20261219.tar.gz \
  --output /tmp/ndu-paired-replay-new
```

入口依次完成这些检查和操作：

1. 核对仓库小文件证据的已登记 bytes/SHA256，以及三份压缩归档的
   `BUNDLE_INDEX.json` 身份。输入文件通过同一个只读描述符读取，读前读后核对
   文件身份和修改时间。
2. 按集合清单逐文件解包，拒绝绝对路径、非规范路径、重复项、未登记项、目录项、
   符号链接、硬链接和稀疏文件。每个普通文件须匹配登记长度及 SHA256；单文件
   上限为 4 MiB，每档展开字节上限为 96 MiB，最终文件集合须完全一致。
3. 保持原始文件 bytes，复制集合回执与正常终态证据。两份原始压缩档分别保存为
   `noncheckpoint_originals.tar.gz`，使独立审计仍执行压缩档身份检查、保持原检查数量。
4. 使用当前 Python 的 `-I -B` 调用独立审计；标准输出、错误输出完整保存。
   复算 JSON 必须与仓库已发表的 `independent_review/audit_results.json` 完全相等。

退出码为 0 时，`REPLAY_RECEIPT.json` 中 `passed=true`、
`audit_json_identical_to_published=true`。该回执另记录 JSON 原始 bytes 是否也完全一致。
前置身份核验失败会返回非零状态，不创建输出目录。输出目录创建后发生错误时，
保留已生成的原件、日志和错误回执；不会自动重试或复用该目录。

| 输出相对路径 | 内容 |
|---|---|
| `originals/` | S32 的 473 个非 checkpoint 原件 |
| `pure/originals/` | 纯监督对照的 241 个非 checkpoint 原件 |
| `bank_targets/` | 40 个绑定原 bank 身份的目标文件 |
| `collection_receipt.json`、`pure/collection_receipt.json` | 各自的完整原件身份、未回收 checkpoint 身份和归档身份 |
| `S32_READBACK_EVIDENCE.json`、`pure/EXECUTION_READBACK.json` | 正常科学 job 的终态及源码/执行回读证据 |
| `noncheckpoint_originals.tar.gz`、`pure/noncheckpoint_originals.tar.gz` | 两份压缩原件档的逐字节副本 |
| `audit_targets.tar.gz`、`AUDIT_TARGETS_MANIFEST.json`、`text_targets.json` | 目标归档及其元数据 |
| `review/audit_results.json`、`review/AUDIT_ZH.md`、`review/ARTIFACT_SHA256.json` | 独立数据审计结果、说明与文件身份 |
| `audit.stdout`、`audit.stderr`、`REPLAY_RECEIPT.json` | 本次离线复算日志与回执 |

### 已执行的完整验证

2026-12-19，从上述三个已保存文件重新物化输入，在全新目录运行一次完整复算：
**194,866 项检查，0 项失败，退出码 0**。结果 JSON 的结构和全部原始 bytes 都与
已发表独立审计完全一致，结果 SHA256 为
`46cb3af5e8de4ba7081cb209c5345be4fc3caace7b874595d4cc77c10ee52a61`。
对应独立审计脚本 SHA256 为
`108c3b898b8bd813f4cdd1b3e0a953964646a5e61187bbdfedbd415e1a7bf702`。
这次复算没有运行模型，冻结源码和原科学结果保持原有 bytes。

## 两个根任务诊断脚本的复算

这两个脚本同样只处理数据。下面的 `replay_root` 应指向上一步成功创建的输出目录；
仍以仓库根目录为当前工作目录。

```bash
replay_root=/tmp/ndu-paired-replay-new

python3 research/ndu_completion_20261219/review_paired_costs.py \
  --s32-originals "$replay_root/originals" \
  --pure-originals "$replay_root/pure/originals" \
  > "$replay_root/review/paired_cost_review.json"

python3 research/ndu_completion_20261219/review_constant_text_baseline.py \
  --originals "$replay_root/originals" \
  --targets "$replay_root/text_targets.json" \
  > "$replay_root/review/constant_text_review.json"
```

`review_paired_costs.py` 复算最终 ungated 臂的线性期望奖励、内容和费用差，并给出
Decimal CE 数值交叉检查。费用份额属于 `E[R]=E[Q]−E[fee]` 的恒等分解，不能当作
非线性 CE 的因果分解。严格有限 CE 区间由独立审计给出。

`review_constant_text_baseline.py` 检查 S32 的最终评估文本增益是否完全等于常数
字节 `p` 在既有 edit-distance 指标下的得分。这是观察结果后的诊断；没有添加新的
确认性 baseline 实验，也没有改变原目标或门。

## 证据边界

本入口复算的是已保存数据及其声明的有限分布。未保存的全部前缀媒体不能重新从
bytes 评分；树记录的完整算术核对与 192 个代表媒体的实际 bytes 评分分别记录。
17 个 S32 和 9 个纯监督大 checkpoint 继续保留在远端，仅有完整文件身份和收集回执；
离线复算不会把它们声明为已在本地重新哈希。父控执行成功也不等于科学内容成功。
这里没有新的 encoder forward、训练、推理、总体置信区间或全局神经最优性结论。

## 完整审计结果的保留位置与源码大小限制

原始完整审计 JSON 为 902,858 bytes，超过仓库现有的 512,000-byte blob 限制。原 bytes 已保留为 [Hepta_NDU_S32_Pure_Independent_Audit_20261219.json](https://chatgpt.com/library?file_id=libfile_fde3_f-e98257c5a360819195c266b89b77582d_8da960a3c0b48191a74898256d846263&account_id=personal)；源码树使用 `independent_review/AUDIT_REFERENCE.json` 记录其原始 SHA-256、字节数、检查数及保存身份。`ARTIFACT_SHA256.json` 与原审计脚本保持原样。

当前 replay v2 在本地重建完整 JSON，必须与原记录的字节数及 SHA-256 完全一致，并复核中文审阅和完整产物 hash 清单。无需下载第四份参考文件，也没有删除检查项、调整数值或放宽仓库大小规则。早先 replay_validation 记录对应 257d63a3 的 v1；本次验证记录另行保存。
