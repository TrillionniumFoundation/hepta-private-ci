# 正式 HIA 标量执行到原 032 任务预算：HOST 因果接线 r2

## 已经验证的结果

本候选实际调用固定 Hepta 提交 `d5d9b688768c22c5e19cb7756da96386085afb51` 的原 `assemble_program`、`verify_program` 和 `execute_program`。程序返回值选择一个事先给定的初始预算，再通过 Java 适配器进入实际 032 JAR 中未修改的 `GeneralAppTaskIntent.parse(owner, budget)` 和 `TaskAuthorization.parseForGeneralApp(owner)`。

这是 HOST 上的真实程序执行和真实消费者参数对照。手机 App 尚未执行 HIA；没有发起任务、改 APK、调用手机、执行发出的 AArch64 对象或模型推理。

实际作业 `1a2d48c5fdf-5600-3f4f` 成功退出，原终态为 exit 0、durable。原始 `qualification-r1/RESULT.json` 为 20982 字节，SHA256 `0276473cdb7e400e08d7f5160c9f79936e3932dbbf5ed57c362a9e41ce0d1073`。`ABI-RESULT.json` 为 7839 字节，SHA256 `d39d7959c746f46844c66c36c82532ecc2ec2e552906102ba7705dee1c9f0196`，22 项检查、13 项预期拒绝通过。所有实际 stdout/stderr、正式 Core 执行报告和生成的绑定保留在 `actual-host/qualification-r1/`；它们是原字节副本。

三个对照使用同一 owner、同一授权候选顺序、同一 10 分钟初始上限及同一参数 `[0]`：

| 程序 | 正式计算 | 原解释器实际返回 | 实际 032 消费者预算 | 实际任务轮数 |
| --- | --- | ---: | ---: | ---: |
| A | `int.add.wrap(seed, 0)` | 0 | `standard_5m_20r`，300000 ms | 20 |
| B | `int.add.wrap(seed, 1)` | 1 | `extended_10m_40r`，600000 ms | 40 |
| C | `int.mul.wrap(seed, 1)` | 0 | `standard_5m_20r`，300000 ms | 20 |

三个 Core 的 SHA256 各不相同。A 与 C 的实际 intent SHA256 相同，B 不同；三个 owner 和工具授权 SHA256 保持相同。这同时验证了“返回值改变导致参数改变”与“程序不同但返回值相同则参数相同”。预算不是按程序哈希选出的常量。各原解释器报告均为 4 steps，资源计数全部为 0。

## 正式语言与应用 ABI 的边界

输入仍是上游正式 `hia-asm.v2` / Core v8，示例在 `fixtures-r2/{A,B,C}.hia`。没有新增购物、机票、点击或记事的 HIA opcode。

`hepta.android.hia-authorized-initial-budget-index.v1` 是独立的应用结果 ABI：一个真实无符号返回值，作为调用方明确授权的原预算候选数组的索引。当前只允许原产品已有的两个预算 ID。候选的时长与轮数均不能超过给定上限；索引越界直接拒绝，不截断、不取模、不回退。它只选择尚未启动任务的初始预算，不续期或修改任何当前 lease。

程序执行前，原 Android scalar emitter 会验证 Core 属于其已有支持范围：Core v8、单函数、单基本块、0–6 个 unsigned 参数、一个 unsigned 返回值、无 effects，仅 const 与 wrap add/sub/mul，最多 64 个 op。随后使用上游原解释器执行同一 canonical Core，限制为 128 steps、0 heap bytes、call depth 1。当前因果样例和参数边界测试使用 u32；不能据此声称已单独验证全部 u8/u64 组合。

请求中的 owner、目标 installation SHA、授权候选及 ceiling 不是 HIA 程序的产物。测试目标 SHA 是全 `1` 的合成值，不是任何实际手机 App 的安装身份，不能拿样例请求启动手机任务。

## 可复用的接线位置

| 文件 / 原接口 | 当前作用 | 已有实际证据 |
| --- | --- | --- |
| `source-r2/execute_hia_budget.py` | 原编译器验证、原解释器执行、真实返回值映射、生成固定绑定 | 三个原 Core 执行报告及 ABI 拒绝测试 |
| `source-r2/java/.../HiaBoundOwnerAdmission.java` | 固定已审产物身份、原 owner、原 typed intent 与授权；保留原 General App start 通道 | 对真实 032 JAR 编译及调用 parse |
| `GeneralAppSession.start(selected, owner, permissionStart, budget, originalAttempt)` | 原 UI 所选工作资料 App 的任务入口 | 适配器编译准确签名；本轮没有调用此 handoff |
| `GeneralAppLeasedStemState` / `GeneralAppHtpOwnerLoop` | 原实际任务、原 owner 线程、原 deadline 与 tensor/dispatch/effect 生命周期 | 实际 032 JAR 的只读 javap，见 HOST baseline032-htp316；本候选不创建或替代这些对象 |
| `NotallyOwnerGrammar` / 固定 `HiaTensorGate` | notes 文本意图 grammar 与固定 tensor gate | 两者都不是任意 HIA 源程序入口 |

