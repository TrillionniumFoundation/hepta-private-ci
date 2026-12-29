# 唯一用途：正式证明前的 affine 表示候选

1. 读取 SOURCE_MANIFEST，完整核新 raw Core、继承域门和原首批 workload；这是源身份核对，不是 proof。
2. 保持旧 split V2 和 UNKNOWN 原件。若根选择试用本新候选，应为该新 Core 建立独立真实服务记录；不重写旧 context、native 或 proof 身份。
3. 外部封闭域沿原 `call_domain.py`：affine=True 且 alpha∈{21203,32768}。sum 源和 sum 调用域不变。
4. 同官方 scalar-call validation profile，同 60 秒预算，同 all-input return/abort/caller-bytes、memory、SysV 和终止覆盖要求。没有新 assumptions、策略字段或白名单配置。
5. 官方 retain/admit/emit/proof 结果完整保全；仅 proved 才进入对应 evaluate。UNKNOWN 仍为 UNKNOWN，不自动重试。
6. 第一匹配 workload 已原字附带，包含 188 个保存 case、repetitions=1、warmup=0；所有 u64 通过原 JSON 字节或 base64 传输。此包没有执行它。
7. 全部 24 批计划、4,512 个 global_case 和 3,760 条组成边不改。future actual reader 必须使用完整官方实际输出和显式 MAP；不能以本地参考值或 expected 填实际结果。

本包不提供实际调用授权，不包含新的正常 START 请求，不部署 checker，不运行任何 candidate。根决定是否采用；若采用，仍由根唯一实际执行。
