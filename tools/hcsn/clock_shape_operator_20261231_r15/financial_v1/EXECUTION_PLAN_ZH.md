# 固定金融包的准入和执行入口（科学前接口修正）

本次数学源、目标、四个普通输入和资源预算沿用原协议。驱动只把 platform.platform() 改为 sys.platform 与 os.uname() 的五字段记录；修正驱动固定 b95356dba05084d4cecd4fb625b8f62ca908c05c，科学清单固定 17aadd450bf148b8dd76c1d4599a04c341af171b。旧源和旧构建均保留，未运行任何金融科学。完整差量说明见 PLATFORM_CHAIN_FIX_ZH.md。

## 普通材料与静态来源

构建入口仍为：

```text
python3 -I -B <snapshot>/tools/hcsn/clock_shape_operator_20261231_r15/financial_v1/build_payload.py --source-root <snapshot> --input-root <fixed-four-inputs> --destination <fresh-build-directory> --provider colab_cpu600
```

构建器内部25秒、AS256 MiB、CPU15/20秒、单CPU，外部35秒监督单列；普通数据复制和源码AST费用不算科学求解。新目录必须独占，旧5086构建目录不覆盖。实际 BUILD_RECEIPT、四副本SHA、真实payload、PRIVATE_INPUT_MANIFEST与执行清单均保存。

修正链唯一静态AST调用已完成（0.082550265秒，0模型导入/0builder/0wrapper/0ODE）。内存源预览165,215 B，SHA256 667037cee9e5e561eb06cb78908949218510f4025ba350549435e37eddf89f79；实际新builder尚未执行。这个预览不代替真实构建与输入读回。

## 正式任务身份及产物计数

正式 CLI request_id **必须**等于 PRIVATE_INPUT_MANIFEST.owning_task 与源内 REQUEST_ID，统一为：

```text
hcsn-r15-financial-five-moment-20261231-v1
```

此身份未被本任务科学提交。旧带7883ea30-colab后缀的计划因保留名遭拒，是另一份已失败的pre-submit计划记录，不能当作执行或容量拒绝。不得把原UNKNOWN任务复用为本请求。

使用当前正式 Colab ordinary private input CPU600：固定 source、private-input-manifest、--colab-private-inputs-cpu600-v1、--colab-resource-profile private-ml-cpu600-as16g-art96m-v1、--timeout 600。实际账号需fresh准入与团队协调，已有sunfo R14、tomas旧UNKNOWN及其他runtime保持隔离。

用户仅通过 --artifact 登记 **14件**：R15F_ARTIFACT_00.zip 至 R15F_ARTIFACT_11.zip、R15F_RECEIPT.json、R15F_BOOTSTRAP_RECEIPT.json。正式router自动追加 hepta-input-attestation.json 与 hepta-process-resources.json，**最终期望收集16件**。两个系统名禁止作为用户artifact登记；不修改保留名门。此规则已由当前已安装正式 base/adoption/cpu600 源静读确认，见 PLATFORM_INTERFACE_EVIDENCE.json。构建器收据分别记录用户、平台追加和最终期望列表/数量，不再用一个含混的artifact_count。

Kaggle fresh准入单列。当前冻结输入接线只支持Colab与ROG；若Kaggle实际接受而需要新接线，应先审该传输，不能伪称容量拒绝。只有两云对本次固定任务明确pre-submit不接受且没有科学submit/UNKNOWN，才沿同一冻结数学源一次ROG回退。回退builder provider=rog_fallback，保留同一逻辑task ID及独立H操作key，外部实际240秒，单CPU与自有1 GiB cgroup（若provider支持）和父256/子768 MiB AS分开记。

## 完成条件

科学120秒共享时钟、4 solves/349 steps、原13门与18实际字段均不改。父256+子768 MiB、同CPU、180秒worker/240秒总外限及全部回收路径沿原已审合同；删掉隐式uname helper后才可声称本任务自有父+worker结构。平台kernel/路由费用另外记录，不称整个服务只占1 GiB。

逐一解出12 ZIP所有成员并核大小/SHA；原stdout的post-ZIP COLLECTION与bootstrap terminal独立保存。权威终态、真实reap/组消失及平台release均须收齐。任何失败保留完成/部分journal与原始收据，不调目标、不补跑、不扩大预算。UNKNOWN仅恢复同一请求。

当前实际次数：旧普通builder 1；旧正式plan 1且明确exit2；新链AST 1；新builder 0；金融科学submit/ODE均0。旧常漂移R15未重跑。
