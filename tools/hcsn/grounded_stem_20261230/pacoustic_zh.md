# 用旧录音写入二分类拒答权重

这是开发集再分析。固定的主线来源为 [d0b741e4](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d0b741e452cde900e98e4ab5adccda4aa9b50cc2/tools/parameter_field)。只在宿主写入一个独立字段，继续使用已有 HIA V9 的整数读出。没有改动原 0.1B 的物理参数、旧十类读出或生产权限。求解是有监督的闭式加正则线性拟合和限额修补，未用反向传播。只允许否决原有提案。

## 支持集和评估

* [Speech Commands v0.02](https://huggingface.co/datasets/google/speech_commands/tree/a751309c0fd613e8a5d30d77900f30e8b42bc2da/v0.02) 的旧 validation 已在仓库其他试验使用。Pete Warden，Google，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。只接受 291,783,181 字节及代码内 SHA256 对应的 9,982 条。分析做降采样和聚合。未用 gword、旧 test 或新标签来拟合、选候选或设阈值。
* 对相同说话人组、16 kHz PCM 或 8 kHz 门输入取连通分量，按每个分量最小键与固定前缀散列分五折。分组 2、3、4 做基础拟合，1 做有限修补，0 只做复验。无旧提案或无描述的行不参与拟合，评估不删行。Parquet 标签列会由 Arrow 读入，仅将本阶段需要的行转成 Python 监督标签。整组来源此前已经见过，不作为新盲测。
* [原 AudioMNIST 600 条](duet_zh.md)沿用 [openmic](openmic_plan_zh.md) 按波形摘要确定的第 0 折，360 条作无词标签参考、120 条定标，余 120 条复验。保留原合成两音色 140 个普通测试和 8 个同音测试。合成标签只在评分用。波形和逐条缓存留在本地私有区。
* 同一评估行同时计入原提案 raw、旧四票一致且最小千分差至少 150 的 legacy、原 openmic 主门和全部新臂。static、no_votes、no_bank、joint 均一次使用所有拟合及修补行，去掉指定特征或保留全部。initial 仅拟合基础行。free 和 protected 在 initial 上用同样的修补行、负例顺序和累计范数预算，前者不保护。guarded 在 protected 上加歧义保护，是唯一主方案。joint 是同支持范围的一次性解，对照不缩小训练分母。它和有选择的修补在每行实际用量上不同。no_votes 仍需原分类器提案，no_bank 只移除近邻分数两列。
* 每个分组报告正确、数字错、数字拒答、普通词或同音词误放以及各数字正确。pooled 直接合并全部评估行，受人为设置的组别比例影响。主判据看旧 validation 的第 0 折。相对原提案，若原正确 C 与非数字误放 U 都正、新正确 c 至少一半、每个数字至少一条正确、误放 u 满足 uC<cU，才算相对通过。另比较与 joint 的每条效用 (正确−10×全部错误放行)/样本数，各项分别报告。即使两项都通过也不构成操作资格。

## 直接写入和冲突

[数据缓存](pacoustic_data.py)复用 margin_cell.audio_one 的旧提案、一致性及两个分差，human_digit 的无词标签描述，vowel_cell 的三个证据统计，以及 openmic 的时序近邻主分与倒序比。静态 H 为常数、12 维全局倒谱和能量、过零率、嘶声。附加 U 为首尾各三个倒谱、起始嘶声、四个旧读出分量、三个元音证据及两个支持度。每个标量先限幅到 ±1，再按 Q12 舍入。用固定整矩阵把七个局部量改为相对全局均值的差。变换后各分量绝对值至多 8192，不重新截断。坐标和源摘要随候选保存。

[新字段](pacoustic_field.py)用三份分块 augmented_leaf 保存加权 [H,U] 与目标的充分统计，用 merge 合并，再由 transport_augmented 实现 H T + U Vᵀ。静态消融只保留 H。正确数字目标为 (+0.5,−0.5)，其余对调。每类总权重 1/2，按平方根同时缩放输入和目标，岭系数 1/512。ridge_recover 的结果与原始展开行的独立堆叠最小二乘逐项比较，要求最大差小于 1e−9 且 Q12 权重相同。这里的浮点核查不构成区间证明。摘要尺寸只含数值字段，另需行号和坐标。改变音频骨干时，除非能在原始行验证上述特征关系，否则不得复用。

修补只看修补折。按错误放行分数降序，每个旧提案最多选一个，最多四个。每项找最近且当前正差至少 1/8 的正确样本作保护点。保护臂用这些向量及先前修补成功点的正交基，调用 minimum_margin_patch 使拒答至少领先 1/8。apply_margin_patch 按父字段身份写入。累计 Frobenius 长度不超过 1，受限方向或预算不足时记录失败。核查真实 float64 保护分差及 Q12 后决定，量化后的新拒答差至少 1/16。整数保护点分差仍可漂移，另报最大漂移和最终歧义门拒答数量。若保护点 x 的正差为 a，反例 y 需求负差 −m，则新权重必须满足 √2‖W新‖F‖x−y‖₂≥a+m。方向不足时不能强写。

零权重的目标给出初始 ‖W‖F≤16。修补后至多 17，两行反对称，每行范数至多 17/√2。Q12 单个系数不超过 65536，32 项有符号整数点积绝对值至多 2³⁴。用一行权重 w 和反向特征 [x,−x] 调用 choose_receipt，最低分 t≥1。主臂每条实际调用 VM，其他臂用整数复算。宿主的浮点特征、分解、正交投影仍未进入 VM。

对训练可用行，若两个相反目标的特征在每轴相差至多 16 个 Q12 数位，就把两个端点都纳入集合 A。主门阈值取 1+8‖w‖₁+max(0,max_A w·x)，空集时最后一项为零。由三角不等式，每个 A 端点的逐轴 ±8 数位邻域都无法通过。此阈值只加一个整数，可能误拒大量其他正确行。其保证限于已暴露的特征冲突，不能推出实物音频受扰范围或未知同音词的安全性。两个完全相同的输入若要求相反的授权，任一确定性读出至少错一条。对保护 e₀、差为 1/2 的例子，要在 e₀+t e₁ 处反转为 −1/2，最小更新范数是 1/(√2 |t|)。t=0 不可行，t=1/4096 时约 2896.31，t=1 时约 0.7071。[独立 V8 对照](pacoustic_bound.json)还覆盖四个冲突端点的 1,156 个整数扰动测试及一个可保留的远处对照。

## 独立重放

Python 3.12、NumPy、SciPy、PyArrow、原 HIA 和两种旧 flite 音色。PF 指向上述固定提交的 tools/parameter_field，三份源码在执行前核验字节。VALID 只接收之前的 validation。CACHE、TRIAL 为两个尚不存在的私有临时子目录。日志和凭证须放在子目录之外。数据步最耗时，完成后可复用同一批绑定的特征。

```sh
set -e -o pipefail
umask 077
sha256sum -c pacoustic.sha256
node pacoustic_bound.cjs | cmp - pacoustic_bound.json
python3 -IB pacoustic_test.py "$PF"
python3 -IB pacoustic_data.py "$VM_ROOT" "$AUDIO" "$VALID" "$CACHE" > "$CACHE.seal.json"
python3 -IB pacoustic_run.py "$VM_ROOT" "$PF" "$VALID" "$CACHE" "$CACHE.seal.json" "$TRIAL" > "$TRIAL.seal.json"
python3 -IB pacoustic_score.py "$VALID" "$AUDIO" "$CACHE" "$CACHE.seal.json" "$TRIAL" "$TRIAL.seal.json" > "$TRIAL/report.json"
```

封存后可单独重跑评分，核对复验行音频、每个原始整数分数对应的决定、字段、数量和摘要。评分会在内存中重新生成原合成词验证身份，不播放。缓存绑定实际输入、旧提案、特征及来源代码，未公开录音。评分器不会重新运行 VM 或从原始波形重算全部特征。若缓存与凭证共同替换，仍须依赖外部事先记录的摘要。本文只预先固定方法。Python 与声学效果待实际运行记录。
