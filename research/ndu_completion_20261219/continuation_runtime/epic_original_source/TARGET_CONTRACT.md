# EPIC-KITCHENS 16 个自然配对候选：原件与目标合同

状态：METADATA_FROZEN / MEDIA_NOT_RECEIVED。只完成官方文本元数据读取、精确分数筛选和原行核对；没有下载视频/音频/图片、执行媒体解码、模型、训练、随机采样或新科学评估。
对应设计：NEURAL_MEDIA_TRAINING_TARGET_AND_INTERFACE_ZH.md，Git bbdca2aee9000bda89f6cbca948b7da17751f135。此清单是下一次正常资源读取的候选输入，不是 16 份已准入媒体。

## 1. 固定选择规则与结果

完整读并核原 Git blob：train CSV 8,415,872 B / 67,217 行；validation CSV 1,184,998 B / 9,668 行。视频表、官方 split 和 publisher MD5 表分别独立配对。
只在有公开 train/validation 标注且 publisher MP4 路径存在的 633 个视频中选择。对每个视频，取最早满足下列条件的 action（按 start_timestamp，再 narration_id）：
动作区间至少 6/5 秒，原 narration 为合法 UTF-8、1–63 字节、无 CR/LF/NUL；中心一秒窗口严格位于动作区间及公布视频时长内，两边各至少 1/10 秒。
先按精确十进制 duration、video_id 顺序取 8 个不同 validation participant；再从 train 取 8 个此前未用 participant。没有基于语义难度、模型输出、质量、收益或可学性筛选。
这给出 8 train + 8 eval、16 个不同 participant、16 个不同原 video。所选官方时长为 11.127783–68.94 秒，15 个来自 55 版 deposit，P22_105 来自 100 extension。
两个大于 60 秒的 train 视频（P12_05、P22_105）是为了保持严格 participant 隔离；此前“4–60 秒 80 条”只是初筛统计，不是本清单的硬域。
未确认跨 participant 是否存在同一住所或其它共享来源；因此这里只证明名单级 participant/video 不交叉，不宣称 16 个自然 IID 样本。

| 实验划分 | participant / 原视频 | 官方总时长秒 | action 边界 | 选中一秒窗口秒 | 原 narration | UTF-8 B |
|---|---|---:|---|---|---|---:|
| train | P06 / P06_02 | 13.947267000000002 | 00:00:01.18–00:00:03.10 | 1.640–2.640 | carry bowl | 10 |
| train | P09 / P09_01 | 14.230882999999999 | 00:00:03.84–00:00:06.16 | 4.500–5.500 | pick up teapot | 14 |
| train | P14 / P14_03 | 20.003317000000003 | 00:00:03.20–00:00:05.29 | 3.745–4.745 | pick up plate | 13 |
| train | P08 / P08_25 | 21.6216 | 00:00:01.08–00:00:03.24 | 1.660–2.660 | get plate | 9 |
| train | P15 / P15_11 | 27.510817 | 00:00:01.34–00:00:20.84 | 10.590–11.590 | stir frying pan contents | 24 |
| train | P16 / P16_02 | 55.70565 | 00:00:00.60–00:00:02.23 | 0.915–1.915 | walk into the kitchen | 21 |
| train | P12 / P12_05 | 60.3603 | 00:00:01.07–00:00:05.91 | 2.990–3.990 | enter kitchen | 13 |
| train | P22 / P22_105 | 68.94 | 00:00:03.04–00:00:05.37 | 3.705–4.705 | open fridge | 11 |
| eval | P03 / P03_26 | 11.127783 | 00:00:00.00–00:00:05.13 | 2.065–3.065 | put plates on the side | 22 |
| eval | P26 / P26_30 | 15.281932999999999 | 00:00:03.18–00:00:07.91 | 5.045–6.045 | pick up small pot | 17 |
| eval | P28 / P28_23 | 25.158467 | 00:00:01.49–00:00:02.85 | 1.670–2.670 | take dish with wraps | 20 |
| eval | P32 / P32_07 | 28.97895 | 00:00:01.40–00:00:10.30 | 5.350–6.350 | open sandwich bread | 19 |
| eval | P02 / P02_13 | 29.512817 | 00:00:04.20–00:00:05.80 | 4.500–5.500 | pick up tray | 12 |
| eval | P11 / P11_21 | 30.613916999999997 | 00:00:03.96–00:00:07.92 | 5.440–6.440 | pouring kale | 12 |
| eval | P04 / P04_26 | 36.88685 | 00:00:01.67–00:00:05.23 | 2.950–3.950 | pick up chillies | 16 |
| eval | P07 / P07_18 | 40.557183 | 00:00:02.15–00:00:04.03 | 2.590–3.590 | pick up plate | 13 |

