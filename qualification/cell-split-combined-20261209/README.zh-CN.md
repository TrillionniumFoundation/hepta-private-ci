# CellSplit 两项组合：证明与核验结果

基线为 `7b19b2269f57776d464d0f5364dd601a2765ba2b`。
本目录保留纯机械组合与目录同步范围的小差量，均未执行 Rust 原生行为测试。
root 报告的 v2 原断言 2/2 失败、v2 候选 runtime 31/31 通过，属于前一个
独立候选；它们不能记为此组合源码的通过结果。

## 输入与机械合并

两个原候选均保持原样。输入分别是完整 plan/handoff 身份绑定与 generation
overflow 修复，以及 Unix 目录持久化和未知结果隔离修复。

`git merge-file --diff3` 对相同的四个源文件做三方组合。两个产品 `.rs` 文件
自动合并且没有冲突；测试文件和迁移说明各只有一个冲突，均为向同一个空白
基线位置追加独立内容。解决方式只是先保留 v2 的完整追加内容，再保留目录
同步的完整追加内容，没有删除或改写任何原测试。输入字节哈希、原冲突文本
和机械组合字节哈希分别保存在 `MECHANICAL_MERGE_INPUTS.json` 与
`MECHANICAL_MERGE_RESULT.json`。

`mechanical-source.patch` 是仅完成上述组合的版本。它保留独立目录候选中
每次提交都同步完整祖先链的行为。`scope-delta.patch` 是其上的局部差量；
`source.patch` 是从基线直接得到最终组合版本的完整补丁。不要把完整补丁叠加
到机械补丁之后。三个文件的准确关系由 `source-manifest.json` 的重建核验记录
和每个源文件的哈希确定。

## 为什么不用每次都同步到根

目录存在与目录项已持久化是两个不同状态。仅用 `exists()`，或只记录
`create_dir_all` 这一次亲自创建了哪些目录，都不足以处理另一个合作进程
刚创建但还没同步的目录。因此首次创建和恢复仍同步完整祖先链。

定义不变量 D：从当前 journal 的父目录到本次确定的根路径，journal 所依赖
的目录项已经完成同步，且 owner 存活期间路径与目录身份保持稳定。这也是
邻接锁文件指向同一 writer 域所需要的既有前提。本补丁不允许用另一个路径、
另一个 attempt 或未经核验的目录存在性代替 D。

创建路径先构造 sequence=0 的 owner，第一次持久化必须使用 `Ancestry`。
只有文件同步、rename 与完整目录链同步均成功，代码才推进内存 sequence
并返回 owner。因此，一个从创建路径正常返回且 sequence>0 的 owner 满足 D。
如果完整同步失败，创建返回错误，不交付一个可继续写的 owner。

恢复路径先持有同一 journal 锁，验证 version、plan/handoff、witness、状态
和 fence，再执行 `Ancestry` 同步，然后才构造返回值。它不会因为磁盘记录
含有较大的 sequence 就跳过恢复同步。因此，从 reopen 正常返回的 owner
同样满足 D；未完成阶段仍然隔离。

同一个 live owner 后续写入只在这个父目录中创建临时文件、替换 journal
目录项，并可能创建相邻锁文件。其祖先路径没有被改变。文件 `sync_all`
与父目录 `sync_all` 成功即可保留 D 并确认该次替换，不必把未变化的祖先
再同步一次。代码使用现有 sequence 区分初次创建：0 选择 `Ancestry`，
其他值选择 `Parent`。这一判断依赖上述两个构造入口及写入后才推进 sequence
的不变量，不能被推广成“磁盘 sequence>0 本身就是持久化证明”。没有新增
持久化状态、格式或公开 API。

任何必须执行的同步失败都仍是 `JournalDurabilityUnknown`。既有 owner
立即隔离，不确认新的 head，不经错误处理或 rollback 重写。恢复总是重新
建立 D，因此失败后不能仅靠重试同一个 live owner 绕过确认条件。

## 权限、文件系统和成本边界

采用 `File::open` 同步目录需要读取该目录的权限，路径解析还需要经过的
目录具有搜索权限。首次创建与每次 reopen 仍要求完整链可打开并支持同步；
本补丁没有通过提权、修改权限或忽略错误绕过它。如果宿主以后提供一个已经
建立持久性与稳定路径约束的目录锚点，才有依据进一步缩短创建/恢复的范围；
单凭现有目录不能假定有这个锚点。

