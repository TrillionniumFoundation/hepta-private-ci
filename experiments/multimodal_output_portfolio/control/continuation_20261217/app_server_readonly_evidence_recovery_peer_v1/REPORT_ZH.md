# F47-01 独立静态复核：只缓存成功的只读 evidence 初始化

**结论：未发现阻断该最小修复的类型、控制流或正常回归接线问题。** 本结论是独立静态 peer；我不是本补丁作者，没有运行 Rust、SQLite、项目测试或 H，也没有修改候选或 ROOT 工作树。实际格式化、编译、原 suite 的结果仍由 ROOT 接收。

候选固定为作者 DEL `98cdd3503f6579be693cae15359aca2f6c256306`。生产后像 `b82ecd5301821d023f48fb4cefe41b4c3dd1b075`（18,381 B /436行）、新增测试 `953b37d7a9c133096dd89f47d340948c15698757`（3,861 B /96行）、完整 diff `facb529f1d98ce43402a7ea0fa3f7176df171fec` 均正常完整获取并核字节；436+96行和 diff 已完整可见阅读。原前像 `ae67d73220708f454a0ecb7d4a7a0071ce73bfe3` 正常完整取回，以全文后像和精确差异进行复核，不把这次 metadata 获取算新的全仓覆盖。

## 生产语义与类型

原 OnceCell 的 T 是 Result<Arc<HeptaEvidenceStore>, Arc<str>>，因此 get_or_init 正常产出的 Err 也会被永久保存。新 T 只保留 Arc<HeptaEvidenceStore>，闭包仍返回 Result<Arc<HeptaEvidenceStore>, Arc<str>>；get_or_try_init 给出 Result<&Arc<HeptaEvidenceStore>, Arc<str>>，map(Arc::clone) 正好恢复原 evidence() 的成功返回类型。原错误转换、日志正文、对外 INTERNAL_ERROR、disabled 产品门和 historical selector 的先验检查保持。

成功才写入 cell；失败不使它初始化完成。后续显式请求可再进入原只读 open；没有新增后台循环、自动 polling 或隐藏 retry。多个等待请求可在失败后依次重新尝试，所以持续错误时只读打开次数会增加；这与不再永久缓存 Err 的目的相符。

我独立从 [Tokio 精确 tag 的 once_cell.rs](https://github.com/tokio-rs/tokio/blob/tokio-1.53.3/tokio/src/sync/once_cell.rs) 正常 Git fetch_file 取得完整内容，并与 primary blob `70ba2b3160bdba17271441333111ca3231abc2e7` 全字相等：17,859 B，SHA256 `cbf11ab03d2d5752cc4fcd96c1bfe279b377d06b329654a8d384cc0fb38fe41a`。339–490行已读，400–437行只有 Ok 分支 set_value，Err 释放当前初始化许可。取消或 panic 不把 cell 标成已初始化；成功的 cell 继续返回其成功引用。固定 Cargo.lock `f6e76802cbc4c30923a7324a28086d9860588155`16387–16431行是1.53.3；workspace Cargo `7dce4790c11fdbfdf8ab858e47c93ab71f06c9f8`的依赖及完整 patch 区未覆盖 tokio 本体。

这只证明匹配锁定版本的 API 及类型使用；没有核本机 crate 压缩包或运行时二进制。普通网页工具首次无法访问 raw URL，该失败保留，实际依据是随后正常 primary Git blob 和精确 tag/file 两次完整字节匹配，不用失败网页当依据。

## 只读和正常 owner 边界

固定 store `04faa323b52369e257d58f131be25eb9945f31d7`38–145行已读。生产仍调用 open_existing_read_only：open_read_only_pool、quick check、existing-store 验证原样保留，不运行迁移，错误仍关闭已建 pool。只有测试中的明确 owner 使用创建型 open；生产没有新建库、写 ledger、改 schema、放宽权限或省略验证。

此修复仅处理**成功初始化之前**的错误缓存。成功以后连接/pool 的失效、文件替换或数据库删除不会自动使 cell 重新初始化。缺少 state_db 的 None 字段也没有新增动态配置能力。Tokio 对初始化许可的取消语义不能扩大为 SQLx 底层资源已被同步关闭，本回归没有测试或承诺那一层终态。

## 新回归确实走同一 processor

新测试19–96行依次完成设计中的正常生命周期：StateRuntime 初始化；同一 enabled processor 在缺库时 summary 和合法 historical 各得到原错误且不创建文件；显式 owner 正常 open；不重建 processor，完整比较空 summary、record=None historical，再比较重复 summary；最后 drop processor、close owner store 和 StateRuntime。

这是可观察请求结果的组件回归，不是直接检查 cache 标记。它没有网络请求、恶意输入或权限变更。它能区分原永久 Err 缓存与新语义：旧逻辑在 owner 建库后的同实例 summary 仍返回第一次 Err。这里是由源码得出的区分能力，未执行旧故障或新测试。

协议 `b37e12861c824d701a3631f070bba87da069d2be` 全187行确认 params 的 Clone、两响应与嵌套字段的 PartialEq/Eq；library `9dea47129776232bc866177194e7721be13bc9df`全152行确认 lineage 与 store 导出；store 的 close(self) 132–134行匹配 owner 用法。整对象 assert_eq 不消耗 expected_summary，后续重复比较类型成立。

新 sibling module 通过 cfg(test)/path 接入；原10项 inline tests 全字未变。app-server Cargo `a92fd4f858653c780ee6376cfc323ce852f7c7b4`全153行已有 tempfile、tokio、pretty_assertions 与相关产品 crate；没有新依赖。BUILD `10ff1129e59918c0b0b4e046982d72d36d4a9d00`全50行未覆盖 crate_srcs；defs `2192bc6d945bf42bf02393d4d196ab0817760226`301–400行的 src/**/*.rs 与 unit test wiring 纳入该新增文件。未重新验收整套 app-server 外部二进制环境，不能把这项静态接线当全 suite 成功。

## 独立完整性检查和范围

冻结的 VERIFY_TEXT.js 只把源码当文本，唯一正常执行得到350项检查：原固定路径/新路径、17个完整对象身份、两目标完整 patch 正向与反向、恰三处生产逻辑变更与模块声明、原10测试全文不变、103新增/3删除均核实。它不执行或解析项目 AST，不替代编译、测试或 ROOT 审查。结果 Git `ee3c38b134d040d7aae3921eeb3b841551ba6918`；checker `632edcbfe79182f044954be9e713751fda16a97d`。

没有要求修改已冻结候选。ROOT 应保持原 just fmt、scoped just fix、just test 与原 timeout/retry/权限合同，并记录实际格式化后像及真实终态。该 peer 全部为独立不可变 Git 文档，local_exact=false、coverage credit=0、H/science/tests/refs=0；没有将 F47 只读诊断恢复写成 NDU 模型集成。
