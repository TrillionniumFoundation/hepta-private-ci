# EPIC16 V9 来源图、assembler 与成功预算独立静审

结论：**PASS_STATIC_FOR_ROOT_NORMAL_DISPATCH_WITH_EXPLICIT_SCOPE**。最终冻结源、完整输入绑定及五条 history-entry 修订预算无剩余静态阻断。ROOT 可按既定正常准入安排唯一 ASM 派发；本审阅没有执行候选。

## 1. 精确身份及审阅范围

- graph：`324e5c84e8c625bcb626479840427fe7e8b55c26`，890 行／65,535 B，SHA256 `d362c72374bab72de3fef2f87a89952bad1c47abb87d6f2134a1b1c1e37e1451`。
- driver：`1d4a75e9943ff675829797b291988b0da5a56e11`，344 行／19,231 B，SHA256 `4c868e84627d1173cc3648d63e244445517379761a818ef72b6ea24af17c5212`。
- 最终合同 `723ddeaaaa008b42d0c6fa86dcfa3060974fc2e3`；预算 `039a944c8e0c6b1a706b7b7074379d6deb6f3cd9`；作者 DELIVERY `83ee25db7e5145fd62ebe6053e483f769812e2da`。
- BINDING `05a7977e5544bf9a2868deab6cf7dbf04cc60bdb`；PROCESS `56408edf9517d3c062ad3a224a05a4049155a30e`。

此前已全文读 V8 graph/driver；本次完整读 V9 差分、新路径、driver、合同和预算，并复读 graph configure/history/collect/cost 与实际调用的 metadata 方法。六处 graph、十二处 driver 替换独立正逆重放均逐字一致，Git/SHA/字节数独算相同。仅文字/JSON/哈希计算；0 候选 AST/import/Python/模型/科学运行，0 H/ref。P 全文审阅由 repo agent 负责，此处不冒领。

## 2. 表示与原件

graph.encode 默认历史编码不变，仅三处新生成 save 使用 compact：receipt reference、fragmented_sources、failed_attempts。driver 新对象/引用/回执使用 compact；历史 source/receipt/H status/binding 原字没有重串，selected/subrange/binding exact-byte 门不变。

encode_receipt 修改 R 的浅副本；只有 sidecar 已成功进入 META_FILES，才以严格 schema/path/bytes/SHA/Git 引用替代 final 中的重复字段。完整 sidecar 仍保存；保存失败不会产生指向未完成文件的成功引用。所有 selected provenance、replacement、失败父链及 unknown 事实保留。

覆盖保持 16 视频、173 canonical、708 selected parts、18 contexts、22 replacements、21 正常 producer job。额外旧失败 R15 receipt 是第 22 条已知成本记录；unknown 成本仍 null，已知账只覆盖所列 producer/failed-parent，不是全部历史总成本。

## 3. 完整成功预算

以全部 21 固定 receipt 加旧失败 R15 `0de2126077814c2a552f72fd703565c2e50e7aae` 作独立 JSON 形状投影，不执行候选。68 个 pre-final 文件的编码长度逐项匹配最终预算。宽整数/浮点原词保留；占位 hash/stat 仅计宽度，不声称实际输出身份。

| 项 | B |
|---|---:|
| 68 个已知文件 | 859,553 |
| 完整 final envelope 已知形状 | 115,585 |
| 已知总数 | 975,138 |
| 两个 resource 对象预留 | 16,384 |
| 64 次 final-stat 增长预留 | 3,804 |
| 数值/record 长度增长预留 | 4,096 |
| shape 交叉核对预留 | 16,384 |
| 完整成功上界 | **1,015,806** |
| 距 1 MiB 余量 | **32,770** |
| final receipt 保守上界 | **156,253** |

本审发现旧预算少计一条 e302 history：四个唯一源码实际追加五条，e302 分别登记 parent_originals、expected_plan+parent_originals，额外 383 B 已纳最终预算/合同。源与请求不变，旧版本保留。

两个 resource 各 encoded≤8192，final disk fingerprint 每次 encoded≤160，均为实际 success guards。64 次当前向量含换行共 6,500 B，增长最多 3,740 B，预算预留 3,804 B 更宽。固定键/路径/父文本由原输入身份约束，剩余 prefix-record 长度位数与未来短数值宽度由 4,096 B 预留覆盖；另留 16,384 B 交叉余量。最长已知 object 为 98,553 B，连相同增长仍低于 262,144 B。三个 prefix-only ETag 与全 16 项 cross tags 的较长投影是明确上估。

## 4. 失败保存与资源口径

单文件/最终回执 262,144 B、总计 1,048,576 B 的原运行门仍在。META_BYTES 是写前预约长度，不是部分 I/O 后的独立盘实测。成功形状上界不保证每种失败都能完整出版。

资源门可在创建 OUT 前拒绝；中途可保留 .preparing、媒体 partial 与已保存对象前缀。object-finally 的 save 失败仍可能遮住更早错误；最终 encode/FINAL_RECEIPT_BOUND 在保存 try 之外，仍可能没有最终 JSON。receipt 保存失败会把 stdout 改为失败。合同明确允许这些边界；不能把缺回执、非零或只有部分数据判为成功，不能自动重放旧 attempt。ROOT 必须保留正常 H 终态及完整 stdout/stderr。

## 5. 七个固定源码及普通请求

逐项核 prefix helper、graph、固定 MIB-v2、phase14、18、20/2、e302 七个源码的顶层及实际 metadata 调用链：顶层为 stdlib import、时间读取、数据和函数定义，main 受 __name__ 门保护。configure/history_namespace 用非-main 名称执行确切固定原字后，覆盖共享 START/DEADLINE/C/R，再调用只读校验方法；没有调用 transport main、HTTP、线程池或写文件方法。历史 sys.executable 对象仅作旧声明比对，不启动解释器，不证明当前环境。此结论依赖这些固定源码，不是任意 Python exec 的沙箱结论。

BINDING 仅 v8→v9 schema 变化，21 个原 H 字符串及全部 receipt 针逐字不变。PROCESS 仅 args/stdin/独立 key 变化；host/executable/cwd/env、900/840、1 GiB、CPU100、nice5 不变。两个 CREATE 都只有支持的四字段并 expected_version=absent，base64 解码逐字等所审源。graph 65,535 B 未放宽 65,536 B 门，余 1 B。

## 6. 可执行结论的边界

这里闭合 ASM 静态来源与完整成功输出形状的可满足性。真实磁盘/正常 supervisor 身份、共享 840 秒完成、全视频 publisher 核验及完整收件仍须由 ROOT 唯一正常运行得到。P 的 8 MiB 输入与 ASM 的 1 MiB 输出是两个门；P/E 环境、64 forward 和科学结果均未由本审取得。旧 V8 预算反证、失败和 unknown 记录没有覆盖或修改。
