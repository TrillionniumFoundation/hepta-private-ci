# P2 最终独立复核与交付

结论：本轮接线和截止时间修复完成，已通过针对性测试、受影响 Agentd crate 门禁及规定的 fix/fmt。最终十四个源文件已逐字节取回并核对；相对固定 parent 实际修改十二个路径。

## 实际验证

| 阶段 | 结果 | 限定 |
| --- | --- | --- |
| V2 首次定向编译 | exit 101，731.631260 秒 | 测试模块导入未声明的 pretty_assertions，尚无测试执行 |
| V3 两处导入修复后的定向门禁 | 16/16 PASS，327 filtered；nextest 0.596 秒，命令 146.554808 秒 | 六项新增目标和原十项 Cell/generation 边界 |
| V3 Agentd 全 crate | 337/337 PASS，6 skipped；nextest 23.187 秒，命令 25.606395 秒 | 三项真实 native-terminal CLI 互操作也通过 |
| scoped just fix | exit 0，325.157154 秒 | 仅指定 codex-hepta-agentd |
| just fmt | exit 0，0.294598 秒 | 之后未运行 Rust 测试 |
| git diff --check | exit 0 | 最终只保留约定的十二路径变化 |

十六个定向测试属于全 crate 三百三十七个通过测试的子集，不能相加作为三百五十三个独立测试。原 V2 失败源、完整编译日志和退出码保留；修复只删除缺失依赖的测试断言导入，以及已不用的测试类型别名，没有新增 Cargo 依赖或改动候选逻辑。准备脚本另有一次 porcelain 首列被 strip 后引起的范围断言失败，已经按原始列复核，单独记录；该阶段没有 Rust 执行。

## 已核查的行为

实际 Cell checkpoint 改变 A/B 选择后，生产 State/runner 消费路径在真正 ContextCompiled 之后请求对应候选的签发材料，继续交给原有 activated-trust/current-owner/evidence 校验。旧候选、旧 context、provider 失败均无静默 fallback；预制 A 的兼容路径只在实际选择仍是 A 时成立。P1 的固定 scope、operation/template 绑定、过期与 pending/cold-recovery 边界保留。

截止转换先采 monotonic anchor，再采 wall clock，并向上取 wall 微秒、保留原向下取整的毫秒期限。测试验证采样暂停、采样过程中到期以及亚微秒边界不会扩张窗口。此检查保证迟到结果拒绝，不是对任意阻塞 host callback 的硬抢占保证。

## 源码和依赖身份

- 固定 parent：`0dda3165e9521e8198e5d3eb90fd42ddca2c6359`；tree：`5fe62ea9c43abe3fd7a847cd394094c0417adde6`。
- 执行前 V3 manifest SHA-256：`fb14b11769981c2136eb63fe420ae5f0ca59f89efc7e0ce0ce37e6b2d80e90a0`。
- 最终 `FINAL_SOURCE.json` SHA-256：`41c2f6cfbc94033848e78008cf3ea88d77ca06bb5a3e46d858daaa915ee0deb5`。
- 最终 patch：35,879 字节，SHA-256 `23f828ccfa475226981160568cdb486e05cc4c9a691829608215fa69f0b58079`。
- 当前 Agentd 的 Cargo.lock SHA-256：`957e772c84051ba0e663f0f7ea2947e65d5cbe93ef280de85db5f397a64dab1b`，Matrix SDK 0.20.1。

`final-source/` 的十四源共 241,178 字节。`intelligence_cell.rs` 与 neuron 的 `cell_population.rs` 在本轮没有变化，实际发布差分是其余十二路径。四个 Matrix 依赖文件及外层 docs/modules、apps/hepta-ui-shared 来源均已按同 parent 核对。

## CLI 前置的明确来源

本次全 crate 使用此前真实构建的 P1 CLI 作为 native-terminal 互操作前置，没有伪造路径，也没有宣称重建了 Matrix 0.20 CLI。该二进制为 1,456,851,760 字节，SHA-256 `e5fef817e6a4e65aeaa8134a706d78d5fc980c549ba98241b6ebd8d1812a96aa`；来源是 P1 V3、base `b6113f52681674272d70dad36bacda76f2aa50ab`，其原 Cargo.lock SHA-256 为 `7fb40fdd6a468b3fde0dd359b1740ffa945fcc8f2f5149e045102ed8cae2119a`，Matrix SDK 0.19.1。此边界在 CLI_FIXTURE 和 provenance 两个 receipt 中同时保留。

## 格式后静态复核

八个源文件在 fix/fmt 后改变字节。完整差分只包含布局、导入拆分/排序、尾逗号及单表达式的大括号；独立词法核对确认导入集合及其余有效 token 保持一致，忽略的括号/逗号差异已手工核读。该核对是静态佐证，不冒称 Rust AST 证明或格式后的重新测试。

Clippy 自动改动了约定范围以外 `compaction_checkpoint_host.rs` 的两处已有闭包。已保存 before/after/patch，恢复精确 parent 字节后再运行 fmt；这项无关变化不在最终差分。没有改动 shared target 中的旧 CLI，未清理其他任务缓存。

本轮关闭的是可安装 host 的真实消费者接线与相关功能缺陷。默认 binary 的 provider 配置、真实 scorer 的总体 V3 资格、Generator/Observer 签发和新增 holdout 验证仍不由这些测试证明。
