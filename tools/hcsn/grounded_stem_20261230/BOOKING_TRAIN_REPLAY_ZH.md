# 中英文训练前段恢复与严格条件的成对代价

[训练源版本](https://github.com/HLTCHKUST/BiToD/tree/a9bd74de9eecdc3d875cb4ebf6a6beaf9c30c2ff)的两个完整文件逐字节恢复，分别是 69,622,684 和 68,490,411 字节。使用原有 Git 对象和 SHA-256 双重核对。场地名称诊断的 6 项测试通过，[诊断结果](bitod_name_result.json)、说明及完整清单均与先前记录的摘要相同。该诊断给定了真实类别，后段 1,016 个调用中规则得到 934 个名称，字典得到 838 个。不能与下面的端到端口径混合。

重新用[冻结代码](booking_trial.py)对训练集前 2,361 段英文和 2,268 段中文进行五臂回放。4,629 段共 46,297 个用户轮，每个臂分别推断并保存提议摘要，再用评分器访问对照字段。[公开的聚合摘要](booking_train_seal1.json)记录所有源、模块、输入和提议的指纹。只公开统计，原始语料和逐轮预测均留在测试环境。以下均为**训练内部复验**，过去已知其中部分分数。数据和来源并不独立，不能作为一次新盲测。

| 语言 | 参考调用 | 策略 | 完全正确 | 错参 | 还有未决值 | 未提议 |
|---|---:|---|---:|---:|---:|---:|
| 英文 | 1,952 | 原版 | 1,303 | 91 | 3 | 555 |
| 英文 | 1,952 | 严格 | 1,229 | 88 | 3 | 632 |
| 英文 | 1,952 | 尾部 | 834 | 179 | 1 | 938 |
| 中文 | 2,204 | 原版 | 2,015 | 83 | 4 | 102 |
| 中文 | 2,204 | 严格 | 1,875 | 77 | 4 | 248 |
| 中文 | 2,204 | 尾部 | 1,538 | 150 | 3 | 513 |

各臂都没有在其他 42,141 轮提出调用。只看当前文本和永不提议的两臂在应调用轮也没有任何提议。完整分母、字段和分组见[英文](booking_train1_en.json)和[中文](booking_train1_zh.json)。

## 严格条件只会压制提议

对原版、严格版逐行比较。没有增发，没有参数变更，未决情况相同。严格条件少了 214 项完全正确的提议，同时减少了 9 项错参，仍有 165 项错参。若一次正确提议价值 \(g>0\)，一次错参损失 \(c\)，弃权为零且未决的处理相同，严格条件相对原版的样本总效用变化恰好是 \(9c-214g\)。临界比为 \(c/g=214/9\)。英文单独为 \(74/3\)，中文为 \(140/6\)。这些取值描述已知样本上的取舍，不能代替实际成本或独立许可。尤其不能用严格条件单独替代七字段目标核对。授权渠道在这两个分区均关闭。

## 复验

在本目录执行，VM_ROOT 为冻结 hepta 模块上层，CACHE 含两份固定的训练语料。使用全新私有目录，只比较聚合结果。

~~~sh
set -eu
umask 077
sha256sum -c booking_train_replay.sha256
WORK="$(mktemp -d)"
python3 -ISB booking_trial.py predict "$WORK/run" "$CACHE" --split train --vm "$VM_ROOT" > "$WORK/seal.json"
cmp "$WORK/seal.json" booking_train_seal1.json
python3 -ISB booking_trial.py score "$WORK/run" "$CACHE" --split train --vm "$VM_ROOT" --record "$WORK/seal.json" --pin a2bb908ebafbd3aa2c564ff6e61a313bf2420eeb87fdd1920ff244de8ba06dfc > "$WORK/run/all.score"
python3 -ISB booking_train_pairs.py "$CACHE" "$WORK/run" | cmp - booking_train_pairs.json
~~~
