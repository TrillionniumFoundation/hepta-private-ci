# Mac crate test → fmt：独立窄静态审阅

结论：所列最终源码及限定范围未见静态阻断。此页没有执行 runner、Git clone、Rust、Cargo、nextest、just、H 或格式化。
ROOT 仍须绑定最终第二阶段源码/真实祖先/完整 pins，并收回实际工程执行结果；静态审阅不代表 crate 已通过。

## 身份与阅读范围

- 最终 runner：Git blob `8fe093199d8e1e35fea788283562f81bd719d495`，199 行/13,296 B，SHA256 `df948b5e29c2c513d7f577434d67aa3f6d88e2ef402d661cd1e9345cbcdc182a`。
- 最终协议：Git blob `ed1fcaee198b4c63a36c3cf3a6f6d622dab8188b`，88 行/9,235 B，SHA256 `3bf510ace24f74317a47944dee558c31f45de59a02071d9238e7dd560d84419f`。
- 已全文读原 c74fea4/f6a0e11 的 199 行；随后分段覆盖最终 199 行全部字节并核 hash。协议 88 行全文已读。
- 入口依据另见已完成 BUILD_AND_TEST_ENTRY_ZH.md：原 justfile、just-shell.py、run-nextest.py、format.py 相关块与六个正常依赖 manifests。未重审所有 workspace crate。

## 已闭合的源码检查

1. 新任务目录 create-only；不复用现有 checkout/target。固定 source SHA 后 clone、detached checkout，并核 HEAD、tree 与真实 BASE ancestry。
2. 稀疏范围包括根文件、.cargo、完整 codex-rs 和 scripts，保留原锁文件、workspace manifests 与 third_party；没有用 stub 替身库。
3. 全树 BASE→HEAD Rust 文件集合须等于 changed_rust，原字节 size/Git SHA1/可选 SHA256 与 HEAD:path 均一致；其他已列格式 owner 变动拒绝。
4. 正常业务入口是完整目标 crate 的 just test --locked -p codex-hepta-bellman-operator，成功且工作树干净后才运行 just fmt --base 首次代码前 BASE。
5. 最终真实 git diff --binary 和 NUL status 留存。fmt exit0 但产生修改时 clean=false、accepted=false，不伪装已格式通过。
6. 自有 Cargo home、target/build_dir、tmp，单 job/test-thread；保留原 local nextest profile（包括原 retries=1），不额外重跑 just。
7. 原 stdout/stderr 落文件，逐命令 row 留 argv/cwd/PID/PGID/退出值/耗时/hash；timeout、异常及正常结束均检查并清理本命令组。
8. 正常 Cargo-home 中的 nextest 只作一个明确路径检查，再以 PATH 实际命中和 cargo nextest --version 验身份；缺件失败，不搜索替身或安装。

## 本次发现与最终修订

初稿 whole=1740 只参与每条命令的准入和 wait，不能覆盖 Python hash/fsync/final publication。
作者已改为 command_deadline，并将 elapsed/CPU 标为 prepublication 快照；协议明确 ROOT 需另外核 H 外层 1800 秒权威终态。
最终稿不再宣称严格整段 1740 秒硬墙，原命令预算与业务范围不变。此条件已闭合。

## 执行仍须满足的条件

depth=4 只有 HEAD 加三层祖先；ROOT 必须保证最终 BASE 可见且本阶段所需距离≤3。失败就保留原失败，不自动 deepen 或改基线。
ROOT 要按新阶段更新 lib.rs 和所有新文件 pins；RUN 模板含 null/旧 pins 时不是可执行交付。
Python 必须实际满足 >=3.10；runner 指定真实版本门。作者引用的 Mac 环境观测由 ROOT 持有，本页没有独立操作 Mac 来重复验证。
group_absent 仅说明该 PGID 观察，不是任意逃逸后代树证明；SIGKILL/磁盘故障不能保证完整 JSON。
16 GiB free-space 是准入观察，单 job/thread 不是 affinity 或 CPU hard cap；没有物理 RSS/cgroup、硬磁盘或硬日志上限主张。
此静态审阅只批准既有普通工程路径的准备完整性；最终 accepted 依赖真实 test/fmt/clean 原件，不扩展到科学正确性、自然收益或总体目标闭合。
