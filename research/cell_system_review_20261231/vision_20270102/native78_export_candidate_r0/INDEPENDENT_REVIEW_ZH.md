# native78 借用单入口候选的独立静态复核

## 结论与边界

当前候选在本次静态复核范围内一致。原先发现的实际接口遗漏已经修复：`build_program_machine` 原来没有将 `parent_death_guard` 传给编译函数，控制末尾要求的链接进程守卫因此不能成立。新候选增加缺省为 `False` 的仅关键字参数、原值转发，并由新控制显式传入 `True`；保留旧守卫实现和原有收尾断言。它修复的是源码中可确认的后继阻断，不应改写原失败运行的首因。

本复核没有导入编译器、运行汇编、生成机器码、链接或加载动态库，没有执行 78 个数值调用，也没有触发工作流。作者保存的 67 项及 71 项纯检查结果未在本次重复运行。当前结论不能替代新编译器或新导出合同的实际资格。

主线 R4 已被选为本轮有限 native78 的后继路线：沿用原编译器和原 Core，把完整 ELF 合同明确限定为 10 个既有 scalar helper 加 `f0`，借用入口表仍只有 `f0 / 21073`。这可以完成原有限面板的独立资格，不要求先落实本目录的新单导出 profile。本目录保留为未来确有“完整 ELF 只导出 f0”要求时的静态备选。两份合同不能互相替换证书。

## 本次实际读取与核验

本次对冻结 manifest 的 12 个载荷逐一核长与 SHA256，独立解析两个补丁的全部 13 个 hunk，将它们仅作为数据应用到保存的原始源码副本。上下文、原文件与全部三个修改后文件的长度、SHA256、Git blob 均精确相符。没有运行作者的补丁生成程序。

| 对象 | 当前候选 SHA256 |
| --- | --- |
| `CANDIDATE_MANIFEST.json` | `eb628839d56591b13e67efa36b14dd55628f92ead5720700b510efb4a5254ce7` |
| 编译器补丁 | `0cd5e8b7530fcd1b4d53ebe3a2e0dd964527eb2e975af4fc8ff8e0ba92daafe2` |
| 控制补丁 | `5ee1bd8a358083af64e403b56647ab42eb455ddbbc0e97a5287a39f5bdedabe1` |
| 修改后 `hia_native_byte_abi.py` | `8bcd6e7c9189f3fe21e5672ecb4cef8ef0f9071019e9fa31f4a7170705e47de9` |
| 修改后 `hia_program_native.py` | `047fda2ebd6854b7717a495b4dff8681adcaa80872f43e2a361bcd840f7d7f31` |
| 修改后 `compile_stage.py` | `6f51a5eb8292ccf7dc62714c51d3bb187efb691e393edd95255a7c3bfed882c4` |

完整机器可读记录见 `INDEPENDENT_REVIEW.json`。该记录绑定的是本次复核前的 delivery manifest；作者后续增加独立复核文档的载荷清单不改变上述冻结源码。

## 空导出边界与旧调用兼容

新 profile 的准入需要同时满足：精确字符串身份、一个不可变借用入口项、非 nominal 程序、文档显式包含类型为 list 的空 `exports`。缺省省略字段、非空 scalar 列表、空借用表、多借用入口和其他 profile 身份均不能走这个新合同。新门之后原有名称、长度、参数类型、借用参数数量与返回类型校验保持原 AST；它没有把一个外部名称直接当成合格入口。

未选择新 profile 时，原来“空借用表直接返回”和“非空借用表不得扩展任意显式 scalar/nominal 合同”的分支保持原行为。已选择 byte wrapper owner 时，新 profile 明确拒绝，不能降级到未获资格的宿主实现；旧 profile 仍走原 owner 接口。

生成后再次比较实际 public symbol 集合与唯一借用名称。编译阶段由镜像精确 profile 身份恢复新选择，重新生成并比较完整镜像；对象检查与最终共享 ELF 导出检查保留。未知 profile 不能借此升级为新合同。

这是对缺省调用路径的静态兼容判断。两个编译器源文件已经改变，现有实现摘要会反映新身份；不能据此沿用旧编译器产物或旧执行资格。

## 原程序身份、派生输入与进程守卫

控制在调用 assembler 之前核原 62,809 字节源的长度、SHA256 和首行，只在该固定首行后插入 10 字节的 `exports()` 指令。独立核验得到 62,819 字节派生源及 manifest 中的精确 SHA256；删除这 10 字节可逐字恢复原件。

这保留科学函数正文，但改变公开导出合同、输入与 canonical 身份。文档应使用“原件保留、派生输入有新身份”，不能写成整个程序身份不变。控制保存派生输入及来源说明，再让原 assembler/verifier 创建对象；没有修改已验证对象内部状态。

AST 对照确认 `_Emitter`、`HIAProgramMachine`、`_implementation_hash`、`_run_logged` 未变。新增 build 参数的缺省值是 `False`，到 compile 的参数值未重写；新控制调用为 `True`。原控制对真实 `process_guard` 的检查完整保留。这里只确认参数链和检查可达，不能由静态源码预先保证某次 Linux 运行或清理成功。

## 与固定主线 R4 的关系

本次另从固定提交 `47fdfaeba6d0ded3531f61427654b7a1766bfb77` 独立读取并核验：

- [R4 compile_stage.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47fdfaeba6d0ded3531f61427654b7a1766bfb77/research/cell_system_review_20261231/gaussian_prior_native78_github_r1/source/compile_stage.py)，blob `79bb3ce4450d7c916596fb56ed144a665eeaadb9`。
- [R4 原静态复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47fdfaeba6d0ded3531f61427654b7a1766bfb77/research/cell_system_review_20261231/gaussian_prior_native78_r4_review/NATIVE78_R4_ROOT_STATIC_REVIEW_R0.json)，blob `198d891bfd52683605170669d376b0fef5a12916`。

R4 使用公开 `verify → emit → compile` 路径，直接传 `parent_death_guard=True`，明确要求 object 与 shared ELF 的 11 项完整集合，编译器调用计划为 assemble 1、build 0、emit 2、compile 1、verify 6。它没有选择本目录的新 profile，也没有在编译中改写原 Core。对 11 个符号的资格不能证明单符号合同，但它没有放开到任意导出。

作者另对 R3→R4 的全部控制差异和 54 个最终载荷做了精确重建，详见同目录 `R4_RECONCILIATION.json`。本独立复核没有重复该全部控制重建，不能把作者的 45 个不变、6 个变更、3 个新增统计算成第二次完整核验。

上述固定静态记录的状态仍为 `source-review-passed-not-executed`。它不能说明当前是否存在活跃 Actions 运行，也不能作为新的原生执行成功证据。当前路线后续应由 owner 对已存在的真实 R4 运行核对唯一身份、原面板输出、完整链接及资源收尾，再决定是否闭合有限 native78；本目录不再为相同面板追加一次科学执行。
