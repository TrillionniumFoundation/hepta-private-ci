# Desktop：counted DAG 的六次真实 HIA 调用

本次已完成独立 Root 验收。原始 normal Rust 门为343通过、1个独立native fixture略过；随后在同一已编译Rust ELF上实际运行该fixture，调用原HIA共享库6次。两项资格分开记录。

## 已实测

| 项目 | 实际结果 |
|---|---|
| 原件 | 72成员；24个native输出共751133字节 |
| materialize | desktop/1a2bc35a80e-49c7-6ff6，H0，完整持久双EOF |
| native | desktop/1a2bc38e601-49c7-7081，H0，完整持久双EOF |
| 调用 | SO加载1次，native调用6次、返回6次 |
| 接合 | 104字节帧、32字节输入保持、两端canary、status、全部9个返回词 |
| 数值 | 7节点与6行结果一致；14个原Rust检查通过 |
| 账户 | 同一账户40434986 / 200000000结构单位；桥接额外24576=6×4096 |
| 独立审阅 | 72整件pins、168运输与绑定检查、482具名native检查 |

完整debug收据仅在六笔预定桥接结构费用及累计值处有差异。所有原law和数值收据保留。原343门的二进制全字节与metadata、原SO、6执行源码、91个已观测runtime文件、43个selector及前后loaded文件身份均已接合。没有重编译该ELF或重发射SO。

这是IPC连接的独立Python host调用原HIA机器码，Rust crate的forbid(unsafe_code)继续保持。范围限于已冻结的合成counted-DAG fixture；结构工作单位不是实测物理费用或服务时钟。这次结果尚不包含自然模型训练、四模态decoder或owner采用。

## 完整原件与复核

ACTUAL_MANIFEST.json列出十个完整字节分片；按index重组后得到原始3226039字节JSON，SHA256为2b5f37a96af1dcc4ff09e97a2bb2b82cd319011b9b936a169c67729ee992911d。每个分片独立低于512000字节。包内含两次原H请求、开始、状态、全部日志/文件读取原件、全部24个输出、执行源码、原始首轮审阅错误及修正。

ROOT_REVIEW_ORIGINAL.json保留Root具名验收原文和不可变blob pin。ROOT_REVIEW_BODY.js对已保留原件做复核，不发起H、Rust或native调用；其中复用的审阅body是原包review/NATIVE_REVIEW_BODY.js，Root已逐行读取。大整数request_fingerprint只从原MCP文本无损解析。

Root重组时最初按运输顺序而peer按文件名排序，导致检查名的排列比较失败；全部482个实际断言当时已经通过。最终比较完整具名断言多集合、所有其余字段和实际原始字节。该审阅器更正不修改候选、不重跑目标。

此前ROG两次part14的historical unknown及官方fence结果完整保留。desktop独立目录的成功不改变那些历史状态，也未创建第三个ROG复制key。

本次native完成后正常流程继续FIX→FMT→CAPTURE。首次FIX在启动clippy前因原父scripts/just-shell.py缺失失败；其原错误与原父恢复过程另行保存，本报告不把它写成已通过。
