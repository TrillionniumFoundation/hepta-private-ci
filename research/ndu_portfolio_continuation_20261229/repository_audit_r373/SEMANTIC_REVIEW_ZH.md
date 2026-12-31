# 固定全仓审计：图像 API 与模型目录接缝补充

本批完整语义阅读固定 commit `85f378d4738b655294ff3b31647a2817ba87232c` 的六个 Rust 文件，共 23211 字节、723 行。原字节与 Git blob 均保留于 SOURCE_PACKET.original.json。没有把本次阅读计成测试执行，也不把固定快照覆盖率冒充当前 main 的全仓覆盖率。

## 与原多模态 portfolio 目标的关系

现有图像 API 已有类型化 generation/edit 请求与鉴权会话转发。它返回图片数据，但 `ImageResponse` 没有保存 fixture 中已出现的 usage/output_format；如果 output portfolio 的费用模型要用该响应的实际 usage，接线仍然缺一层。这个结论只涉及本响应类型，不能据此宣称全项目完全没有其他计费路径。

Model/input_modalities 与 provider capability 是目录声明；它们没有定义同一 context 的联合输出 law、完整生成初值、STOP/budget 状态或递归 NDU 目标。需要将这些研究层合同明确接到实际执行层，而不能把支持图像输入等同于完成全模态最优生成。

## 逐文件审阅

- `codex-rs/app-server/src/image_url.rs`（8 行）：按第一个冒号取 scheme，并以 ASCII 不区分大小写识别 http/https；这里只提供拒绝远端 URL 的分类和固定错误文字，不负责 data URL 解码、尺寸限额或访问授权。没有根据单个谓词推断整个调用链已经安全或存在绕过。

- `codex-rs/codex-api/src/images.rs`（70 行）：完整读取图像 generation/edit 请求与响应类型。请求显式编码 model/prompt、可选 background/n/quality/size，edit 携带 ImageUrl 列表。响应保留 created/data/background/quality/size；data 每项只有 b64_json。usage/output_format 等响应扩展未进入这一类型。

- `codex-rs/codex-api/src/endpoint/images.rs`（300 行）：完整读取 ImagesClient 的两个 POST 路径、统一序列化和响应解码，以及三项原有测试源码。EndpointSession 负责传输/鉴权/重试；本文件没有实际生成或成本决策。测试 fixture 含 usage，但 expected_response 不含 usage，缺少 data 则返回解码错误。原测试仅审阅，未执行。

- `codex-rs/app-server-protocol/src/protocol/v2/model.rs`（194 行）：完整读取 v2 Model 与能力、服务级别、分页、迁移和通知协议。input_modalities 有 upstream 默认函数，能力声明不含 NDU 联合输出 law、费用分布或生成状态。字段被列入协议不等于生产模型已实现相应质量或本任务控制器。

- `codex-rs/app-server/src/models_refresh_worker.rs`（72 行）：完整读取周期刷新 worker。使用 Weak 避免任务永久持有 manager；循环在在线刷新完成后等待三分钟。shutdown/drop 取消 token，取消在循环检查/等待分支生效；in-flight list_models 的取消行为须由该调用自身合同决定，本文件没有选择中断正在 await 的刷新。

- `codex-rs/app-server/src/models.rs`（79 行）：完整读取 supported_models 和映射。OnlineIfUncached 取目录，按 show_in_picker/include_hidden 过滤；字段逐项映射 input modalities、reasoning、service tiers、retirement timestamp。目录展示与隐藏逻辑不构成执行准入或 output portfolio 可行集。

## 保留覆盖数

固定分母 3898：1292 → **1298** 个 canonical 源文件完成语义阅读；剩余 **2600**。所有保留记录 1512，含原有214个非 canonical 行。第231–297段丢失内容没有重建，没有对仅恢复字节的文件给语义信用。全仓审计仍未完成。
