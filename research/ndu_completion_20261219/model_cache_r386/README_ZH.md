# 模型目录缓存：跨 owner 条件续期与同源内存 snapshot

状态：**SOURCE_ONLY / RUST_UNRUN**。本包不执行 Rust、H、模型、provider、科学菜单或普通 Git ref 写入。固定研究基点为 `7db5844140eb7433add4b0f50677f6d1f0b4d8a8`。此前设计包 `39cfa653a1e5f348732c12899302ee5abe347f6e` 保留；本件给出可按顺序应用的两项实际源码增量。

## 结果与提交范围

1. `01_CACHE_TRANSACTION.patch`：2 文件，295 additions +24 deletions =319 changed lines。增加保守的条件续期接口，内建文件缓存通过稳定 sidecar 的真实 OS 锁完成完整事务；增加5个回归函数。
2. `02_MANAGER_SNAPSHOT.patch`：3 文件，174 additions +48 deletions =222 changed lines。manager 将原始缓存条目与派生目录在一把 RwLock 下发布，并把同源 expected entry 传给条件续期；给既有注入 cache fixture 实现条件接口，另增2个真实 manager 路径回归。

合计5个 Rust 路径、541 changed lines，必须按两个小于500行的逻辑提交处理。第二项依赖第一项的新 trait 方法。没有 Cargo.toml、Cargo.lock、features、TTL、版本串、权限、认证、模型筛选、费用或正常 runner 改动。没有删除原测试或改变原断言。所有测试定义仍未运行。

## 已核的真实消费链

当前研究基点完整 cache.rs / manager.rs / manager_tests.rs 已全文读取，core 的 injected_models_cache.rs 全文读取。provider.rs 仅支持区间审阅，不冒称整文件新信用。

ConfiguredModelProvider::models_manager 在无配置静态 catalog 时构造 OpenAiModelsEndpoint，再以 codex_home 构造 OpenAiModelsManager；默认路径是 models_cache.json。显式配置 catalog 的分支使用 StaticModelsManager。models_manager_with_cache 把 caller 的 Arc<dyn ModelsCache> 交入同一 manager；无缓存入口保留。此前 Bedrock 的静态目录反证仍有效，不能把文件缓存缺口概括为所有 provider 都使用此文件。

OpenAiModelsEndpoint::list_models 的原 auth / provider / request URL 构造、原五秒 transport+list timeout 未变。其结果只有 models 和 ETag，没有与请求绑定的 provider/tenant cache namespace。此次不伪造这个缺失身份。

原 manager 同 ETag 路径只传 client_version 给 refresh_ttl；原文件实现忽略该参数，在两个分离的异步读写间允许别的 owner 替换文件。相同 client_version、甚至相同 ETag 也不足以标识完整 models。原在线路径先 models 后 ETag，缓存加载路径先 ETag 后 models；取消或交错可以留下二者不同代次。

## 阶段1：真实文件事务与条件比较

新增 refresh_ttl_if_matches(expected) 返回 Result<bool, ModelsCacheError>。比较 models、ETag、client_version；fetched_at 是可延长的新鲜度，不是 catalog 身份。缺失/不同/未实现条件接口返回 false。默认实现明确返回 false，绝不回退到旧无条件续期，已有第三方 trait 实现仍可编译但要显式实现原子条件更新才能恢复这种 TTL 延长。

FileModelsCache 的 store、legacy refresh 和 conditional refresh，以及存在文件的 load，均调用同一个 with_locked_file。它在一个 spawn_blocking closure 内：

- 建立原配置父目录；打开固定 `<cache_path>.lock`，read+write+create、truncate(false)；
- 对这一独立 handle 调用 Rust1.96 的 File::try_lock；
- 取得锁后重读、比较、决定时间、序列化并写完；File 局部 owner 在 operation 返回后才析构；
- 不删除 sidecar，不克隆其 handle，不把解锁 guard 放在会被取消的 async caller 中。

try_lock 争用立即变为原 ModelsCacheError 路径，避免新增长时间等待锁的 blocking-pool 任务。cache 是 best-effort：加载错误按既有 manager 策略回退；续期/存储错误按既有路径记录，不当作成功。没有设置新的等待超时、重试次数或资源阈值。实际文件 I/O 和操作系统调度仍无 hard-real-time 保证。

load 对不存在的 catalog 先返回正常 miss，不为此创建父目录。这个存在性预查只决定保守 miss，不读取/批准任何旧 catalog；存在后的实际读取在文件锁内。已有 catalog 的读取现在要求能打开 sidecar；只读目录、锁不支持、锁争用均是可见 cache 错误，manager 保留原非致命处理。legacy refresh 保留接口；对不同 client_version 不写文件，但它自身仍没有 expected ETag 参数，生产 manager 在阶段2迁移。

同一逻辑路径的合作实例/进程可以依赖 OS 锁互斥。这个范围不包含未升级的无锁写者、sidecar 被外部删除/替换、不同路径别名/硬链接/恶意同 UID 操作，也没有新增 provider/tenant 分区。原 fs::write 不是崩溃原子替换；没有宣称 fsync、目录持久化、掉电可恢复或完整 JSON 总能被读取。读/写失败仍是原 cache error/miss 语义。

## 阶段2：原始 entry 与派生 models 同源发布

RemoteModelsSnapshot 同时持有 derived models 和 Option<ModelsCacheEntry>。构造时 bundled models 对应 None；在线/缓存入口准备原 entry，保留原 ChatGPT remote-only 与 bundled-by-slug merge，最后一次写 guard 整体替换 snapshot。

