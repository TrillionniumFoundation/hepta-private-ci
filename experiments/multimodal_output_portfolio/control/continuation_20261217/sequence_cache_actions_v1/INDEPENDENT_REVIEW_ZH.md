# Sequence cache 两 crate Actions 门：独立静态 peer

结论：PASS_STATIC_FOR_ROOT_SINGLE_PUSH；本次审查范围内未发现剩余静态阻断。
审阅者：runtime_compute_v2。仅 Git 读取、文本/JSON 身份计算与本报告 create_blob；0 H、0 AST、0 源码导入、0 测试/fix/fmt、0 ref。

## 精确绑定

| 原件 | Git blob | 原字节 / 行数 | SHA256 |
|---|---|---:|---|
| helper | 962477c3ed7238acfef37d07d5d26fef621a6c08 | 25267 / 356 | 4a7b2eaeeaa556446c05974f63a95abb680209d87cd0d8fb469d501602fbbfa4 |
| workflow | b284a76e30b48edb068242bff24025069304efab | 4620 / 113 | 9da9915eb8c8036edd2a0cb488ffd8e24da7f35a395ab92b24e4341e215ff151 |
| RUN | 883dd6e01ef5199421eb0307ab2f9c4af501d045 | 7397 / 43 | fa8f85db9294f2095ec42c73b5c044a4096fe73e11072636f71fa31cf761ede6 |
| 协议 | 8e99ff524cb88182ca82a05331a64be4e29b6d68 | 10086 / 104 | 9c21e879c364eb03720963fd98924596aba330bb4ace880adf39bcda5621903d |

以上四件均完整取回、逐字计数/哈希并全文阅读；两项 engineering pin 与实际 helper/workflow 原字节一致。
RUN 的 28 个唯一路径合 683302 B；六 changed Rust 与 helper 的六项固定 Git blob 映射一致，packages/required_tests 两表与调用相符。
本轮没有独立重新获取这 28 份 Rust/workspace 原件，也没有重新调用 compare API；本报告不把作者 ahead5/58paths 的已读证据冒充本人的重新读取。
运行时仍必须核真实 source f6c34307bdd884b577783bac6e5617779eaaaae9、tree d0f02b1772c101b8aea870df5e1fe3b1b362dfce、base c3955df63675bcfdb759974d914d585e21980731，以及真实祖先距离 5。

## 生命周期、身份与资源

新 workflow 仅 RUN 路径的固定研究分支 push 触发；独立 concurrency 不取消旧 owner 门，也不保证消除平台排队。
工程 checkout 使用实际 github.sha；科学源码 checkout 固定 f6c343；helper 验 event SHA、repository/ref/attempt1 与 source/tree，并拒绝混同两者。
完整 codex-rs/.cargo/scripts 与根文件保留；深度64，没有伪 workspace、deepen/replay 或旧测试结果替代。
实际全树 NUL diff 必须只含约定六个 Rust owner；28 原件及 helper/workflow/RUN 必须与真实 Git tree 和文件原字节匹配。
固定 Python3.12.16、Rust1.96.0、just1.51.0、nextest0.9.143；clippy 同工具链，RUSTC 明确绑定；继承 override 拒绝。
真实顺序为两包 just test --locked → 两包 just fix → just fmt --base c395；测试失败/超时不进入后续，fix 非零仍保全返回码并按合同尝试 fmt。
与继承 ebc2f220ab1c1df7d21bfd4be126a7afc4a8a8a9 比较，absent/cleanup/git/text 完全相同，run 仅原日志 identity 改为流式 identity_file。
每个 owned group 的清理结果仍在 finally 更新 unsafe_group；未确认消失就拒绝后续命令，EPERM/异常保留，不能用外层 receipt 代替组消失证据。
2040秒为命令准入/等待窗口；test1200、两包共同 fix600、fmt120、短命令30、清理2、最终取证90，外层 step36min/job45min 不变。
未主张严格 Python 全过程2040秒、物理内存硬限或 aggregate CPU quota；线程环境与 free8GiB 观察均准确限定。
CPU 与分别的 RSS 是发布前观测；RSS 不相加。额外 source/manifest 哈希与 always 上传不伪称已包含在命令窗口内。

## 原件与验收范围

JUnit 从真实 workspace codex-rs/target/nextest/local/junit.xml 取，测试前无旧 XML；不是独立 Cargo target 的猜测路径。
复制只尝试一次到 .preparing；完整源/副本哈希相等才 replace 为 junit.xml 并标 complete；失败保留 partial/异常，不第二次拷贝制造成功。
8MiB 是解析准入门，复制后的超大原件仍保留并拒绝通过；硬终止、磁盘/IO 故障不能保证完整报告。
六必要 fixture 用唯一 leaf 且无 failure/error/skipped；实际 name/classname/全部属性/子标签与完整 XML 保留，不假定尚未实证的 full-name 编排。
原 nextest retries=1 不改；通过不等于首次全过，原 XML/日志仍需 ROOT 阅读实际 attempts。
快照覆盖原/当前文件、NUL status、完整 binary patch 与所有实际 dirty/untracked 路径；范围上限或 IO 失败只保留已取得前缀，不标完整。
可通过的后处理范围严格限定六个 Rust 文件，并保留 cfg/cfg_attr、DENY_ALL、grants_any 的文字行；这是保守文字门，不是语义等价证明。
日志流式 SHA256/Git blob 不截断原日志；身份核是稳定大小与全字节观测，未主张对并发外部写入的一般原子快照保证。
最终 gate 要求原测试源未变、六 fixture、fix/fmt exit0、完整 final snapshot、原 JUnit complete、合法范围且无记录错误/未知组。
后处理字节没有重测，postprocessed_content_tested 与 production_authority 始终 false；真实 patch 仍必须 ROOT 独审。

## 尚待实际证据

本报告只准备用源；不能据此宣布编译成功、六测试通过、资源充足、原件已上传或 cache/owner/全模态系统已整体可用。
ROOT 仍须发布一次真实事件，收取完整平台终态/日志/artifact，按本合同验收并审阅实际后处理差分。
