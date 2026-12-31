# 数字语音与另一套手写数据的盲测

这份协议在取新原件前冻结。只检查了公开 Git 树的对象号、大小、旧清单和 torchvision 的校验说明。先提交协议、清单及程序，之后才取新样本。保留来源、匿名输入、程序、预测、合成工件、独立回执和评分的摘要。先固定两档预测与回执，再运行评分。禁用外部合成器、播放、设备接口、网络模型及私人材料。

## 来源和划分

[清单](semcard_panel.json) 中的 100 个 WAV 来自 [Free Spoken Digit Dataset](https://github.com/Jakobovski/free-spoken-digit-dataset/tree/26eb9aaf76e81b692f806f9140c2d2777410d7a1)，该项目贡献者按 CC BY-SA 4.0 发布。保留[原校准](audcard_protocol_zh.md)的 60 个模板。按中间名的 ASCII 顺序给六组编号。新录音选组 5 和 6，录次 35 至 49。每组先对原 500 条应用[历史排除](audcard_overlap.cjs)，移除旧顺序前 80 条及随后每个数字前 12 条。再排除 human_digit_manifest 和 audcard_panel 中所有对象。每组每数字余 5 至 12 条，按 SHA256("semcard.v1/select/"+小写对象号) 升序取前二。合计 40 条，与官方第 0 至 4 录次不交叠。说话者在旧实验中出现过，录次来自发布方训练分区，其他项目可能已接触全部 3000 个原件。只声称相对列明的排除规则和本任务留出。

图像来自 Semeion Research Center 和 University of Brescia 的 [UCI Semeion Handwritten Digit](https://archive.ics.uci.edu/ml/datasets/semeion+handwritten+digit)。固定 Git 镜像 [CRLF](https://github.com/dmalaminos/semeion-digits/blob/54a3d4346916ccf18ff44b9835f94101bdd19d61/semeion.data) 与 [LF](https://github.com/furkankykc/SemeionsHandwrittenDigits/blob/0e3de9e7037e8a2e86096cf56e16e4571e85c0c0/data/semeion.data)。交叉核对两份 Git blob 和 [torchvision 记录](https://github.com/pytorch/vision/blob/4174d08e42fb04453a373a1208bb086913347adf/torchvision/datasets/semeion.py) 的原版文件摘要。任一校验失败保留失败，不更换图像。此次模型和阈值没有用这些图像校准。检索组织默认分支只见包清单命中 Semeion，不能排除未索引代码或历史分支接触。

执行 [选择器](semcard_select.cjs) 时标准输入为固定 FSDD 提交的完整递归 Git 树 JSON，只向本地保管区传递文件名。逐项按 blob 定位路径，使用 GitHub fetch_file 的 base64 原件。图像只取一种换行版本，和音频一起按 Git blob 小写 SHA 到原件标准 Base64 的映射组成 JSON。若需要分段取图像，先复原所有行和行尾，校验对象号后再编码。源包共 101 项。不发布测试原音、图像、说话者、路径表或带标签的逐项输出。完整原件仅供本地隔离计算。

## 盲化与输入

- 对全部 1,593 行，以 SHA256("semcard.v1/image/"+不补零的零基行号) 升序排列。每行前 256 个二值墨点按行优先构成 16×16 图，逐个不重叠的 2×2 区域求和乘四，得到 8×8、强度 0 至 16 的输入。不调节画幅、不按标签选题。最后十列仅在评分时解码。
- 对 40 条测试语音独立按 SHA256("semcard.v1/audio/"+小写对象号) 升序排列。依次与排序后前 40 张图组成新批 E00 至 E39，各批以不同的预测摘要区分。预测程序只能接收 60 份校准 PCM、40 份测试 PCM 和 1,593 份重排像素。不得传入测试类别、清单、行号、源对象号、配对时的排序键或原声路径。
- 每项单独计算原代价。沿用 [HIA 排序与组装](audcard_gate_zh.md) 的 full 和 joint 两档。前者两个阈值均为零，后者为 35 和 120。程序散列、特征参数、排序、校验、放行与拒绝定义固定。视觉评分覆盖整库，无图或静音时停止对应操作。累计执行 3,270 次排序与 560 次组装。完整屏蔽、静音、空白和两臂轮换复用前次定义。任何重新校准只能作为复测。
- 语音模板、光学笔迹和特征仍走 CPU 显式计算，实际 HIA 负责排序与交付编码。本批不主张通过 F32 物理主干执行了整套识别，亦不拿 HIA 输出互相一致作为原始语义正确的证明。

## 指标与重放

主指标是 full 和 joint 各自 40 项中的严格成功数。沿用[首轮](audcard_protocol_zh.md)门槛，主臂全对、无错投、缺件不交付、十二项反例全部拒绝、所有实际消费均回滚。两档分别报告槽、数量、错写、拒绝、独立读出失败、轮换对照和所有失败位置。不得根据结果只选其中一档。次指标是整套图像的全分母准确率、拒绝数和十行十一列混淆矩阵，最后一列表示拒绝。这 40 对与整库前 40 张图重叠。不合并为 1,633 个独立样本。没有用户设备任务，不晋级生产权重。

先执行 sha256sum -c semcard.sha256。四个独立临时目录分别为保管、推理、渲染、消费。保管区含 semcard_custody.py、semcard_panel.json、semcard_judge.py。推理区含 semcard_infer.py、audcard_gate.py、audcard_predict.py、human_digit.py、optical_bank.py、三个手写参数 JSON、meta_source.py、hia_draft.py，另有锁定的 VM_ROOT。渲染区只含 audcard_gate_emit.py 与 audcard_emit.py，消费区只含 audcard_receive.py。使用[首轮环境](audcard_run_zh.md)的 NumPy 与 Pillow，其余为标准库。每步独立进程仅传指定输入。运行命令如下。

```sh
node semcard_select.cjs < tree.json | cmp - semcard_panel.json
python3 -IB "$CUSTODY/semcard_custody.py" < "$SOURCE" > signal
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 "$NUM_PY" -IB "$PRED/semcard_infer.py" "$VM_ROOT" < signal > batch
```

把 batch.predictions.full 和 batch.predictions.joint 各自用 `json.dumps(x,sort_keys=True,separators=(",",":")).encode("ascii")+b"\n"` 写入独立目录下的 prediction。下列步骤按每档各做一次。保留两档所有摘要，先封存两个目录中的预测、工件与消费结果，再执行最后一行评分。

```sh
P=$(sha256sum prediction | cut -d' ' -f1)
python3 -IB "$EMIT/audcard_gate_emit.py" "$P" < prediction > media
M=$(sha256sum media | cut -d' ' -f1)
"$GUI_PY" -IB "$READ/audcard_receive.py" "$P" "$M" < media > receipt
R=$(sha256sum receipt | cut -d' ' -f1)
cat prediction media receipt "$SOURCE" | python3 -IB "$CUSTODY/semcard_judge.py" "$P" "$M" "$R" > report
```
