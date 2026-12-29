# 运行与证据合同

## 两个不同阶段

1. 原 host 的 `host_extract.py` 是只读既存材料的 extraction。它要求 frozen J1 reader `935cbe59…c1d4753` 的真实 RESULT、PROCESS、RECEIPT 已成功且由根准入。它只使用 reader 的原 `Archive` 和 `Retained` inert 解包器；重新检查整份原 archive 的字节/CRC/EOF，然后读取八个选定 typed records，不运行 reader 的全语义验证器、原 model/codec/native 或本包 DP。
2. Colab 的 `colab_entry.py` 才执行新有限数学计算：集合编辑距离 DP、128 次有理三次根区间二分、固定 law 的精确 RN64 运算和统一 error bound 检查。它没有原科学 runtime 依赖。不能把这个阶段描述成“零计算”或一轮新的生成实验。

封包时两个阶段都未执行。所有实际运行身份和结果模板保持 null；作者只做了源/字节/AST 工作。根代理是唯一 H 调用、实际执行和 Git refs 写入者。

## 八个源记录与最小字段

| 角色 | 原 retained label / phase | 消费字段 |
|---|---|---|
| observed_public | `encoder_gc.actual_observed_public`，唯一项 | `public.packets[0].identity`、`memories[0].raw` |
| fixed_preference | `j1.fixed_exogenous_preference`，唯一项 | `identity` |
| hard_definition | `j1.actual_hard_definition`，唯一项 | `identity` |
| fixed_fees | `j1.fixed_fee_contract`，唯一项 | `identity`、G/E/R、terminal/outside/stop/paid total |
| stop_bundle | `j1.complete_bundle / before_emit` 的第一项，必须 `key=('stop',)` | `emitted.decoded[0]`、`emitted.payloads[0]` |
| stop_hard | `j1.bound_hard_return / before_score` 的第一项，必须 `key=('stop',)` | 四个 exact Fraction quality、bundle/target ACK |
| target_release | `j1.target_cache.return / before_closed`，唯一项 | `value.targets[0][0]` 中原已暴露 development target 的解码字节 |
| hard_objective | `j1.hard_objective.complete_return / before_hard_objective`，唯一项 | 原 Stop exact/word、parent/law identity、C0 的固定 p/q、native normalization diagnostics 和 native binding |

Stop/minus/plus 的三项顺序来自已完成 full reader 准入；adapter 只物化第一项并核对 Stop key。八项完整 `{name,sequence,label,phase,bytes,sha256}` descriptors 保留到新 INPUT。两个 ACK 必须实际指向选中的原 bundle/target 项。

目标是原 archive 已保存的 `before_closed` 目标释放返回。这里没有再调用 target loader，也没有把已暴露 development target 声称为 blind holdout。字符串通过 UTF8 值域检查，原 text codec 不重跑。

最小 INPUT 包含三份至多 63 字节的文本、4 个 exact quality、7 个 exact fee、Stop exact/word、6 个 native law/normalization words，及原件 provenance。rational 编码是约分后的 numerator/denominator 十进制字符串；浮点词固定为大端 16 位小写十六进制。无浮点近似文本值可替代原词。

## 原 host extraction

固定安装 root 是 `/data/HeptaRuntimeTasks/ndu-j1-text-bottleneck-bound-29c21622-v1`，安装器只 create-only 放置源与 provenance，并做 AST/完整字节核验；它不会调用 extraction 或 DP。

根先填写 `templates/HOST_REQUEST.template.json`。其中 `reader_admission.root_admitted_full_saved_semantics` 初始为 false，三个实际 pins/job 初始为 null。必须由根核验真实 reader normal 和终态原件后填入，不能为了使脚本通过而先设 true。另需填 Colab task id 以及原私有来源适用的 authorization/license label。

请求的 `reader_files` 必须分别指向真实 reader RESULT、PROCESS、RECEIPT 原件，其 pins 与 reader_admission 一致。脚本再次核对 RESULT 的 reader source、原 archive、complete semantic PASS、HOLD，以及 PROCESS/RECEIPT 的无错误收尾；它不会把 producer 的旧 PASS 当成 reader PASS。

实际入口形状为：

```text
/usr/bin/python3 -I -B -S /data/HeptaRuntimeTasks/ndu-j1-text-bottleneck-bound-29c21622-v1/source_package/source/host_extract.py --request <actual root request path> --request-sha <complete SHA256>
```

