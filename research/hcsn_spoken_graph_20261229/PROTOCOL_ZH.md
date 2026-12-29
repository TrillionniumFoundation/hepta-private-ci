# 双时钟局部原型场的留出协议

本轮先封存新索引、程序、旧样本开发结果和判据。只有在上游发布冻结点后才允许对新录音做模型评测。开发中看过旧查询和标签，涉及结构、时钟增益、对齐窗口和预算的选择。此目录的 `DEVELOPMENT.json` 和 `PILOTS.json` 只记录旧数据。

## 来源、排除和三折次序

FSDD 来源为 [Jakobovski/free-spoken-digit-dataset](https://github.com/Jakobovski/free-spoken-digit-dataset/tree/26eb9aaf76e81b692f806f9140c2d2777410d7a1)，按作者说明 CC BY-SA 4.0。沿用 8 kHz 单声道原始录音，分析时提取特征。只公开索引、代码和汇总，不复制录音或原始特征。

| 身份 | 固定依据 |
|---|---|
| 文件清单 | 本仓 1ef93c67b0a6b6e0c11b77e4ca2a8922c467a34f 的 `research/ndu_portfolio_continuation_20261229/natural_inputs/speech_reconstruction/FSDD_RECORDING_PINS.json`，SHA-256 为 37d95fa941611bea4c083304397551154c9323d16608c335cf23487bd17fbd8d |
| 旧识别 | 本仓 8eea9b46e5df97bb7e91bd3d63bce27732e9edb8 的 `research/hcsn_spoken_digits_20261229/INDEX.json`，SHA-256 为 1da883117f95638842dca1caa372c1ec0e9cf50bcf386daa9a9b3c69e999fba3 |
| 旧语音重建 | 与上述文件清单同目录的 `speech_data.py`、`SPEECH_PRE_RUN_PROTOCOL.md`。每位说话人的 500 个文件按 SHA-256 排序选 64 个，排序输入为 UTF-8 的 `hepta-fsdd-subset-v1:2961:{speaker}:{filename}`，同值按文件名升序 |
| 新索引 | `INDEX.json` 的 SHA-256 为 417d5db494f87997c792d0b43cc8768f3b01f8672fa3a7b298f18435772ba6f9，720 个录音共 5,120,874 字节 |

检索 FSDD、free-spoken-digit-dataset、源提交、spoken_digits_20261229，核对可见默认分支和上述研究版本。旧识别 600 项与重建 384 项互不相交。全部 3,000 项 Git blob 各异。按文件名及 blob 同时排除这 984 项，剩余每个说话人×数字至少 28 项。原项目曾为来源校验读取全集格式，未检查所有私有语料、未索引分支或其他训练所见，也无法用 Git blob 判定不同编码的同一录音。本轮仅相对已核实的这两组任务留出，且说话人的其他录音已用于开发。

`EXCLUSIONS.json` 明列各组旧识别编号 prior、重建编号 ndu、剩余数和新编号 selected。按文件名 `{digit}_{speaker}_{id}.wav` 还原。对每个说话人×数字，把未排除项按 UTF-8 的 `hcsn-spoken31-v1/{filename}` 的 SHA-256 升序，文件名破并列。取前 12 项。索引依次按 george、jackson、lucas、nicolas、theo、yweweler 排列，每人数字 0 至 9，每数字前六为可用支持，后六为固定查询。

| 折号 | 省略支持的说话人序号 | 保留支持 |
|---|---|---|
| 0 | 0、1 | 2、3、4、5 |
| 1 | 2、3 | 0、1、4、5 |
| 2 | 4、5 | 0、1、2、3 |

每折清空读出并从其 240 条支持重新直写。每个说话人每数字查询 6 条，共 360 条，其中同人 240 条，跨人 120 条。任何查询均不进入其余折的支持。每条查询跨人一次、同人两次。汇总按六名说话人分别报告，并保留每折人数、净胜、净负和逐人差。三折的 1,080 条决定不能当成独立样本。此划分和标准 FSDD 划分不同。

## 前向和判定

保持旧 `front.py` 的音频变换、`edit.py` 的两时钟读出和三档实际权重流，唯一数据相关改动是按新索引准备整批 720 条并允许尾批。每条特征为 32×16，模型输出为 32×32，小端 float32，C 连续。先验要求 original 及三个编辑尺寸的实际权重流与旧批次一致，校验 INPUT 和各 MODEL 的输入输出摘要。使用者还应核对本轮推理过程的独立凭据，缓存摘要本身不能证明模型执行。读出器不使用待测者真实说话人选择原型。

固定三档主臂为 *.joint。强对照全部列入，包括原始帧最近邻、直接满窗口 DTW、同预算 raw.joint、smooth.joint、smooth.inverse、smooth.fast、smooth.slow、original.joint。另报告平直时间、单中心、双局部中心和只取快或慢臂等消融。附录给出漂移和舍入约束。先密封推理，再由 judge 使用独立真值顺序计分。

沿用旧 judge 的阈值。每折每个跨人说话人至少 30/60 正确。相对每一个对照，跨人净增至少 3/120、同人下降至多 2/240，且任一跨人说话人均不得减少。每档主通过要求三折全部通过，分别列出失败项。扩容另用同一标准对每个更小尺寸比较，每折均过才有扩大证据。不会通过改选表现最佳的消融、折、尺寸或聚合口径补过。量化并列与主结果分列，若精确距离和 Q24 驱动仅因并列产生不同首位，主结果固定取精确距离。

## 重放

从仓库根执行。公开 Hepta 编译器采用 632c7a928a762b2de842fed56f4d658ad07ff675，在 PYTHONPATH 中提供 hepta 包父目录。使用 x86-64 Linux、g++ 和 Python 标准库。同批 `spoken_drive_hia_20261229` 的 HIA 程序和包装器须保留对应源码身份。OLD_DIR 和 NEW_DIR 分别提供已验证的 INPUT.json、front.npy 及四个标签下的 MODEL.json、codes.npy。OLD_DIR 另含旧 PREDICTIONS.json。运行目录需为新的受控本地目录，只发布汇总文件。

```sh
T=tools/hcsn/spoken_graph_20261229
R=research/hcsn_spoken_graph_20261229
sha256sum -c "$R/SHA256SUMS"
python3 -B -S "$T/split.py" "$PINS" "$OLD_INDEX" "$NEW_INDEX_DIR"
cmp "$NEW_INDEX_DIR/INDEX.json" "$R/INDEX.json"
cmp "$NEW_INDEX_DIR/EXCLUSIONS.json" "$R/EXCLUSIONS.json"
python3 -B -S "$T/pilot.py" "$OLD_DIR"
python3 -B -S "$T/run.py" development "$OLD_DIR" "$OUT/old_decisions.json"
python3 -B -S "$T/run.py" judge "$OUT/old_decisions.json" "$OUT/development.json"
cmp "$OUT/development.json" "$R/DEVELOPMENT.json"
```

待预案正式冻结且实际前向证据就绪后使用以下两条命令。

```sh
python3 -B -S "$T/run.py" fresh "$NEW_DIR" "$OUT/fresh_decisions.json"
python3 -B -S "$T/run.py" judge "$OUT/fresh_decisions.json" "$OUT/fresh_aggregate.json"
```

编译器版本与产物哈希保存在结果中。若工具链不同，先比较逐臂决定和权重哈希，再独立核实二进制差异。
