# 对主线 R4 的固定增量调和

本节固定在 `hepta-private-ci` 提交 `47fdfaeba6d0ded3531f61427654b7a1766bfb77`。仅读四件指定原源、R3 已核原 capsule 及一件原 ELF 回执合同源；不执行其中程序、不调用编译器、不派发或重试。直接来源和完整身份见 `R4_RECONCILIATION.json`。

## R4 已解决什么

主线 `gaussian_prior_native78_github_r1` 已把原入口误解和父进程守卫参数遗漏一并做成有明确身份的新控制。它保留原 dc7 编译器、原 62,809 bytes Core、原 reference、原 78 调用面板与资源预算，使用现成的公开 `verify_program → emit_program_machine → compile_program_machine(parent_death_guard=True)`，把计划中的 build 调用改为 0，其他计数仍为 assemble 1、emit 2、compile 1、verify 6。

R4 把 scalar 白名单冻结为原源码静态推导出的 10 个 helper，完整 object/shared ELF 白名单固定为这 10 个名字加 f0，共 11 项；borrowed manifest 仍只有 `(("f0",21073),)`，有限数值面板仍只调用 f0。控制和保存件 reader 同时核完整 ELF 导出、borrowed 表、原值身份与真实 guarded linker receipt。它没有简单删除断言，也没有允许任意多余导出。

另直接核原 dc7 的 `elf_shared_abi.py`：检查通过后返回的 `dynamic_exports` 确为排序 list，`source_exports_rechecked` 确为 True，字段存在且类型吻合 R4 断言。原 program 的 normalization report 同样给出排序 scalar 列表。该检查不等于已经生成或检验新的 ELF。

本次按原 ZIP 成员边界读取 51 件 R3 published capsule，把全部 1,666 行 R3→R4 diff 作为数据逐 hunk 核对并应用到内存副本。所有上下文精确匹配；新 manifest 的全部 postimage 长度/hash 通过；恢复的 compile 脚本和 continuation 说明与固定 GitHub 原件逐字相等。结果为 54 件新 capsule：45 件原文件字节不变、6 件更新、3 件新增。资源、stage 上限、面板 counts、held-service、launch 和 native loop 均不变。这里核的是 patch/capsule，不冒称独立核了其 root review 所列全部 61 个公共载体。

## 与本目录候选的边界

| 项目 | 主线 R4 | 本目录显式 profile 候选 |
| --- | --- | --- |
| 编译器 | 原 dc7，不改 | dc7 的两个源文件新增合同，需新身份和资格 |
| Core | 原字节与原缺省 exports | 原件保留；派生输入插入 `exports()`，有新身份 |
| 完整 ELF 白名单 | 固定 11 项：10 helper + f0 | 精确只有 f0 |
| borrowed manifest | 只有 f0 / 21073 | 只有 f0 / 21073 |
| link guard | 现成公开 compile 显式 True | build 新增原值转发，由控制传 True |
| 已有证据 | 固定控制与 static review | 两次纯 helper/AST 检查，67/71 项 |

因此 R4 是对**原编译器现有 ABI 的有界控制合同修订**，可以作为原78有限 f0 面板的较短后继路线；它不是“ELF 只导出 f0”合同的等价实现。当前工作已选择既有 R4 作为 finite native78 后继，以独立新协议和实际回执完成资格；本目录的新 profile 保留为静态备选，待确有单导出需求再另立资格，不为同一个 78 面板启动第二条科学执行。如果未来目标必须是只导出 f0，则不能把 R4 的 11 导出资格转述成该目标已经完成。

固定 `NATIVE78_R4_ROOT_STATIC_REVIEW_R0.json` 的状态明确为 `source-review-passed-not-executed`，其新增 compiler/native 调用为 0。这四件固定源码没有提供新的 R4 原执行回执。本次没有做 Actions 全部 run/job 枚举，故不能仅由这些文档推断观察时刻绝对没有活跃 R4 run；实际派发前仍需由原 owner 核对原 run，避免重复计算。

R4 说明正确指出，R3 上层的次级成功终态检查失败不能单独证明清理完成。本目录另外已对原 artifact 的 service、pidfd、held cgroup 与 stop 记录做直接机械核验，确认 R3 以 retained_failure 清理关闭。这两种证据层级并不冲突。
