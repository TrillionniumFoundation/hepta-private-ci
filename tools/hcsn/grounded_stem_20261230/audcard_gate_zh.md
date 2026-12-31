# 从两个整数候选表到 HIA 交付或拒绝

本轮复用[首批已封存](audcard_seal.json)的匿名信号。全部 40 个案例与所有模态控制均已用于先前实验。即使复测时不再给推理进程提供类别，也不能称为新留出、跨域泛化、外部奖励或升级证据。

## 可写参数和动作

[audcard_gate.py](audcard_gate.py) 复用原特征计算，语音给出十个 Q24 代价，图像给出手绘模板每类的整数最小代价。主程序不读测试清单、类别或原始文件名。HIA v9 对每列独立排序，严格更小才替换当前第一名，并保持第二名。全量模式同分取较小数字，有门槛的模式拒绝并列。每次真实调用都把返回值与普通整数复算逐项比较。只记录调用轨迹的摘要。

设最低与次低代价为 m、n，阈值 t 以千分数给出。语音采用 1000(n−m)>t(n+m)，同时要求 m 至多为四舍五入的 0.68×2²⁴。图像采用 1000(n−m)≥tn。t 为零时只检查信号存在及候选范围。间隔与上限来自[旧语音参数](human_digit.py)和[旧图像参数](optical_weights.json)，不同特征上的这些常数没有新的校准保证。

|模式|语音 t|图像 t|
|---|---:|---:|
|full|0|0|
|audio|35|0|
|image|0|120|
|joint|35|120|
|strict|70|240|

门槛是显式整数输入，两列各用一对设置。保持模型和原数字不变，仅允许撤下某一项。单轴缺失时语音槽用 10 表示无效，视觉数量用 0 表示无效，两个校验位置均用 10 表示不能交付。HIA 对可用数字生成槽号、数量及提交和撤销两位校验，[输出端](audcard_gate_emit.py)直接用这两位校验渲染四类文件，另行核对原校验公式。未放行不生成工件。这里没有将音频特征、图像模板或门槛写进 STAR 的 F32 分区。

一个完整信号复测只计算 40 份语音、40 份手写和缺失标志。每个设置执行 82 次 HIA 排序，再对七臂各 40 个任务做组装，共 410 次排序和 1,400 次组装。缺信号、静音和空白必须在原特征入口拒绝，重复观测只使用同一提议。full 还原原预测格式后的字节摘要必须等于首批封存摘要，否则停止并记录量化或环境差异。

## 复现

推理区放原盲推理所需文件以及 audcard_gate.py、meta_source.py、hia_draft.py。VM_ROOT 是已有 hia-vm-sources.sha256 与 hepta 目录所在根。发件区只需 audcard_gate_emit.py 和 audcard_emit.py。收件、评分隔离方式见[原运行说明](audcard_run_zh.md)。V8 的算术控制已在固定程序上核对 32,768 个阈值边界、8,000 组合法记录和 840 组缺项，结果见[参考](audcard_gate_reference.json)。原版 HIA 和真实跨进程结果需另有运行收据。

```sh
sha256sum -c audcard_gate.sha256
node audcard_gate_review.cjs --selftest | cmp - audcard_gate_reference.json
"$NUM_PY" -IB "$PRED/audcard_gate.py" "$VM_ROOT" --selftest
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 "$NUM_PY" -IB "$PRED/audcard_gate.py" "$VM_ROOT" < signal > batch
```

从 batch 的 predictions 对象取对应名字的五份预测，逐份用 `json.dumps(x,sort_keys=True,separators=(",",":")).encode("ascii")+b"\n"` 保存。保留摘要和旧失败记录。每个 profile 使用不同的隔离输出文件，以下展示单一 profile。确认全部预测及消费证据已固定后再运行最后的评分命令。

```sh
P=$(sha256sum prediction | cut -d' ' -f1)
python3 -IB "$EMIT/audcard_gate_emit.py" "$P" < prediction > media
M=$(sha256sum media | cut -d' ' -f1)
"$GUI_PY" -IB "$READ/audcard_receive.py" "$P" "$M" < media > receipt
R=$(sha256sum receipt | cut -d' ' -f1)
cat prediction media receipt "$SOURCE" | python3 -IB "$CUSTODY/audcard_judge.py" "$P" "$M" "$R" > report
```

[audcard_gate_review.cjs](audcard_gate_review.cjs) 无参数时接受 JSON 对象。batch 字段为上述完整推断对象，reports 为以五个模式名为键的评分对象。检查预测封存、校验位、HIA 调用量、交付子集和逐题标签一致性。prevented 只计原误写转拒绝，lost 只计原正确转拒绝。不能仅看条件正确率就宣布提升。任何档位在本批都不晋级。
