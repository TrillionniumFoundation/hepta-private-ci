# 四种事件数据集的项目使用记录

核对时点为 2026-11-29 23:52:18.462968 UTC 的全引用快照，同时检索已有研究报告和证据包。逐一检查该快照中 95,960 个唯一 Git 目录的 3,820,029 个直接目录项，对大小写、连写和分隔符作变体匹配。历史材料另扫描嵌套 34 个 ZIP、约 63 MB 可读内容和索引匹配行，检索到的四处独立字样“SSC”均位于嵌入压缩数据的编码字串。此前为对象身份建立的 237,525 个 blob 总账，其内容哈希逐个核验过；其历史全文扫描的关键词不包含这四个数据集，所以本次没有把这些对象全部计作数据集全文排查。未命中记录只限定在所检查的项目证据。原子快照与封存材料有各自的时间。 [前次报告与证据包](https://chatgpt.com/library?file_id=libfile_fde3_f-b571d12856088191ad48a792fcd4bb88_0ce1b0b60ad08191b6976e2fe4851ad1&account_id=personal)

| 数据集 | 项目记录 | 对新评估的判断 |
|---|---|---|
| Spiking Heidelberg Digits，SHD | 六条 SHD 命名分支。11 月 27 日表中已记录 2,264 条官方测试音频的说话人平衡准确率，构造法较冻结随机特征 +23.20 个百分点，较同壳 BP −0.073，区间 [−5.14,+4.20]，较开发集选定的 CNN −9.39，区间 [−12.96,−5.75]。 | 可复验既有成绩。相同官方测试录音先前已经打分。 |
| IBM DVS128 Gesture | 已核材料没有 DVS、DVSGesture、DVS128、IBMGesture、AEDAT 的训练、加载、评分或命名档案。 | 四者中历史重叠疑虑最低，适合作本项目新传感器和新主体评估候选。作者确立 23 人训练、6 人留出。Tonic 版保留真实相机事件，已经切成动作段并将时间精度降到毫秒。 |
| Neuromorphic MNIST，N-MNIST | 未查到此前运行事件版的记录。仓库保存普通 MNIST 数组和按模型、种子分组的研究测量。 | 作者用 ATIS 传感器扫动摄录原 MNIST 的同一组 60,000/10,000 训练/测试图。可声称事件表示新，而全语料图样的独立性需要逐图核对。 |
| Spiking Speech Commands，SSC | 未查到官方 SSC 尖峰 HDF5 的运行或分数。11 月 28 日研究分支明确存在一份 Google Speech Commands 来源文件。仅凭文件名无法判断下载成功、使用的版本、片段或划分。 | 作者从 Google Speech Commands v0.2 转成 700 通道的人工耳蜗尖峰，35 类，75,466/9,981/20,382 条。母录音交集尚需核对。 |

[SHD 原研究结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/21e979fe97cc35d686ea3ea8336b02d6b962cd77/qualification/hcsn_new_boundary_20261127/shd/RECOVERY_RESULTS.md) · [项目普通 MNIST 原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b23212876226715c4388cc8331e84b67555bee5/experiments/hcsn_free_boundary_v1/data/study001/mnist.npz) · [项目 Speech Commands 来源原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/81d9753a4d9f28e24df1321da95f17fa746dbdb0/qualification/hcsn_finite_multilayer_edit_20261128/SPEECH_COMMANDS_SOURCE.json) · [Heidelberg 数据作者](https://zenkelab.org/resources/spiking-heidelberg-datasets-shd/) · [N-MNIST 作者](https://www.garrickorchard.com/datasets/n-mnist) · [IBM DVS Gesture 论文](https://openaccess.thecvf.com/content_cvpr_2017/papers/Amir_A_Low_Power_CVPR_2017_paper.pdf) · [Tonic 原加载器](https://tonic.readthedocs.io/en/latest/_modules/tonic/datasets/dvsgesture.html)
