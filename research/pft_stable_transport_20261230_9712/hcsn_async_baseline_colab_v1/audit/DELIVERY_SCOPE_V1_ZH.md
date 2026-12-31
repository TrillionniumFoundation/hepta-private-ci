# 独立审计交付范围

`PUBLIC_DELIVERY_MANIFEST_V1.json` 是明确公开白名单。只有该清单的相对路径可并入公开 Git。`original/` 内文件是原件逐字节副本，`audit/` 内是独立审计新产物；不覆盖旧源或实际结果。

公开内容包括原冻结的 33 份公开研究源/协议/历史依据及 source freeze、实际授权与 root review、十份实际数值产物和日志、新审计源码/冻结/执行记录/结果/中文报告、provider 与资格的明确投影。公开产物的两个 stdout 已通过 JSON 对象相等检查，没有夹带额外 provider 输出。

以下原件仅在完整私有归档保留：原始 provider 请求/回执、逐块传输数据、完整本地下载记录、已有资格完整轨迹和收据，以及嵌入这些资格原件的 prepared runtime source/ZIP 与 builder receipt。公开摘要保留这些原件的 SHA256，不公开账户、endpoint、远端路径或完整请求。完整私有归档保存审计读取的全部 54 份原件。

公开包不单独包含全部输入，因此公开脚本的完整 provider/传输审计需要持有用户授权的完整私有原件。不能把公开投影当作私有原件逐字节替代品，也不能修改原 `AUDIT_INPUTS_V1.json` 来绕过缺失输入。数学轨迹和公开结果本身完整保留。

本次独立只读审计已执行一次，618/618 检查通过；源码在该唯一执行前已冻结。打包、显示小数和 SHA 检查是保存/报告工作，不是新的图点或科学重跑。未申请新 Colab 资源，未触碰其他任务的原 unknown 身份，不推送 Git。

Science scope: one original clean_d2 target, seven parameters, seven logical owners in one physical process. No general LLM recovery, physical multi-host speedup, or cache-optimized runtime result is claimed. Historical numerical-library and displayed-q assumptions remain explicit.