每条原 CSV 行、行号、narration_id、完整字段、精确有理窗口、publisher MD5、版本和逐视频 URL 都在 EPIC_CANDIDATE16_MANIFEST.json；表中小数仅为同一精确分数的有限十进制写法。
旧 raw URL 的 train/test 目录不等于 EPIC100 AR split。例如 P09_01 的原路径在 videos/test，但官方当前 AR split 为 train；本文保留二者，不按路径猜 split。

## 2. 每条原件的许可出处

55 deposit 的原 readme 明确 License 段覆盖其中全部文件；对应本清单 15 条 MP4。100 extension 的原 readme 作同一覆盖声明，对应 P22_105。两份原文均声明 CC BY-NC 4.0；annotation 仓的 license.txt 同样如此。[S1–S4]
本轮明确为非商业研究候选，不因 NC 条件停止正常研究准备。接收包保留作者署名、数据集引用、许可链接、原视频来源及裁剪/重采样/破损等修改说明；不声称商业部署授权。
Bristol 两 catalog 的 Licence 字段另写 Non-Commercial Government Licence。这个元数据不一致保持可见：媒体适用依据定位到各自 deposit 中对全部文件作声明的原 readme，不删除 catalog 或自行替发布者改写许可。[S5,S6]
完整原许可文件已只读取得并计算 SHA256。它们的 hash 证明本次读取身份，不是媒体完整性的替代，也不是对所有第三方权利的额外授权。

## 3. 严格时间关系与真实配对待验项

对 action 区间 [a,b]，固定 t0=(a+b−1)/2、t1=t0+1。则 t0−a=b−t1=(b−a−1)/2≥1/10>0；因此整个一秒窗口严格被 action 边界包住。
音频取同一原 MP4 在 [t0,t1) 的真实音轨，16 kHz、mono、16,000 个样本。不得用 narration 录音、网页配乐或另一文件替代原环境音轨。
视频四个查询时刻为 t0+(1,3,5,7)/8，输出 4 fps、四帧、总时长一秒；PNG 查询 t0+1/2。查询时刻都位于窗口内部。
实际解码时必须记录 stream id、timebase、PTS、每个源帧的覆盖区间和音频插值所用源样本的时间。不得用舍入 fps×秒代替真实 PTS；所有所用源时间还必须在 (a,b) 内。
固定选择“覆盖查询时刻的最后一帧”，要求该帧实际覆盖查询时刻，不跨解码空洞；如实际覆盖/音轨/时长条件不成立，拒绝候选并保留原因，不自动挪动窗口或换一条更有利片段。
人工 action 描述覆盖整段，并不自动证明其每个词在选中一秒都可由声画验证。接收后须按预声明的内容核查规则记录一致/不确定/不合格，不把原标注视为无误差总体真值。

## 4. 从原件产生真实 target，而非标签模板

下表是待实现并在训练前冻结的确定性目标流程；版本、原字节和实际结果仍须记录。它不声称现有 first12 已验证这个一秒配对协议。

