# 协议根类型：93 件完整阅读

固定审计版本为 85f378d4738b655294ff3b31647a2817ba87232c。本轮完整阅读 app-server-protocol/schema/typescript 的根类型及 serde_json/JsonValue，共 93 件、89,708 B；逐件原文与观察到的 main 96fa08b6bd2cb48c859cb8828147f84a59b0f1bc 比对，93 件全部相同。v2 内部文件不因被 import 而获得阅读计数。

ClientRequest 有 99 个互异方法，ServerRequest 有 10 个，ServerNotification 有 78 个；带 emittedAtMs 的 envelope 与普通通知的全部 method/params 配对一致。这些是已保存源码接合检查，没有运行 Rust 或 TypeScript 运行时测试。

## 与全模态 NDU 接入直接相关的发现

输入模态声明为 text/image/audio，实时输出声明为 text/audio。ContentItem 没有视频时序或联合输出组合状态分支。这些具体类型不能证明整个系统绝无视频支持，但全模态动态控制接入必须明确验证视频、同步、联合状态及费用/预算事件的传递方式。

ResponseItem、工具输出与图像生成记录表达传输内容和状态；它们没有定义 encoder 的充分性、联合概率、NDU 目标或动态 portfolio value。不能以 wire type 已生成作为模型功能已实现的证据。

AbsolutePathBuf、PathUri、ThreadId、GitSha 等在 TS 中退化为 string；Rust 文档中的约束不会自动成为客户端运行时验证。RequestId 的 number 和 LocalShellExecAction 的 bigint 还需要正确的数值/JSON 边界处理。这是接口边界要求，没有仅凭类型断言运行时已存在漏洞。

FunctionCallOutputContentItem 的注释称其为 ContentItem 子集，但 encrypted_content 只出现在前者；这是可定位的注释关系不一致，未更改生成文件。RealtimeVoicesList 仅列 v1/v2，conversation version 另有 v3；需读具体使用点才能判断版本兼容，当前不伪报为已确认 bug。

## 覆盖更新

固定 canonical 审计由 1,416 增至 **1,509 / 3,898**，剩余 **2,389**。FULL_JOIN.json 与 REMAINING.json 保留完整接续表；逐件 semantic status、结论及原文身份在 SEMANTIC_AUDIT.json 与 SOURCE_ORIGINALS.packet.json。新增类型阅读不覆盖运行时行为、未读 v2 文件、全部最新 main，亦不改变现存语音泛化、动态联合模型及硬件成本 blocker。
