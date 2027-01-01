# Hepta 568766029：携程异步只读作用域修复、封包和安装入口

本目录保存真实 028 → 029 功能增量的构建源码、独立校验、签名结果和安装入口资格。手机操作由主操作线程另行执行；这里的成功结论限定为 HOST 构建、签名、输入契约和安装入口验证，不把 HOST 回归等同于携程业务完成。

## 修复边界

真实 E1 携程执行已进入后台业务，随后在截图异步回调的 `CalendarGrant → CurrentTask → Request` 活性检查中触发 `HCSN_SEARCH_REQUEST_RETIRED_OR_CHANGED`。异步只读回调运行于非 owner 线程，旧的 `requireScope()` 把线程限定和其它活性条件捆在同一入口。

029 将只读活性检查与 owner 线程上的状态修改检查分开。取消、当前对象保留、运行时、owner、显示、generation、目标、授权、checkpoint、期限以及资源活性条件仍保留；发布和三种 claim 状态修改仍要求 owner 线程。精确 donor 和真实队列回归来自相邻的 `async_read_scope` 交付，构建会重新读取其固定原件。

完整实际 028 JAR 是唯一父包，SHA-256 为 `adb6870d8e958b13e21aeeb444abb83a55a722dae7784d81a99d0a20fd6f8314`。只覆盖三个条目：

- `GeneralAppHcsnSearchProposal$Request.class`
- `GeneralAppHcsnSearchProposal$Proposal.class`
- `GeneralAppSearchOrigin.class`

另外 2,825 个 class 条目逐字相同。028 的 MainActivity 五条说明文字保留，MainActivity class SHA-256 仍为 `685bb49fe960db60db9e9dd3134ea476ddc6c46b94a73cdd22efc756ccc4dd16`。独立实际字节码比较确认 7 个既有方法变化、3 个新增方法、96 个既有方法语义不变，保留实际父包中后续加入的 8 个 prepared-input 路由方法。测试平台 fakes 未进入生产 JAR。

## 真实构建与签名

`evidence/build/BUILD-RESULT.json` 和 `evidence/verify/VERIFICATION.json` 分别保存真实构建和独立验证。原严格 ABI、accessor、Android JSON ABI、DEX 和 native HIA 检查全部通过，豁免数量为 0。独立验证另行运行真实方法检查器，并重新读取父包、候选包的编译 manifest。

APK 仅有 `AndroidManifest.xml`、`classes.dex`、`assets/hepta-build-identity.json` 三个逻辑 payload 改变，其余 51 个 payload 逐字不变，包含权重、native 库、QNN/DSP 载荷、HIA 和依赖 DEX。Manifest 语义变化仅为 versionCode/versionName。继承的完整源码来源记录保持原样；新方法 overlay 单独记入 `incremental029`，不宣称已恢复全部源代码。

| 产物 | 字节数 | SHA-256 |
|---|---:|---|
| 实际 unsigned029 APK | 110193705 | `3e658e8f4b7d3098c1a2437765a603702a3f9e4c0d9d0a0b13fb6ef8c67b983e` |
| 实际 signed029 APK | 110207648 | `6ebcc7a230780d3477c1f94565c68c01d211fcb4c9077f3379d9445b355fd1f4` |
| BUILD-RESULT | 209616 | `d45a5d30a23098a953bf72283194adb160efad191d9c12227e565c576cdf075b` |
| 独立 VERIFICATION | 219511 | `4bf02208109129e71e08c37e796830656be3d11eb8ca23a69325f43c4220f48f` |
| 实际签名 RESULT | 4157 | `9d936c7c117039d8afac5fe1053121e34f0154725de4452aea6b66ad76e0d7f8` |

签名调用仅一次，仍使用既有 certificate SHA-256 `202d00f853589c753069189086e0c76cb308d11745c33e70200985e4de3129d5`。签名前后应用 payload 相等；没有导出凭据，也没有设备操作。大型 APK/JAR 和完整 JSON ABI 报告保留在结果中逐项固定的 HOST 原路径。

## 安装入口与新 controller 的关联

`controller_factory_functional_gate029.py` 提供只读 `verify_actual029(request)`，输入恰为 build_result、sign_result、signing_input、signed_apk 四个完整 ref。它重新联结固定的构建、方法、payload、签名原件，返回 `functional_scope`，不沿用 028 的 UI-only 结论。签名验证字段明确标注为原真实 signer 命令记录，没有伪称再次运行 apksigner。

安装入口保留 27 个旧 helper 的源码和原 Runner 流程。原共享 operation lock、boot/双用户 UID/包身份、当前 GPU 配置与携程 user10 选择、前后 preferences/accessibility、主副屏 census 和单次原子安装 intent 仍生效。首行增加 `INSTRUMENTATION-UNKNOWN-CLEANUP.json` 硬锁；文件、目录、坏符号链接均拒绝，检查错误不会放行，没有解锁开关。

安装历史联结实际 028 安装以及 E1 ordinary release 的两次独立 absence 观察。E1 原 goal=false 和原错误完整保留；历史释放不替代安装时的新鲜 idle 检查。HOST 资格实际完成 110 项检查、72 项预期拒绝，另有一次真实 `--check-only` 通过，未触发 ADB 或安装。完整待执行参数位于 `INSTALL-PREPARATION-RESULT.json`；实际设备安装和后续业务结果另行归档。

## 文件来源与重放范围

`PUBLICATION-MANIFEST.json` 逐项列出从 AI MAX 原路径取回的 41 个原文件及其真实字节/hash；manifest 自身是第 42 个归档成员。每个原件均在本地按 HOST pin 核验，未修改。`SOURCE-SUPPLEMENT.json` 标记本地准备脚本、精确补丁和解析过的输入上下文，解析上下文不冒充原始证据字节。

这些脚本使用冻结的 HOST 工具链与证据绝对路径，重放必须保留同一依赖链或显式建立新的、经核验的输入契约；本目录不声称可脱离那些依赖独立构建。通用自然语言/HIA 程序入口、全部 App 任务和新的通用 foundation/RSI 能力仍需单独完成与验证。
