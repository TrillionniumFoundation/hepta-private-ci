# 持久 MEM 完成帧的独立语义校验

日期：2026-12-23（America/New_York）。本次修复关闭一个有真实故障复现的运行边界问题：原 `NativePersistentRuntime` 对成功返回只核对 checkpoint 的形状与计数，未独立核对 WRITE/HOLD/READ/RESET 的完整状态和值。错误的保留值、有效位或读出因此可能被研究 SQLite owner 接受。

修复仍返回真实 native 产生的字节；Python 只计算合同要求的对照字节并作比较。它不代替原生核，不补造状态，不写 owner，也不把失败后的未知执行自动重试。HIA 源码、ABI 和 checkpoint schema 均未改动。

## 固定来源与最新分支关系

补丁针对七族源提交 `cbae9bf26407225452148539dc1cacf6b4ceea1c`。本目录加入 `c7828c267f05a406269b9a65d7851ec73241ce02` 所在的研究发布线；该线按固定提交及归档保存七族源码，根目录没有 `scripts/hepta_cells/`。

最新线的 `research/cell_system_audit_20261221/native_gate_pair/summaries/SOURCE_FREEZE.json` 仍固定以下原文件，因而本问题也适用于该连续资格实际使用的源码：

| 对象 | 身份 |
|---|---|
| 原 runtime Git blob | `828cd1e867d228f3a6353a70ae0acfd31a8aed7b` |
| 原 runtime SHA-256 | `b1e3b400fb569b6270b3dddf59545332d4125fa12a202879da5246519893806d` |
| 修复、格式化后的 runtime SHA-256 | `8960f46d9224e21d1bd5eb142fb4c2c1c60009ba7a6e157c7a3804c180d3546c` |
| 新语义测试 SHA-256 | `1b637ed3480a905f69163f086fae53cc5e715fbbdec379af5cf5670f3b5d4ca1` |

`persistent_frame_validation.patch` 包含两个文件的完整修改：runtime 与独立故障注入测试。补丁单独发布，不修改既有 gate-pair archive、源冻结、原 checker FAIL 或其后续 PASS。

## 故障与修复内容

原成功路径会接受值合法但语义错误的返回。例如空寄存器请求写入 17，native 返回相同 generation/epoch/revision/sequence、但保留值为 18；旧 wrapper 能解析该 checkpoint，元数据也相符，故会继续交给 owner。

新检查逐项约束命令 schema、操作码、保留字段、前驱 generation/epoch/revision、递增序号、目标 epoch、输入值范围和操作输入形状。随后比较整个返回帧，包括 present、保留向量、read_valid、read_epoch、读出向量和所有非读操作的零读出。occupied WRITE 等应拒绝命令若被 native 宣称成功，也会被拒绝。既有边界哨兵、输入不可变、拒绝时输出不可变检查保留。

测试含 12 类错误成功帧和 5 类非法命令伪成功。旧实现有 **16 个子例失败**；其中 stale sequence 原本已能拒绝，故不是 17 个新漏洞。正例覆盖宽度 1/5/64、Q24 正负端点、WRITE/HOLD/READ/RESET、空态读取和合法序号跳跃。

## 本次实际验证

最终源码格式化后，使用新取得的真实构建产物完整执行一次 `reproduce_all.py`。此前调试证据另行保留，未覆盖。

| 检查 | 观测结果 |
|---|---|
| 原固定 runtime + 新语义测试 | 3 个测试运行，16 个故障子例 FAIL；原错误放行得到复现 |
| 修复 runtime 的语义及原契约测试 | 7 个测试 PASS |
| 原独立整数 oracle 对真实 `.so` | 43 个边界 case，173 次调用；34 次拒绝均不写输出；完整帧逐字节相同 |
| 真实 SQLite owner live/cold/pending-kill/pending-cold | 四个独立进程退出 `0/0/79/0` |
| owner 正常及冷恢复 | live 10 次、cold 2 次 native 调用；历史与精确重放无新增调用 |
| 原生已返回、owner 未提交时退出 | 1 次真实调用后在原 `_settle` 入口 `os._exit(79)`；恢复不调用 native |
| 独立只读 owner 检查器 | 15 个已提交 intent、12 次已提交 native 调用、1 次无 receipt 的崩溃前调用；PASS |
| 真实原生返回后故意篡改首个保留值 | 1 次实际 WRITE；修复拒绝，owner 保留 pending、原状态与已预留预算，无自动重试 |
| 格式 gate | 实际 `just fmt`、`just fmt --check`、`git diff --check` 均 exit 0；Ruff 0.15.13，just 1.60.0 |

