# 当前 HCSNQ001：真实训练权重的只读检查

**两个主线真实 checkpoint 的布局与参数字均已核验；它们不是同一个 body 上的纯 readout 修改。**两文件的166个参数词全部不同，其中前76个决定时序动力学的参数也全部不同。因此，不能把两模型之差解释成一次等价折叠、一次90参数直接编辑，或本轮获得的新质量改善。

读取固定到 [hepta-private-ci main 8e49e8b6](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8e49e8b6d8ce994d898e19e336b2aa9c6884374c) 的两个训练模型及 TRAINED_EXPORT.json。没有读取 development inputs、golden/prediction 文件，没有执行 native Model、forward、训练、solver 或质量评价。

## 文件和布局

| 文件 | 字节数 | SHA256 |
|---|---:|---|
| trained_raw.hcsnq | 1,526 | 143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299 |
| trained_anchored_folded.hcsnq | 1,526 | 0ceae27ca0dab28d059612fc88d395475e543f349c71c4122eafb3f1204e3f26 |

两份198B头部完全相同，按源码逐字核对 magic、版本、拓扑、六个维度、11个物理常量和七个参数形状。整数头为 big-endian，常量及参数为 little-endian F64。第 i 个参数位于198+8i；332个读取词全部有限。[固定codec源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/hcsn_qvi.rs)

本检查不调用 native from_parameters 的 softplus/libm 路径；有限参数不是未来任意修改都能通过gain/轨迹有效性检查的证明。

## 权重范围

分段按原 step、initial_state、forward 的固定读取位置，未根据结果重新选择。

| 参数范围/语义 | raw 最小—最大 | anchored folded 最小—最大 |
|---|---:|---:|
| 0–19：输入 drive | −4.442077 — 5.024553 | −3.157874 — 3.170874 |
| 20–27：drive bias | −1.710558 — 1.496439 | −1.503457 — 0.856632 |
| 28–43：Call/Risk raw gain | −1.229084 — 1.732942 | −2.293913 — 1.420853 |
| 44–51：自身 boundary 反馈 | −1.483651 — 4.229549 | −1.514302 — 1.647429 |
| 52–67：跨层旧 boundary | −5.350246 — 6.145957 | −3.499826 — 3.162171 |
| 68–75：初始 boundary logit | −0.659536 — 0.817237 | −0.497534 — 1.093844 |
| 76–155：feature-major readout | −6.459990 — 6.258117 | −130.425812 — 172.170253 |
| 156–165：readout bias | −1.400103 — 2.162689 | −30.727973 — 29.221939 |

| 范数 | raw | anchored folded |
|---|---:|---:|
| body76 L2 | 20.2105907430 | 11.8204902318 |
| readout90 Frobenius/L2 | 29.5193628950 | 543.9708430379 |

readout90 两文件之差的 L2 为534.1349507051。所有平方范数由实际binary64词的精确Fraction计算，开平方只用60位Decimal作显示；完整分数、各输出列9维范数及逐段变化数量见 [RESULT.json](word_audit_output/RESULT.json)。小数显示不用于门限判断。

较大的 anchored readout 范数不是坏权重证据。既有导出manifest明示 W_eff=W_prime/scale，并将anchor项折入bias；scale约为0.0067–0.028。坐标缩放本来就会改变有效readout范数。两个独立训练模型的body也不同，单看两文件不能隔离anchor、训练或折叠对质量的贡献。[既有导出说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/fixtures/hcsn_qvi/TRAINED_EXPORT.json)

## 可直接编辑子空间

源级审核确认：76–165只在全部时序演化完成后读取。因此固定前76词、输入和执行画像时，只编辑这90词不经该源的数据流改变物理状态或8维特征。增广特征H为N×9、readout Θ为9×10，理想实数输出是HΘ。

指定目标改变量D的最小Frobenius编辑为H†D，条件为HH†D=D。精确保留锚点Hp时，令Π=I−Hp†Hp、A=HtΠ，则最小范数保留解为ΠA†Dt，条件AA†Dt=Dt。Hp满列秩9时Π=0，非零目标修改与精确保留冲突。本次没有读取特征、计算秩、求伪逆或生成编辑。

当前10类logit/Call-Risk模型不同于历史fit53六动作/Belief/Continuation Q布局。F32 safetensors事务也不自动等于HCSNQ001 F64 codec或质量门已获原生支持。参数映射通过不代表识别率、NDU或未知环境收益通过。

## 执行与证据

本次唯一只读统计约0.007306秒，读取2×1526B、解码332个F64词。新增forward、native decode、训练、solver、质量评价、候选和熵均为零。Git普通文本fetch曾拒绝二进文件，随后使用工具明确支持的encoding=base64取得原字节；均未触发模型计算。

- 方案 WORD_AUDIT_PROTOCOL.json：SHA 8e04460ca297985c321f142962445496b5ea65b690a06fcc0bc00a8704a4b687。
- 实现 source/inspect_trained_words.py：SHA a646f385f5435b449e350ad6aabfcc4105cbea30dba2188013ef7bc9d89704c4。
- 结果 word_audit_output/RESULT.json：SHA e492fc3ea2f305f1561c21a9ac7c1fe1344835b74b119756e63bcd1227ef87e7。
- 输出manifest：SHA 59cb12279856cb6a18a8c9a740064f05ff564841ded64cd009ace699367a8eb7。

既有export中的训练/识别率保持历史身份。本报告没有重验1495开发样本，也没有把它们当新official test或前瞻holdout。