该静态 argv 只在根实际执行时生效。脚本使用 CPU 300/360 秒、AS 4GiB、work wall 300 秒；normal 外层应为 420 秒、memory 5GiB、nice15、CPU100%。超时/失败没有成功证书，也没有重试语义。新路径 `first_extract_v1` 只创建一次。

成功输出为：

- `first_extract_v1/private_inputs/INPUT.json`。
- 同目录的原字 `ieee64_exact.py`、`bound_core.py`。
- `first_extract_v1/PRIVATE_MANIFEST.json`、`REQUEST.original.json`、`EXTRACTION_RESULT.json`。

三个私有文件均 create-only、0600、完整 EOF/SHA 回读。安装源的 0444 文件不直接用作 private manifest 输入，因为 v54 合同要求 source owner-private；这里明确复制为三个 0600 私有文件。

## Colab 私有 CPU600

必须选择现有 v54 的 `private-ml-cpu600-as16g-art96m-v1`，provider `colab`，accelerator `cpu`，wall 600，并显式开启 `colab_private_inputs_cpu600_v1`。本包不申请公共 profile，不上传 61MB 原 archive，不调用旧 desktop binary。

根的 router plan 参数应使用：

| 参数 | 值 |
|---|---|
| source | 冻结 `source/colab_entry.py` 的实际安装绝对路径 |
| request_id | 与 private manifest 的 owning_task 完全一致 |
| provider | `colab` |
| accelerator | `cpu` |
| wall_seconds | `600` |
| colab_resource_profile | `private-ml-cpu600-as16g-art96m-v1` |
| colab_private_inputs_cpu600_v1 | `true` |
| private_input_manifest | 实际 `PRIVATE_MANIFEST.json` 绝对路径 |
| artifacts | 只显式列 `DP_BOUND.json` 与 `PROOF_CHECKS.json` |

v54 router 自动添加 `hepta-input-attestation.json` 和 `hepta-process-resources.json`；不要把这些保留名重复列入用户 artifacts。

profile 输入至多16件，每件4MiB，总8MiB。本包实际要求恰好3件；INPUT 另限128KiB，两模块各限128KiB。进程继承 CPU550/560s、AS16GiB、单文件4MiB、NOFILE64、CORE0、nice≥15、单 CPU affinity；源码会核对父 protocol 的 resource receipt 和当前实际 rlimits。内层 work wall480s、CPU500s，为收尾保留空间。这些是合同上限，非实测耗时。

入口只从 `HEPTA_PRIVATE_INPUT_ROOT` 读取这三个文件，核对 actual private attestation、冻结模块 pins 和源前后完整字节。代码由 router 作为 source 发送，不属于三个私有数据文件。完整来源 proof sources 保留在原 host / Git blob，机器 word 计算不需要在 Colab 安装 Rust、Torch、NumPy 或原模型。

## 成功、证书、未判定三者不要混淆

完整运行成功要求退出0、`DP_BOUND.calculation_complete=true`、`PROOF_CHECKS.calculation_complete=true`、两文件 pins 互相对应、actual private/source/resource receipts 通过根复核。

运行成功后，机器 decision 仍可能是 `BOUND_INCONCLUSIVE`。`ideal.real_source_expression_no_improving_continuation=true` 也不允许覆盖机器未判定。只有 `machine.no_successful_original_F64_continuation_can_beat_Stop=true` 才给对应的全成功动作族 Stop 证书，并仍带原 RNE/source/origin 条件。

输出包括两张完整 DP 表、松弛 witness、exact real threshold margin、native 均值 error terms、全部固定 RN64 操作的输入/输出词、原 Stop/upper bound words 及精确词差。witness 不提交给任何模型；如果 finite language relaxation 的最优字节串看起来更好，也不表示实际 gain 可以生成它。

错误路径仅输出失败状态和 error type；不在 stdout 回显私有文本。任何部分结果、缺失 artifact、source/input drift、未完成收尾都拒绝形成证书。根收集完整实际 normal、stdout/stderr、两结果、两 protocol attestation 后再作实际结论和 Git 发布。

## 下一步的分叉

如果机器界证明 Stop，下一实质任务是增加真正可达的输出能力，并保持原外生偏好和完整 paid J 可比；单纯重复旧 gain 搜索无效。如果未判定，先定位松弛余量：更紧的可能 argmax 类别集合需要全盒有效的 logit 差界；理想/机器差距需要明确原浮点 primitive 的有效误差合同。两者均不能由现有两端点的局部数值替代。