这里的同步对象是 canonical 真实目录链。路径中的符号链接和挂载绑定需要
由宿主预先建立并保持稳定；本 helper 不会替宿主同步其他位置新建符号链接
所在的目录。如果调用者刚创建了一个未同步的路径别名，仅同步其 canonical
目标不能证明该别名在崩溃后仍可解析。使用相对路径还依赖进程工作目录稳定。
这些路径条件没有被本次 syscall 故障测试或源状态证明扩展为通用断电保证。

每次都到根会额外依赖未修改祖先的读取权限及同步能力，并可能涉及另一处
挂载的目录。权限失败、只读挂载或不支持所需同步的文件系统都会带来可用性
边界。范围差量消除了 live update 对未修改祖先的显式同步依赖，保留首次
创建与恢复的保守要求，以及每次实际修改父目录后的强制同步。

设 canonical 父目录到根有 d 个目录。本次源码可确定的调用数量是：

| 操作 | 文件同步 | 目录同步 |
|---|---:|---:|
| 初次持久化 | 1 | d |
| 每次 reopen | 0 | d |
| 同一 live owner 后续成功写入 | 1 | 1 |

这只是调用数量和状态依赖分析，未测量吞吐、延迟或总性能。目录同步仍依赖
操作系统、文件系统与设备遵守其 API 约定；未执行断电实验。非 Unix 目录
持久性保持未验证状态。这些改动不涉及 eval、authority 或科研功效判断。

## 新增祖先故障核验

保留原目录候选的三项真实 directory-fsync EIO 测试。范围差量再增加
`audit_directory_sync_error_checks_ancestry_on_create_and_reopen`：

1. 在 journal 的一个祖先目录注入同步 EIO，嵌套目录的首次创建必须拒绝
   成功确认。
2. 清除故障后，reopen 必须实际同步完整链，才能交付 owner。
3. 再次令未修改的祖先目录同步失败；已经建立 D 的 live owner 对同一个
   journal 的 snapshot/migrate 应在父目录同步成功后正常完成。
4. 丢弃 owner 后再次 reopen，不能复用已丢失的内存不变量，必须重新同步
   祖先并在 EIO 下拒绝接受。
5. 清除故障后恢复同一 Committed envelope，原 journal 字节不变。

组合目录中的 C 拦截器保留按 envelope phase 选择故障的模式，另增加 marker
`any`，用于该层目录没有 journal 的祖先故障。它只使该测试目录的实际 fsync
返回 EIO，不写 journal，也不变更任何同步成功条件。原始目录候选中的 C
文件没有改变。新组合测试必须使用这里的新 C 文件。

本地仅执行了 C 编译与拦截器本身的 Python fsync 自检，结果单独保存在
`INTERPOSER_SELF_CHECK.json`，其中 `native_rust_runtime_tests_executed=false`。
这不能替代 Rust owner 的原生行为测试。

远端编译拦截器后，从被测 checkout 的 `codex-rs` 执行：

```bash
cc -shared -fPIC -O2 -Wall -Wextra -Werror \
  directory_fsync_fault.c -o directory_fsync_fault.so

LD_PRELOAD=/绝对路径/directory_fsync_fault.so \
  just test --locked -p codex-hepta-runtime \
  -E 'test(cell_split::tests::audit_directory_sync_error_)' \
  --run-ignored only

just test --locked -p codex-hepta-runtime
```

最终范围版本应有四项 EIO 测试；纯机械组合只有原三项。二者都必须分别记录
实际 source hash。`just fmt` 或 scoped lint 修改字节后，也须重新生成 manifest，
不能把此前结果移记到变化后的代码。当前未 commit、push，也没有运行远端任务。

## 直接参考

- [Linux fsync(2)](https://man7.org/linux/man-pages/man2/fsync.2.html)：目录项的显式同步要求及错误语义。
- [Linux open(2)](https://man7.org/linux/man-pages/man2/open.2.html)：读取、路径搜索权限和打开目录的边界。
- [tempfile persist](https://docs.rs/tempfile/latest/tempfile/struct.NamedTempFile.html#method.persist)：原子替换不自动同步目录。
