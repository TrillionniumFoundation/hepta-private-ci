# 034 Notes：从真实任务提取原始 effect episode

本目录是 HOST 端的证据提取适配器。它复用已经发布的 B1 extractor 和现有 `phone_training_contract.py`，不训练模型、不调用手机、不改变已安装 APK、不授权部署。034 的新任务是否通过，仍由真实手机回执及原有完整 consumer 决定。

## 已实际验证

`qualification-r1/RESULT.json` 的 9 项检查已通过。读取了原 B1 capture 目录，重新核对 195 条 JNI receipt、12 个候选、5 个独立 effect、4 个 owner commit 和 336 个 readout F32 输出；重新提取的 candidates/effects 与已发布 B1 dataset 完全一致。对新的身份参数化入口进行同一 B1 回归，输出也完全一致。原 B1 collector 的失败记录保持原样。

同时直接读取实际 signed034 APK（SHA-256 `d44366f7868c5c4689ac108cf4c5f6eaa2a4e0eca3d92bcf8f7205ccae63094f`），核实下列内容与 B1 完全相同：

| APK 内容 | 字节数 | SHA-256 |
|---|---:|---|
| `assets/hcsn/leased-stem/leased-stem-java-f64.bin` | 151768 | `101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6` |
| `assets/hcsn/leased-stem/phone-readout-edited.f32le` | 7952 | `936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929` |
| `lib/arm64-v8a/libhepta_leased316_htp.so` | 229560 | `5851dac0ceecef1f16d76c3607632ce5f35ddb07f128bd63794b671e724646ca` |

这里的 ABI 是 neutral input32 → state316f64 → features71 → 28×71 F32 readout。316 是 recurrent state 的标量数量；并非模型参数数量。它不等同于 GPU 路线的 state64 / head28×33。

该结果不表示 N1/N2 已执行，不构成新的硬件精度或性能测量。当前验证仍明确记录 `actual034_episodes_extracted=0` 和 `actual034_consumer_replay_tested=false`。

## 新 capture 的最小命令

在 root 已完成一个真实 034 Notes 任务并冻结其 capture `RESULT.json` 后，使用真实路径和实际 SHA；输出目录必须不存在：

```sh
/usr/bin/python3 -I -B \
  /home/qq/hepta-razr-7981e29f-unified034-r1/readout034-compat-r1/extract_actual034.py \
  --capture-result /ABSOLUTE/ACTUAL/entry-TIMESTAMP-capture/RESULT.json \
  --capture-sha256 ACTUAL_CAPTURE_RESULT_SHA256 \
  --out /ABSOLUTE/NEW/N1-extracted
```

N2 使用另一条真实任务和另一份已完成 capture，输出到另一全新目录。N2 的任务、workflow、model run 和原始 effect 来源必须独立，不能把 N1 的候选行拆成 heldout。N2 可沿用原 Notes grammar，使用独立标题 `Hepta034-7981e29f-N2` 和正文 `本机NPU后台验收。编号7981e29f034N2。`。这里给出的文本不表示 N2 已执行或已有标签。

入口先检查原 capture 完成状态、STATE-AFTER、034 product binding、Notes/NPU profile、实际任务和 scope，再逐字节核对全部 `app_observation.general.files` 对应原件。随后调用冻结的原 034 Notes driver，纯 HOST 重放完整 business consumer，要求结果与 capture 中原结果完全相同。重放期间审计钩子禁止新进程、网络和文件修改。

然后复用 canonical B1 的 dispatch → 独立原始 AX effect → owner state commit 联结及 readout 位级重放。仅 9 个历史身份字面量被明确替换为当前回执中的 VD、Android task、PID/TID、deadline、target UID。没有改标签、阈值、检查、返回结果或 sample count。原 12 候选/5 effect/4 commit/195 JNI 形状保持严格；不同形状会拒绝，需另行审查真实原因。

## 输出与训练边界

成功时产生 `EPISODE.json`、`EDITOR-INPUTS.partial.json`、`NATIVE-ORIGINAL-INDEX.json`、`RESULT.json`。原未执行候选坐标保留 `None` 和 false mask；不能把观察、未调用的 CREATE、工具 Back 或 terminal FINISH 变成监督标签。完整 316 个 recurrent state 值并未从现有回执提供，报告保留 `full_recurrent_state_available=false`。

partial inputs 中 `protection`、`validation`、`max_stored_update_norm` 保留 `null`。入口不会扩充 `SourceAuthority`。N1/N2 提取成功后仍须独立审查原始来源，再在可信调用方明确批准 extract digests、划分训练/heldout 并指定保护策略和储存 F32 更新预算，才能调用已存在的 `compile_readout_request(...)`。该 API 输出原 editor 支持的 frozen scalar-F32 request；现有 `tools/propose_edit.py` 继续负责 checked edit。这里没有运行 fitter，也没有生成候选权重。

`archive_member` 沿用原 dataset 字段名，仅作为稳定逻辑成员标识；本入口不声称生成了新的 tar 归档。

## 原始来源与保留闭包

- Canonical extractor：`TrillionniumFoundation/hepta-private-ci`，commit `d65ef9d81a9192918d97a0eed21817002532c529`，路径 `tools/hcsn/mobile_razr_20261227/phone_readout_editor/qualification/scalar-f32-admission-r2/reference/extract_leased316_b1.py`，32551 B，SHA-256 `8295b55c00e9cbec39ee41e2358d53d3561faab52252deaf830e5dfd2a70b195`。
- 已发布实际 B1 episode：同 commit 下 `phone_readout_editor/qualification/scalar-f32-admission-r2/inputs/EPISODE.json`，94238 B，SHA-256 `11122f4b8d24ad8348dbae1c72a62163c55a3a9a72057b2f5923b930808eb0d6`。
- 现有 contract：`/home/qq/hepta-razr-7981e29f-npu-grouped-r1/phone_training_contract.py`，17547 B，SHA-256 `f4f4a671325c35a0e22e12a619839d12a68ba86ca80b2a761c58ab2b8f13a9a4`。
- 034 Notes driver：`controller-business034-r1/notes-r1/controller/ordinary_task_driver034_notes_wireless.py`，SHA-256 `2fab1ed197ecdaec174f2a2216d4f31c34c28ffe3fb21f13675e03134aca4cc2`；`PRODUCT-BINDING.json` SHA-256 `267cb89fa129402961790789509fa54fdf882b599d9afd2bf19fbdf35d028146`。

最终方案须保留以上原始来源、034 driver 的既有 dependency closure 和实际 N1/N2 capture 原件。不能只保留提取后的 episode 而删除它引用的真实 AX、dispatch、workflow、native receipts。发布源码时引用已有 canonical B1 文件即可，不重复上传 APK 或整个原始归档。
