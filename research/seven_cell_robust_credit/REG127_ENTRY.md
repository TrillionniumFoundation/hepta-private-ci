# 普通命令行、显式配置和签名测试各能启动什么

[主干源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-agentd) · [研究源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/93cf27ec7fe467fc7dae2840d9791a9fdb5e4bb3/codex-rs/hepta-agentd) · [按文件核对](reg127_entry.py) · [主干位置](reg127_baseline.json) · [研究位置](reg127_candidate.json)

**这两个快照的默认 Agentd 命令行都无法自行走完目标、学习、独立评价、下一任务使用和冷恢复。** 2026 年 12 月 28 日 13:49 UTC 再次核对主干为 a09f6a41，研究分支 codex-rs 子树为 ab87d5f02570dba8c1ce3901ff7e3648a93699dc。两边 main.rs 的 SHA-256 都是 00f3134561b2f5773c1f114fba897e369db9f2c4f28192086596a37bf93ba319。运行时和配置不同。下文只讨论这两个版本、这个二进制的启动路径以及点名的配置方法。外部代码调用库构造其他服务另论。

## 配置逐层核对

|步骤|主干|研究分支|实际后果|
|---|---|---|---|
|从环境构造配置|从 load 取得默认空槽，只补充检索模式|相同，另有空的 learning_runtime|入口没有从普通请求数据安装所有者|
|解析命令行和设置字段|可附信任、检查点、目标配置、效果宿主、证据恢复、智能运行器与可塑性描述符|相同|八种配置调用的字段并集不包含调用输入提供方、产品策略宿主、共享终端或可选目标观察者。研究分支也没有安装学习执行通道|
|智能运行器|所查启动路径无研究分支的配对检查|run 开始时要求运行器和调用来源同有或同无|即使三项智能运行器参数全部合法且此前配置成功，研究版也因缺 provider 返回 agentd.intelligence.startup.invocation_provider_required。未传这三项只说明通过配对检查，不能推出具备智能调用|
|共享终端|必须匹配身份、已有策略宿主及同一学习写入端|相同|未配置共有终端时就没有相应的后台所有者。可塑性描述符写的是另一字段|
|目标发布|可选目标观察与正式调用分开|正式调用还接收已发布目标材料|缺观察者会跳过该观察，不能把它计成所有目标都无法编译。编译、准入、执行与真正取得训练标签是不同事件|
|启动学习|所查配置与运行时没有该学习通道|只在 take_learning_runtime 取得所有者后才启动 learning-owner|研究版已有明确接线位置。默认命令行不能从未安装的通道取得学习句柄|

可参照研究树的 [main.rs](../../codex-rs/hepta-agentd/src/main.rs)、[config.rs](../../codex-rs/hepta-agentd/src/config.rs)、[启动检查](../../codex-rs/hepta-agentd/src/runtime.rs) 和 [目标发布](../../codex-rs/hepta-agentd/src/objective_runtime.rs)。构造函数、方法直接写入的字段以及每个关键调用所在的行号均在两份 JSON 内。检查器在取出文件后先核对内容摘要，再验证这次人工核实的函数顺序与写入。对原文件在内存里分别制造 6 项和 10 项变更，绕开文件摘要只做结构检查，全部被识别。两台机器的检查输出一致。它是版本特定的回归检查，遇到结构变化需重读代码，不能充当一般 Rust 控制流分析。没有把主干上缺少同名检查推断为允许成功执行。

## 哪些工作已在宿主中实测

[实际两轮学习](AGENTD.md)、[选择后评价](COMMITTED_RUN.md)、[在发布目标上绑定](BRIDGE_RUN.md)和[外部标签的预测](FORECAST_SAMPLE_RUN.md)涉及不同的调用层次。

1. [测试宿主](../../codex-rs/hepta-agentd/tests/support/native_capture_driver_host.rs)在启动前显式生成同一生成代次的策略所有者与共享终端，并给调用者一次安装机会。研究版[配置测试](../../codex-rs/hepta-agentd/tests/learning_runtime.rs)提供原始通道。[拟合准备](../../codex-rs/hepta-agentd/tests/support/learning_fit_setup.rs)的另一条路径直接从共享终端安装学习驱动，检查重复安装会失败，并以受控模型和两种指定动作覆盖表格训练。真实运行器调用和受控响应同时存在。
2. 发布目标的工厂需要运行时独立取得每次 RunStart 对应的已授权资源、Cell 阶段及评价端口。直接用命令行运行器替代这份资源无法完成调用。推荐让受信任宿主在启动前把运行器和工厂作为一组绑定，沿用 with_published_committed_intelligence_v1。普通请求不能提交自己的评分器或部署凭证。
3. [面板宿主](../../codex-rs/hepta-agentd/src/learning_panel_host.rs)从同一共享终端取得核验者，拆分经验、数据集、训练、评价、提案、选择六个端点。C 的实际使用另走见证和确认路径。六个端点不自动构成独立机构，默认没有阶段适配器。下一步应让宿主在启动前一次性完成所需组合，保持来源、代次、写入端和评价资源的检查。拒绝不完整配置，不应放宽配对或复用一份人为答案。
4. 即使装配好所有者，仍需单独确认[严格训练的动作覆盖](TERMINAL_RUN.md)。真实被选动作不提供专用弃权标识的样本，不能在缺值处造标签。预测同一动作的后果可以单独训练和评价。要比较替代动作，须先取得允许观察的不同动作及独立结果。

## 复核

在本报告对应研究提交中运行第一组命令。第二组以实际取出的主干 Agentd 目录为输入。两个目录都只读，无需启动服务或取得任何真实签名权限。

~~~bash
set -eo pipefail
python3 -B reg127_entry.py candidate | cmp - reg127_candidate.json
python3 -B reg127_entry.py baseline "$BASELINE_AGENTD" | cmp - reg127_baseline.json
~~~
