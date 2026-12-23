# 真实 EPIC16 输入准备：V10 原入口与 PyAV 19 修正的接合

**已完成的是原 16 份视频组装、当前文件全 SHA256 复核和新候选的源码资格。新的 P16 解码、E64 编码和四模态训练尚未执行。** 本目录提供可直接重建的候选，不重放旧作业，也不把旧目录的 `ready_for_launch=false` 当作较新数据仍然缺失的证据。

## 已完成的输入证据

审计固定于分支 `fix/ndu-pyav19-side-data-20261219-1786` 的完整 commit `27025a1e2a3e6f0f7211a5a7e870290792e5ee85`。共同 Git 路径前缀为 `experiments/multimodal_output_portfolio/control/continuation_20261217/`。

`fixed_input_extents_v1/assembly_epic16_v10/actual/files/receipt.json` 是 115,200 字节原件，SHA256 为 `43d9947105d0be86be980422ed2582a0ef265a4e873912575b562d774ac51093`。它记录 16 个完整视频共 **1,956,384,776 字节**，实际完整文件 SHA256、Git blob 和发布者 MD5，708 个选定分片及其连续覆盖。正常终态是成功、exit 0、输出完整且持久。该证据已经超过旧 `0da0c244` 快照中的未组装状态。

其同目录 `actual/independent/V10_ASSEMBLY_ACTUAL_INDEPENDENT_PEER_ZH.md` 及 `DELIVERY.json` 记录了 5,004 项有效元数据一致性检查；后者 SHA256 为 `6017b6eaec464092664029f2a155a5a58e61d79a78b4cb712a7d7ea2ffd490f3`。该独审本身没有重新读取约 1.96 GB 视频，也没有给出 P/E 运行准入。

本轮随后对历史回执中的 **16 个确切缓存文件** 进行了新的只读 `file_info` 全文件 SHA256 检查。16 个大小与 SHA 全部吻合，总字节数不变，模式为只读 `0444`；没有启动、恢复或重复任何作业。公开摘要是 [current_cache_sha256.json](evidence/current_cache_sha256.json)。这证明该次观察时原件实际存在；它不建立未来不可变租约，P 仍必须在解码前后重新核全文件身份。

[NATURAL_INPUTS.json](NATURAL_INPUTS.json) 给出每个视频的原始发布 URL、完整 SHA256、发布者 MD5、字节数、固定窗口、参与者与原 8 train／8 eval 划分。相对缓存位置为 `media/<id>.MP4`。主机绝对路径和 16 个原始工具回执保留在审计私有缓存；新公开文件没有复制账号路径。

## 原 P4 失败已取得实际原件

本轮从正常运行时只读收回已知旧 P4 的权威终态、完整 stdout 和 `result.json`，未发起重试。原结果为 6,328 字节，SHA256 为 `0e0c71c17b91a6c0884c8f2c52e0bd0f8ecbd3a33dad82ad05ed97a3e1e58cc2`。exit 1、已解码上下文 0、encoder forward 0；16 份原视频在失败之前已通过一次全文件哈希。

失败发生在 `epic_media_windows.py` 的实际表达式：

```python
[str(s.type) for s in chosen.side_data]
```

PyAV 19.1.0 的该容器迭代返回类型键，因此触发 `AttributeError: 'Type' object has no attribute 'type'`。实际总墙钟为 18.530837 秒，CPU 18.0253 秒，进程峰值 RSS 87,011,328 字节。该成本仅到第一个上下文失败，不能作为完整 P16 成本估计。脱敏原件摘要见 [historical_p4_failure.json](evidence/historical_p4_failure.json)。

`natural_encoder_bank_assembly_v2/PYAV19_SOURCE_UPDATE_ZH.md` 发布的修正为完整位置切片 `chosen.side_data[:]`，保持位置次序和重复类型。它的 `epic_media_windows.py` SHA256 是 `abab7d58aace1dd9906735620c7b22a5beecb873766bf6f6fbfcc325b359e6e0`。旧单媒体诊断的执行仍未取得可信结果；本候选完全不使用或重放那个请求。

## 必须接合两份实际源码

直接运行修正目录的 `prepare_epic16.py` 仍然错误：它只接受历史 `assembly.v2` 和第 02 份组装路径，不能接收已经成功的 `assembly.v10`。实际 P4 使用的是另一份 V10 staging 中的入口。

本目录的 [build_p16_candidate.py](build_p16_candidate.py) 从固定提交的 `epic16_P_v10_prepared/STAGING_CREATE_BUNDLE.json` 恢复全部 11 份原 staged 文件，逐份核大小、SHA256 和 Git blob，总共 138,057 字节。然后只在科学源码中插入原已发布的三个字节 `[:]`。

