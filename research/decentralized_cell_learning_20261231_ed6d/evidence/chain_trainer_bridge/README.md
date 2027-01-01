# 真实 QR/SVD 候选接入原 Native Head V2

这次从冻结 training 正文真实计算候选参数，再经原 V2 的 parent/candidate/selected-next-use 三个冷进程执行和独立读回。它补上原先纯手工候选 fixture 没有训练生成的一段，仍是同 operator、合成两类、固定特征的功能实验。

## 实际结果

| 项目 | 原观察 |
| --- | --- |
| 分区行数 | training 8，calibration 0，future 6，retention 4，next_use 4 |
| 候选 | 88d614e71455946a9a57286d303b15d2a15c6773f125f348ec4b0fc0ef6111af |
| 重复性 | 两个独立 trainer 进程产生完全相同 candidate 与 mapped_training 字节 |
| Future 分类 | parent 3/6，candidate 6/6 |
| Retention 回退 | 0 |
| 原决策 | Selection |
| 已选 head 的 next-use | 4/4 |
| Parent next-use 冷进程 | 本轮未另执行，字段为 null |
| 越界控制 | 实际solver返回超出Q24参数范围；原进程exit1，没有发布candidate |
| 源与输入 | 冻结正文、parent、spec和原reader前后hash一致 |

这6条future数据没有传给trainer，但来自同一明确编写的合成分类规则，不是独立用户或跨域泛化证据。next-use 4/4不是对未执行的parent-next-use成本或效果的测量。

## 数据与算法

两个输入坐标乘Q24。标签规则为第一个坐标小于零则read，否则search。训练8点：x属于{-3,-1,1,3}、y属于{-2,2}。其他三分区使用不同坐标，task全局唯一，cluster/event/outcome/feature身份跨role不重合。原V2分区reader已验证这些屏障。

Parent action weights为零、read bias为Q24/32，因此为明确常量基线。value行为[Q24/4,-Q24/8]、bias为Q24/2，uncertainty行为零、bias为Q24/16，abstain threshold为Q24/8。这两条额外行和bias在候选中逐字保持，避免将未参与拟合的head部分重置为零。

薄桥 fit_cell_head.py 仅接受training.jsonl、parent.json、六字段spec以及固定源码路径；不接受future/retention/next_use标签。它将action标签显式映射为indicator(action=label)-1/action_width；这不是教师logits。

计算复用Hepta f7b7fde8da1ef3c96ef904e51eeef686faf538b6的tools/parameter_field/mergeable_readout.py。leaf/recover使用既有QR/SVD与closest-to-prior语义，rcond固定1e-12，**没有ridge参数**。solver SHA-256为f5c411891252fefcfd92bcfc1de9ace67123e0fb2e8ce8ad68ade0730091c7d9；薄桥SHA-256为e4583e9b94dba9a7491f701e84269ac6bd62ace32c54f737d82a3527c856423a。结果经nearest-even取整转Q24，超范围直接拒绝，再由原native.validate_head验证完整head。

原solver报告的0.8000000000000002是其centered训练目标，不是未来分类错误率。共同logit方向保留原prior语义，两个action bias均为262144；不把它解释成另一个ridge最优解。

## 固定来源和实际链接

- Chain wrapper：264ee88493062598a507d50c68f8c590554a4cf8，tree f5acb0d8dc4f8fe98b2e7f86eb4868d8ebbf6e04。
- Native evaluator：Hepta 9d03b7c178fcf250395dbb5757f7f0ed87511952，tree82dffafa30c30d03b2311bfd0ec33ee707b23ef9。
- Native ELF：34c567a1e79e87cc663d99e2bfab505186861ccc3d8e67f6ab58f0cb2db91397。
- PRETRAIN_FREEZE：0976fba3617d82187e0fbfda2a180d700b59ae95aafaee0732bd8e82ff77583b。
- 原训练外层回执：7f26382adf5f8931edbc9cbc540c2a46c2540cca6696759c4c2185617391ab1a。
- 原三冷执行job：1a2cb6fa163-13a23-3054。
- 原native COMPLETION：76b8f2739e1eb3c3c066caaa1650545bb651652a81bd6e121cd0ea9a342e1a04。

本目录input-verification.json记录本地材料链接；原TRAINER_RECEIPT、外层真实argv/exit/log/输入及源前后hash均保留。新V2 admission的Chain source_pair使用实际264ee884，不沿用旧手工fixture的8ec1f0ed。原21项测试和原V2 namespace/权威字段完全未改。

## 成本分开记录

| 测量范围 | 结果 |
| --- | --- |
| 第一trainer完整子进程wall | 142385187 ns |
| 第一trainer归属CPU | user 0.074686 s + system 0.020906 s |
| 第二trainer完整子进程wall | 84103157 ns |
| 三个native冷进程原collector CPU总和 | 154928000 ns |
| 三个native冷进程原collector wall总和 | 608634345 ns |
| 外层V2 execute调用wall | 1372753812 ns |

这些窗口不同，不能相加后宣称完整分布式训练成本，也不支持一般训练加速结论。特征由明确的合成生成器提供，未训练表示，没有教师API、GPU、网络、存储或链结算成本测量。

## 留存与发布

60个小文本/元数据文件共186098字节已按远端SHA-256转存，TRANSFER_MANIFEST.json记录它们。57个运行原件的子集由SMALL_FILE_MANIFEST.json标识；其余是完整库存和包描述。

共同原件ZIP仍位于ROG：

```text
/home/qian-qi/work/chain-decentral-native-ed6d/qrfit-v1-original-run-001.zip
bytes: 738852
entries: 107
uncompressed bytes: 2103085
sha256: b847d875b21a946101ea78ed5631919aa10efe9b1f229fe5dc15ece201c2dfb5
```

该包包括两次trainer输入/源/mapping/candidate/receipt、原rawlogs、overflow失败、完整五分区、实际ELF、native请求/measurements/源/COMPLETION。两个原目录保持不变：

```text
/home/qian-qi/work/hepta-decentral-native-ed6d/trainer-bridge-v1
/home/qian-qi/work/chain-decentral-native-ed6d/trainer-bridge-v1
```

原native-run位于cold-evaluation-001/native-run；读回仍绑定原路径。ZIP是原件传输，不承诺任意重定位后的直接读回。

建议追加到既有V2分支docs/development/evidence/qrfit-native-v2-20261231-ed6d/；交付后继commit不是原受测源。

## 未关闭的边界

training_lineage_verified、execution_authenticated、statistical_independence_established、independent_user_evidence、candidate_adoption_authorized、final_use_authorized、cost_completeness_verified、learning_reward_authorized、settlement_authorized、production_activation等原旗标继续为false。本地材料核对与实际进程观察没有变成原生owner完成的学习checkpoint、独立来源证明或付款权限。

本轮建立的是“冻结正文→实际解析生成候选→完整Q24 head→原三冷执行/读回”的受控功能链接；不宣称生产去中心化学习循环、通用BP替代或foundation model形成。

