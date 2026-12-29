# Division 独立资格 owner：SOURCE_ONLY

本包把已冻结 research.v2 division 源接到已实际完成的三叶owner结构。没有派发 H，没有执行新的 compiler/reference/native；原三叶不重跑，official/issued profile不变。

## 完整可审阅入口

- `QUALIFICATION_REQUEST.json` 是本地生成的完整固定请求；其内容由包内 `BIND_REQUEST.js`、`REQUEST_TEMPLATE.json`、`BOOTSTRAP.py`、`SOURCE_FREEZE.json` 和68个原文源码成员逐字重建。
- 审阅bundle不重复嵌入大request和payload；完整本地原文及其pins在 `EXACT_REQUEST_PINS.json`。纯JS binder已实际重建相同原文，无compiler/科学入口调用。
- `OWNER_DELTA.patch` 和 `OWNER_CHANGE_INDEX.json` 列出9个父owner/配置/请求/采集件的完整before→after差异；`before/`保存全部原件。Evidence、runtime_bindings、MXCSR C源及Native的load/get/set/permission/close方法逐字保持。
- 58个division源码成员（52compiler＋2leaf＋4reference）与a2ccc父包逐字相同。参考48+28库存修正及修正前原件保留于history。
- 原三叶实际RESULT完整存于 `authority/PARENT_RESULT.original.json`。stdin仅带该原件严格提取的31个runtime条目和原预检stdout，避免超过1MiB。

## 固定范围

118次候选原生调用：53 raw、65 checked；76次独立整数除法参考；另单列1次直接除法与倒数再乘的直线整数身份审计，0额外candidate/oracle调用。两个旧schema的实际拒绝、两个新ELF的source/implementation/tool身份、完整u64 ABI、整页canary、五种MXCSR模式以及ordinary拒绝不写输出均须保留实际记录。

原H600/CPU100/2GiB/work500/final550及读写/模块/日志帽不提高。新root/key在CONFIG内固定，存在即拒绝，不复用旧资格目录。Root唯一派发者；未来job、结果及成功状态没有预填。

静态报告只检查源码、pins、JSON绑定、AST、父方法和正反patch；不把这些检查当成division已通过。详细顺序、失败范围、36个原始输出和后继未闭合边界见PROTOCOL_ZH与COLLECTION_PLAN。