| 模态 | 从该原视频/标注得到的干净目标 | 神经 head / writer 输出边界 |
|---|---|---|
| Text | 原 narration 的 UTF-8 字节，逐字保留；当前 16 条均为 ASCII 子集，9–24 B | 64×257 logits，token 0–255 是 byte，256 是 EOS；64 位置内必须出现 EOS，之前字节须严格 UTF-8；无 EOS/非法编码按预定失败值计，不能替换成参考 caption |
| Image | 同视频 t0+1/2 的真实帧，固定 RGB24 转换与 32×32 重采样 | 3,072 个连续输出实际量化成 RGB PNG，不用 noun/verb 标签选择图片 |
| Audio | 同原音轨一秒，固定混声、重采样、PCM16 规则，16,000 samples | 16,000 个有界输出实际写 mono 16 kHz PCM WAV，不用标签合成预置音调 |
| Video | 同原视频四个固定时刻，32×32 RGB、四帧、4 fps、一秒 | 12,288 个有界输出实际写固定 raw-DIB AVI，并从生成容器解码供反馈，不把帧 ID 映射回原视频 |

具体数学约定：
- RGB 重采样采用固定中心最近邻：输出像素 j 对应 floor((2j+1)W/64)，高方向同式；越界仅按定义夹到最后像素。原色彩空间到 RGB 的实际库/版本与矩阵另固定记录；这是一项低分辨率目标变换，不宣称自然语义不变。
- 音频先按原 PTS 得到各声道样本，固定算术平均混成 mono；在 t0+(i+1/2)/16000 查询并作相邻原样本线性插值。覆盖不足、非有限、缺音轨拒绝；不能零补缺失原音轨后仍称其存在。
- PCM 目标与生成 writer 使用相同预声明量化：clamp 到 [-1,1]，乘 32767，round-to-nearest ties-to-even，写 little-endian signed16。实际重采样/转换误差与协议版本留在数据 lineage。
- Text 长度域为最多 63 个 UTF-8 **字节**而非字符；第 L 位置放 EOS，后续训练 padding 也为 EOS。遇超长候选时拒绝，不截断成另一语句。推理字节解码采用 strict；输出可读文本与训练 surrogate loss 不应混同。
- Writer 只能接收当前 head 数值；不能接收 narration_id、clean target 或按 record_id 检索 target。上述像素/PCM/字节重建任务仍只是有限自然数据重建，不等于已有预训练自然生成 decoder 或自然语义泛化。

### 4.1 事前固定的一套破损输入

仅提出一套固定、无 RNG 的条件恢复任务，不在模型结果出来后挑破损强度：
1. Text：以原 Unicode codepoint 的零基位置 j 计，保留空白和偶数位置，其他 codepoint 替为下划线。当前 ASCII 字符串因此仍是合法 UTF-8；原长度、部分字符和空格结构属于明确允许的输入信息，不称完全盲生成。
2. Image：32×32 中行/列 8–23 的中央 16×16 区域置 RGB 128，其余为原目标像素。
3. Audio：PCM indices 4000–11999 置零，其余保留；不进行样本级归一化或以目标统计选 gain。
4. Video：完整中间两帧（indices 1、2）置 RGB 128，首末两帧保留。图像与视频同源的冗余是本条件任务的一部分，应在对照中一致保留。

所有破损规则由数据 owner 一次生成，保存 clean target 与 corrupted input 的分离清单。完整自然原件和目标在 evaluator/训练监督侧；actor 只取得 corrupted input 的固定编码、缺失/预算字段以及已实际生成并解码的 feedback。
不能将干净 caption、target pixels/samples、target loss、视频/参与者 ID、未观察 innovation、未来分支或目标相关菜单放入 public h。teacher/evaluator 有目标读取权限，不等于 actor 可见。
四模态的缺失 mask 与融合接口沿 v2；h_next 仅从旧 public h、所选动作、真实 decoded observation 和剩余预算更新。两条相同 public history 必须使用同一条件策略。
不能在隐藏 target 不同但 public history 相同的两个调用中，因私有索引生成不同动作菜单。eval 目标只用于最终预先固定的比较，不用于选择 proposal、超参数、seed、数据替代项或停止时刻。

