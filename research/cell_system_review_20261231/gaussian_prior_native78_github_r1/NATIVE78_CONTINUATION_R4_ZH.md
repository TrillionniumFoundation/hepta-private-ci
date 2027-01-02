# Gaussian prior native78：R4 最小控制修订

## 当前状态和原失败

本文件对应独立 R4 候选，尚未导入候选、调用官方编译器、执行 VM/native、派发服务或更新仓库 ref。原 R3 的失败、原参考 R2 的成功与独立保存件验收分别保留。R4 不是原 R3 的自动重试。

R3 首次原 run 53306869636 / attempt 1 的 compile stage 在检查 `program.scalar_entrypoints == frozenset()` 时返回失败。原调用记录是 assemble entered/return 各 1、verify entered/return 各 1；build、emit、compile、VM 和 native 为 0。随后 held-service 的成功终态检查拒绝属于次级错误，不能据此补称原 scope 已完成清理。

完整原 artifact 为 18470455336，31,660,167 B，SHA-256 `0a04c4e99a698e9a0f7eee2724f99a78811fc0a816a439d7d438229d3e6fa817`。本修订的 before 来自该原 artifact 中完整的 51 件 published capsule；不以工作目录猜测其原字节。

## 一、固定 Core 的精确导出合同

Core 仍为原 62,809 B、Git `44e83c6b1d1ce78e4edf05e9810537a7901f6cf3`、SHA-256 `6f6b4d84bd01bfda69a81ae510f16760b555b2dd39d61cce921502df711053c4`。它没有 `exports(...)` 指令。固定 dc7 的 `VerifiedProgram.scalar_entrypoints` 因而按参数和返回值是否全部属于 SCALARS 推导入口，不依据函数名字、effects 或调用可达性排除 helper。

精确 10 个标量入口为：

```text
add64
gm_history_valid
gm_sum_valid
gm_term
gp_div_normal
mish_log32_shrjam_r46_v1
mul64
multiply_high
pack64
shrjam
```

唯一显式 borrowed 导出为 `(("f0", 21073),)`，它的 Core 签名为 `readbuf, mutbuf, mutbuf -> u32`，有效形状仍是输入 21,072 B、输出 17,648 B、work 0 B。共同 foreign extent 仍为 21,073。

官方 emitter 将上述 10 个标量入口与 borrowed f0 一并放入 object/shared ELF；故完整 ELF 导出必须恰为这 11 个名字，不能声称“ELF 只导出 f0”。实际有限面板仍只调用 f0。原 loader 的 f0-only signature 验证其载入地址，并不等于完整 ELF 的导出清点；R4 在正式 object/ELF receipt 和保存件中分别核验完整集合。

不会在 Core 中新增 `exports()` 来隐藏 helper。固定 borrowed ABI normalization 对带 exports 字段的 Core 有独立拒绝，这种改法也会改变已固定的科学字节。

## 二、官方 API 分解与受保护链接

固定官方 `build_program_machine` 不接收 `parent_death_guard`，且调用 `compile_program_machine` 时不会传递该值。后者默认 false。原 R3 同时要求两份 link command 包含 `linux-pdeathsig-sigkill-exec-v1`；仅修正 scalar 集合仍不能满足这个检查。该问题是源码发现，原 R3 没有执行到链接。

R4 明确调用以下官方序列：

```python
checked = program_module.verify_program(program)
image = native.emit_program_machine(
    checked, foreign_buffer_exports=(("f0", 21073),))
receipt = native.compile_program_machine(
    image, program=checked, output=artifact, kind="shared",
    linker=protocol["linker"]["path"], command_log=commands,
    parent_death_guard=True)
```

这保留便捷入口原有的 verify → emit → compile 路径；没有静态资源资格选项被删去，原调用该选项本来就是 None。compile 内部仍重新发射并严格比较 machine image。目标、GNU ld、link flags、ELF inspection、create-only publication、原源码与工具后验检查均由同一个固定官方实现完成。新增参数只启用官方现成的父进程退出保护，不修改工具链源、不 monkeypatch、不绕过 guard。

| 官方函数 | R3 计划 | R4 计划 | R4 精确依据 |
|---|---:|---:|---|
| assemble_program | 1 | 1 | 原 Core assembly |
| build_program_machine | 1 | 0 | 便捷入口被显式序列替代，profile 仍记录并拒绝任何意外进入 |
| emit_program_machine | 2 | 2 | 显式一次；compile 内部重发射一次 |
| compile_program_machine | 1 | 1 | 官方 shared 编译入口 |
| verify_program | 6 | 6 | assemble 1；report 与 normalization 各 1；显式 verify 1；两次 emit 各 1 |

