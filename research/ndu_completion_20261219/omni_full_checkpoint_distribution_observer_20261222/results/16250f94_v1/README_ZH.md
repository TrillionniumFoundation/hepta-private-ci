# Omni PyTorch-only/NVIDIA profile：16250f94 原失败证据

## 结果

本次原 provider job 是 `16250f94-107c-4c1a-84ff-52b5fe5ca7b8`，科学结果为失败。
已保存 launcher 的 science 子进程真实 wait exit=1、非 timeout、最终后代 ECHILD；安装子进程 wait exit=0。
官方 provider 终态的外部观察由 root 保留；本包不把 CLI 完成的 exit0 当成科学成功，也不把 summary 的 planned exit 当实际 wait。
原 summary 的 `actual_requests` 与 `actual_backbone_forwards` 均为 null，完整原 RESULT 和 summary 保持原 schema、原 null。
`weight_files_written=0`、`frontend_calls=0`、`neural_calls_before_ready=0`、`optimizer_updates=0`。
没有完成 imports closure、ABI、meta 模型构造、权重安装、ready 或生成；没有真实音频或四模态输出成功声明。

## 确定首错与原因

首错位于 `import_policy.py` 的 `InferencePolicy._checked_audit`，异常 `ValueError: official_provenance_https_host`。
调用链：worker imports closure → loaded distribution → OfficialWheels.record/_open → urllib HTTPS → socket.getaddrinfo → policy.audit。
目标是固定 `nx_cugraph_cu13-26.6.0-py3-none-any.whl` 的官方 `pypi.nvidia.com` URL。
下载器已经允许这个唯一 URL，但运行审计仍只允许旧四主机，二者配置不一致。
最后 NVIDIA 请求原记录是 open_failed、body_bytes=0、http_status=null；未到 wheel 响应、SHA 或 RECORD 比较阶段。
policy.finish 对已记录违规再次拒绝，产生最终 `worker_cleanup_or_identity_failure`。完整异常链保留，不能把二次收尾错误当首因。
修复候选在独立目录，旧运行、旧源码和原件没有改写；本包不宣称新候选已通过。

## 已完成的范围与成本

PyTorch-only 的 REQUIRED/MODEL/FINAL 原记录均显示其他框架模块空集，Torch=true、TF/Flax/XLA=false；完整 loaded closure 仍未完成。
selected dependency preflight 原记录：88 分发、1269 声明行，通过；不声称完整 FunASR 全局健康。
失败前 OfficialWheels 已核 70 分发、10827 潜在代码文件，实际已检查 2785 文件，119 次 HTTP 尝试，wire counter 2556232828 B。
上述 wire 仅是 OfficialWheels 原计数；不将其冒称所有 bootstrap、Torch overlay、模型或网络总流量。
原 worker elapsed=161.38336759200007 s；owned science elapsed=163.55946684000003 s；summary 含归档 elapsed=183.531564285 s。
这些是不同记录边界，没有把 bootstrap/安装/归档时间重叠相加。

## 完整性与文件

`SCIENTIFIC_RESULT.json`、`OWNED_LAUNCHER_RESULT.json`、`BOOTSTRAP.json`、`SUMMARY.json`、原两 manifest、首错、双流均为原字节副本。
`EXTRACTION_MANIFEST.json` 保留全部 238 普通文件的大小、SHA256、Git blob SHA1；原归档共 3471500 B，成员总字节 24658258 B。
受限字节操作逐项核 outer manifest 的 237 成员和 science manifest 的 174 成员；所有238原件首末相同。
`TRACEBACK.raw.json`、`WORKER_CLEANUP_ERRORS.raw.json` 与 `LAST_HTTP_ATTEMPT.raw.json` 是原 RESULT 的连续原字节切片，偏移见 RAW_SLICE_INDEX。
`TRACEBACK.txt` 仅为原 JSON 字符串的准确解码，方便阅读；完整原件仍在 SCIENTIFIC_RESULT 中。
`ACTUAL_BYTE_VERIFICATION.json` 只描述抽取/只读核验工具的实际0，不把它称为科学成功。
`PUBLIC_MANIFEST.json` 给全部交付成员的大小、SHA256 与 Git blob SHA1；完整 3.47 MB 原归档继续留在 ROG，不重复压缩或删除。
旧未知任务、旧失败和原资源记录不被本包重新解释。后继必须独立源码/发布/真实执行，不能重放此 job。