一般 App 的 `GeneralAppTaskIntent` 是原 owner 文本与预算的 typed admission；它不等于 HTP316 notes 的数值轨迹或本地模型参数。notes 的标题、正文、保存重开要求仍由原消费者解释；本桥没有把 HIA 算术值改造成 notes 内容或模型理解。HTP316 的实际 event、原任务 deadline、原 owner、scope/receipt/cleanup 仍须由现有手机系统产生。当前候选没有替换 NPU/GPU 后端，也没有为任何模型添加新能力。

实际 032 JAR：8368658 字节，SHA256 `185f8321ce35b252e9f5163237f61330c987753ce71f7c282b68a1efc0e97378`。完整工具路径、工具与输入 SHA、真实 argv 位于原 `RESULT.json` 和 `actual-host/HOST-ARGV.json`。公开运行源码用参数接收 JAR / JDK 路径。

## 仍需闭合的手机接入

1. 本 r2 使用 HOST 的上游 Python 解释器，结果通过每程序生成的 Java 绑定传入 typed consumer。已安装手机 App 内尚没有这个动态 HIA 执行入口，发出的 AArch64 ELF 对象也没有被加载执行。下一小步应为经过正式 Core 验证的同一标量子集增加可在 App 中执行的绑定或小执行器，再对照原解释器；不能把当前构建绑定称为手机执行完成。
2. 实际 UI 接入必须把原用户授权的 budget ceiling / 候选交给 admission。当前 HOST 请求中的 ceiling 是测试输入；外部 JSON 自称授权不能成为手机权限来源。Java handoff 接线时应独立收取并约束真实原 UI 上限，不能仅信任生成的预算 ID。
3. 原用户选择、原 `GeneralAppPermissionPreparation.Start`、`GeneralAppStartAttempt`、运行时模型配置、虚拟屏 owner、未完成任务与 cleanup gate 继续使用原通道。必须待原手机 owner 完整释放后，由根代理在新鲜身份和完整 idle 条件下安排集成试验。本包没有提供绕过这些检查的执行器。
4. 成功运行算术预算选择不等于 HIA 理解购物/机票/备忘录，也不等于 HCSN foundation/RSI 已训练完成。

`HiaBoundOwnerAdmission` 是复用 r1 的固定产物接收层；它自己的 `evidence().hia_program_executed=false` 指该 Java 层没有执行 HIA。本 r2 的 `BINDING.json` 分别记录 `hia_program_executed_on_host=true` 与 `hia_program_executed_in_app=false`，不得将前者改作 App 执行回执。

## 运行与拒绝验证

本包附带固定提交的 40 个所需上游模块/文档闭包，不是完整 Hepta 仓库。`formal-d5d9b688/SOURCE-MANIFEST.json` 逐项保存提交、Git blob、原 URL、字节数及 SHA256。未修改这些上游文件。

在提供精确 032 JAR、Android 编译 stub 与 JDK 后，可在新的输出目录复核 HOST 因果链：

```bash
python3 -B source-r2/run_causal_host.py \
  --baseline-jar /absolute/path/hepta-032-classes.jar \
  --android-jar /absolute/path/android.jar \
  --jdk-bin /absolute/path/jdk/bin \
  --output /absolute/path/new-hia-host-check
```

拒绝覆盖实际 unsigned 下溢/上溢/参数数量、不允许 bool、越界返回、wrap 下溢不被夹为合法索引、候选超过上限、重复候选、伪造结果字段、外来结果 ABI、effects 与单候选越权。非法结果不会发布 typed candidate 目录。原失败路径不改为成功，不自动重试任务。

## 证据与归档

`SOURCE-MANIFEST.json` 是实际 HOST 源清单的原字节；`DELIVERY-MANIFEST.json` 是此交付包的另外一份封装清单。`actual-host/` 为原件，不更改其内部绝对路径。编译工具、Android SDK、完整产品 JAR 与 APK 不复制入包。r1 sidecar-only 结果仍独立保存，r2 没有覆盖或提升它的资格。

上游来源：<https://github.com/TrillionniumFoundation/Hepta/tree/d5d9b688768c22c5e19cb7756da96386085afb51>。