## 5. 逐视频原件读取与失败边界

EPIC_CANDIDATE16_MANIFEST.json 提供 16 个逐视频原 URL，其来源是官方 downloader 的 base URL 和 publisher MD5 表，不是自己猜文件名。URL 此轮未作媒体 GET/HEAD；可达性、原 bytes、实际 file size 与 SHA256 均 null/false。
下一正常读取应在 ROOT 冻结每文件/总字节/时间/输出上限后进行；先接完整原 MP4，记录完整 bytes/SHA256 并核 publisher MD5。响应长度或 ETag 不是完整字节验证。没有授权自动提高上限、删除原件、跨镜像换源或反复试数据。
原始 MP4 预算与派生 32×32/一秒数据、checkpoint/结果预算分别计算。16 个压缩派生 target 可很小，并不能推得原 16 个 1080p MP4 也很小；仅从 11–69 秒时长不可声称总下载大小。
官方大小尚未知，manifest 的媒体 size/SHA、音轨、PTS、内容一致性、dataset_admitted、training_executed 均保留 unknown/false。本清单不是下载器，也不修改已有 96 MiB 训练输出提案或 first12 的源/限额。
失败必须保留原行、URL、partial bytes 身份及具体原因。需要补换时先另冻结候选/排除记录，不在看到收益后替换；本轮没有自动备用名单。

## 6. 来源、原字身份与许可保留

本地纯元数据目录：/dev/shm/hepta-ndu-control-theory-publication/epic_candidate16/；由 ROOT 在 workspace ENOSPC 后明确指定。没有删除共享目录。原始 train/validation CSV、video_info、splits、publisher MD5 与三许可文件在该目录。
完整媒体未读取；可见文字和原 metadata 原行不是媒体 SHA 的替代。完整表的来源/大小/SHA256/Git 内容身份在 manifest；各行原字段和 split 不因本实验分配而重写。
此清单使用 publisher 明确面向非商业研究的许可继续推进；对 catalog 标签不一致和待验内容保持记录，不将其偷换为无限商业部署权限。

- [S1](https://data.bris.ac.uk/datasets/3h91syskeag572hl6tvuovwv4d/readme.txt)：55 原件 deposit README，SHA256 d20856a95913ee3dd22d9ef2953bc59b309350e276edaa3a79540c7bbacb8347。
- [S2](https://data.bris.ac.uk/datasets/2g1n6qdydwa9u22shpxqzp0t8m/readme.txt)：100 原件 deposit README，SHA256 4198f81adff3055373fbf635475992d5b2227df8f9796d670f3bcf08fa74e260。
- [S3](https://github.com/epic-kitchens/epic-kitchens-100-annotations/blob/master/license.txt)：annotation license，Git 03889f6757f0b56e5194d4bfcb57dcb66a7abd41。
- [S4](https://creativecommons.org/licenses/by-nc/4.0/)：CC BY-NC 4.0 官方许可说明。
- [S5](https://data.bris.ac.uk/data/dataset/3h91syskeag572hl6tvuovwv4d)：55 catalog；[S6](https://data.bris.ac.uk/data/dataset/2g1n6qdydwa9u22shpxqzp0t8m)：100 catalog。
- [S7](https://github.com/epic-kitchens/epic-kitchens-100-annotations)：标注字段与 README，Git b6cd0f56c744a09589affa280fdb7f7f0385cbcc；video_info Git be226d778c0c80dd68cddc041fac9f6761949cd2。
- [S8](https://github.com/epic-kitchens/epic-kitchens-download-scripts)：split Git 10563a493bb97f4d173876bf8fb9e04c83faf1fb；MD5 Git 5bfdf8891aa1b52e28a19bc26500504bbb332dd5；downloader URL 常量源 Git 442123c9a49fa6a839fed520d4bc62443ab98ad3。
- [S9](https://github.com/ekazakos/temporal-binding-network#data-preparation)：作者原音频基线说明从同一原 MP4 提取；本轮未执行该流程。
