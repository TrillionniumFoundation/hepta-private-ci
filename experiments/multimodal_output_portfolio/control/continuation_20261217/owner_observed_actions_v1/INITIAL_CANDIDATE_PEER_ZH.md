# Observed owner 双 crate 工程门：独立窄审

结论：PASS_STATIC_FOR_ROOT_SINGLE_EVENT。当前审阅范围没有剩余静态阻断；没有执行候选、AST、Rust、测试、H 或 ref。
本审绑定实际源码 fc6733d6e51548528c5a2c9a9ea077eecc23f677 / tree b389d524d766de0c159cf543e6708b3165b24cfc / base 2bc2d45fb1d138c76a51160e2e8d8b911242f66b。
它不改变旧 numeric 2bc 门、cache 门或任何已运行工程任务的来源与结果。

## 实读与身份

全文只读 helper b60272a2d1ca35b8b9543b74e510fc226869cea0，371 行、26420 B，SHA256 7b2eca5adfa205c5d8685a84bbe01f3f74d035dd2e8dd26d70a306d4878a9857。
全文只读 workflow a40c49787c9634ca7eae839e80f69b678e51aafa，113 行、4627 B，SHA256 f9f452423322e55069b35bd005fbd6e88a69f7730cb694d27d1ab2d8cd7115d7。
全文只读 RUN cca676fcd2adfa3bc0bccc6c6fb9201b6bf53733，377 行、15698 B，SHA256 5da7e032990b4cb1872b6a7e5bd1460c376d30eddfc0757a2f00bc38f122562a。
全文只读合同 792ba7ab4ca90bafc439b15c0805c73df8acc1dd，58 行、6055 B，SHA256 dc221ce602537f9515c3f2f1019a88f06871d5b7f77e9c9c6ce6a0444f6635c7。
另完整取回前代 numeric helper 1c230e8b0834375f8c9a309b003b90e2ea329cf5，检查全部文本差分；absent、cleanup、run、git 四个函数分别逐字不变。
元数据独核 RUN 是 55 个唯一 source pin、合计 915397 B、16 个 changed Rust 路径；两项工程 source 的 bytes/SHA/Git 与本次实读原件完全匹配。
本审没有再从 fc6733 独立读取全部 55 份 Rust/配置原件；逐份源提交对齐由作者已交读取记录支持，实际 gate 还必须重核字节与真实 Git tree。

## 命令及原件闭环

新的 workflow 路径、RUN 触发路径、concurrency group 与输出目录相互吻合；唯一 attempt 1 push 事件头与固定 Rust source 分别记录和验证。
source checkout 保留完整 .cargo/codex-rs/scripts，原 Cargo.lock 保留；不是缩小或替换 workspace。
运行时要求实际 HEAD/tree、真实 base ancestor、距离恰为 5、完整 NUL tree/diff，以及无漏掉的 formatter-owned 变动；预期 16 Rust 集合与 RUN 一致。
fetch-depth 64 不自动深化；准入失败不能称祖先门通过。
命令为两 -p 的真实 just test --locked --success-output immediate，成功且源 clean/pins 未变后才执行两 -p 的 just fix，再执行 just fmt --base 2bc2d45...。
三阶段原 argv/cwd/退出码/stdout/stderr、每阶段 source 快照、原字、完整 binary diff、NUL 状态清单与最终 manifest 均保留。
fix 正常非零仍可在组已清且剩余预算内保存原件并继续 fmt，最终仍失败；timeout 或组状态未确认会拒绝后续命令。
实际后处理范围仅两 crate 的 src/*.rs，拒绝新增 untracked 或范围外变化；这只是路径门，不能替代 ROOT 对 cfg/权限/断言/目标语义的 patch 审读。
postprocessed_content_tested 始终 false；没有 fix/fmt 后再测，也不把 dirty 修后内容称为原先已测源码。

## JUnit 与数值收件

读取真实 workspace 下 codex-rs/target/nextest/local/junit.xml，测试前拒绝已有 XML；失败收尾尽量保留原件。
所有报告 testcase 均不得含最终 failure/error/skipped；Bellman binary classname 下恰为 68 项，原 10 个必要 leaf 与新增 4 个 leaf 均须各自唯一。
Agentd 的全量 testcase 数量从实际 XML 记录，不猜；指定 native_original_sink_to_bound_training_publication_load_and_current_use 在其 binary 下须唯一成功。
原始 XML 与 name/classname 原属性保留；本审未重新读取 nextest 的全部实现或本次尚未产生的 XML，实际 classname/数量不符必须失败。
原 nextest retry/ignored 规则保持；最终成功不等于全部尝试首次成功，也不代表所有 feature/ignored 项获测。
六条 numeric 原行从同一 just_test 原 stdout/stderr 抽取，完整保存原行位置/hash、实际输入字节 hash、固定 eta/action 唯一集合。
这些行属于本次 fc6733 门；strict_interval_checked=false，不可借成固定 2bc 接收验收或宣称已完成独立区间证书。

## 资源与未执行边界

沿原 CPython 3.12.16、Rust 1.96.0 + rustfmt/clippy、just 1.51.0、nextest 0.9.143 和固定四个 Actions SHA。
RUSTC 显式绑定真实已观测工具路径，拒绝继承编译覆盖；独立 Cargo home/target/tmp，build/test 线程各 1。
job 45 分钟、gate step 36 分钟；command admission 窗口 2040 秒，test 1200 / fix 600 / fmt 120 / short 30 / cleanup 2 / final capture 90 秒不变。
2040 秒不是严格整个 Python 生命周期 wall 上限；没有物理 memory/CPU quota 或 aggregate CPU 硬限制主张，free disk 8 GiB 也只是观察。
正常与异常路径均保留 group_absent；cleanup finally 的 unsafe_group 拒后续命令保持。真正平台硬取消可能来不及保存完整末尾或上传，须按实际原件表述。
self/reaped children CPU 可相加，各自 peak RSS 不相加；大 Agentd 编译闭包是否在原预算内通过只能由实际首跑决定。
本次仅静态审源码、JSON 与文本差分；不把 PASS_STATIC 当真实 test/fix/fmt 成功，不关闭完整 CellUpdatePort/真实 working_bytes 测量或全模型训练门。
