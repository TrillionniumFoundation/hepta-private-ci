# Gaussian 原运行失败与后继修复核对

日期：2027-01-02。本记录接续固定 `56d7be57950f247f11f6acd432ed72382296673b` 的[发布增量快照](PUBLICATION_DELTA_ZH.md)。快照反映当时已读取文稿；以下结论来自随后完整取得的原 GitHub Actions 归档。两次原运行都失败，不能继续把它们记作尚未启动，也不能把原件上传成功记作资格通过。

## 1. 已核验的两份原件

| 项目 | native78 R3 | migration48 / 52 |
| --- | --- | --- |
| 原 run | [53306869636](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53306869636) | [53306869735](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53306869735) |
| attempt | 1 | 1 |
| job | 165085002050 | 165085002842 |
| 控制 commit | 1123f069fb3cdad4713ba4300fa17ca32bd7518b | 1123f069fb3cdad4713ba4300fa17ca32bd7518b |
| Artifact ID | 18470455336 | 18471100916 |
| ZIP 字节 | 31,660,167 | 18,261,577 |
| ZIP 成员 | 830 | 76 |
| 解压内容字节 | 31,357,923 | 82,925,371 |
| 实际测试或 native 结果 | native 0 | selected tests 0 |

native78 ZIP 的 SHA-256 为 `0a04c4e99a698e9a0f7eee2724f99a78811fc0a816a439d7d438229d3e6fa817`。migration48 ZIP 的 SHA-256 为 `b36f3f10fcec2391dcb787b4bb5274a875de1f7720782d82bd0fd7ad73bd6d8a`。两个 ZIP 均完整读取，各成员通过 EOF/CRC 校验并计算身份。原件下载和只读核对不增加科学实验或资格执行次数；没有执行归档中的脚本。

native78 另核对827项 artifact payload、51份发布 capsule 文件、52份冻结输入、250份官方编译器源码及7份原控制命令。migration48 的输入、fmt_initial 末态和 scoped_fix 失败末态各含完整48源，逐一核对长度、SHA-256 和 Git blob；7项命令记录与各自完整 stdout/stderr 摘要一致。

## 2. native78：首错属于导出接口契约

首个实际错误在冻结 `source/compile_stage.py:71`：

    program.scalar_entrypoints == frozenset()

断言失败消息为 `only explicit borrowed export`。原编译阶段记录 assemble 和 verify 各进入、返回一次；build、emit、compile、VM、native loader、链接和 native 调用全部为零。不能称为78项数值失败，也没有新 ELF 可用于下一个阶段。

原源码身份已与 GitHub 固定版本复核：[compile_stage.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1123f069fb3cdad4713ba4300fa17ca32bd7518b/research/cell_system_review_20261231/gaussian_prior_native78_github_r0/source/compile_stage.py)，以及 Hepta 编译器 `dc7c2d68440cc030426054e19665b6f20a85290a` 的 [hia_program.py](https://github.com/TrillionniumFoundation/Hepta/blob/dc7c2d68440cc030426054e19665b6f20a85290a/hepta/hia_program.py)。

继续审查发现，给源码增加空 `exports()` 不能单独解决此问题：该固定版本的 borrowed-buffer ABI 明确拒绝含 `exports` 字段的程序，包括空列表。删除原断言也会暴露原合同未允许的标量 helper。曾考虑的单独空导出修法已撤回，尚未作为候选运行。后继需要有明确来源与完整导出检查的编译器接口或新的显式 profile；它必须保留只有 f0 的 borrowed 导出、21073字节的固定缓冲区合同和原拒绝条件的适用范围。

最外层 held_service.identity 报错不是首个数值或编译原因。原服务记录确认 main_pidfd_exited=true、原 cgroup 已移除且为空、stop 返回0、systemd scope 已关闭，终态为 retained_failure。整个资格没有成功，但这不等于原服务还在运行。

## 3. migration48：fix 删除了测试需要的重导出

原执行命令为：

    just fix -p codex-hepta-neuron --locked --offline --no-default-features

其 recipe 实际为 cargo clippy --fix --tests --allow-dirty，返回101。原格式化末态仍包含父模块对 GaussianPredecessorObservationV2 的重导出；scoped_fix 的完整 patch 删除该行，随后 origin tests 的导入报 E0432。枚举仍在私有 view 模块中。编译器建议的相似名称属于另一个枚举，不能机械替换。

7项登记命令中，版本检查、fmt_initial 和 metadata 成功，scoped_fix 失败。fmt_final、fmt_check、scoped_clippy、build_library、list_selected 和 selected_tests 没有启动回执。scoped_fix 自身确实进行了编译；“未到达 build_library”不表示整个过程没有编译工作。

协议包含25项原兼容测试、27项新结构测试，共52个互不重复身份。选定测试执行、通过、断言失败数均为0；尚无实际 nextest listing，不能推算其忽略或筛选数量。HIA调用、真实 prior 数值迁移、下一任务收益和生产采用均无新增结果。

原 outer 返回1、accepted=false；7个原命令组均已关闭和回收，外层 cgroup_closed 与 cgroup_observed_empty 为true。descendant_escape_isolation_qualified 为false，不能把原组关闭记录扩展为任意后代逃逸的隔离证明。

## 4. 已形成的最小 Rust 后继候选

[最小候选](../gaussian_migration_featureless48_reexport_candidate_r1/README_ZH.md)在原运行实际 fmt_initial 末态上只加一行：

    #[cfg(test)]
    pub(crate) use view::GaussianPredecessorObservationV2;

唯一父 capsule 的 SHA-256 是 `cdf5742535f5947b49d2d2869c6926da755b7e4f3c137bb9963d2524f1b7b442`。父文件 Git blob 为 `b1b16bfdb8b6ca8f68e06d8136f56d6ddbbd7f87`，候选为 `72a35420f82f5a4bbd0d59fe83a393c7ecbe95a7`；补丁371字节，实际源码净增加13字节。

完整48源的引用核对表明，该名称在定义模块外仅由父模块重导出和 origin tests 使用。52项测试中44项定义在 capsule，另外8项已按原固定树身份补读其源文件。补丁没有抑制 lint、扩大模块可见性、删除测试或放宽资源条件；其余47源和原11份不可变上下文保持。

根代理另核对全部四个被清单引用的候选文件身份，并逐字确认移除这一属性行即可还原父像。静态 patch 检查成功。候选目前只证明已针对首个编译问题构造了可审阅修改；还需要原顺序的 fix、fmt、clippy、构建、实际 listing、同一测试 ELF 的52项无重试执行与完整原件保管。

新执行必须有自己的源、控制、操作和结果身份，原失败保留。不能复用旧操作键制造“原运行成功”，也不能把该一行修改静态成立当作整个迁移链已经闭合。

## 5. 对当前 Cell 开发次序的影响

这两个失败把下一步收敛到具体接口和构建门。Gaussian 的已有19源组合与51条 prior reference 结果仍各自有效；它们不补出这两次未执行的 native 或迁移结果。先完成固定导出接口和测试作用域修复，再继续真实参数迁移、原 owner 写入、冷恢复、下一不同任务使用和全费用评价。状态、模型、控制、执行记录必须分别有可追溯身份。

本记录和候选属于当前研究分支，未改变原生产源码、冻结 capsule、原资格结果或部署状态。
