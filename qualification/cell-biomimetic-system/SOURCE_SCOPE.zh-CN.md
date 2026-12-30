# 固定源码快照的清单与覆盖范围

## 固定对象与方法

本清单固定于 `TrillionniumFoundation/hepta-private-ci` 的 main 提交 `7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6`，Git tree 为 `50a7a22eb67a14c225937f6c08951e601bd25ac2`；当前研究分支新增文件不计入基线。
审查方式是完整枚举该 tree 的受跟踪路径，读取 5 份登记 JSON 和全部 40 份 `IMPLEMENTATION_MAP.json`，并将声明的根目录、技术文档、操作源码及 Cargo manifest 路径与同一 tree 交叉核对。
读取使用本地 Git 对象并禁止 lazy fetch；没有新增 fetch、读取大型代码 blob、遍历全部分支差异或运行生产程序。
`SOURCE_INVENTORY.json` 保留基线身份、枚举摘要哈希、5 份登记表身份、40 个模块的声明位置和实现映射路径、源根与两套生产标志。

## 实际计数

| 核对对象 | 固定快照结果 |
| --- | ---: |
| 受跟踪路径 | 12,550；均为 blob，含 12,459 个普通模式、90 个可执行模式和 1 个 symlink 模式 |
| `MODULES.json` 模块声明 | 40 个不同模块 |
| `SOURCE_BINDINGS.json` | 40 条绑定 |
| `MODULE_DOCS.json` | 40 条文档登记；40 个对应路径存在 |
| `CARGO_BINDINGS.json` | 51 条绑定，覆盖 37 个模块；51 个 Cargo.toml 路径存在 |
| `PROTOCOL_REGISTRY_V1.json` | 8 条 foundation protocol 登记，覆盖 7 个模块 |
| `IMPLEMENTATION_MAP.json` | 40 份，与 40 个模块一一对应 |
| 模块声明的源根绑定 | 46 条、46 个不同源根；均在 tree 中有受跟踪路径 |
| 映射中的操作条目 | 376 条、373 个不同操作名；376 个 sourcePath 引用均存在，涉及 205 个不同源码路径 |

这是路径存在性和登记字段核对；没有从路径数量推导代码质量、测试通过率或产品可用性。

## 生产标志不一致必须保留

`MODULES.json`、`SOURCE_BINDINGS.json`、`MODULE_DOCS.json` 的模块级 `production_implementation` 均为 **38 个 false、2 个 true**；40 个模块的 `sourceStatus` 均为 `existing_bound`。
40 份实现映射的顶层 `productionImplementation` 和 `claimBoundary.productionImplementation` 则均为 **false**，`sourceRootPresent` 均为 true。

| 模块 | 三份模块登记表 | 实现映射顶层与 claimBoundary |
| --- | --- | --- |
| `objective.compiler` | true | false |
| `cognitive.store` | true | false |

这是静态声明口径的实际差异，未擅自替任何 owner 将其改写为同一状态。映射的 `sourceBase` 与 caller/writer 状态也保存在 JSON，避免抹掉历史及范围限定。
**false 不等于没有代码，true 也不等于已部署运行。** 376 条操作映射关联的源码路径确实存在，但本清单不为这些实现的正确性、当前产品接线、持久恢复、外部验收或 RSI 提供执行证明。

## 远端分支记录的独立范围

另行核对仓库外的已有 `../remote_heads.tsv`：共有 **5,807** 条非空 `refs/heads/` 记录、5,807 个不同分支名；文件 SHA-256 为 `f4c11f5889f7d153f79ee4b043c93f0c8f2fa7ed0896d7aed98bbabdc96c6ec8`。
这只是已有远端引用清单的本地复核；TSV 没有采集时间字段，本文日期不冒充其联网检索时间，也不保证此刻远端数量未变。
5,807 个分支没有全部 fetch、没有全部逐行审计；它们不属于上述固定 main tree 的内容审查范围。
本清单完成的是**全树路径枚举及全部 40 个模块登记/实现映射核对**；专题源码阅读、研究分支证据和实际实验应分别标注其提交、路径与执行范围。
