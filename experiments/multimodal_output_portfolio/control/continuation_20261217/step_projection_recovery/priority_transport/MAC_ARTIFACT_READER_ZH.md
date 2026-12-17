# 原 priority CI artifact 的 Mac 标准库读取候选

状态：仅源码与静态文字审阅，未 AST/import/H/下载/执行。此工具只读取唯一原 CI 的制品，不启动或重跑 I1–I5、20-case、旧 T1–T8 或任何科学任务。

## 固定源与输入

- helper：`read_priority_ci_artifact.py`，blob `311e9e9d6a0c68e875b2ddb1a8740d3b8296189b`，335行15600B。
- RUN 原件固定 Git blob `83012e9931be1957551425aa2f5e04e299a115ad`，36 source records。
- 原 artifact manifest schema：`hepta.priority-interface-actions.artifact-inventory.v1`，来自已冻结 CI helper `871800b9d05ccd4e28269892aaf248a06370d091`。
- 新数据输入必须来自该原 workflow/run/artifact 的正常 GitHub 工具返回。不得预填假 digest、size、run/job/artifact ID 或 URL。

程序从 stdin 接收不超过128KiB的严格JSON，字段恰为：

```json
{
  "download_url": "<download_workflow_artifact 实际返回的 HTTPS URL>",
  "archive_sha256": "<原 artifact 的 64 位小写 SHA256>",
  "archive_bytes": 0,
  "run_id": 0,
  "run_attempt": 1,
  "artifact_id": 0,
  "source_commit": "<原 run 的完整 head SHA>",
  "run_manifest_utf8": "<83012e 原 UTF8 字节对应的完整文本，保留换行>"
}
```

上例0和尖括号只是未执行模板，程序会拒绝。run_manifest 不能先解析再重新格式化；程序独立重算 Git blob，必须精确等于83012e。输入URL由调用者锚到真实GitHub工具返回；本工具不会查询API重新认证artifact ownership。完整URL及签名query不会写入输出或异常消息，记录只保留hostname。

## 目录与边界

正常命令形状是 `python3 -I -B read_priority_ci_artifact.py < actual_request.json`。Python须有本源所用标准库接口；不安装依赖，不导入 NumPy/Torch/归档中的 Python。

目标固定为当前用户 home 下 `HeptaRuntimeTasks/ndu-priority-ci-artifact-20261217-v1`，必须全新，已存在即拒绝且不向该旧目录写失败receipt。不会chmod/chown、修改旧目录、删旧文件或迁移既有缓存。父级任务目录如不存在可普通创建；只读空间预检至少需要68MiB可用，但这不是用户quota保证。

单ZIP下载最多32MiB，展开所有文件合计最多32MiB，最多8192成员；源、metadata和reader receipt额外保留。下载单socket timeout10秒，最多3次HTTPS重定向，无重试；用HTTPResponse.read1让逐次读后回到deadline检查。内部120秒是成功验收期限，包含下载、ZIP检查、成员写入和复哈希、原receipt解析及首次reader receipt写入；末尾超时只可改写失败。

阻塞I/O不是硬实时保证。root正常HeptaRuntime外监督应给同一次读取明确总wall上限（建议150秒，含失败保存余量）；断线先核原job，不能换key重读冒充首跑。工具不设置LinuxMemoryMax、cgroup或RLIMIT_AS，不声称Mac有这些隔离；只观察platform/Python/ru_maxrss并标注Darwin为bytes、Linux为KiB。若实际平台要求更严格内存隔离，须由受支持外监督另外准入，不伪造。

## 独立完整性检查

1. 将下载流保留为 `download.partial`；实际完整bytes/SHA匹配外部锚后才命名 `original.zip`。失败保留已有原件。
2. 拒绝重复成员、危险/非规范名称、反斜杠/NUL、绝对/父目录路径、大小写折叠冲突、文件父目录冲突、symlink/特殊文件、加密或不支持压缩；所有路径限定为此冻结输出使用的ASCII字母数字及`_./-`。
3. 不调用extractall。逐件写普通create-only文件，并计算bytes/SHA256/Git blob；完整读取会检查ZIP CRC。目录的旧权限不复制，归档内的代码、pickle及checkpoint不执行。
4. artifact_manifest须严格JSON且无重复key/非有限数；实际非目录成员集精确等于其files加manifest自身，expected_zip_members也须精确一致，每个原件三项身份一致。
5. 必须包含隐藏workflow，并把36份source逐项与外部固定RUN比较。原RUN文本必须逐字节相同，execution_identity必须匹配真实run/attempt/commit及原RUN身份。
6. 所有已解出的文件、原ZIP、helper原件和其源码快照在成功前再次核身份；首次reader receipt写完后再观测120秒期限。

保留原ZIP、所有members（含原receipt/verification JSON）、来源RUN、helper原件、去掉URLquery的请求metadata及reader receipt。reader receipt列出全部文件身份与原gate receipt的reported_passed；它不生成新的verification结果，不重演数学。reader exit0仅表示此源码和制品读取合同通过；原门若失败，其原报告仍是失败，不能把transport完整性写成门成功。若任何环节失败，integrity_complete=false，保留partial供原身份恢复。

此候选尚未执行，也未获得新Mac运行身份。所有实际工具返回参数及外监督合同由root冻结、审阅后才可首跑。

首跑前独立静审仅补一项JSON边界：除parse_constant拒NaN/Infinity外，parse_float也须math.isfinite，拒绝1e999这类合法数字token变成无穷值。下载/ZIP/源身份/目录/资源合同均未改；未运行新门。
