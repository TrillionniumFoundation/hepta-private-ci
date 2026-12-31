# 固定金融包的准入和执行入口

本文件描述待执行命令，不是运行成功报告。科学入口为本目录 qualify.py，固定源 7883ea30；原科学清单固定 4b141a8e。run_isolated.py 的资源合同见 RESOURCE_CONTRACT_ZH.md，根需审完整外包后才允许一次科学。

## 先构建普通材料

在已授权持久路径建立固定源快照及四个原 JSON 输入。仅做普通数据复制的命令：

```text
python3 -I -B <snapshot>/tools/hcsn/clock_shape_operator_20261231_r15/financial_v1/build_payload.py --source-root <snapshot> --input-root <fixed-four-inputs> --destination <fresh-build-directory> --provider colab_cpu600
```

构建器内部 25 秒、AS 256 MiB、CPU 15/20 秒和单 CPU，外部调度至少单列实际 35 秒监督。其实际 BUILD_RECEIPT、四副本全部 SHA、R15F_PAYLOAD.py、PRIVATE_INPUT_MANIFEST.json 和执行清单都需保留。根目录和目标必须为实际磁盘，不使用已知 UNKNOWN 目录或 key。此步零科学，不运行 wrapper。

完整静态源预览为 164,804 B（AST 通过），SHA256 a43e3e49ba202c839ba422a6a62ac8a6233d3283730410db2a8fe0d0ef80607b；它用真实十份固定源在内存拼接，但尚未实际运行 builder/读取普通四输入，不能代替实际构建收据。正式提交以真实构建输出逐字核验为准；不一致时停止并保留差异，不修改科学源。

## 唯一正式请求

逻辑 request 固定 hcsn-r15-financial-five-moment-20261231-v1。拟用独立 Colab 请求 hcsn-r15-financial-five-moment-7883ea30-20261231-colab-v1，实际账号需先 fresh evaluate 与团队协调，不接管其他 runtime。已有 tomas UNKNOWN、R14 reconciliation 身份全部隔离。

正式 plan 使用当前 HeptaRuntime 的 Colab ordinary private input CPU600 路径：固定 source、private-input-manifest、--colab-private-inputs-cpu600-v1、--colab-resource-profile private-ml-cpu600-as16g-art96m-v1、--timeout 600。固定 artifact 名为 R15F_ARTIFACT_00.zip 至 R15F_ARTIFACT_11.zip、R15F_RECEIPT.json、R15F_BOOTSTRAP_RECEIPT.json、hepta-input-attestation.json、hepta-process-resources.json。执行/观察/收集沿同一 request；UNKNOWN 只 inspect/collect 原身份。

Kaggle 需 fresh 正式能力/资源检查，不能引用历史 401 代替本次准入。当前 wrapper 的冻结输入接线未声明 Kaggle：若实际支持可用但需要额外输入传输，先冻结该明确接线再审，不能因此武断记作已拒绝。只有两云对固定任务给出明确 pre-submit 不接受，且没有科学提交/未知调用，才能启用同一科学源的 ROG 普通输入回退。回退 builder 使用 --provider rog_fallback，固定新请求 hcsn-r15-financial-five-moment-7883ea30-20261231-rog-v1，外部 timeout 实际 240 秒，单 CPU、1 GiB 自有 cgroup（若 provider 实际可设置）与内部父256/子768 MiB AS分开记录。

## 机械完成与数学门分别验收

归档 12 ZIP 的每个成员全量解出并核长度/SHA，保留原 stdout 中独立的 post-ZIP COLLECTION 与 bootstrap terminal。最终外部终态、两个自有进程身份/回收和 release 必须真实确认。数学验收仍是原13门及18实际字段，不以 source/hash/exit0 替代。失败不扩大120秒、4solve/349steps或重新选目标；原始 JSON、全部完成/部分 journal、错误、资源、时间与实际调用费用按原样保存并发布。

构建尚未执行；正式 plan/execute/collect 均为零；本包没有部署、HIA replay、旧原件重求解或原 UNKNOWN 状态重置。
