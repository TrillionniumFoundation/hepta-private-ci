# Q30 四份旧公开回执的原件与字段投影核对

日期：2026-12-27。此次是历史证据的只读核对，未重新编译、运行原生核、执行资格实验或修改原 MANIFEST / NATIVE_BINDING。公开输入固定在提交 `19ba9b3d5f821446ffc70206491add40b6951afe`，其 Git blob、完整字节数与 SHA256 保存在 [PUBLIC_INPUT_MANIFEST.json](PUBLIC_INPUT_MANIFEST.json)。

## 结果：四项中两项完成完整字节与字段核对

| 回执 | 原件字节数 → 公开字节数 | 本轮结论 |
| --- | ---: | --- |
| CAPTURE_METADATA | 2252 → 2214 | 找回真实原件，旧 SHA256 命中；仅一处已观察目录字符串脱敏 |
| COST_LEDGER_TASK | 2900 → 2832 | 找回真实原件，旧 SHA256 命中；仅一处已观察文件路径字符串脱敏 |
| FORMAT_RECEIPT | 5054 → 4847 | 尚未取回完整原件，整对象投影未证明 |
| SUPPLEMENTAL_EXECUTION | 3424 → 2969 | 尚未取回完整原件，整对象投影未证明 |

结合此前已经验证的 [BUILD_RECEIPT 投影](../Q30_BUILD_PUBLIC_PROJECTION.json)，旧包的五份哈希不一致回执中，目前三份的公开投影有逐字段证据，两份仍未核验。[原 41 文件检查](../Q30_RETAINED_BYTE_REVIEW.json) 的原始身份与历史结论没有被改写。路径投影经过证明也不会让公开文件重新拥有原始字节哈希，因此原生加载器原有字节绑定不会自动通过。

### 已完成的两项

[CAPTURE_METADATA_PROJECTION.json](CAPTURE_METADATA_PROJECTION.json) 证明：

- 从实际保留目录完整读取 2252 字节，独立 SHA256 与读取服务端摘要、旧 manifest 三者一致。
- 仅 `/writes_only_task_private_directory` 变为 `/REDACTED_LOCAL_PATH`。
- 47 个其他叶值、所有对象键和数组长度相同。
- 在原 JSON 的该字符串 token 位置替换公开 token 后，全部公开字节精确一致。

[COST_LEDGER_TASK_PROJECTION.json](COST_LEDGER_TASK_PROJECTION.json) 证明：

- 从同一实际目录完整读取 2900 字节，原件摘要精确命中旧 manifest。
- 仅 `/source_raw_retained_privately` 变为 `/REDACTED_LOCAL_PATH`。
- 56 个其他叶值、所有对象键和数组长度相同。
- 同样通过完整公开字节的替换一致性检查。

上述两处原始字符串还分别等于已观察捕获目录和原证据记录指向的完整成本文件路径。这使“仅路径脱敏”有明确来源，区别于仅发现两个任意字符串不同。

原件定位依据是已发布 EXECUTION_LEDGER 的已有证据字段；实际读取使用 HeptaRuntime 的完整文件只读接口。四份包装回执本身没有可用的对应 HIA artifact 引用。COST / CAPTURE 中的 artifact ID 指向底层完整成本账或测量数据，不能将这些底层对象冒充包装回执。原始路径、原件 payload 和完整成本账均未写入本目录。

底层完整成本 artifact 已通过原始 HIA URI 分页读取完毕：9 页、588,827 字节，独立计算的 SHA256 精确命中原始身份。其 [读取摘要](COST_ARTIFACT_READ.json) 只保存对象身份、完整性和范围；遇到 accepted 的读取请求按原进程身份观察并恢复，没有重启原生实验。

## 尚未完成的两项与实际访问结果

完整访问记录在 [UNRESOLVED_ACCESS.json](UNRESOLVED_ACCESS.json)。明确区分以下结果：

- 捕获目录中的两个命名文件读取失败。服务的原始错误同时涵盖文件缺失、读根权限、文件类型、UTF-8 和字节预算，不能把它擅自解释为“已删除”。
- 在已观察捕获目录的父目录内，限定文件名的搜索完成，遍历 28 个条目，零命中。
- 在历史格式化进程实际打印的源码目录内，限定文件名的搜索完成，遍历 49 个条目，零命中。
- 查询历史保留主机的 durable-job 元数据时，分页源验证返回 `INVALID_ARGUMENT`，理由为 `durable inventory source entry bound exceeded`。没有绕过这个限制。
- 既有 formatting、supplemental、retention 进程的权威状态仍为成功，相关 stdout 可读。这只证明所读日志/状态仍在，不能代替完整包装 JSON 的旧字节身份。

没有从公开 JSON、已知私有路径、成功 status 或 stdout 拼造 FORMAT / SUPPLEMENTAL 原件。现有公开 SUPPLEMENTAL 中还存在 host / ssh_target 的 `REDACTED` 值；在未获得原件前，不能把其全部差异一概称为“仅路径替换”。

闭合剩余项需要在已有授权范围内取得完整原件：FORMAT 的 SHA256 必须为 `7e35bb79e274c918bce94d11d39aea2eda0bcb7b5624a9ee589f69da6a4a5843`；SUPPLEMENTAL 必须为 `932895242da3c9330f8917969052d5579d6330ddb8a3307b992ad4a82e80b9ee`。新执行、日志拼接、重新序列化或新的近似包装文件均不能替代此要求。

## 比较方法和可重复核对

[verify_projection.mjs](verify_projection.mjs) 只接受本地已授权取得的真实原件和公开文件。先用 Node 标准 SHA256 核对整份原件，再保留 JSON number 的精确 token，比较所有键、数组长度、类型和叶值。这样不会将超过 binary64 精确整数范围的 process fingerprint 舍入成相同数。

输出只包含整对象摘要、公开 JSON pointer、类型和公开值，不输出私有原值或输入路径。它按原 token 的准确位置替换公开 token，最后检查全部公开字节；不会依靠重新序列化掩盖其他变化。字符串差异是否为路径仍需要已有来源证据，不由通用比较器自动认定。

使用方式：

```bash
node verify_projection.mjs ORIGINAL PUBLIC EXPECTED_ORIGINAL_SHA256
```

实际 [功能回执](COMPARATOR_CHECKS.json) 通过七项检查，绑定 [资格脚本](qualify_comparator.mjs) 和比较器源码：只差最后一位的大整数会被识别，字段替换可精确保留字节，输出不含原始路径，错误原件 SHA、重复 JSON 键和 JSON 标准之外的 NBSP/BOM 空白会被拒绝。空白仅接受空格、TAB、CR、LF。此项是比较器的功能校验，没有再次运行 Q30 原生程序或新增神经网络实验。

