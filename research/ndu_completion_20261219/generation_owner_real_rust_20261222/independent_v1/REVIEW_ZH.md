# 真实 Rust 两阶段包 v1：独立限定源审

## 结论与执行状态

本次发现一个确定的执行合同缺口 F1：第一阶段没有对 filter 被服务端忽略的情况 fail closed。原 v1 应保留，修订后的获取范围门须另行审阅。所列其他部分未发现第二个确定阻断；这不表示第一阶段已经成功，也不表示 Rust 已编译或八个测试已执行。

本审阅没有启动 H、Git、Cargo、编译器、测试、模型、下载、安装、候选 Python import 或 AST。仅全文只读、JS 字节/SHA/文本相等核对和本报告的 create-only 写入。Root 独占实际派发及 Git 发布。原 40 个 Python exporter 资格不作为 Rust 资格。

## 输入范围与身份

审阅源根为 /home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v1/source_v1，SOURCE_MANIFEST.json 为 2519 B / 8823c27da86656456507dbef6e51801fe2330f69ad4fe8301363352327280a67。18 个新文件共 138175 B 全文读取。另读固定 owned_command、原 git_materialize、原 byte_inputs 三源；原 owner 候选 13 件；安装工具链的五份文本 manifests。合计 39 件、265877 B，首末完整字节、SHA 和文件版本全部相同，完整清单见 READ_IDENTITIES.json。

未遍历或读取 Cargo 个人 config/credentials，也未读取控制侧件。未读取全部 10451 源树文件、106 个 archive 或 Git pack 内容；其实际完整读取仍是未来 materialization 的工作，不能把作者的既有库存声明当成此次已执行。

## F1：filter 不支持时仍可能获得成功状态

materialize.py 第 65–66 行对 fixed_tree_fetch 传 --filter=blob:none，但 git() 返回只消费原 helper 的成功收据和 stdout。原 owned_command 要求子进程 exit0、双 EOF、回收及资源界，没有 filter 能力判断。当前 wrapper 也没有检查保存的 stderr 或实际对象集合来拒绝 filter 被忽略。

触发情形是服务端不支持 filter，Git 发出“filtering not recognized by server, ignoring”一类警告后仍以成功退出完成未过滤获取。只要对象库落在现有 1 GiB 界内，后续选中树、blob SHA、补丁和 profile 门仍可通过；因此该运行可被标记 passed。它违反 PROTOCOL 的“服务不支持 filter 即失败、没有全仓回退”声明。这里没有声称当前服务端已触发此情形，也没有声称选中候选字节失真。

最小修订应保留原版本，在固定获取阶段显式证明/检查采用了过滤；不能将 exit0 视作该证据。已有保留 stderr 可用于拒绝明确的 filter 忽略，若合同要求在取得未过滤对象之前拒绝，还必须有对应的能力/协议前置门。事后检查不能消除已经发生的网络量；现有对象库采样上限也不能冒充实时网络上限。原脚本没有自行第二次重试命令或替换账号，这一事实与 Git 内部忽略 filter 的缺口分开。

## 字节物化与来源主链

固定提交为 3681dd297fe6b30b1bd27ca13b20e4d78c5ab655，选择 .cargo 和完整 codex-rs。ls-remote 只保存远端当时 HEAD，不替代固定提交。随后原始 commit 对象的 Git SHA、完整 topology rows SHA、带尺寸 rows SHA、10451 文件/110200544 B 和 10322 个唯一 blob 均须匹配。第二次 fetch 使用显式 --stdin 对象列表；GIT_NO_LAZY_FETCH=1，没有候选代码中的逐文件补取或全仓备用命令。F1 仍限制对此获取范围的结论。

BlobSink 类体与原 git_materialize.py 逐字相同；safe_relative、tree_identities、exact_patch、blob_id 四函数也逐字相同。该 sink 要求每个 blob header/type/size/hash、分隔符和完整批次一致；唯一原 symlink 的目标必须留在候选树内。新源不执行 checkout filters 或仓库脚本。

完整原树核验后，三个父源分别核原 Git blob/全 SHA，十个精确 hunk 不允许偏移或模糊应用，结果再次与已审 materialized 字节相同；两个新模块要求原目标不存在。修改后应为 10453 文件、110221293 B。whole tree 的前后扫描校验全部预期文件及禁止未知文件，而不是只核五个修改目标。

## 缓存和工具 profile

