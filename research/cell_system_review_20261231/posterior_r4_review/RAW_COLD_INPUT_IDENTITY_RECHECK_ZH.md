# R4 已发布原始冷输入身份补检

**结果：通过。** 本次直接读取固定提交 `c5623ed32d7597f9e06e07064596ab5c579cc114` 的原始 `POSTERIOR_VALIDATION_V1.zip`，没有依据报告代替原件。ZIP 为 1,566,730 字节，SHA256 为 `72f2f01c5d18858c06842d2cd09d59d456af14c2beca1b7d7be5e138efaf395c`，Git blob 为 `5f535e6511b79bc113f131264d9b1ba066a22094`，读取前后均保持一致。

## 三方绑定

| 检查对象 | 实际结果 |
|---|---|
| `COLD_INPUTS.npy` dtype | `<f8`，小端 float64 |
| shape | `(64, 32)`，与冻结合同首个 `static_iid` 场景长度一致 |
| 数值字节 | 全部 32 坐标，C 顺序，共 16,384 字节 |
| 原始数组 C 字节 SHA256 | `ea80c303d3f9b1acecd1e048d7876d4a4103bbf35f6232e94e7461281d8561e0` |
| `COLD_RESULT.json` 的 `input_sha256` | 与上述摘要相同 |
| `EPISODES.jsonl.gz` 第一行的 `observation_input_f64le_sha256` | 与上述摘要相同 |

第一行的既有身份为 `scenario=static_iid`、`scenario_index=0`、`pair=0`、`mirror=1`、`row_id=134020000`、`seed=67010000`。`row_id` 按冻结 `run.py` 的 `2*seed+int(mirror==-1)` 规则核对。这里只读取已存储的 seed 数值，没有调用任何生成器。NPY 文件为 16,512 字节、C 连续，`allow_pickle=False`，没有额外尾随字节。校验覆盖全部数值坐标，包含模型投影可能没有使用的坐标。

## 来源绑定

原执行、独立检查与科学结果均记录源提交 `93a45fc0561cd4c958dfc37cf56e2a69123aa64d`，科学 execution ID 为 `d6dba7cb-66e1-4306-81a6-1ceac0d58249`。归档中的 **7 份 R4 自有源码**逐项计算 Git blob，与该固定提交独立获取的 blob 身份一致；其 SHA256 同时匹配原 execution、cold 和 science 记录。**20 份依赖**逐项匹配该已核实 SOURCE_MANIFEST 的 SHA256、Git blob 与可用字节数，并匹配 cold/science 的来源记录；本次没有另行读取这些依赖的远端历史提交。

归档的两份字段 NPZ 原始字节摘要均为 `b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade`，与 manifest 及 execution/cold/science/checker 记录一致。本补检不执行字段模型。归档内的 execution identity 与 independent check 原始文件，也分别匹配结果提交公开保存的 Git blobs。

原归档验证器 SHA256 为 `0c6ecedd476b923aef1f1a61ae225bfdd136fcce693d727595492dfda2bb3da8`，确为未含 `babf43` 四行输入绑定修复的原版本。它的输出保持原样；本文件是对**这一份已经发布的原始存储输入**追加的独立补检。

## 执行边界

本次 **模型调用=0、core 调用=0、filter 更新=0、生成器重放=0、新 seed 生成=0、优化器调用=0、原 `verify.py` 调用=0、provider 请求=0**。仅运行标准库和 NumPy 的归档读取、NPY 解码与摘要比较；仓库 Python 源码仅作为数据读取，合同常量用 AST 字面量解析。

该补检确认存储输入与两处摘要的身份一致，不能替代历史冷进程的再次执行或 provider 现场审查，也不改变原科学判定或有限样本资格结果。完整逐项证据保存在 `RAW_COLD_INPUT_IDENTITY_RECHECK.json`，SHA256 `30cea5e4a097a383b0b43b4e01c89bcb12a42ba5a625a0c5004731a2434ac16d`。完整纯读取脚本保存在 `recheck_raw_cold_input_identity.py`，SHA256 `48a1825020107fd151d8c278de52954d88c02f889d6e8cac9e6dbf5ec9788516`；固定 Git 检索身份内嵌，不依赖临时元数据文件。可使用 `python recheck_raw_cold_input_identity.py --archive /path/to/POSTERIOR_VALIDATION_V1.zip --output-directory /path/to/supplement-output` 复核。

原件：[固定结果 ZIP](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5623ed32d7597f9e06e07064596ab5c579cc114/tools/hcsn/posterior_validation_20261230_r4/results/POSTERIOR_VALIDATION_V1.zip)；来源：[固定源 manifest](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/93a45fc0561cd4c958dfc37cf56e2a69123aa64d/tools/hcsn/posterior_validation_20261230_r4/SOURCE_MANIFEST.json)。
