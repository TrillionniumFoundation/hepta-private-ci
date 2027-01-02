# Connector directory 重复游标终止窄修
状态：SOURCE_ONLY / RUST_UNRUN。0AST、0Rust、0tests、0H、0CI、0model、0普通ref；只作文字patch重建/原件pin连接。
Repository TrillionniumFoundation/hepta-private-ci。
固定生产前像21fc32c5031e17e8f54ac6ea32c5393d0c583869（包含安装器026905与CWD1dcf）。本补丁的lib.rs前像fresh全文同ec8b19c9217b41998bf96bdf3420c87e2b797d04；新测试路径fresh404。
## 改动
2个Rust文件，176 changed lines：lib.rs新增10行，独立测试166行。无依赖、锁、配置或公开函数签名变动。未接入NDU/训练/费用。
list_directory_connectors在每次请求非空token前，把已经trim的token记入本轮私有HashSet；若重复则以原函数anyhow::Result错误返回。错误文本不输出opaque token。请求过的同一token不再次发起；第一无token页、全唯一合法链、空/None终止、URL编码、hidden过滤、页顺序与原请求error对象继续原语义。
不加入任意页数/字节cap，不保证无限全唯一token链的总工作界。HashSet自身按已访问不同cursor增长；重复环检测不是全响应大小或全链deadline的替代。
错误会沿现有chatgpt/app-server路径传播，不缓存这个失败结果。已积累局部apps随Err释放，不发布部分成功目录。
## 真实源码链与已有门的边界
- codex-rs/connectors/src/lib.rs259–289：原loop只以next_token None终止。
- codex-rs/chatgpt/src/connectors.rs98–125：实际wrapper每页60秒GET，非整链。
- codex-rs/chatgpt/src/chatgpt_client.rs62–117：实际HTTP timeout施加在单request。
- codex-rs/app-server/src/request_processors/apps_processor.rs208–231/233–270：两个spawn丢handle，90秒只等receiver。因此外层90秒不能证明原循环已经取消。
本候选只修F1重复链；F2子任务取消拥有权与F3auth scope仍独立open，未用本修复遮蔽它们。正常网络调用、权限/审批与费用语义不变。
## 四个真实算法回归定义（未运行）
1. 两响应next_token为带空白t及t。修后仅请求initial和t，精确重复error；原代码会发第三次请求，得到测试自己的fallback error，比较失败。因此旧版也有界，不依赖wall timeout供顺序。
2. initial→a→b→a的多cursor环，只发initial/a/b，禁止第四次请求旧a。原行为有界fallback并不匹配精确trace/error。
3. 合法unique含空白/page2及slash/page3，末页空白token停止；精确核URL编码、3页顺序和HIDDEN剔除。无网络/缓存全局状态。
4. 第二页原io::Error(PermissionDenied)经anyhow返回后仍能downcast且原message不变，精确2请求trace。未用合成分页错误覆盖原因。
测试调用真实list_directory_connectors，不建立另一个模拟循环。DirectoryApp本身没有PartialEq，所以正向比较实际交付id序列+完整请求trace，未为测试扩大生产derive。全部旧inline tests逐字保留，新增模块独立文件；生产大型lib仅局部6行逻辑和4行导入/接线，没有无关移动。
## 构建/规则
根AGENTS.md在21fc fresh同已读原文；codex-rs及connectors/、connectors/src/未有更近AGENTS，原404留存。
Cargo包codex-connectors；anyhow/tokio宏/pretty_assertions已在现有manifest，无依赖修改。BUILD.bazel调用根//:defs.bzl；原宏lib_srcs使用src/**/*.rs，正常unit crate会包含新增兄弟模块，无include_str!/compile_data新增。
最初误查codex-rs/defs.bzl得到404，随后按BUILD原标签读取正确根defs.bzl；两次准备函数遭消息到达前aborted-before-dispatch，均0工具效果。原回执保留，未冒称任何Rust验证。
