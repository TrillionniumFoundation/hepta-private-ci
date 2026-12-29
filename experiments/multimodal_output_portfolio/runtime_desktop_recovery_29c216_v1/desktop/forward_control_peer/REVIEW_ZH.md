# Desktop V2：F 元数据填充器独立增量审阅

结论：**ADMIT_SOURCE_ONLY_METADATA_BUILDER**。全文读 243 行 `controls/BUILD_FORWARD_METADATA.py` 与 V1→V2 差分、两份 F intent 模板、完整历史 packet-binding、协议和七文件控制清单；25 项原字/JSON/AST 检查 exit 0，stdout 79 B、stderr 0。没有导入或运行填充器，没有发 CONTROL/H/F/R 请求，没有读取 observed 媒体正文。

正式 builder 为 12289 B / `03a0c92cda8b763d2fb27702fd5f8b159b7fea75072d47e0d95d47276d9feb71`。控制清单 `metadata/FORWARD_CONTROL_MANIFEST.json` 为 1286 B / `290ab8818c63d4b14e612949970195959b33a9ec1fda477b52d6bf5c3c6a5cf2`，其七件全身份核同。科学 MF 为 `1fbd42eaedb4e8a6ecb3a612c021a7eecc403b63976d84b421369cec566c48b1`，本填充器不改它；39 payload 的完整身份与 V2 preparation 审阅相接。

## 精确增量

移除固定旧 `PREPARATION_JOB=1a2bc4a9910-49c7-73ec`；新增必需 `--preparation-job-id`。`preparation_binding` 要求此参数为有限 ASCII job 字符串，并与所提供完整 binding 的 job_id 相等。参数名称、调用与 BUILD_REPORT 一致，没有留旧签名调用。REMOTE、SCIENCE_SHA、两模板 SHA、CONTROL key 与预期 F key 换为 V2。其它序列化、保存与来源核对逻辑不变。

两 F 模板与完整 preparation binding 模板只替换 V1→V2 根路径；两行 observed 的四模态路径/大小/SHA、模型根、stage/column 和 future-null 状态原字不变。历史 packet-binding 仍是 5771 B / `049f9b713dce6875648ab121e23d0a324de54dde28dc3843304a9f44445dc44a`，明确 new_packet_admissions=0、new_model_calls=0。完整八个 observed descriptors 同时与 packet-binding、各模板、冻结 OBSERVED_INPUT_PINS.json 相等。

## 准入边界与调用顺序

填充器是本地元数据工具。它验证 root 提供 binding 的整 SHA、字段集合、有限大小/SHA/绝对路径，以及 V2 REPORT/INVENTORY/RECEIPT/ZIP 的固定位置。它没有读取远端 normal 或判断 preparation 成功，也没有自行认证 caller 任意给出的 job。其报告明确 `actual_preparation_admitted_by_this_serializer=false`。旧失败 job 不可用；最终防止旧 normal 或虚构成功通过的门仍是冻结 `DESKTOP_ENTRY` 对真实完整 normal、源 MF、报告、完整 ZIP、当前环境与模型的联合准入。

真实准备成功后，root 用完整原件生成绑定，带新 job ID 执行此元数据填充器。它先保留原参数/binding/source MF/packet-binding，再仅填两份 F intent，写 create-only 上传清单、两个 CONTROL normal 请求及预期 F 输出路径。每次写入 fsync、目录同步、整读回；异常写 FAILURE，保留先前输出。它本身不调用服务或候选。若本地输入通过 canonical path 门，输出目录必须独立新建；canonical workspace symlink 应用真实 resolved 路径，不能绕过此门。

root 随后按原 CONTROL 请求只建立对应 F 绑定和真正 normal 请求，完整取回并核对后才启动 F。两行分别唯一 `ndu-desktop-projection-29c21622-v2-02-forward-first` 和 `...-03-forward-first`，不得通过换 key 隐式重跑。每行原 4 forward / 12 named / 42 typed captures / 44 typed frames，内部 1200+180 s、16 GiB、normal 1440 s 合同未变。

PACKET_BINDING 的 GC packet 标签是历史来源，不是本次新的 `admit_packet`。后续 NDU caller 仍必须用同一 raw/class 进行真实准入，再核新 F ticket；本工具不能证明这些来源的数学或目标梯度。后续 J/H_T/H_I/H_A/H_V 的 R 必须另有真实同点 cotangent 与 F/normal/source 绑定；本次没有将五个 column 名称当成五个正确梯度。

本报告不改变先前 source-only F/R 审阅，也不把目前新准备、F 或 R 记成已完成。无确定源码 blocker，准入只针对这份冻结元数据工具及其所声明边界。
