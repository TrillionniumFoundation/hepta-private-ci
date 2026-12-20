# dd25 四文件全文 delta 审阅

## 结论

main 的新固定版本为 dd25ea192c1be82044066706d38d894f74865ee6，根 tree 为 7dbed7e359f00a64af682449c248624fe734c2d7。对旧 9b849 的完整树身份链逐层核对，只有四个 prompt delivery/pipeline blob 修改，没有增删路径或 mode/type 变化。四个新版全文读完：73,404 字节、1,944 行、11 个完整可见段，零截断。旧文件仅作为 diff 数据复制，不回填旧版阅读信用。

本次变化是已合入 PR 8621 的普通诊断隐去细节：两类错误的 Display/Debug 改为固定类别标签，新增两项回归定义。没有发现该 delta 新增的功能错误；未编译或运行测试，不把静态审阅称为运行通过。既有训练、模型、研究分数和资格状态均不由此改变。

## 1. 新旧身份

| 路径（均在 codex-rs/hepta-intelligence/src） | 9b849 blob | dd25 blob | 旧版正式覆盖 |
|---|---|---|---|
| prompt_delivery.rs | 1a19ce51253e5f3a7bdfe0b4573d6b1f7d4d54a8 | 6669282f4122ae9cffdf23262f28ea3126dfe52e | 是 |
| prompt_delivery_tests.rs | 1625b6282b28a6da31a69fdf97357a1e487dcfdf | 71386f3cae17d97a942a00ed44fff4e3494c6fd9 | 否 |
| prompt_pipeline.rs | f1c0ef930d9b95c16ee0c17d54df18e53b414c41 | ea15c55a6f7dc299f520fe2763f6e43e976ddc30 | 是 |
| prompt_pipeline_tests.rs | 5075cdf298069971caa5dbd8001d7cd774ceae96 | d5daa7abad09ed48d51edc29a9d20553cde27c06 | 否 |

新文件行数依次318、532、729、365。全部新旧字节与 Git 原 blob 相符。Git compare 正常返回 ahead4、behind0、四个 modified；其 too_large 为 null。本报告没有将 null 当作完整性证明，而是额外核了四层完整非递归 tree 子集合。

根→codex-rs→hepta-intelligence→src 的新 tree 依次为 7dbed7e359f00a64af682449c248624fe734c2d7、ee85b95e75ff51a1ab4ba645ade72dea0af5c6de、ba688f3ad36f444c9194409c07b810dd51ad79dd、ba4637932f13a592d5bd14e16e9b1bd3baa024b0。四层共268个子条目，261个条目逐项 mode/type/size/SHA 保持；其余是三个下级 tree 指针和四个源码 blob。每层无增删、无截断，由旧完整树可精确转移所有未变子树。

## 2. 诊断改动与兼容性

prompt_delivery.rs 287–314 保留五个 typed error variant 与 Error 实现；取消 derived Debug，Debug 在295–299单向委托 Display。Display 在301–312穷举五类，只调用 write_str 写静态名称，不调用内部错误的 formatter。因此没有 Debug/Display 相互递归，也不输出 Registry/Pipeline/Context 内部细节。

prompt_pipeline.rs 161–207 保留 Clone、Eq、PartialEq、十四个 variant 和所有字段，仅替换 Debug/Display。十四分支都写静态类别；七个 String 字段及 ExerciseRejected(action) 保留可供类型匹配，内容不由这两个 formatter 输出。73–78、302–306等 map_err 仍可能将上游细节存入 typed String。这是两个错误类型的格式化收敛，不能表述为清除了内存中的细节、改变了所有日志或让所有含 payload 的 struct Debug 都安全。

外部若依赖原 Debug 文本中的字段，文本兼容性确实变化；稳定 typed variant 和 Eq 的语义仍在。该四文件范围内既有断言按 typed error 比较，未见为让测试通过而丢弃字段的改动。未审所有外部文本消费者，不能宣称全仓日志消费者都已核实。

新 prompt_delivery_tests.rs 524–532 用 Pipeline(Registry(detail)) 检查 Display、Debug、alternate Debug 均仅 Pipeline。新 prompt_pipeline_tests.rs 328–365 对七个 String variant 各检查这三种格式，共21个断言；加上外层3个为24个新增格式断言。测试不是运行回执。其余不带 String 或带动作的静态分支由完整穷举实现覆盖；不额外宣称每个分支都有新动态测试。

## 3. 原产品链保持的范围

prompt_delivery.rs 147–248 仍从同一 durable owner 验证 canonical exercise，精确读取选中 realization，强制保留选中组并序列化实际存储 bytes；251–285 的 role/identity/length framing 未改变。70–144 继续验证 attachment、payload、绑定与 deny-all。这里只管理输入 prompt/context 的组合，不是用户研究中的多模态 output portfolio 训练器。

prompt_pipeline.rs 283–424 保留 tokenizer/profile 一致、实际字节 token_cost、拒绝额外 base_candidates、完整选中项与 admission；426–545 交付前再次 exercise/current materialize、验证字节不漂移并计完整 framing token；547–555 仍直接返回 ProviderEvidenceRequired，不能用调用方 true/Delivered 替代 provider 证据；558–725 的 materialization/serialization 顺序及作用域门均未改变。

完整测试文件还覆盖实际 durable registry payload、撤销、model tuple drift、framing budget、tokenizer drift、时间回退、materialization mismatch、遗漏选中 bytes。fixture 使用 ByteTokenizer、固定语义/model identities 和正常授权测试接口；未执行真实 provider、encoder、数值训练或 NDU 求解。该 delta 不关闭 Batch22 F22-01，也不改变任何 UNKNOWN、lease、admission 边界。

## 4. 覆盖与后续

ROOT 已以 7442c8 exit0、993项检查接受固定9b849的1093路径，回执 Git 6c0c427403ac4417a4441f5f4d389a1697f78207 已正常全文取回。迁到 dd25 时只能无新增阅读信用地继承1091个同 blob 路径；两个变更实现旧信用暂不能用于新版。完成本次四个新 blob 全文审阅后，候选新版覆盖为1091+4=1095，其中两个是刷新既有路径、两个是首次覆盖测试路径。

原9b849的1093不修改、不回填；新dd25的1095等 ROOT 独立接受。原固定 NEXT_SCOPE 50项498116字节不含本次四路径，全部 blob 在新树也保持。后续仍按 ROOT 指派的固定菜单执行，不擅自切换源版本或追加信用。

本包只有静态源码、元数据和不可变 Git；没有 H、项目、测试、模型、科学、AST/import、tree/commit/ref 操作。SOURCE_DIFFS.patch 是纯字节 diff 数据，不是待应用补丁。完整逐段记录与逐路径转移在对应 JSON 中。
