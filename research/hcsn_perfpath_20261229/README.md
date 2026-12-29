# PERF-01 原公开树恢复与真实构建入口

**已经在独立 Linux 目录恢复实际 Rust 子树 10,633 个文件，校验原树和两文件修订树，并通过离线工作区、依赖树及四项工具链预检。** 本记录截止到构建准备。没有将预检计作整包通过或 16 路时限通过。后续构建、整包、双服务实测须各自保存结果。

## 找回的依据

- [REG130 预注册](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG130_PLAN.md)指向最初送编的树 44e42a6b3b95b6d2f619c699ec1175ea975f16b3。该树仍未恢复。保留这一事实，按独立试验树继续，不覆盖原记录。
- [公开仓起点](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c85ff8b89a7111f5deb37e0c42434ab78dac2026)与[经复核的 robust 提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f564ad396e3142fa306b6a40305c6c24b33f539d)之间，Rust 子树只需替换或增加 282 个文件，另附 10 个两版相同的公开对象以容纳部分离线缓存。离线程序逐个核对文件 Git ID，再按全树索引核对根。来源端只读指定历史树，不访问当前工作副本，也不启用按需联网取对象。
- 在 [SIGNED_RUN.md 第 23 行](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/SIGNED_RUN.md#L23) 找到此前未定位的 signedcheck 定义。该文件 Git ID 为 9d46527897fa83e656f575ae39a5e1b38d91bd2d。继承 dev，优化 2，调试信息 0，保留调试断言与溢出检查，关闭增量编译，16 个代码生成单元。配置在隔离根内按记录重建，保留原 SQLite 配置。没有改动受检 Rust 子树。

|身份|Git 树或摘要|
|---|---|
|起点 codex-rs|0cf15ef38da5904b6c2c99cb7488fc75324a4201|
|还原的公开 codex-rs|ab87d5f02570dba8c1ce3901ff7e3648a93699dc|
|试验 codex-rs|2dc22900727997967d89dcae010c09b70a6dfd0b|
|合并配置 SHA-256|1bf3ebfa7c3323155d36c8c6f4f58c8c2175e18cc593f4467a92a4b95ddf4af4|
|969,068 字节恢复包 SHA-256|1abe578fc9428aab0b28aeb5b3f8f163da712bcdd27b41c97224a6d208cdf313|

原树与试验树只差 hepta-agentd/src 下的 objective_empty_schema_tests.rs、objective_published_commit_tests.rs。前者按[同程序方案](../hcsn_perf130_20261229/README.md)在批内从零建空库、封存和分发。后者按[额外开销复核](../hcsn_perfnext_20261229/README.md)保留独立冷读，跳过同步读者不使用的 Tokio 建池。试验树的 R、T 共用同一份修订和高精度计量，仅切换空库生成方式。所有权、签名、独立目录、实际提交、B1、B2、实际 C 及冷读原断言不删减。

## 可复验记录

[打包清单](assembly.json)、[独立恢复和工具链读数](recovery.json)、[包内容复算](checks.json)。Cargo 与 rustc 均为 1.96.0，just 1.58.0，cargo-nextest 0.9.154。仓中只保留重建程序、公开对象名称和摘要，不收录原始构建机文件或私人资料。恢复包按需生成。

使用含两个历史提交完整对象的只读 Git 仓 G。SRC 为已有起点历史树的本地副本，可以和 G 相同。只能使用新的空路径 NEW。初次生成所需前两阶段工具都在同一工具父目录下。不同 Python 或压缩器版本可能改变包字节，需先比较报告的恢复包摘要、三个树和配置。若包摘要发生变化，应独立复核差异并冻结新摘要。

~~~bash
set -euo pipefail
T="$PWD/tools/hcsn/perfpath_20261229"
D="$PWD/research/hcsn_perfpath_20261229"
OUT="$(mktemp -d)"
python3 -BS "$T/source.py" "$G" "$OUT/restore.py" > "$OUT/assembly.json"
cmp "$D/assembly.json" "$OUT/assembly.json"
python3 -BS "$T/check.py" "$OUT/restore.py" "$D" | cmp - "$D/checks.json"
python3 -BS "$T/channel_test.py" | cmp - "$D/channel.json"
python3 -BS "$OUT/restore.py" restore "$SRC" "$NEW"
python3 -BS "$OUT/restore.py" probe "$NEW"
python3 -BS "$T/build.py" "$NEW" profile
~~~

恢复程序按源对象逐一复制，只构造 codex-rs 和本次需要的根配置与启动器。没有把整个 GitHub 根树或任何 Git 作者身份写入生成目录。原 Rust 树保留在独立 Git 对象库，候选 Rust 树保留在独立索引。以下命令核查二者。

~~~bash
git -C "$NEW" rev-parse refs/isolated/public-tree
git -C "$NEW" write-tree --prefix=codex-rs/
git -C "$NEW" diff --name-only ab87d5f02570dba8c1ce3901ff7e3648a93699dc 2dc22900727997967d89dcae010c09b70a6dfd0b
~~~

## 构建和封存

以下指令只针对本阶段隔离根。每项有独立本地日志，首次尝试标签 a。若发生技术问题，原日志和尝试标签必须保留。修订源码后须重算和核准实际树与程序。不得用重跑覆盖已开始的计时。固定离线 Cargo 和 1 个编译任务，原包测使用 4 个测试线程和 0 次重试。

~~~bash
python3 -BS "$T/build.py" "$NEW" cli a
python3 -BS "$T/build.py" "$NEW" suite a
python3 -BS "$T/seal.py" "$NEW" a a
~~~

封存器要求两段构建均有成功回执、日志及 CLI 哈希一致，核验原 478 个执行标识和新增的单个测试，检查 25 个二进制的用例清单和 13 个跳过项。只有程序、运行清单和源码都核对无误才形成 pin130.json。此条目本身不授予部署或发布权限。下一步的同机诊断与独立三机受控中转详见 [CHANNEL.md](CHANNEL.md)。
