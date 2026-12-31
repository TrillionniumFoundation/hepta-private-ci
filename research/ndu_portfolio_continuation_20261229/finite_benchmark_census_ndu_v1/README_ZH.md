# 固定有限基准的 NDU census：数学与前瞻协议

本包冻结一个明确的有限 capture-index law、数学推导和未来实验协议，状态仍为 SOURCE_ONLY。固定 30 个 capture 的顺序及每项权重 1/30 保存在 [FINITE_INDEX_V1.json](FINITE_INDEX_V1.json)。发表没有执行这份 census，没有新模型、native、采样、评分、统计计算或训练更新，也没有把未来 600 NN / 90 native 上限当成实际调用或执行授权。

阅读入口：[数学正文](FINITE_BENCHMARK_CENSUS_NDU_V1_ZH.md)、[前瞻协议](PROSPECTIVE_PROTOCOL_V1_ZH.md)、[原声明范围](DECLARED_SCOPE_V1.json)。ROOT 完整读取正文、协议、索引与范围并核 17 项；General 的 FORMULA_PEER_SCOPE_V1.json 只代表公式级审阅，不能写成全文 peer。共同 ROOT 出版门及身份读回位于相邻 theory_reviews/hcsn_mean_and_finite_census_v1。

## 数学对象与可得结论

论文以将来钉住的 binary64 loss words 的精确二进有理值为科学目标，区分理想实数 MSE 和 native floor 量化分数。负支撑上的均值、原二阶矩和方差区间保留正确符号；风险 backup 对均值、方差和费用的方向决定上下界组合。

八个 generation slots 加一个独立 setup transform 逐层递推，终端方差罚只计一次。缺失 capture 保留原权重和合法支撑区间，不能只对成功输出重新归一化。即使未来所有 capture 成为 singleton 数据，消失的也只是缺失数据区间，不是尚未解决的数值 enclosure 义务。

有限候选集 regret 使用共同可行集合上的最大 upper 减所选 lower。事后最优不是可在线免费访问未来信息的策略。分 cell 的 NDU 值不能直接平均：总方差还有 cell 内与 cell 间两部分。未知随机成本与未解决的 host 成本继续保留 NULL；不存在一般完整 NDU 净值已计算的结论。

新 30 与旧 50 名称不重叠是 metadata 事实，不证明自然总体 IID，也不证明给定完整输入 X 的未来条件 law。frame3 已知图像重建与四个未知未来视频帧仍是不同任务。原开发 21/34 行、Copy15 四个负净值、失败 W/U=NULL 和原内存证明范围不改变。

## 后续文本来源核对

原 DECLARED_SCOPE 的 SOURCES pending、SOURCE_CANDIDATE 的全文 peer pending 都是冻结时的历史标签；原件不回写。后续仅补读官方 archive 的 SOURCES.md，HTTP Range、固定 ETag、CRC 与字节身份见 rights_followup/FOLLOWUP_RECEIPT_V1.json。

原 README 的 Credits 与 Terms 分别出现 CC BY 4.0 和 CC BY-NC 4.0 文本。SOURCES 列表对这 30 个 Test-Dev 名称的匹配数为 0，因此 30 项逐来源归属仍 unknown，不能由文本随访推断所有像素具有统一许可。三份随访原件在 rights_followup/；它们没有获取图像、解码媒体或访问链接的视频/音频。

## 来源与执行边界

WRITE_AND_PIN_V1.py 是原源码写入/身份检查器：它核 17 个原 pin、split 文本顺序和固定有理权重，然后写文档。728 行 FINITE_INDEX_V1.json 是该固定机械输出，按原字节保留，不能将它视为新增 30 次实验。完整身份原件和来源映射保留已有模型、数据目录及数学依赖的位置，不复制私有媒体或权重。

协议中的 canonical-prefix reuse 尚需独立资格，新的来源、checkpoint、RNG、环境、输入、资源与 RUN 也须单独冻结。论文本身不授权执行；后续具体门不会反向修改这份 SOURCE_ONLY 历史。未来若观测失败或费用未知，仍须保留原行和不确定性。
