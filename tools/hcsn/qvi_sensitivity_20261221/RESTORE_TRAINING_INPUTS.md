# 恢复原 fit 输入并核对冻结 development

此命令只恢复和编码数据，不导入旧训练程序、不执行模型、不打开 official test。
需要 Python 3 和 NumPy。从仓库根目录运行，显式指定一个新的输出目录：

    python3 tools/hcsn/qvi_sensitivity_20261221/restore_training_inputs.py \
      --output /tmp/hcsn-original-inputs-new

默认通过本仓 Git 的固定 commit:path 读取归档与 normalization 源码。
若固定对象不可读，可通过配置的 origin 对指定 SHA 做 depth=1 的定向 fetch；
不 checkout、不 merge、不改分支。--remote 可指定另一个已有 remote 名称，
不接受任意下载地址。--no-fetch 禁止显式 commit fetch；部分克隆的 git show
仍由其已有 promisor 配置处理。完全离线时应同时提供下列两个缓存：

    python3 tools/hcsn/qvi_sensitivity_20261221/restore_training_inputs.py \
      --archive /path/to/training_seed271_initial.tar.gz \
      --normalization-source /path/to/study.py \
      --no-fetch \
      --output /tmp/hcsn-original-inputs-offline-new

--repo 可指定另一个 checkout，用于 Git 读取及当前 development fixture 比对。
两种读取方式都检查相同的 byte length、SHA-256 和 Git blob，缓存不会放宽身份校验。

## 固定来源

| 输入 | Commit / path | SHA-256 |
|---|---|---|
| 原训练归档 | c3a090dc05ece8a6c821cd9fc39fd489ec33d38b / research/hcsn_continuous_boundary/experiments/primary_training/archives/training_seed271_initial.tar.gz | 1ab993099dd0be33c78316837a4edd29f5377957fa7f7ae4f188a9eae40f4fd6 |
| 原 normalization | 7a7083b305e4a3d5cf2d31b98e7e90b82a065752 / research/wsp_causal_scope_hcsn_20261220/study/study.py | 00398958374dca631066d596e82b8d4ec112580b90ee9ccc3bb69a687898b085 |

归档只读取两个白名单 regular members：
training/data/pendigits_train_only.npz 与 training/results/split.npz。
不调用 extract/extractall，不导入任何旧包。NPZ 禁用 pickle，校验固定哈希、
shape/dtype、训练集完整分割与原 seed 20261208851 的分割算法。

本地 normalization 的四行函数与固定 study.py 的 normalize AST 完全比较。
执行的是本地函数，不执行原 study.py。保持原 FP32 运算顺序：
坐标 /50−1、二维相邻差分（首帧零）、八个 [-1,1] 位置。重复帧只由后续
输入加载器展开；这里存储八个 unique frames。

## 输出与验收

输出目录包含 train.npz、split.npz、fit_inputs.bin、validation_inputs.bin
及 RESTORE_INPUTS_RECEIPT.json。所有验证在输出写入前完成；已有不同字节、
symlink 或不相关文件导致拒绝，文件不会被覆盖。每次运行使用新目录，receipt
包含该次读取方式、NumPy 版本和测量时间。

| 产物 | 例数 / 字节 | 固定 SHA-256 |
|---|---:|---|
| fit_inputs.bin | 5999 / 965859 | 02158986a9070faad0c03ff6ccc6528bad5d745b3b0f1b7b997efa7cafef025b |
| validation_inputs.bin | 1495 / 240715 | ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6 |

编码为 8 字节 HCSNI01+NUL，BE u32(N,8,10)，LE f32[N,8,5]，u8[N] 标签。
validation 必须与当前
codex-rs/hepta-neuron/fixtures/hcsn_qvi/development_inputs.bin **逐字节相同**。
该 development 已被研究使用，不能因重新编码而成为独立 test。

## 本轮实际验证

[RESTORE_TRAINING_INPUTS_VALIDATION.json](RESTORE_TRAINING_INPUTS_VALIDATION.json)
保留本轮新目录实跑：默认 Git 读取 exit0，fit 与此前恢复文件完全相同，
development 与当前 fixture 完全相同；wall 6.203811188 秒、CPU 1.516785 秒。
另在两个固定缓存下离线执行并得到完全相同字节；对预先存在的不同 fit 文件
验证拒绝，原字节保留且没有写入其他文件。原审计目录的两份历史 receipt 未变。
所有这些操作仅处理输入数据，没有新增模型评估或训练。
