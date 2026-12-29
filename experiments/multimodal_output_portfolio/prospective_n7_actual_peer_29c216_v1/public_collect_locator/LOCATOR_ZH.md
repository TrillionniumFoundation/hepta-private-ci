# 已定位正式释放计划需要的 ROG public collect RESULT

## 可直接只读核验的路径

ROG：

`/home/qian-qi/work/ndu-modal4-prospective-evaluator-93254713-recovery-v1/public_transport_v1/collect/RESULT.json`

完整 **62069 B**，SHA256 **`6883a6bac8338d32f80b73a8217c071d1f84e7df1e7da72acb2788dce9829842`**。

这是已保存实际绑定中明确给出的路径，不是根据目录命名推测。root 可先 `h_file_info` 核当前身份，再 `binary_read`（offset0、limit65536）完整取得这一份公开元数据。两者都是对既有原件的只读核验，不需要再次运输或重新 collect。本审阅者没有发 H，也没有把本地路径定位宣称为本轮重新观察过的远端文件状态。

## 两份实际绑定交叉证据

1. `public_cpu28_actual_v1/independent_readback/UPSTREAM_BINDING.json`，32600 B / `7c03ee5e04e073e9eeeefa60dd81521919422c888150d1056e6e3d72e6b4c3bc`。其 `window_collect.result` 给出上述 ROG 路径、62069 B 和完整 SHA；`window_collect.original_root` 仍保留原 desktop collect 根。CPU 独立读回的实际 RESULT 又精确绑定整份 UPSTREAM_BINDING，而非仅一个摘要位。
2. `public_n7_io_v3/interface_qualification_v1/RESULT.json`，57013 B / `3ecd8b1a1e58674d11e237b38b85bfadc3c70ba846b621e68d8586f5bfaa7256`。其 `upstream.window.result` 对同一 ROG 路径、长度和 SHA 完全相等；该原结果明确完整 checkpoint/window/CPU provenance 通过且新 model/encoder/codec/generate/score/target 调用为0。

本包保存上述公开原件及严格路径投影。未读取 F32、媒体、权重、目标 descriptor、payload 或 private packet；UPSTREAM 中出现的是这些公开文件与 commitment 的元数据 pins。

## Desktop 原件及运输链

原 desktop 文件：

`/home/qian-qi/HeptaRuntimeTasks/ndu-modal4-prospective-windows-29c21622-20261226-v2/root_continuation_93254713_v1/window_recovery_v1/first_collect/RESULT.json`

同样是62069 B / `6883a6ba…`。本团队原保存的 `COLLECT_PROOF.original.json`（2163 B / `bed4f283568a496352c40d006bd916585a1af9922ffbe3e26248940f5d6a147f`）给出这一确切路径。对应实际 collect 为 `1a2b88c4c2a-49c7-49e`，原 key `ndu-prospective-seven-collect-recovery-native-link-93254713-v1`。

UPSTREAM 还保留 ROG 的 collect archive、receipt、四正常原件和运输收据路径。原归档185136 B / `cc71c3872f4587b6c8882b533086d91a38b28fd6b3e5ad048865109fcc774c85`；receipt 的 `archive.members['RESULT.json']` 又独立给出相同完整 RESULT pin。无需为本次定位重复读取完整归档。

## 现成 FREEZE_OPERATOR 的六个参数

构建器仍为7128 B / `304af779d46813a0f7c83423fe7f6ab694f3efb8893447893bedf4a27af79d2b`，与上一全文审查原字一致；本轮只用 AST 提取字段，没有执行任何被审函数。

| 顶层 stdin 字段 | 当前可用性 |
|---|---|
| `new_G_R_complete` | 已知：52756 B 完整新 G/R 最终准入，远端 pin 见本包 JSON |
| `scoring_source` | 已知：S V2 完整 root 与 manifest `b5d505…` |
| `scoring_source_review` | 已知：6079 B / `ce1065e3…` 独立 review 的准确 ROG 路径 |
| `scoring_source_qualification` | 已知：17569 B / `8860e1f9…` 实际零科学资格结果 |
| `source_collect_metadata` | **本轮已闭合准确 ROG 路径和完整 pin** |
| `operator_source_review` | 四源码的 V3 独立 review 原字、长度与 SHA 已有；公开快照未给其已安装 ROG 文件路径。不能猜路径，需 root 采用已核同字原件或显式放置这一份公开审查文件 |

构建器还固定读取 `/home/qian-qi/work/ndu-n7-target-operator-source-review-93254713-v3/MANIFEST.json` 和四份 review source，以及新 G/R 的原 REGISTRATION。它检查 collect 原结果 passed、七个 windows、ordinal 和完整旧窗口根，写入正式 RELEASE_PLAN 后才生成运行时 source manifest。上述输入不能用 projection 或手写摘要代替。

## 正式版本状态与协同

本次公开文件名范围仍只有 `public_target_controls_review_v3` 及其已发表副本；未找到新公开 `RELEASE_PLAN.json`、formal `SOURCE_INSTALL_RESULT.json`、gate/assembly/T/S 的实际 REQUEST/START/RESULT。V3 的 MANIFEST 仍明确 formal_release_plan_frozen=false。该结论仅覆盖所读公开快照，不排除外部正在准备或未公开的远端工作。

因此本包只填 source_collect_metadata 定位与候选 input 引用，不创建新 T/S、不赋予运行权限、不发新 key。root 在实际准备前应先接收外部最新同 root/key 状态，避免并行重复。上一包 source_collect_metadata 的 ROG path 为 null 是当时观察状态，保持原包不改；本包作为独立后续补充关闭该项。

## Root 随后已完成唯一远端原字读回

定位发出后，root 已对同一 ROG 文件完成 H 身份确认及完整 binary read：62069 B、完整 SHA、EOF 均通过，原件保存于 `root_new7_public_window_copy_v1/{READ.original.json,RESULT.original.json,ROOT_READBACK.json}`。本包收录其小型 ROOT_READBACK 原字与精确身份；没有重复远端调用、没有重新运输、没有新 process 或目标读取。这一具体 blocker 现已闭合，后续正式构建可直接使用上述 `source_collect_metadata` pin。
