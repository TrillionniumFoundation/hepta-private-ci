# Sequence cache V4：首次工程门的实际失败与修复依据

本记录只解释已执行的工程门，不把准备源码当作验收通过。

## 实际任务

- 固定科学/产品源码：`f6c34307bdd884b577783bac6e5617779eaaaae9`，tree `d0f02b1772c101b8aea870df5e1fe3b1b362dfce`。
- 工程触发提交：`6da03ecd4a1cb331b45d001d4962c39b4e23fddb`。
- GitHub Actions run `50304023397` / job `155165001753`，artifact `17237429060`。
- 原始 ZIP：971966 B，SHA256 `6ad30b2799308dd0b1c26cce1cfd0cf09eaacabeb0cb5bd2548f6ab775b4d99e`，Git blob `0a7558d3cb94d946f83e0da9add74f48aff1accd`。

完整 ZIP 已实际接收并读取全部 187 个 regular member，展开 3667037 B。182 个 gate 成员的清单与每文件 bytes/SHA256/Git 全部吻合；另五件为安装和 workflow 原件，其中两份 workflow JSON 的校验值与原 sha256 文件一致。完整原件保存在同目录 ZIP；`ROOT_RECEPTION_V3.json` 保存逐件身份。

## 发生了什么

原命令是 `just test --locked -p codex-hepta-infer-core -p codex-hepta-infer-worker-host`。其原回执记录耗时 973.2382440567017 秒，退出码 101；owned process group 已消失，没有宣称测试已通过。随后 fix 与 fmt 都未启动，JUnit 原件不存在。

原 stderr 的最后一个编译错误位于 `hepta-fleet/src/module_catalog.rs:15`：

```rust
const CANONICAL_MODULES_JSON: &str = include_str!("../../../docs/modules/MODULES.json");
```

编译器报告该文件不存在。此依赖由 worker-host 的正常依赖闭包进入；稀疏检出没有带入编译期所需的 `docs/modules/MODULES.json`。因此，这轮没有运行到缓存行为测试。该原件不能证明缓存逻辑正确，也不能将失败归因为缓存算法。

原 stderr 为 115693 B，SHA256 `84468409483368fecef5ab34f8105c03613853cb4f65d78047bb6e0fc304a542`，Git blob `dd8dafbfe752c7d8d308d0452d36b11d70349710`。完整执行回执为 72993 B，SHA256 `b37d16051463b6e800b4af4cf422cbb163c554a2e582a467a8ecf41e40a6535c`，Git blob `c82005ea5936887f481c8bb47475588dcae90831`。两件都已包含于完整 ZIP。

## 下一次工程门的精确修复

保留同一产品源码和原测试、fix、fmt 预算；将上述编译期 JSON 与引用它的模块纳入源码身份清单和正常 sparse checkout。新工程 helper、workflow、RUN 与独立审阅都必须绑定修改后的输入闭包。真实 Agentd observed-fit 双 crate 门也需要该依赖，不能沿用缺文件版本。

只有新门产生完整终态、实际测试/JUnit、fix/fmt 及对应源码原件后，才能改变工程验收状态。本记录没有新测试、模型 forward、RNG、VM/native 或科学重放。

## 原件接收过程的边界

接收器曾错误假设 receipt 位于 ZIP 根目录，以及所有成员共享 gate 前缀；实际五件外层 workflow/setup 原件使该假设失败。随后又发现 workflow 校验文件使用原 runner 绝对路径；最终只按实际固定路径前缀对应归档中的原件，完成全部校验。这些是数据读取器的修正，原 ZIP、失败 CI 和原科学源码均未改变。

第一次本地下载链接在 15:40:18 UTC 到期；刷新正常 GitHub artifact connector 的临时链接后接收成功。临时签名 URL 和私有下载描述符不进入仓库。

状态：`engineering_gate_passed=false`；`tests_executed_to_completion=false`；`production_authority=false`。