pending 调用在 owner 账本中的实际工作成本仍为 unknown，未被填成零。完整计数、执行参数和 stdout/stderr 见 `EXECUTION.json` 与归档内 `final-source-qualification/`；原 checker 不导入被测 owner/runtime，而是按保存帧及 SQLite 独立重算。

### 新编译与旧产物分别记录

最初资格先恢复历史归档的原库，明确记录为 retained build。随后在 rog 找到已准入的固定 B3 和源码，执行一次新的构建，进程 `1a2a163ea4e-d253-10309`，exit 0。新库已实际下载并用于最终全链资格。

| 对象 | 固定身份或实测值 |
|---|---|
| 编译器 source revision | `ef784f65c50bcc3c72ffffbb715caadcf0f96b44` |
| B3 SHA-256 | `8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a` |
| 原 `.hepta` 源码 SHA-256 | `9df23a852ad0cb081a8cadf2715e98cdee6f6932c098ec00e8412e5288694517` |
| 新 ELF object SHA-256 | `7ee91369e7d6ac51dde89dca5353bb0a9cdd3e8d99d23c8cc96fd87a519eb7ba` |
| 新 `.so` SHA-256 | `22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8` |
| 新 `.so` 大小 | 33,576 bytes；与历史库逐字节相同 |
| 新构建 wall | 127,649,015 ns；编译器实际 native 段 16,427,860 ns |

本修复改变宿主 transport 的校验；原 HIA 核未改，因此新库与旧库相同符合预期。构建的 source-file、compiler source 和恢复回执核对由原 `build.py` 执行，详细命令、构建回执及 host 进程记录保存在归档中。

## 复现与云 CPU 小包

`evidence.tar.xz` 为 92,780 bytes，SHA-256 为 `2d38152a591d17d16cd2f0116e075f3eb3b0b0d5d83dbdca227230dfbecaa71b`。其中 `FILES.json` 逐项列出全部 117 个原始文件的字节数与 SHA-256。可在新目录用 Python 的 `tarfile.extractall(..., filter="data")` 解包，随后逐一核对清单。不要覆盖任何已有执行目录。

从固定 `cbae9bf` 新 checkout 应用补丁；检查原 runtime 的上述 SHA 后执行：

```bash
git apply /path/to/persistent_frame_validation.patch
python3 -B /path/to/reproduce_all.py --repository /path/to/cbae_checkout --build /path/to/unpacked/new-build --output /path/to/new-qualification
```

脚本会重新构造原固定 runtime 的故障对照，运行修复测试、真实数值核、四进程 owner、独立 checker 和实际返回值篡改。它要求新 output 不存在。`new-build/` 包含此次新构建的库与回执；重新编译需另取上述固定 B3/source 并使用原 `build.py`，不能把这条资格命令称为编译。

`cloud-payload.tar.gz` 只有 **13,504 bytes**，SHA-256 `14a617ed6478be460b5006322b26ae69cc3b3452f2ee0a970bdf0c531b4db64d`。这是 Linux x86-64 CPU 小包，无 pip 依赖，含实际 transport 源码、新 `.so`、故障测试及逐文件 manifest：

```bash
python3 -B cloud_entry.py --output /tmp/hepta-persistent-result-new
```

入口运行 3 组故障注入测试和 **22 次实际 native 调用**，输出 `RESULT.json`、`TRACE.json`、`UNITTEST.txt`。本目录只包含该 payload 的本地资格结果；外部 Colab/Kaggle 的实际执行回执应另行附加，不能把小包存在当作云执行完成。云小包也不代替完整四进程 owner 资格。

## 闭合范围

此次闭合的是持久 MEM transport 的一个成功帧语义漏洞，以及针对该修复的真实构建、正常/错误路径和研究 owner 冷恢复资格。生产 Rust composite owner、共享 head 与 MEM 的完整事务关系、持续时长、学习收益、七族共同分化或 RSI 均不由这些检查推出。

最新 CTRL 研究仍需独立推进：c7828 中 joint-risk 的选择集均值 0.010728386 高于 strong stateful margin 的 0.010703933；E 为 0。精确 Uniform 后验的当前参考最多 8 步，尚非 512 步有界精度生产观察器。单独风险核的 262,148 次 native 调用证明其有限数值一致性，并未把 joint belief、MEM 和 Rust 产品 owner 接成完整闭环。这些未闭合问题不因本次功能修复而改为 PASS。
