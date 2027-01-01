# 获准文件捕获路径的现有证据

读取范围是本任务既有 discovery manifest/tool catalog、artifact-profile 原 issued artifact 的一次正常读取、V1 四份注册请求和 V2 复用身份，以及固定 Hepta 2c9b23acfc4d25293797acc22221b1cf0e3e443c 的已读服务源码。没有扫描账户目录、猜根、改配置或调用新的科学任务。

当前 profile 只公布一个管理员配置根的 SHA256 摘要 a070fca02db275ed770a95fe2a9d86da89a5d0b0a77d0dd562c7bdedbbcf092e。schema 明确 path_authority=administrator configured roots only，symlink_capture=false。V1 的 core/workload/objective/cost 四项均 source.kind=utf8；V2 沿用原四 artifact，因此没有可以复用的 source.path。已读 guide 中的 owned state root/TMPDIR 说明描述执行临时目录，不是 artifact capture 根授权。

固定 hepta/hia_agent_service.py（259408 bytes/SHA71e1fa3ee2409b0c73f99eb2afa106d1af21fde68f79a6de8f2c011abcbd074f）构造时把传入 artifact_roots resolve(strict=True) 并核目录；_profiles 只公开根数量和列表摘要；_hia_artifact 直接把用户路径、实际 self.artifact_roots、max_bytes 交 capture_path，再核 expected_sha256。代码说明参数语义，不披露当前部署的实参。不能据代码默认值或 build 临时路径冒称获准捕获位置。

正常只读接口 hia_read 可按 server-issued artifact URI 读出完整 profile，但这份 profile 没有根路径字段。hia_describe 的当前 manifest 列出相同 profile 引用，也没有专用捕获根定位资源。h_effective_config 的工具契约明确不返回 private paths、环境值或原 policy；因此不额外调用它来假定会提供路径。当前可用 h_binary_upload 支持分块+原子commit，但仍必须先有真实允许的 host/path，不能据此越过捕获准入。

最短下一步：由正常已授权配置或原任务真实 source.path 回执取得明确 capture 根/目的路径，再追加精确路径冻结，执行 create-only 分块上传并以原 profile 捕获。当前现有材料不能提供该路径；这是尚未取得部署实参的能力接口缺口，不是已观察到的权限拒绝，也不是原科学失败。根摘要不是用于猜测路径的检索空间。
