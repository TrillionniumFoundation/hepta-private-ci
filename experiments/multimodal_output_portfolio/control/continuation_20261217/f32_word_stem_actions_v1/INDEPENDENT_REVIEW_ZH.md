# Neuron F32 原字层＋NDU 双 crate 工程门独立静审

结论：PASS_STATIC_WITH_ACTUAL_ENGINEERING_REQUIRED。完整候选 helper 362 行、workflow 114 行、协议 72 行及 RUN/来源表/差分已读；本范围未发现静态阻断。
本次只有 Git 原件读取、文本/JSON/hash/精确替换；没有 AST、import、编译、测试、formatter、候选执行、H 或 ref 操作。

## 冻结身份

- source 925d28ba8460d035da489a6ea8a583b942d1a0a7，tree 20071745c4491097e07aee5d128bb2b8b0e45c20，base 7b34b68349dbfc167581f166f1772cc92c842468。
- helper 5792fa138c59759cceb861abbf070e83ccdf9546，25,739 B，SHA256 8c4dc4be455bf167287cdde8eefe92a8d7266aba0bda70c851fed69d4773005d。
- workflow 7a55d38f876a035ad3ef363f47e01a3ddb2c2035，4,676 B，SHA256 03981246408803420fdee29b3c148102716d0089119507ae2c0880ac0e943ddb。
- RUN e09c77eb0ad15f2ea51148af98843179488ec2d9；协议 c9c5a37c140d7a13465ae5d99f885508591c0aab；来源绑定 2d1876e646a6282114b01d11c73bfdd3bfff1e4f。
- 精确差分 66f77bf6eddce4da2cacace5d6a0187f1d7303e9；独立核对 973469f3a59d3df57d6fc96fc82954a4a9f871c4，4,555 B，SHA256 3c38f54772fedafb6556c94db3eebdd261433f31e24f0b7d6d07a7360b968f3a。

## 来源与差分的实际核对

重新读取旧 helper e75848173a82f1e192028e927f0c948e00ac5d1c 和 workflow fe6b89843da5accab201db73a9360adbb91c31d9。21＋9 处替换的正向和反向重放均逐字相同；列出的 15 个监督/保存/JUnit/进程清理函数也独立逐字相同。
正常 Git compare 独立确认 base 是 source 唯一直接父、ahead=1、behind=0；实际 Rust 改动只有 f32_word_stem.rs、f32_word_stem_tests.rs、lib.rs。另两项是本层合同和 ROOT review 文档。
在实际 source ref 重新取得上述三 Rust、Neuron Cargo.toml 和 journal_tests.rs，其完整字节/SHA/Git 均等于 RUN。三 Rust 的数值/范围审查沿已经封存的 e2468bbba92bda04f0135833d6bc59e46d0554fc，不把工程门准备称为七测试通过。
RUN 独立核 197 个唯一 pin、总 5,124,545 B，与来源绑定表完全相同；其中 Neuron 124 个 src/tests/examples/fixture，加其 Cargo/BUILD 等工程件，NDU src 54，合计工程/Cargo 19。
本 peer 没有冒称重新逐行语义审计全部 197 文件。原完整 workspace/docs/scripts 与 fixture 路径留存；运行时须取得真实 NUL tree 并逐项核 pin，不以表中非零 hash 代替实际文件。

## 真正执行对象与结果范围

一次完整命令为 just test --locked -p codex-hepta-neuron -p codex-hepta-ndu；随后只对 Neuron 调 just fix，最后按实际直接父 base 调 just fmt。
必要叶是旧 NDU 两叶加新 Neuron 七叶，完整九名在 RUN；没有另造“旧六叶”。每名须唯一 leaf 匹配、无 failure/error/skipped，并保留原 name/classname；整条 test 命令也须 exit0。
没有 case filter、删旧用例或改原 ignore/retry/profile。实际总 testcase 数由这次原 XML 给出；旧 NDU 的 153 只属于旧 source，不能外推新双 crate 总数或通过结论。
已实读 journal_tests.rs 的 current_exe 子进程与 child fixture，实际 Cargo 没有 codex-cli 依赖。对已读直接调用范围无需增加 CLI 预构建；这不是全仓所有消费者都不需外部工具的断言，实际缺依赖应原样失败。
测试前拒绝已有原 JUnit；成功后先核源码/pins/工作树未变，再读取实际 nextest/local/junit.xml。finally 仍保留可取得的完整原 XML/失败原件，不把保留下来的部分结果自动称完整通过。
fix/fmt 的原返回码、stdout/stderr、完整 binary diff、三个允许 Rust 的保护行及所有前后像保留。任何越界修改/untracked/保护行变化令 gate 失败。
postprocessed_content_tested 恒为 false；formatter 后的内容不能直接继承测试前 source 的通过身份。

## 资源与生命周期

job 45 分钟、gate step 36 分钟；共享 command window 2040 秒，test/fix/fmt 分别 1200/600/120 秒，short30、cleanup2、final capture90 均与旧 NDU 门相同。
唯一容量变化是 source snapshot 的路径数 160→224，用于容纳 197 pins；单文件 8 MiB、单阶段 64 MiB 不变。它不是增加运行时长、硬 CPU 或物理内存预算。
每个命令取阶段上限与剩余窗口减5秒的较小值；final capture 独立90秒还受外层 step/job。2040 不是包含所有 JSON/hash/I/O 的进程硬时限。
子命令独占 process group，超时或结束后按原 TERM/KILL 路径确认 group absent；清理未知不启动下一命令。硬取消、文件系统或出版失败仍可能使末报告缺失。
短私有 /tmp/ht-* 核 UID、权限、非 symlink 与长度；独立 Cargo home/target。CARGO_BUILD_JOBS/NEXTEST/RUST_TEST_THREADS=1 是调度配置，不冒称 OS 单核配额。
self 与已 reaped children CPU 分别保留并可求和；RSS 峰值不相加。8 GiB 空闲盘只作开始前观察；本门未声称硬物理内存或 aggregate CPU 上限。

## 派发与生产边界

固定正常 push 分支、单次 attempt=1、新 workflow/RUN 路径和 concurrency、cancel-in-progress=false；工程 event 与科学 source 必须不同，旧队列/运行历史不覆盖。
输入和运行时工具版本实际核对失败即保留错误，不隐藏安装/补建/改限额。候选未派发，本 peer 不授权 ROOT 以外主体触发。
本层仍是 non-authorizing F32→Q24 数值结果；通过本门也不认证 producer、证明 encoder 信息充分、启用 daemon、赋予 owner 权限或产生新的 NDU/自然数据改善证据。
