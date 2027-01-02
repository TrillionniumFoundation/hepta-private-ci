# Candidate 034：scope033 与 HIA owner R5 的实际合并构建

本阶段已完成 **HOST 构建、独立字节码验证、一次同证书签名及实际 successor gate 验证**。版本为 `568766034`，包名为 `org.trillionnium.hepta.local`。本阶段手机操作为零，**034 尚未安装，尚无本版本手机端业务验收结果**。

本次组合共同基于实际 032 的两个已分别验证改动：`PublicDormantRecentRead` 的 scope discovery 修复，以及 `MainActivity.beginGeneralTask` 的 HIA scalar singleton owner 接入。HIA 接口仍为已实现的标量程序和固定 owner admission。

## 实际结果

| 项目 | 实测结果 |
| --- | --- |
| 原生产类替换 / 新增 HIA 类 | 2 / 11 个 |
| 原 JAR 条目保持相同 | 2,837 个 |
| 原类中修改 / 保留的方法 | 3 / 331 个 |
| 原类新增 helper / 新类方法数 | 1 / 33 个 |
| 原 APK 逻辑 payload 保持相同 | 51 / 54 个；只修改 manifest 版本、DEX、build identity |
| 实际构建命令 / 独立验证命令 | 11 / 6 项，全部成功 |
| 签名 | 原证书、一次签名；7 项命令成功，逻辑 payload 不变 |
| successor gate | 1 个实际 signed APK 正例、5 个错误 pin 或输入集合拒绝例 |
| 手机操作 | 0 |

签名 APK 位于 HOST：

`/home/qq/hepta-razr-7981e29f-unified034-r1/release568766034-r1/sign-r1/hepta-local-0.568766034.0-hcsn-local-bg.apk`

大小 `110240416` 字节，SHA-256 `d44366f7868c5c4689ac108cf4c5f6eaa2a4e0eca3d92bcf8f7205ccae63094f`。证书 SHA-256 `202d00f853589c753069189086e0c76cb308d11745c33e70200985e4de3129d5`。仓库保存最终源码与小型回执，不重复保存 APK、JAR、SDK 或密钥材料。

## 能力和验证边界

原 032 的 native 库、模型资产、8 个 prepared-input overlays，以及既有异步 scope、readonly lifecycle、deadline/watchdog 语义保持不变。构建后的 manifest 没有 INTERNET 权限。本阶段没有训练或编辑新权重，也没有新增 NPU/HMX 利用率或手机端模型能力测量。

这些结果不代表全量旧 LLM 已退役、HCSN 通用 foundation 已训练完成，或后台购物、机票、备忘录已完成。安装与业务验收须在原 032 资源回收结束后，使用保留 live idle、accessibility、操作锁、配置和选择项检查的升级流程另行执行。

## 最终源码与原始回执

`SOURCE-MANIFEST.json` 列出实际执行的 8 个 canonical 源文件。`evidence/` 保存未改写的 actual successor proof、gate qualification、method delta、HIA audit 与 signed result；完整 build、verification、signing input 的 HOST 路径与身份在 actual proof 中。

最终 verifier 位于 `source-verifier-r2/`。初次 method-only inventory 漏计两个零方法 `$1` synthetic marker 类，导致 verify-r1 拒绝。r2 对每个类显式输出类名与 SHA-256，保留原 331 个未变方法、3 个变更方法及 1 个新 helper 的检查。APK 没有因此改动，旧失败回执也没有改写。仓库只提交最终 verifier。

## 复现和清理依赖

执行根目录为 `/home/qq/hepta-razr-7981e29f-unified034-r1`；源码映射到 HOST 时保留本目录各 `source-*` 相对路径。已有目录是一次实际执行证据，禁止覆盖或重复签名。

原 033 contract 保持原字节，SHA-256 为 `fc5b910a315bc4d06eb65940f9a94a5390eda0dc5865b0e577ded9870d84a248`。它来自基线提交 `d65ef9d81a9192918d97a0eed21817002532c529` 的 `candidates/033/selected-history-scope-r2/product033-r2/source-r1/product033_contract.py`，执行时位于 HOST 根目录的 `parent033/source-r1/`。该历史文件不在本候选重复提交。

最终 gate 仍读取下列历史依赖，不能按旧版本号整目录删除：

- `/home/qq/hepta-razr-daf91a-20261231/release022/` 中由 027/028 工具链及 029→032 验证链绑定的源码、工具 pins、构建/验证/签名记录、生产 JAR/APK 与命令日志。
- `/home/qq/hepta-razr-d1b5e200-calculator032-recents-r1/` 中实际 scope033 donor、delivery、source reproduction、29-check regression 和 dependencies。
- `/home/qq/hepta-razr-d1b5e200-r8-hia-singleton-build-r3/` 中实际 HIA JAR、RESULT、14-file source snapshot、17 个命令回执与 method audit。
- 034 根目录的最终源码、build-r1、verify-r2、release568766034-r1、gate-qualification-r1，以及所绑定的公共 Android/JDK 工具。

清理须按实际通过的 gate 读取闭包逐文件判断；上述说明不是要求永久保留整棵目录，也不是删除清单。安装器还需要最终恢复 archive/verifier、实际 032 安装父链、当前配置和操作锁。重放 `verify_actual034(EXPECTED)` 是纯 HOST 读取，不创建控制器、不签名、不操作手机。
