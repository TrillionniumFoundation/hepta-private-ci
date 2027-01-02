# rank8 实际结果独审与语音表示边界

## 独审结论

冻结 `e4701ca599253db26b34f7dfadaaaed05634aeb8258cb6d68dc0c2c09c4f95b4` 的唯一实际运行完成，但 rank8 头未通过固定 validation 保留门；最终选择仍为 silence。实际写入静音末层后的保留门通过，不表示 rank8 被采用或语音质量提升。

本次 173 行 stdlib 脚本 `read_retained.py` 对保存原件做 2,218 项检查，全部通过。没有导入候选、Torch/NumPy，没有加载私有 hidden 或模型数组，没有新增模型/PCA/拟合/求根/评分。独审结果 `INDEPENDENT_READBACK.json` 为 16,224 B，SHA256 `474513b4ab4f69bce1330b0e33efbd07ee360cb75f94feaafa9d9f9beb1cb809`。原科学源和原回执均未修改。

## 原件与选择顺序

| 原件 | 字节 | SHA256 |
| --- | ---: | --- |
| RESULT.json | 87,269 | 16cb14c779dc1c69e96eecaa6d952d90a01680631f041ed821ecd774c1b74d92 |
| CV_SELECTION.json | 165,534 | 9bb306e16a0a4a3e745fb36e2ee99203fbb2165574742fb304a6158d712d3ff3 |
| SELECTION.json | 15,980 | 3d19fbd8425b4f6928f2cc0638fd387b1df5f98b2006dd70e669c0571b895197 |
| EVENTS.jsonl | 290,385 | dbb74e92079af325ede638ffd396291b2aa7723aefe950d9988ab23c9f553932 |

本地 42 份科学源逐项与 e470 freeze 一致。保存的前后身份记录原字节相同，内含 14 inputs、42 sources、8 wrapper 身份；本次没有重新读取这 14 个私有输入，不能把对身份记录的核对写成新增原媒体复验。

四个 fold 各 48 training/16 held 行，互不重叠且 held 恰覆盖原 64 行一次。每个 fold 的 PCA/head 拟合行与 training 行绑定。encoder 原先已在这些训练说话人上训练，因此这是给定该 encoder 的 head 留说话人验证，不是 encoder 未见说话人泛化确认。

| λ | OOF speech MSE | OOF 共同 NDU |
| ---: | ---: | ---: |
| 0.000001 | 0.006313167022258664 | -0.2800458146582627 |
| 0.001 | 0.006292052286907823 | -0.2800406461162549 |
| 1 | 0.00529093487505161 | -0.2797956505310448 |
| 1000 | 0.0049297123251464976 | -0.27970727654378613 |

四项 OOF MSE 都高于原训练静音值 0.004929705529560645。λ1000 的 OOF 共同 NDU 比训练静音低约 1.658931×10⁻⁹。原合同只在四个预设 λ 内排序，不保证优于静音。OOF seal 事件1204先于首次 validation操作1303；最终 selection1343先于首次 test操作1344。两次 seal 的文件身份与事件/RESULT 一致。原同分规则及 F64 排序没有升级为实数区间分离证书。

## 完整重拟合的负结果

| 候选 | train MSE | train门 | validation MSE | validation门 |
| --- | ---: | :---: | ---: | :---: |
| original | 0.004946989110510143 | 假 | 0.00037239308774690354 | 假 |
| silence | 0.004929705529560645 | 真 | 0.00030650454992974256 | 真 |
| rank8, λ1000 | 0.0049277569034791874 | 真 | 0.0003065081519211146 | 假 |

rank8 比静音的 train MSE 低 1.9486260814573914×10⁻⁶，validation 高 3.6019913720545388×10⁻⁹。保留门固定为 `candidate <= ceiling + 2e-12 + 2e-10*abs(ceiling)`；这里 validation 容差2.0613009099859483×10⁻¹²，超额约为它的1747.436倍。共同 NDU 相对静音的差为 train +4.768276532507443×10⁻⁷、validation −8.811423812815633×10⁻¹⁰。

rank8 未被选中，所以没有它的 test 预测或 test 分数。test只评价原模型、静音和真实所选权重。最终静音 test MSE 为0.0001626565077991375，共同NDU为-0.2774219673406991。它们不能填写为 rank8 的 test 成绩。

## 计费与实际权重

1,435事件连续、时间非递减，716操作 begin/end 全配对，无pending。独立逐事件汇总与RESULT全部计数一致：72个B8模型批次/576模型行，5 PCA，589 ridge solves，17参数折叠，18双路径head检查/384head行，15共同NDU根/1,200二分，0 backward。

dense MAC共608,744,768：模型415,531,008，PCA声明产品1,003,520，ridge声明产品38,659,392，参数折叠40,108,032，head产品113,442,816。SVD/线性求解算法内部工作、非线性、I/O和host开销不在这些MAC内，调用数和运行时另报。费用没有扣入本实验原共同NDU，不能称动态计算成本已被纳入优化目标。

真实只更改speech.decoder.2.weight/bias，其余参数身份不变；最后内存参数与写回后的身份一致。所选静音train/validation/test的实际Torch输出与其预期数组最大差均0，最终统计等于silence基线。该实际Torch验证不延伸到未选rank8的test。actual_candidate_accepted=true、rollback=false、严格优于静音质量=false、production_adoption_authorized=false。数据已暴露，不是pristine confirmation。

## 相位、符号与信息压缩：源码事实

`training_data.py` 107–129使用signed int16→F32除32768→F64，source与target为相同PCM的视图/克隆，长度mask仅排除padding。这一二进制缩放精确保留int16数值及符号，没有转为幅度谱、绝对值或功率谱。

`speech_models.py` 34–56将4096样本按顺序分成64×64帧，调用stem；只取最后有效帧的两层b/ready，拼成128维。decoder先Linear(128,64)+tanh，再Linear(64,4096)+tanh；没有原PCM旁路或decoder长度输入。`upstream/model.py` 190–204先逐帧Linear(64,32)；110–112的RMS normalization是向量乘正标量，不是把向量替换成RMS。79–92、124–153保持有序递归，通道/时间率依赖输入，不能称全模型被强制为符号或移相不变。

rank8的真实hook位于decoder[1]（run_rank8.py 105–143），因此其输入是末状态后的hidden64，再压为8维。它没有使用全帧状态轨迹，也没有新原始波形通道。逐帧64→32线性映射在完整实数域上必有非零核，末状态与hidden64进一步压缩；但这不证明当前有限PCM样本实际碰撞，亦不证明此次失败已归因到相位丢失。

保存的静音MSE是逐例有效前缀均方能量均值：train0.004929705529560645、validation0.00030650454992974256、test0.0001626565077991375；train/validation比16.0836292、train/test比30.3074595。它们支持幅度分布差异，不能证明条件均值为零。当前结果没有区分表示不足、相位/时间对齐、样本量和替代目标各自的因果贡献。

当前拟合仍是atanh(clipped target)的train-only加权ridge surrogate，随后以原MSE/NDU检验；不是原tanh/MSE/NDU凸子问题的最优解。仅在同一hidden上组合低维读出不能预设收益。

源pins：speech_models.py 4,981B / 704a024374942aacacaeaa26940291b6e363a587f12d8748d9052ae25317a344；training_data.py 7,533B / d4067bb522a4633dd9835bb40ab6fbc6b56c4690670161dff5cccee470c7ef9a；upstream/model.py 13,012B / 3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3。全部42源原相对路径与pins保留在独审JSON。