| 文件 | 新候选处理 |
|---|---|
| `prepare_epic16.py` | 保持 V10 原字节，SHA256 `e7127660ebcacf0269cb15bfc654613e4bfc4dab8bcf4348613bb1373bb036e3` |
| `epic_media_windows.py` | 使用已发布 PyAV 修正，SHA256 `abab7d58aace1dd9906735620c7b22a5beecb873766bf6f6fbfcc325b359e6e0` |
| `epic_bank_support.py`、`neural_media_codecs.py`、`encode_epic64.py` | 保持实际 V10 原字节 |
| `SOURCE_MANIFEST.json` | 更新这一份 worker 身份和候选说明，保留输入、transport、资源与目标合同 |
| affinity/exec 入口 | 仅改新目录、自身身份、闭包身份，并将可执行阶段缩为 P；原 CPU／cgroup／时间 guard 保留 |

新的五源码闭包 SHA256 为 **`2f83386a2f486018be1b793da901604d87f682502c4fbd418cab38556ebd1b4b`**。生成器不会调用运行时；其生成的 process request 使用独立输出目录及新 request identity。原 V2、V10、P4 失败与来源均不修改。

[qualify_p16_candidate.py](qualify_p16_candidate.py) 已执行 45 项本地检查：全部固定输入与五源码身份、V10 入口完全未改、唯一三字节差异、四项 launcher 赋值差异、原成功 assembly 绑定、完整资源 guard、实际 bootstrap 接受新闭包、未登记源码篡改被拒绝，以及重复 SideData 类型的位置次序。最后一项使用模拟 mapping 检查实际源码表达式，**不声称已执行 native PyAV 或原视频解码**。完整回执在 [source_qualification.json](evidence/source_qualification.json)。

## 可复建的具体入口

三份输入的固定 URL、大小与 SHA256 都在 [build_receipt.json](evidence/build_receipt.json)。先按这些身份取得 `STAGING_CREATE_BUNDLE.json`、`STAGING_MANIFEST.json`、`P_PROCESS.json`，放在一个本地目录，然后执行：

```sh
python build_p16_candidate.py \
  --input-dir /absolute/path/to/pinned_v10_inputs \
  --output /absolute/path/to/new_local_package \
  --runtime-root /absolute/path/to/fresh_runtime_directory \
  --request-key new-unique-p16-request
python qualify_p16_candidate.py \
  --input-dir /absolute/path/to/pinned_v10_inputs \
  --package /absolute/path/to/new_local_package \
  --output /absolute/path/to/source_qualification.json
```

这两条命令只构建／检查，不执行媒体任务。生成包包含原五源码、固定 candidate/runtime/assembly 元数据、只允许 P 的实际入口，以及私有 `P_BINDING.private.json` 和 `P_PROCESS.private.json`。其中主机路径由新根目录明确绑定；不要把私有请求或完整运行时路径复制到公开 Git 结果。

## 资源与执行前仍需核实的事项

候选沿用已实际启动过的普通运行时 P 配置：外层 600 秒，协作期限最多 576 秒，4 GiB 内存、100% 单 CPU quota，并将 affinity 缩至一个允许 CPU。P 的元数据输入上限是 **8 MiB**，实际历史唯一元数据为 5,728,332 字节；输出仍是 **4 MiB／152 文件**。没有把元数据输入扩容误写成输出扩容，也没有继承神经 worker 的 1 GiB 内存预算。

已存在的视频缓存约 1.96 GB，无需生成第二份完整拷贝。P 自身前后完整哈希需要读取 3,912,769,552 字节，另加媒体解码及元数据读取。原虚拟环境的磁盘大小本轮未测；不能将视频字节数当作全部工作集。现有 `work1g` 的 Colab profile 不能直接容纳一份全视频下载。就地完成输入准备可避免重复传输原视频；后续 E／训练仍可按用户优先使用 Colab／Kaggle 的要求独立绑定资源与传输较小 P 产物。

[DEPENDENCIES.json](DEPENDENCIES.json) 列出继承的 Python 3.12.3 和 39 个精确版本，原 guard 会检查全部分发版本。P 直接使用 PyAV 19.1.0、NumPy 2.4.6、Pillow 13.0.0；它不加载模型。版本字符串不能代替当前安装文件／原生库身份，本轮尚未重核这些二进制。训练关键路径结束后，应只读核该已知环境、当前源码和完整 metadata 图；若不符，保留失败并明确重新绑定环境，不替换成旧入口或移除 guard。

## 一次新 P16 的验收

运行前冻结 [P16_PROTOCOL.json](P16_PROTOCOL.json) 所列源码闭包、输入和资源。实际工作必须全部输出 16 个上下文、128 份 clean/damaged 媒体、16 份来源轨迹，完成原视频前后全哈希及全部 metadata／源码复核。收取正常成功终态、完整日志、`MEDIA_MANIFEST.json`、`result.json` 和每份实际输出字节，并独立核对全部文件大小／SHA、固定窗口、codec 和损坏规则。失败保留所有已写前缀与原错误，不换样本、不缩小队列、不自动重试。

P 中的 `accepted` 仍不能当作语义生成验收；P 只准备原始输入，encoder forward 必须为零。只有 P 原件完整收取后，才绑定 E 的实际 64 次四模态 encoder 调用。E64 和后续全局 NDU 四模态训练仍是独立未完成事项，first12 的数值资格向量不能代替它们。
