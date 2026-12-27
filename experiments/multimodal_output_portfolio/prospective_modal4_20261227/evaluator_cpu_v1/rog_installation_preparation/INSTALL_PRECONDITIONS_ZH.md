# N7 CPU 源安装：本地核对与前置条件

**本地静态核对通过；远端镜像与安装仍未闭合。** 当前按根指令暂停所有远端 START、轮询和重放。H 通道先后返回 `tunnel_client_not_connected` 与 `tunnel_client_not_seen`；这些错误不证明原操作从未执行。第 9 件 `SOURCE_BEFORE.json` 的原写入历史继续记为 UNKNOWN，同一 reconcile key 不变。

## 写入范围与完整性

安装唯一根为 `/home/qian-qi/work/ndu-modal4-prospective-evaluator-29c21622-cpu-v1`。持久化文件只有其 `frozen_source/`、`execution/` 与 `source_preparation_v1/` 三个子树；对已存在父目录仅作归属检查和目录同步。根目录创建使用 `exist_ok=False`，所有文件写入使用 `xb`。若原根已存在，安装器拒绝继续，不覆盖或合并旧输出。

| 项目 | 固定内容 |
|---|---|
| 科学源清单 | `d7047ebaa01349efbad659246ab19c67ad6830119765cb5173af2a6ec52c6b0a`；162 成员＋清单自身 |
| 执行器清单 | `1c156c943149982d9993ebcd9e45b5c04e21b593f470d634bdff9055d27d6505`；3 成员＋清单自身 |
| 完整候选 | 167 文件、1,577,141 原始字节；与原 `candidate_v2` 全部同字 |
| AST/compile-only | 科学源 121、执行器 2；另查安装器 1。没有执行生成的 code object |
| 安装器 | 15,085 B；`eac7f9fe7cc6c24009c870ff36f234e1033a9bd07eaa10a0f5614ffe6ca9d04f` |
| 唯一正常请求 | 629,201 B；`a3ccbd30d983ccf90e2f1a021434f30691e2f2315485c77e35b3b7cf55aad941`；尚未提交 |

安装器先核 gzip、完整包和两个清单的固定 SHA，再核全部成员的 UTF-8 原字、相对路径与精确命名空间。源码写入、file fsync 与目录同步后逐字回读；将全部实际源原文另封入 gzip 返回。成功分支包含 177 个文件，其中静态 ZIP 174 成员，逐成员流式核 SHA/CRC/EOF，并核 ZIP 整体身份。这里描述的是冻结源码行为，尚未作为实际安装成功证据。

## 执行与失败边界

唯一 key 为 `ndu-n7-cpu-source-only-29c21622-v1`；ROG 正常入口 `/usr/bin/python3 -I -B -u -c`，1 CPU、512 MiB、nice 15、180 秒外层，150 秒主体，CPU 90/100 秒。源码总量上限 4 MiB，静态 ZIP 上限 8 MiB。安装器只导入标准库；候选内容仅经 `ast.parse` 和 `compile`，没有 `exec`、`eval`、候选导入、网络、模型、native、窗口选择或目标调用。

准入失败发生在新根创建前时，错误留在原正常两流；创建之后的失败保留已写前缀并尝试写 `FAILURE.json`，主体超时也保留外层 30 秒收尾区间。失败不会触发自动重新安装。ROG 原科学 Python/NumPy 环境和 CPU/云历史证据均不修改。

## 安装前尚缺的事实

1. 正式 H 通道恢复后，只恢复 `ndu-cpu28-env-samepath-reconcile-29c21622-v1` 这一原操作。
2. 完整核回 CPU lock 与其 4 份 normal、5 份环境原件，全部保持原绝对路径、原字与 SHA。当前前 8 件已有成功写返回；第 9 件未知；lock 未经原 binary-write 循环提交，后续 reconcile 历史仍未定。
3. 安装器会重新完整读取这 10 件、核总计 1,358,324 B；未满足时在新 N7 根创建前拒绝。不得以本地副本代替实际 ROG 镜像成功。

## CPU 公共输入 31 文件仍未满足项

`CPU_BINDING.json`、`GPU_INPUT_MANIFEST.json`、`SOURCE_PUBLIC_MANIFEST.json` 加 28 份 observed 原件构成精确 31 文件目录。顺序固定为 P17 四行、P37 三行，每行 text/image/audio/video。旧 GPU 文件名是已冻结的公共观察 ABI，不表示 GPU 执行。

仍需根后续产生的实际 preparation plan identity、两份完整公共 manifest 原字及 SHA、28 个 observed 原字及来源/window 身份，以及实际 CPU 发布与一次执行授权。每条输入的 `source` 必须原样匹配 manifest descriptor，不能重写其原路径；staged `name` 另行指向唯一相对文件。模型、私有 descriptor/target、临时文件和 receipt 不进入此目录。当前模板 `inputs=[]`、`public_manifest=null`、`preparation_plan_identity=null`、`execution_authorized=false` 明确尚不可执行。

这些 31 文件是未来编码前置条件，不是本次纯源码安装的输入，也不应现在用占位成功值补齐。`prepare_public_plan`、选择窗口和实际 28 forwards 仍由根另行启动。

## 可复核原件

`LOCAL_INSTALLER_AUDIT.json` 保存 796 个本地文件身份/AST/请求一致性检查，全部通过；其 SHA 为 `63161bd3664ba12cf42bc4ee031c1ad8f83a0b25b0558f3504fb8884ca5b0e3e`。这些是静态检查，不能称为科学调用或远端安装验收。原通道失败链位于同级 `runtime_hia_cpu28_env_transport_rog_v1/CURRENT_BLOCKED_HANDOFF.json`；31 文件逐字段要求见该目录 `CPU_PUBLIC_STAGING_REQUIREMENTS.json`。
