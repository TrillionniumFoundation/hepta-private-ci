# HCSNO001 原生双输出资格结果

32 份真实 Rust 执行结果已与原 NPZ 和独立 NumPy QVI 参考作比较，全部通过。
原生 scoped tests 为 **333/333，通过、0 跳过**。这里使用两套明确未训练的合成
checkpoint 和四张合成可见图像，不读取训练、验证或确认集；它是有限实现资格，
不是学习效果报告。训练权重资格另记，不能把合成权重结果替代它。

## 运行与身份

源码先发布于 `9950816b2ef1347def2a6a9fb2987d7fdca7dc3a`；被测版本补充四处
参数名注释，并使用此前格式化的初态 adapter。被测与 fix/fmt 后字节分别保存在
`TESTED_SOURCE_MANIFEST.json`、`FINAL_SOURCE_MANIFEST.json`，没有混成同一个 SHA。
五项新增测试覆盖 malformed envelope/input、F64 roundtrip/模型不可变性、fixed
identity 初始化、实际 QVI prefix、depth=0、费用、ties-to-even 和 categorical。

`just test --locked -p codex-hepta-neuron`、probe build、32 次 binary probe、
scoped fix、`just fmt --base bc902fb7edb8f3683705db73e3eb57fa94ec2fae` 均 exit 0。
没有依赖或锁文件变化；按仓库要求未在 fix/fmt 后重测。独立 diff 审阅确认排版、
注释和 closure braces 以外，Clippy 仅将 `% 2 == 0` 改成等价 `is_multiple_of(2)`。

## 独立比对结果

| 模式 | 输入×退出 | 比较的 F64 标量 | 最大绝对差 | 最大 scaled 差 |
|---|---:|---:|---:|---:|
| fixed | 4×4=16 | 8,656 | 5.10702591327572e-15 | 2.1373240994496183e-15 |
| conditioned | 4×4=16 | 8,656 | 1.2656542480726785e-14 | 5.340516823023203e-15 |
| 合计 | 32 | 17,312 | 1.2656542480726785e-14 | 5.340516823023203e-15 |

scaled 差为 `abs(native-reference)/(1+abs(reference))`，冻结容差为 `2e-11`。
第一版比较器直接通过，没有放宽容差，没有改变模型或数值算法来迎合结果。
比较字段包括400个最终状态存储坐标、encoder输出、累计readout、八维特征、42个
logits、10项token概率、64个连续像素和八项expected renewal event counts。

严格检查同时通过：

- 每个7176-byte模型含891个F64字；NPZ中存在的参数/mean原字保持，fixed缺少的
  48槽明确补零。原生decode→encode字节完全一致。
- 32份binary请求的64个像素字全部逐位一致，没有JSON held-input传输偏差。
- **2048个u8像素全部精确相同**；连续输出可见位置精确复制输入，最终量化包括
  全部64像素。这里只验证mode-L 8×8像素，不宣称原生实现PNG压缩器。
- token完整categorical law、归一化及固定`.37` variate样本一致；固定variate是
  可重放资格输入，不是采样性能或统计独立性证据。
- ticks、费用分别为所选depth、`3+depth`，controller_calls=0；depth=0没有tick。
- source/request/input/model/initial各身份按实际原生F64字复算；四个退出点保持
  相同初态身份。参考运算的微小舍入差异没有被混同为内容身份差异。

## 产物与范围

固定合成模型SHA为 `7a9ad7102b494fa68e13f8c419c2500b4c89b6d39b7e3db68d9a4d896eb42e89`；
conditioned合成模型SHA为 `3bff3b34ab7d3b9b1c814c68b0e302a90baed34d21a96c01eea478f80f5a37b6`。
原生回传包 `native_output_validation_20261225.zip` 初次SHA为
`a171cf036a4c7809728575e221ed5c588a917e9c3d23df13bae604ffd0d1cc51`；后续纯注释
收尾若产生新包，用其自己的新manifest，不覆盖旧包身份。独立结果为两个模式各自的
`INDEPENDENT_OUTPUT_PARITY_V1.json`，比较器为`verify_native_output_model.py`。

该切片完成了固定profile的F64加载、输入→合法冷启动→真实QVI前缀→双头→u8像素/
categorical law的有限资格。费用是抽象encoder/tick/head单位，权限仍为DENY_ALL。
训练权重、独立critic加载、惰性Continue/Emit会话、host grant/receipt、自然多模态
语义和全局最优性各需自己的证据；本结果也不代表远端全仓CI通过。

## 首个真实训练权重的补充资格

`fixed_eta4_seed17` 的原训练NPZ SHA为
`091c59e7cee30d6dab7bc386d9adc4eb52e471e73ee0126af1255b7e12231dbe`，导出envelope SHA为
`58315c106dded871ebd4894cc623c94e977bfa27ab102b94e5e74ffb2aab22d3`。16个原合成请求
经同一已构建原生binary实际执行，exit均为0。独立比较8,656个F64标量，最大scaled差
`1.0550757294121722e-15`，模型/input原字、全部1024个u8像素、token law和费用一致。
第一版比较器直接通过；没有读任何确认行或选择新的策略。

实际binary SHA为 `1ba105e5ccc3b56e4ef327fd4905a1eca77c63bf71d0630efab66cc5839f471c`，
沿用原被测源码manifest，不将之后仅含注释/格式的源码冒充该binary的构建输入。
新请求/输出原包 `trained_fixed_eta4_seed17_native_validation.zip` SHA为
`b82bf6c5329f4230c0e5acda5032862fb34ad4643f1d32b2704736a0444ce3a3`；独立回执为
`INDEPENDENT_TRAINED_OUTPUT_PARITY_V1.json`。这增加了一个真实训练checkpoint的实现
资格，仍不代替该模型在独立数据上的效果证据。

`conditioned_eta4_seed17` 也完成同样16个原合成请求资格。原训练NPZ SHA为
`cce107c934a3b4155b23526a887cd1ae164547e07b3626d0364b002a6e7abd7d`，envelope SHA为
`4daaa5a15309964478be7219b7d64a4621c212960e15076ba585ad1959045474`。同一已构建binary
执行均exit0；8,656个F64标量最大scaled差为 `2.3152075700382716e-15`，全部1024个
u8像素及身份/费用检查通过。比较器和容差未改，未读确认行。原包
`trained_conditioned_eta4_seed17_native_validation.zip` SHA为
`bc669fdcea31bcaa0d7f6693a34b5ec2de41fa6f0c48d0940d075e8376a7b947`。该模式自己的
`INDEPENDENT_TRAINED_OUTPUT_PARITY_V1.json` 保存逐请求结果，不能与fixed回执混用。
