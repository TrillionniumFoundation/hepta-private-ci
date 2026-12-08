# 二十条原曝光的公开数据准入

owner 已只读核对原 61 文件和实际 SQLite 表，将旧二十条曝光导出为二十份完整 `hepta.policy-eligible-tool-exposure.v1` 文档。结果为 `ADMITTED_EXTERNAL_UNANCHORED`；这不是原生 Observer 信用或新的环境实验。

训练允许端口只有 `admission-v1/public/source-01.json` 至 `source-20.json` 的完整原字节。`public/MANIFEST.json` 给出这些公开正文的长度与 SHA，其原文件 SHA256 为 `83a8fda06a65293c328f277ea64eaf12c44929224ce31245d1f4bffe23e8bf5c`。每个正文严格限制八个顶层字段；schema 的所有嵌套层也拒绝额外字段。

owner 私有端为 `admission-v1/owner/AUDIT.json`。它持有原件 SHA、原环境承诺和 nonce 到实际原件的对应，不能传入训练 child、模型上下文或策略。数据源正文不包含这条路径或任何原世界、私有回执、原 PLAN/环境承诺摘要。公开 ID 是实际独立分配的 23 个 256-bit nonce，未从私有内容求 hash 派生。

本阶段实际 CPU 为 **0.015751941 秒**、墙钟 **0.036953933 秒**，不含模块导入与最后结果序列化。新增工具 API 调用、工作者、模型 forward 和科学样本均为零。源发布与实际命令回执保存在 `ADMISSION-CODE-PUBLICATION.json`。

六项入口验证已通过，包括各层私有字段注入在进入模型前拒绝、改变私有摘要/映射/未来计划不改变允许正文、typed 值及原字节检查、缺失响应仍为 UNKNOWN，以及实际跨 revision 拒绝不能改成 observed 值。它们只读取既有原件，没有调用环境。

后续 belief reducer 只能读取这二十份完整允许正文。预期仅四条新 probe 提供函数输入输出；其余十六条仍作为曝光保留。原夹具的生成映射本来已公开，因此“四条事实、二十四种兼容赋值”只能称给定这个限定输入和假说类的推导，不能称对全部公开知识的后验，更不能当作隐藏约定发现成绩。

真实原生接收仍需独立 owner/Observer 验证与访问权。旧 finite importer 当前不接受这个新 profile；不把本文档包进伪 native envelope，也不将其变成旧有限测试标签、Dataset V3、IPS 或采用许可。
