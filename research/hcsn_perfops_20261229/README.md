# 补齐试验树以外的两个编译输入

[上一阶段](../hcsn_perfpath_20261229/README.md)恢复的 10,633 个 Rust 子树文件通过了树摘要和离线依赖预检。第一次 CLI 编译暴露一个缺口。hepta-fleet/src/module_catalog.rs 第 15 行的 include_str! 引用了根目录的 docs/modules/MODULES.json。原恢复包只带 Rust 子树、启动和测试所需的若干根文件，漏掉了这个输入。**复现者应在第一次构建之前补齐下表两项。** 此记录只处理缺源和修复，不给出编译、测试或时限通过结论。

|固定提交中的引入点|根目录中的输入|字节|Git 文件 ID|
|---|---|---:|---|
|[module_catalog.rs 第 15 行](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-fleet/src/module_catalog.rs#L15)|docs/modules/MODULES.json|60,117|e4a5965a06b0af917130bd929158e714684a91bc|
|[chat.rs 第 17 行](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-matrixd/src/chat.rs#L17)|apps/hepta-ui-shared/chat_transport.rs|8,938|05bd5e8f1ed33ba98d1c0eaddea0157e72a8fc6a|

在实际恢复的 2dc22900727997967d89dcae010c09b70a6dfd0b 树上，扫描器只读 Git 对象，遍历 6,843 个 .rs 文件。第一次缺文件的编译已出现原始诊断。第二项由扫描相对路径找到，再独立取得同一提交的引用者和被引用者，确认 #[path] 接 pub mod wire。两项均未改写 codex-rs 内的文件。第二项是否在这次 CLI 编译中实际启用取决于 Cargo 选中的包和特性。

[scan.json](scan.json) 是补入模块目录清单之后的实际扫描结果。扫描覆盖直接 include!、include_str!、include_bytes! 和若干相对路径字面量，无法证明所有构建脚本、条件、宏展开和运行期路径都齐备。[supplement.json](supplement.json) 独立核对两个引用者和两个输入的 Git 文件 ID、输入长度及 SHA-256。[checks.json](checks.json) 覆盖临时目录的一次补入、一次不替换复验及五个拒绝测试，分别针对两项输入、两项引用者内容变更和符号链接。测试用新副本，不接触真实构建目录。

## 复现

ROBUST 指向公开的 f564ad396e3142fa306b6a40305c6c24b33f539d。NEW 是上一阶段生成的独立恢复目录。操作者可以只保留新根所需的两个已核对输入，文件本身不收进本目录。install 先检查两项内容，目标同内容则保持，目标不同则拒绝。已有失败记录、程序和编译缓存都不覆盖。实际构建机按相同路径传入了模块目录清单，产物摘要和包测状态另行收集。以下程序支持完全离线重建。

~~~bash
set -euo pipefail
T=tools/hcsn/perfops_20261229
D=research/hcsn_perfops_20261229
sha256sum -c "$D/SHA256SUMS"
python3 -BS "$T/supplement.py" verify "$ROBUST" | cmp - "$D/supplement.json"
python3 -BS "$T/checks.py" "$ROBUST" "$D" | cmp - "$D/checks.json"
python3 -BS "$T/supplement.py" install "$ROBUST" "$NEW" | cmp - "$D/supplement.json"
python3 -BS "$T/deps.py" "$NEW" | cmp - "$D/scan.json"
~~~

首次构建若已失败，保留原失败的 log 和 JSON，使用新标签重复同一 CLI 构建，并将实际成功标签交给 seal.py。若源文件只做补齐，Rust 子树仍为 2dc22900727997967d89dcae010c09b70a6dfd0b。若更改了 Rust 源码，则需另行冻结完整树并重新核查所有受影响产物。下列示例假定第一次 CLI 使用 a 并失败，第二次 CLI 使用 b，第一次整包使用 a。

~~~bash
B=tools/hcsn/perfpath_20261229
python3 -BS "$B/build.py" "$NEW" cli b
python3 -BS "$B/build.py" "$NEW" suite a
python3 -BS "$B/seal.py" "$NEW" b a
~~~