prepare_cache 固定读取公共 registry config、1155 个锁内名称的 sparse index 和 106 个指定 archive；缺件仅记录，实际离线 resolution 决定能否编译。archive 必须匹配固定 checksum。缓存复制保守范围不是 Cargo feature 解析成功，也不能把显示 KB 当实际完整哈希。

五个 Git cache 仅复制 HEAD/packed-refs/shallow、白名单 objects/refs；拒绝 alternates 和路径 symlink，promisor marker 须为空。原 config/credentials/logs 不打开或复制；新 config 只写固定公开 origin；指定 commit 内容再核 Git SHA。复制总 384 MiB/60000 regular files/20000 directories，单 index/archive/pack 界分别为 8/64/256 MiB，失败保留 partial STATE。原缓存与复制品的字节及原自然 metadata 在后续再核。

compiler profile 的 97 个列名文件包含已读 host std manifest 全 62 个文件；五份安装 manifest 和七个固定二进制输入另核 pin。其余列名文件在实际第一阶段生成逐字 profile，第二阶段须消费此已成功实际 profile 并首末一致。代码不把未列 OS 组件视为完整 hermetic 证明；本次没有运行 rustc/cargo，也没有重新哈希这些大二进制。

## 真实 materialization 授权与编译

第二阶段 BUILD_AUTH 强制同 source freeze、完整实际 materialization RESULT pin、精确原请求、整数 exit0 以及 output_complete/durable/terminal/双 EOF；模板 null 不能通过。还要求首末 source 相同、三个执行计数为零，且不存在原 FINALIZATION_FAILED。PATCHED_TREE/CACHE/COMPILER 三个 artifact 全读后比 pin。仅 passed=true 不够。

新独立 CARGO_HOME/target 与清洁显式环境用于真实原工作区。所有 checkout 外祖先 Cargo config 必须不存在；系统/global Git config 指向固定空文件。固定 Rust1.96 的 version/host 真实输出须通过，之后只有原 cargo test --locked --offline -p codex-hepta-ndu --lib --no-run --profile ci-test --target x86_64-unknown-linux-gnu -j 2 --message-format=json。没有 mock crate、Cargo.toml、Cargo.lock 或 BUILD 替换。缺缓存或工具链拒绝时不降级继续。

Cargo 输出须有且仅有一个成功的目标 lib test executable，src_path 精确指原 hepta-ndu/src/lib.rs；二进制必须位于新 target 内，并保存完整 SHA，执行后再核。过滤器固定 generation_completion::execution_evidence::tests::，--test-threads=1。源码实际八个 #[test] 名称与 CASE_PLAN 八名完全一致，接受还需八条 ok 与唯一 8 passed/0 failed/0 ignored/0 measured 终末。10 owner/82 事件是静态案例计数，不伪称另有运行仪表。

这八例仍只验证被动 owner 日志、拒绝状态保留和单条 observed path；Sealed、caller digest、建模成本和内部状态不因此升级为已认证 decoder、真实 MAC、公共信息或完整反事实策略。

## 费用与失败收尾

两阶段分别 540 s 工作、580 s 收尾、600 s 外 H；2/4 GiB、CPU200。Python 自有读取 8 GiB/200000 calls、自有写入 1 GiB；bootstrap 另列。BlobSink、Git/Cargo 内部 IO 和日志不混入这个有限 Python 账。对象库/构建输出是采样加末次磁盘门，不是实时协议网络硬界。固定源/工具/缓存读取和实际编译工作不得解释成零费用。

原 owned_command 完整 7723 B / 205aab0a1bb7bc97a74d7fbe0b697b44dfa362ccdd93753c34758139ab609391 原字节加载，保留首错与 cleanup、实际返回/有界保留字节、两 EOF、leader ECHILD 和新建进程组回收。失败命令未加入成功 commands 数组时，其独立 argv/流/receipt 文件仍保留，不能只用成功数组代表全部命令成本。

PRE_RESULT/RESULT 完整写入和回读后才 flush stdout，并再次检查截止；late failure 保存独立 FINALIZATION_FAILED 并返回 1。真实外 H0 仍是必要条件，不能以较早 passed RESULT 覆盖终末非零。bootstrap 或目录创建的早期失败可能没有业务 RESULT，须保留外 H/日志，不伪装为完整业务输出。

## 复审边界

当前 v1 唯一确定阻断为 F1；本次没有实际资格通过结论。后继应只对明确修订、来源及新请求做窄复审，保持原冻结 v1 与所有实际失败。不得因为本报告或静态八例预期成立而自动启动任何进程。
