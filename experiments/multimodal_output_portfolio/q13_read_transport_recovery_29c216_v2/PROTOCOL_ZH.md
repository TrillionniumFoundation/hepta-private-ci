# Q13 保存页读回 V2：严格布尔修复

V1 的 need 只接受真正 bool。原 page_data 条件的最后一项是非空 request_id 字符串。因此三个实际 completed 页都被误拒绝；根原工具错误位于 state line213 -> page_data line171。旧页原件不是缺少 request_id。V1 全源、输出目录和失败原件保留，不改为成功。

本版唯一 Python 语义差分：末项改为 len(terminal['request_id']) > 0。need 的 exact-bool 门、字符串非空门、artifact/cursor/catalog/max_bytes/whole SHA/EOF 以及 operation 门均保留。三个计划除独立新输出目录外逐项相同。旧非 JSON H 读数仍是 UNKNOWN；本次 V1 本地失败在新请求落盘前，不能拿此结论改写更早远端错误。

根加载 source/read_pages_v4.js，分别调用 readQ13PagesV4(13)、readQ13PagesV4(15)、readQ13PagesV4(0)。输出为 root_q13_page_transport_recovery_v2/batch_XX/cost_ledger。首次 H 参数仍为旧 PAGE009/PAGE012/PAGE004 的原 artifact、cursor、catalog 和 65536 字节；完整旧 prefix 只复制。原三条请求、错误和完整第一页终态已在本包 originals 保存。

保存规则和限额不变：request 先落盘、完整 tool result 与原 text 各自保全；64 pages、25 polls/page、128 observations/invocation、8MiB原件上限；Python helper30wall/20CPU/512MiB。未知工具异常必须保留并停下，不自动重发。真正官方响应才进入 INITIAL/后续 polls；全部 read-attempt history 通过既有 binding.history 完整归档。R6 冻结 reader 不改。

最终根在 24 服务/96 artifacts 全齐后执行 runtime_hia_q13_final_binding_preparation_v4 的 ROOT_PREPARE_REQUEST.json 一次。作者只 AST/compile、JS syntax 和保存 header 的标准库类型核对，未调用 state/normalize/prepare、H、reader 或科学。
