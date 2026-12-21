# F35 最小普通功能修复设计（未应用、未执行）

## 共同边界

固定 preimage 是 main 9b849，具体文件 blob 已列 FINDINGS。没有改生产源码、schema、依赖、owner/访问控制、认证优先级、lease/fence、UNKNOWN 或 TTL 阈值。设计仅解决目录缓存语义；不增加 provider effect 重试。测试只描述正常配置/快照状态，未执行或构造攻击输入。

适用 AGENTS 根合同保持：Rust gate 用 `just test`，格式用 `just fmt`；若真正改变 Cargo dependencies，需在 root 用 `just bazel-lock-update` 并包含 MODULE.bazel.lock。ROOT 应先核当前分支 preimages 与 scoped AGENTS。不要从这里直接抄独立 cargo test 命令，也不预填 gate pass。

## F35-01：默认缓存身份

原边界为 provider.rs 497–519 → OpenAiModelsManager::new → FileModelsCache(path, TTL) → load(version)。最小生产修改必须让这个实际构造路径携带稳定 lookup identity，而非只修改注释或测试 backend。

建议 identity 至少覆盖有效 provider/endpoint 路由、与目录可见性相关的 tenant/account 作用域和 client version。不得把 access token、secret、动态签名、原始请求 header 或随机 nonce 作为目录键/日志。身份应从既有可信 provider/当前账户抽象取得；无法取得可靠分区身份时，使用原未缓存/普通 miss 路径，不猜身份或借另一 provider 的 cache。endpoint 的 query/path/base 行为要沿已有 API 合同，不以随意字符串正规化混同不同服务。

兼容性有两种可审实现：在默认 entry 里加入可选身份字段并对旧缺字段视为 miss；或将默认文件放入明确身份分区。选择哪种需结合当前调用者和 app-server 的原 cache fixture。旧缓存只是可再生元数据，不应迁移成猜测身份的“已验证”新 entry。注入 ModelsCache 的既有责任已经规定 provider/tenant 分区，不应为修默认文件而强迫外部实现泄露凭据。

load/store/refresh 必须共用同一身份；account 切换不能仅在显示时过滤后继续续租旧身份目录。保留远端刷新资格、显式 config catalog、无 cache 入口、原错误非致命处理与默认模型 fallback 条件。

正常回归菜单：
1. 同一身份、相同 client version 的合法 cache 命中保持，避免网络。
2. 同一 codex_home 下两个合法 provider/endpoint 身份，各自返回不同合法 ModelInfo；切换不能返回另一身份快照。
3. 当前目录可见性相关的 tenant/account 正常变更后，旧 cache 不再命中；不检查真实凭据。
4. 旧缺身份文件为普通 miss；原刷新不允许时保留 bundled/已有策略，不擅自开放网络。
5. 显式 static catalog 和 no-cache 的原行为保持，注入 backend 合同明确而不重复隐式分区。

这些是消费者级普通功能回归，不是压力测试、漏洞复现或授权测试。

## F35-02：条件续期而非任意磁盘续租

原 `refresh_ttl(_client_version)` 先读文件，超过半 TTL 即刷新 fetched_at。第一步最小修复是：在 freshness 节流或修改前，检查 entry.client_version == expected client_version。缺字段或 mismatch 应不改写任何 entry；按原非致命 cache miss/error 合同处理。

这个 version 检查**不能完整关闭同版本的 snapshot 变化问题**。manager 当前只拿自己的内存 ETag 与通知比较，随后磁盘可能已经换成另一 ETag。完整合同需要传递期望 lookup identity/version/ETag，或者使用等价的 backend conditional revalidation 句柄。读取后“检查再无条件覆盖”仍可能覆盖之后到达的新 snapshot；文件 backend 应按其并发/原子替换机制保证只续期所核 snapshot。不要用 manager.store(旧内存快照) 覆盖当前文件来伪造条件操作。

公开 ModelsCache trait 是兼容性边界。可以新增明确 conditional revalidation 方法并保留受控默认行为，也可以在受影响调用者统一升级签名；必须列出 source/API 兼容代价，不能偷偷给默认方法返回成功但未做任何重验证。仅实施 version 子修复时，报告应保留 ETag 子问题未关闭。

保留原同 identity/version/ETag 已过期快照的合法续期，保留半 TTL 写入节流、300 秒默认 TTL 与 payload/ETag/version 不变。不存在文件、解析错误或身份变化沿原非致命处理；不得为保证命中而回退到未知 snapshot。

正常回归菜单：
1. 当前 version、原 ETag、同一 payload 的 expired entry 可合法恢复 freshness，除 fetched_at 外所有字段不变。
2. version A manager 遇到合法 version B entry：不续期、不覆盖，原 B 字节保持。
3. 同 version 但 ETag 由 A 换到 B：旧 A 的重验证不能续租 B。
4. 不同 provider/tenant 的 entry 遵守 F35-01 同一身份条件。
5. 多个正常 writer 的 snapshot 替换与条件续期交错：任意新 entry 不被旧快照覆盖；不需要网络或随机时序，可用可控 backend gate。
6. fresh 半 TTL 节流仍生效；正常 cache miss/write error 的原非致命语义保持。

## 回归与真实产品范围

现有 manager_tests 覆盖 file/injected cache、version mismatch load、合法 expired renewal、payload 保留。应在这些 API 的正常 test module 增补相应 case，并在 provider 工厂或原 app-server/core cache integration 处至少验证一次 identity 传递。只测新 helper 不足以证明产品构造分支已接线。

本包不生成 patch、没有运行新旧测试，也没有声称 source-level 修复已经部署。修复完成后还需要 ROOT 的 preimage 核验、实际 `just` gate 与原发布流程。它们仍不代替用户原全模态 NDU 模型的数值训练/推理实验。
