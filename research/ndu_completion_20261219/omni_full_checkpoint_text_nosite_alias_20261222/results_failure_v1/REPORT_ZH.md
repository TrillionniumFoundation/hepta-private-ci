# Omni no-site alias：实际失败、来源定位与控制状态

## 实际结论

固定科学源码 [5e7da25bf652e25b83a618c0aa672dfd5a41c741](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5e7da25bf652e25b83a618c0aa672dfd5a41c741) 对应的 provider science 作业实际为 **failed / exit 1**。运行控制命令本身的 H exit 0 表示它返回了该 provider 结果，不能代替科学进程退出码。安装子进程实际 wait 0，科学子进程实际 wait 1；二者最终均 ECHILD、observed=[]，没有记录超时。

这份包只处理已有字节与终态。SUMMARY.json 保留原 649 字节，包括 actual_requests=null、actual_backbone_forwards=null 和 planned_outer_exit=1；实际外部退出另见 ACTUAL_TERMINAL_PROJECTION.json。缺字段没有改写成已经完成的零次资格。

## 第一失败与已到达范围

此前 no-site 失败的相对 sentinel 路径问题见 [原 13 件投影](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c889e6e589ab25d141fd4c576f531226dda140ab/research/ndu_completion_20261219/omni_full_checkpoint_text_nosite_20261222/results_failure_v1)。本次原 RESULT 已分别记录 torch.ops→torch._ops、torch.classes→torch._classes 的严格 owner 映射及官方来源文件身份。这两项通过没有改变其它来源检查。

本次首错是 imports 阶段处理 google 模块的 /usr/local/lib/python3.13/dist-packages/google/__init__.py 时，发行包官方元数据查询抛出 HTTPError：HTTP Error 404: Not Found。保存 traceback 的调用链为 observe→_loaded→distribution→record→select→_small→_open。IMPORT_REJECTION.json 保存模块、路径、阶段及原始错误；没有捕获失败 owner 的发行包名、版本或 URL，三者保持未知，不能由 google 命名空间或某一依赖名推定。

原 RESULT 记录 50 项 required module 身份、3 次 RapidFuzz native 有限调用及其 3 个返回值。imports_closure 赋值未完成，loaded_closure.observations=[]。all_known_files_unchanged=true 只覆盖此前登记的文件，不能把失败的完整导入来源闭包写成通过。保存验证中的 10 条 google/protobuf 相关可选需求均 inactive，也不能据此定位失败 owner。

原 pre_ready_calls 的 frontend_calls=0、neural_calls_before_ready=0，以及 required_additions.model_forwards=0、weight_files_written=0、optimizer_updates=0 按各自字段范围保留。3 次 RapidFuzz native 调用不属于生成请求；这些局部零值不替代摘要中为 null 的整任务请求和 backbone 计数。没有完整 checkpoint、文本生成或四模态完成结果。

## 启动与费用范围

科学 worker 使用 -I -S -B，保存环境为 CPython 3.13.18。NO_SITE_FINAL.json 中 candidate_pth_execution=false、custom_modules_present=[]、denied_import_count=0；父 bootstrap、launcher、installer 的 site 启动作用不在这一观察范围内。pristine_environment_claimed=false，搜索路径也不是来源白名单。

COST_SCOPE.json 从保存账本逐项汇总：OfficialWheels 的 116 个成功 HTTP 响应 body 合计 2,554,082,265 字节，其中 58 个 wheel body 为 2,552,057,951 字节，另 58 个元数据或索引 body 为 2,024,314 字节。该成功列表没有记录此次 404 的 URL 或 body 数。另一个独立 official_torch_wire 记录完整 Torch wheel 554,620,639 字节、SHA 已通过、whole_file_written=false。以上是依赖来源工作；没有将其称为 checkpoint 或模型完成流量，也不冒充任务全部网络账。

原 worker elapsed 为 171.20046319799997 秒，owned science wait 窗口 174.29238417100004 秒，outer 归档前 184.65950268200004 秒，摘要含归档窗口 193.89259164000003 秒。这些范围相互重叠，不能相加，也没有推理吞吐或加速结论。RLIMIT_FSIZE 等原环境字段仍在完整 RESULT 中，本轮没有改变限制或执行资源操作。

## 后续 metadata 与释放状态

另一个 metadata 作业与上述 science 作业不同。其最新保存观察仍为 unknown / unavailable，refresh_error=FileNotFoundError、cloud_receipt=null、artifacts={}、submit_attempts=1、cloud_execution_stopped=false。metadata 的实际 OS 退出未知，不能写作未执行、失败 1 或已经停止。

原 cancel 控制命令实际 H exit 0，返回 cancel_requested_at，但仍保留 unknown 和 stopped=false；它不是取消完成或进程已停止的证明。原 release 控制命令实际 H exit 2，返回 blocked / FIXED_RUNTIME_NOT_FOUND，没有成功释放回执。science 的 cloud_execution_stopped=true 仅描述该已失败作业，不证明这次后续 metadata 或 allocation 已闭合。本轮没有新 provider 查询、提交、取消或释放。

根先前把非 artifact manifest 成员的 stdout/stderr 交给 run fetch，得到 artifact_not_in_verified_manifest / exit 2；该操作错误按执行交接记录保留，不改成 science 原因。本投影未取得那两次旧 fetch 的精确 H ID，CONTROL_STATUS_PUBLIC.json 明示此证据边界。之后正确的官方 run read 原作业已由本轮只读核实：stdout 649 字节与 SUMMARY.json 逐字同一，stderr 0 字节，均 verified=true 且 EOF；其 H 双流也完整。

## 无损保存与复核边界

SCIENCE_RESULT.json.gz、OUTER_RESULT.json.gz、SCIENCE_MANIFEST.json.gz、EVIDENCE_MANIFEST.json.gz、SOURCE_PUBLICATION_RECEIPT.json.gz 均无损压缩原字节并解压逐字验证；所有原 schema、null、失败和完整字段保留。科学 stdout/stderr 与 provider stdout/stderr 分别保存，避免混淆 521/1039 字节的内部流和 649/0 字节的外部流。

原 archive 为 3,467,932 字节，SHA256=43701904826917d098cd5c665a822ba5eae2ed5b50c73737c2383f23c3db9c06。已有提取记录为 232 个成员、24,913,229 字节；完整外层清单列 231 个 payload，内层清单列 168 个 payload。已有字节验证记录为 passed=true、21 source roles / 30 input roles 一致。232 包含外层清单自身，不与 231 矛盾。

本轮只读重核 archive 的文件身份、选定原件字节、全部清单之间的成员身份关系及 source/input 首末记录；没有再次下载或执行 science，也没有重新逐字读取其余全部 232 成员。完整原 archive 继续保存在 ROG，可由 root 另决定是否作为独立 Git 附件。本小包不以选定文件的复核冒充全量重新验证。

ACTUAL_TERMINAL_PROJECTION 和 CONTROL_STATUS_PUBLIC 是受限派生投影，不是伪造的原工具回包；它们去除了账户、endpoint、kernel/session 和控制 nonce。完整原始 H 回包仍私有保存。phase2 原清单记录 47 件并声明一个缺失 store key；本包没有把该清单说成没有缺件。原 science 文件与两阶段控制记录均未覆盖或删除。

## 仍开放的事项

完整导入来源闭包在 google 所属发行包的官方查询处未闭合，失败 owner 细节缺失；下一 metadata 作业尚无实际终态，正常释放也未成功。由此不能宣称 ABI、meta 模型、完整权重或任何真实生成闭环通过。本包固定这些失败和未知状态，后继方法或新作业须另有自己的来源和实际结果。