调用计数是 R4 的待执行验收条件，不是已经发生的编译成绩。编译阶段 VM/native loader 必须为 0。

原两份 GNU ld 命令的完整 stdout/stderr、completed/returncode0、保护 profile 检查保持。新增实际 receipt 的 `parent_death_guarded_linker is True`、borrowed 表、完整 11 导出与 `binary_inventory.source_exports_rechecked is True` 检查，不删除任何原成功判据。保存件 reader 也核对这些原回执及同一完整 ELF 身份。

## 三、允许的控制差分

原 51 件中，仅 6 条路径发生变化：

- `source/compile_stage.py`：精确入口合同、官方 API 分解和受保护链接回执。
- `source/review_saved.py`：核对同一入口/API/链接合同；原 78 条逐记录完整 buffer、redzone、repeat 与拒绝判据不变。
- `ci/prepare_actions.py`：R4 身份；将已冻结 compile contract/counts 放入 runtime protocol。
- `ci/ci_common.py`：仅 workflow、capsule 与独立 R4 工作目录身份。
- `CONTROL_PLAN_R1.json`：仅 compiler.expected_call_counts 的 build 1→0，及新增 entry_contract。
- `CONTROL_MANIFEST_R1.json`：刷新真实长度/SHA，保留既有 bootstrap 所需文件名及 schema。

另加 R4 协议、本说明与来源索引。原 R3 协议、说明和来源文件逐字保留，作为历史快照；它们的空 scalar/build1 描述不是本轮有效合同。有效合同由 `NATIVE78_PROTOCOL_R4.json`、本说明和实际绑定的 CONTROL_PLAN 决定。

`ci/held_service.py`、`ci/launch_actions.py`、`ci/collect_artifact.py`、全部 prototype、4 件 inputs、native_stage、stage_runtime、case_io、call_layout 和 reference loader 全部逐字保持。外层监督、失败保管和成功终态判据不变。

## 四、科学输入、资源与保管范围

只消费已独立接受的原 reference artifact 18464952305：完整 406 成员、15,401,880 B 展开字节、每成员名称/长度/SHA/CRC，及原 9,002,077 B inner ZIP 均严格核验。actions 下载提示不是验收依据。不重新计算 reference，不生成或改变任何预期值。

面板仍为 78 = 51 standard + 13 repeat + 12 ABI + 2 adjacency；结果划分为 28 success、38 Core refusal、12 ABI refusal。12 ABI 包含 extent/null/overflow/alias 各 3。所有完整 backing、32 B redzones、拒绝不写入和 13 次独立 repeat 比较保持。

资源保持原 compile 180/190 CPU、2 GiB AS、300 s 内墙钟/315 s 外门；native 60/65 CPU、512 MiB AS、90/120 s；saved reader 30/35 CPU、512 MiB AS、60/70 s。Controller、TasksMax、cgroup、磁盘/原件上限及 Actions 20 分钟门全部不变，详细数值仍在同源协议。

R4 只准备独立的首次新身份。原 R3 不重跑、不改写；原参考成功不授 native、B3、Rust、owner、模型采用或迁移安装资格。只有本轮完整原 run/job/artifact、正式编译/78 调用、保存件 reader 与原终态保管全部满足后，才可声明这一有限 hosted-direct 门完成。

## 固定源码依据

- Hepta revision：`dc7c2d68440cc030426054e19665b6f20a85290a`。
- `hia_program.py`：Git `6656756e67180e75079c9fa3fbb2590010397d25`。
- `hia_program_native.py`：Git `21d8e71df98315ed5a9e33170db78ba23dbb6eed`。
- `hia_agent_assembly.py`：Git `defb53d6ea71e4dd73a3bcfec2dc9cab89acdff3`。
- `hia_native_byte_abi.py`：Git `1c5e935b9544f824b1f589c36d34c8bf8a3aadce`。
- 原独立源码审查：`a14c7f46d57d6c75ee89c68356bcc7e78516921c`；机械事实索引 `1e69d714d21bc59ac2fa5c3eee1966e5a21e2190`。

以上依据均已按原固定 Git 对象全文读取；没有用一次新编译或采样结果代替源码解释。

