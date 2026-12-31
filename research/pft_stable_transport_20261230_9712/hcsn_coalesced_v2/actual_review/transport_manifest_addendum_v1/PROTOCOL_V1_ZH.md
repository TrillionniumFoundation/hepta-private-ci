# 17 条 transport manifest 元数据补核协议 V1

原独立 V2 审计唯一执行结果是 749/766，状态 failed，完整子进程 CPU 0.359963 s / wall 0.369218820000242 s。原结果、源码、输入、freeze、operator 和失败成本永久保留，不改为 PASS。本补核只处理其中 17 个 `source.transport_manifest.*` 条目，不调用旧审计，不重做已通过 749 项，不做 Fraction / 图 / 模型 / 云 / 旧资格运算。

## 错误与修正范围

原审计对 manifest 每行的 `{bytes, sha256, source_path}` 与 `identity(raw)` 的 `{bytes, sha256}` 作整字典相等判断，造成 17 个 false。不能只忽略 source_path。本新源码硬编码固定 17 个名称，要求完整行键集合恰为上述三项，并逐条完成：

1. manifest 的 source_path 字符串、显式 expected_paths 映射、原审计执行前已冻结的私有 locator 三者完全相等。expected_paths 取自原 locator，不取自被检查 manifest。
2. 该路径是绝对、已解析、非 symlink 的原文件路径；只有路径门通过后才读取该固定文件。
3. 原文件实际 bytes / SHA-256 同时等于 manifest 两项内容身份与原审计输入名册的已冻结身份。
4. 原先 17 条失败名称集合须与这里的 17 名称完全相等，原审计其余失败不得被本补核掩盖。原 audit result、operator、inputs、locators、freeze 与 transport manifest 共六份前置文件全部独立 hash 绑定，并核内部身份链。
5. 六份前置材料及 17 个目标文件结束后逐项 hash；新源和 binding 也核前后身份。

## 独立新执行

root 审源码、绑定和本协议之后，才准入一次新元数据进程。独占新的 actual_v1 输出目录；一 CPU affinity、256 MiB AS、10/11 s CPU、8 MiB FSIZE、20 s wall，最多 5 s kill/reap 清理。CPU/RSS 取新 owned-child wait4，未知保持 null，全部失败和部分读计数写入结果。不得自动更换 key/目录重跑。

成功只表示新 17 项内容身份和 17 项路径绑定均通过，以及它们的输入/原失败作用域完整性检查通过。报告必须分别写原 749/766 failed 和新补核结果，合计两次只读核验的已测子进程成本；不把它们包装成原审计首轮全过。

## 交付

公共包可包含源码、协议、freeze、只含身份的 binding 摘要、独立新结果和成本；私有完整 INPUT_BINDINGS_V1.private.json 留在完整私包。原 HCSN 源和实际原件不修改。Library 保全后由 root 统一 Git 发布。