refresh_if_new_etag 先在一个读 guard 下克隆原 entry，再释放 guard，然后调用 cache.refresh_ttl_if_matches。expected 是真实缓存/端点的原始 models，不是合并后的目录。两个 Tokio guard 均不跨后续 await。缓存 store 留在发布后执行，与原时点相同；取消后可能内存新而磁盘旧，但内存内部不会拼接不同目录和 ETag。条件续期遇磁盘已经更换时不写。

本修复不定义“较新网络响应”的全局顺序；两个无版本排序的在线请求仍按完成顺序发布/存储。也不承诺内存与跨进程磁盘在所有瞬间一致。provider/tenant 错误命中与请求期账号切换需要后续显式同源 namespace，不能由此次 ETag/CAS 充当解决。

## 七个新增回归函数的辨别力（定义，非通过结果）

1. 两独立 FileModelsCache、相同 ETag/版本但不同 models：旧 expected 续期返回 false，原文件字节不变；匹配新 entry 返回 true，只有时间允许变化。
2. 相同 models 分别替换 ETag / client_version：两个真实文件场景均拒绝写入，保持原字。
3. 仅 fetched_at 被另一续期更新：仍是同 catalog；已有半 TTL 内新鲜条目不被再写。
4. legacy refresh 的错误客户端版本保持文件字节。
5. 在真实 with_locked_file 中取得 OS 锁后用 channel 握手暂停；丢弃实际 awaiting future，再调用另一 cache owner 的 store，必须因锁争用失败且原字仍在。放行后用另一真实 File::lock 观察完成并核全字，未依赖 yield_now。测试 release receiver 的五秒超时只防 fixture 挂死，不改变生产合同。
6. manager 从文件加载 A，另一文件 owner 写入同 ETag/版本的 B；真实 refresh_if_new_etag 不能续期 B，不能把 A 写回，也不发新 endpoint 请求。
7. 持有真实 catalog read guard，手动 poll 实际 Offline load 的 publication，再取消。端点和注入 cache 的 futures 都同步 ready，单次 poll 用锁定 Tokio 的 unconstrained 排除 cooperative-budget 提前 yield；因此停点是已持 read guard 阻挡的 write。释放 guard 后，旧 ETag 的真实 refresh_if_new_etag 不得触发 endpoint fetch。原二锁实现先写新 ETag，因而该断言具有辨别力。没有 guard 跨 await，也不需要轮询或 sleep。

新文件 cache_tests.rs / manager_cache_tests.rs 按规则独立模块；Bazel 的 src/**/*.rs glob 自动包含它们，compile_data 没有新增需求。manager_tests.rs 只增条件 fixture 方法和子模块声明，所有原用例和断言原字保留，尤其 injected_cache_ttl_refresh_preserves_cached_payload 继续要求续期保存原始 catalog。

## 版本与正常门

固定 toolchain 为 Rust1.96.0；Cargo.lock 的 Tokio 为1.53.3。已全文读取官方同版本 task/blocking.rs、Tokio Cargo.toml、unconstrained.rs；Rust1.96 官方 fs.rs 的 File 锁合同和 wake.rs 的 Waker::noop 精确区间保留。File::try_lock 自1.89稳定；noop 自1.85稳定。models-manager 的正常依赖 codex-http-client 开启 Tokio rt/macros，codex-login 也开启 macros/rt-multi-thread；没有借其他测试包的 dev-feature 拼凑可见性。

最小必需正常门：`just test --locked -p codex-models-manager` → 成功后 `just fix --locked -p codex-models-manager` → `just fmt`。若 Root 要覆盖原真实注入 consumer，另在 fix/fmt 前执行完整 `just test --locked -p codex-core`；不以一个函数过滤冒充完整 consumer gate。未改 common/core/protocol，仓库规则不强制此次全 workspace。正常 local profile 原重试1次、30秒×2 slow timeout 不改。不使用 cargo test；fix/fmt 后不复测。实际资源、完整 checkout、binary 前件与测试结果由 Root 另行准入，当前均 UNRUN。

## main 与研究分支严格分开

本次只读固定 main=`80306dd205a53b0c2900053697ea7f7823807dd9`；cache.rs 8650B/a03dfacc...、manager.rs 24274B/3055482c...，完整字节和上次 main89 读取一致。与研究前像的唯一区别是 hia-native freshness 与 metadata lookup 分支，完整差分单列。旧 refresh_ttl 的分离读写和两把状态锁仍原样存在，因此源码缺口在该 main 的相关块仍适用；本包的完整 after 文件只适用于研究7db，不得整文件覆盖 main 的 HIA 分支。当前 main 的 HIA 模块、features 或正常执行没有在此包新增资格。

## 证据和边界

原设计、8件预览 c826c505...、最终 preview→final 测试小差分均保留。一次 fetch_blob 使用错误参数名导致工具拒绝，改为正式 blob_sha 后全文回读；一次 main manager GET 返回 HTTP503，保留原回执，随后同固定 ref 正常读取成功；一次本地 apply_patch 缺完整函数签名而在写入前拒绝，纠正后逐字核对。这些都是运输/装配记录，不是 Rust 测试失败或通过。

STATIC_SOURCE_CHECKS 只检查原字、差分、路径、方法和门合同，不能替代编译或回归运行。本包所有 source/support 都是已覆盖对象或独立当前版本支持，**canonical 新信用为0**。正式全仓覆盖仍为 fixed85 的1953/3898，remaining1945。
