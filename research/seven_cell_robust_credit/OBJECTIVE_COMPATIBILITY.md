# 主干目标材料候选与本分支的合入边界

[主干两次编译证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/66837aac10f5fd6a76637a49de41470673195461/research/cell_system_review_20261227/validation/canonical_objective) · [清点](main_66837aac_index.json) · [结果](objective_compatibility.json) · [逐片段核对](objective_compatibility.mjs) · [本分支的三输入决策](DECISION_SOURCES.md)

**先接通宿主保存的目标材料和时限，再验证两个决策入口。** 这份候选从 ObjectiveRuntime 交付已经发布并读回的目标、准入配置和上下文，读取当前提示词注册表并枚举候选。它还为准备阶段加入原目标的剩余时限。它本身没有提供完整的模型、推理、学习和独立评估服务。

主干从 74e9f8c2 到 66837aac 改动八个路径，净增五个。逐路径核对后清点为 21575 条、361724612 字节。两个编译归档分别有 38 和 39 个普通文件。在内存中核对归档的字节数、SHA-256、gzip 校验、tar 头和两个 FINAL.patch 的独立摘要。将每份补丁精确应用到各自记录的 9f1ae428 基线文本，17 份输出均逐项匹配归档的文件字节数和摘要。没有运行归档内的程序。

- 第一轮编译日志两处 E0432，两个测试文件都引用了未声明的 pretty_assertions。第二轮 E0433，prompt_runtime_registry_tests.rs 中仍有断言使用 AuthorityPosture。两轮退出码 101，执行测试数都是零，各自依赖清单在编译前后逐字节相同。
- 逐文件比较，第二轮仅改了这两个测试文件。从第一轮删去两条 pretty_assertions 导入，并再删去一条 AuthorityPosture 导入，会逐字节得到第二轮。结果表中的 expectedFiles 是仅移除前两条导入、保留最后一条导入的预期 17 份文件身份。它不表示第三轮曾编译，后续实际提交需另行比对。
- 本分支对照固定为 375a46bb。七个纯新增文件在此提交中均不存在。十个已有文件中四个保持不变，另六个已经改动。第二轮补丁中修改既有文件的 30 段旧文本，有 18 段逐行唯一出现，12 段不再原样出现，零段出现多次。这是定位移植工作的文本统计，未尝试忽略空白或自动三方合并，不能等同于 12 个独立逻辑冲突。

|已有改动的文件|原文唯一出现|原文缺失|
|---|---:|---:|
|intelligence_ingress.rs|2|1|
|intelligence_product.rs|1|0|
|intelligence_product_runner.rs|2|6|
|intelligence_product_tests.rs|0|3|
|lib.rs|2|1|
|state.rs|5|1|

## 哪些语义要一起保留

1. [调用入口](../../codex-rs/hepta-agentd/src/intelligence_ingress.rs)已有由宿主选定的已提交状态路径。候选要给 build 传入已验证的目标材料。所有实际实现和测试夹具都要同步签名，决策来源绑定失败时不能悄悄换回其他候选。
2. [运行器](../../codex-rs/hepta-agentd/src/intelligence_product_runner.rs)负责 V3 多作用域、主体、运行和代次检查，并允许被选候选的独立评价。把剩余时限贯穿构造、等待和返回，仍要保留全部作用域一致、真实检查点、候选身份和评估拒绝测试。原文唯一出现也需要编译和语义复核。
3. [状态入口](../../codex-rs/hepta-agentd/src/state.rs)负责当前已准入版本、提示词根目录和真实调度链。需在同一运行上检验启动后提示词版本推进、执行前过期、返回前过期、不同主体和重开后的日志连续性。不能把目标材料当成发布或采用权限。

可用导出的 compatibility 函数重新检查。前两个参数分别为两份归档中文件基名到原始字节字符串的映射，接着是固定基线和本分支两个按完整路径索引的映射。未存在文件用 null。字节字符串按 Latin-1 一字节一字符读取，不改变换行。最后一个参数是对这些原始字节返回小写十六进制 SHA-256 的函数。检查器验证旧上下文、重建结果和两个修正之间的精确差异。工作只涉及源码审查，没有把未通过编译的候选覆盖到运行树。
