# 共享特征上下文：真实误接反例与限定修复

审计基线是 PR #7926 的 `e74adcb76798ae45e5a03ce026c97648ba42367d`。
本目录记录实际 Rust 调用路径的工程反例；人工构造的向量用于验证契约，
不作为真实用户轨迹、跨用户收益、训练提速或模型能力证据。

## 修复的问题

`NeuronRuntimeConfigV1` 分别声明 encoder、tokenizer、preprocessor、
normalization、quantization 及输入特征维数。`CellDefinitionV1::semantic_digest`
验证并绑定完整定义；旧 `SharedEncoderOwnerV1::from_runtime_config` 却只保留
原始 encoder digest 与 generation。共享 batch、head 和本地 partition 随后
只依赖这个被缩减的身份，无法分辨同形状的不同坐标语义。

第一个反例从合法 Cell 定义产生 `[Q, 2Q]`，由权重 `[Q, 0]` 读出 `Q`。
在 encoder、generation 和维数不变时，分别改变四种静态上下文，并由严格检查
原始 encoder 身份的 driver 产生 `[2Q, Q]`。四个完整定义仍通过原生验证。
旧 head 全部接收并输出 `2Q = 33554432`，没有报告身份不匹配。

第二个反例改变训练定义的 preprocessor，而保留旧 head 与数据，旧 dense learner
仍能构造。第三个反例使用不同 preprocessor 的 owner 产生数值和 feature hash
完全相同的 batch，分别替换 training、parent retention、candidate retention；
旧 dense learner 三个入口都未拒绝。这说明数值 hash 不能代替坐标语义身份。

## 最小静态绑定

新增 `canonical_shared_encoder_space_digest_v1(config)`，按下列顺序编码：

1. 域字节 `hepta.neuron.shared-encoder.runtime-feature-space.q24.v1`。
2. 原始 encoder、tokenizer、preprocessor、normalization、quantization 的五个
   固定长度 digest，各为 32 字节，均不得为零。
3. `input_feature_dimension` 的八字节大端整数，范围为 `1..=4096`。

结果由 `Digest32::of_bytes` 计算。generation 仍由原有独立检查约束。
`from_runtime_config` 构造的 owner、外部 request、batch 与 head 使用这个静态
feature-space composite；具体 driver 收到并返回的仍是原始 encoder artifact
identity。owner 额外验证 driver 输出维数等于 config 声明的特征维数。

私有 head、weights、model manifest、native 动力学、config id 和校准 artifact
不纳入此 composite。因此，相同静态特征空间下，不同 Cell 的学习状态不会把
共享空间错误地拆开。正向控制验证这些动态差异仍共享同一 `Arc` 切片，两个
不同 head 分别得到正确读出。

`CellHeadUpdateLearnerV1::new` 用原始 runtime config 重算此身份，拒绝定义与
head 的上下文不一致。原有 training/retention、head、partition 的身份检查
因而可以识别工厂产生的不同上下文。参数学习、科学阈值、授权状态均未改变。

## 冷恢复与兼容边界

Head artifact 的序列化结构没有变更。由此工厂建立的新 head 将 composite 存在
原有 encoder identity 字段；冷 decode 后可从原 config 重算并匹配。实际 dense
candidate 测试会冷加载 artifact、由原 config 和下一 generation 重建 owner，
再检查输出与原 retention batch 完全一致。

工厂的 `encoder_digest()` 返回值发生了语义收紧：调用者应使用 owner 返回的
身份构造外部 request 与 head，而不能继续把 raw `config.encoder_digest` 填入
共享侧。旧的 raw-id head 不会自动升级；dense 准入会拒绝未绑定 composite 的
旧 artifact。不得在没有原始特征语义证据时改标签伪装兼容。

显式 `SharedEncoderOwnerV1::new` 仍接受调用者提供的不透明身份，适用于已有
研究 artifact 自行承诺其完整坐标语义的路径。它不会认证模型或执行 backend。
本修复也不会证明 caller 提供的 tokenizer/preprocessor digest 对应真实执行；
恶意 driver、错误声明、跨模型对齐以及真实原始轨迹到数值特征的可信转换，
仍需要各自的执行与数据证据。不能将此项修复写成所有 V1 artifact 已获认证。

## 验证记录的读法

完整包命令为 `just test -p codex-hepta-neuron --offline --test-threads 4`。
实际结果：**260 tests run: 260 passed (1 slow), 0 skipped**，nextest 53.940 秒，
含构建的外层时间 69.67306709219702 秒，退出码 0。运行前后 97 个包内文件
哈希一致。此处时间是资格命令成本，不是学习速度对照。

随后 `just fix -p codex-hepta-neuron --offline`、`just fmt` 与
`git diff --check` 均退出 0。Clippy 未修改生产代码；格式化只改变两个测试文件
的换行。按仓库要求未在 fix/fmt 后重复运行测试，两个 manifest 分别保留实际
被测和最终格式化源码的字节身份。

| 记录 | 实际用途 |
| --- | --- |
| `red-source.json`、`native-red-summary.json`、`native-red.log.gz` | 四种静态上下文误接，以及合法共享正向控制；1 失败、1 通过 |
| `dense-native-red-summary.json`、`dense-native-red.log.gz` | 定义 preprocessor 与旧 head 不一致仍被接收；1 失败 |
| `dense-batch-native-red-summary.json`、`dense-batch-native-red.log.gz` | 三个 batch 入口的相同数值、不同语义误接；1 失败 |
| `*.red.rs.gz`、`dense-batch-red-source.rs.gz` | 对照实际 RED source SHA 的完整新增测试或修改文件，可叠加在精确基线上复现 |
| `green-source-manifest.json`、`native-green-summary.json`、`native-green.log.gz` | 97 个包内路径身份与全包 260 项原始执行 |
| `final-source-manifest.json`、`fix-fmt-summary.json`、`fix.log.gz`、`fmt.log.gz` | 完成静态检查与格式化后的可提交源码 |
| `environment.json`、`SHA256SUMS.json` | 工具链及本目录实际文件哈希 |

解压后的 GREEN 原始日志 SHA256 为
`37d2c6993e9cb56758b03a8a730fd87adb53101b8b4e4e8c35e6ab7cd5472524`。
首次共享路径 RED 的 SHA256 为
`352578338a1315377d3aa0e07e242897c037667848e38acb282cee0610afb778`。

目录中的原始日志、source manifest 和 summary 分别记录修复前的三个失败实验，
以及修复后的整个 `codex-hepta-neuron` 包执行。失败实验使用 nextest 的仓库
默认 local profile；日志中的 `TRY 2 FAIL` 是配置的重试，不能写成零重试。
第三次实验曾因操作者误设一秒作业期限中止，未取得测试结果；该次记录单独
保留，之后在相同源码上明确重启，未丢弃失败的测试结果。

本地 partition API 仍是同进程顺序执行的固定列切分，没有 RPC、远程并发、
通信成本测量或自行发现拓扑。本证据不改变这些能力边界，也不将授权 posture
从 `DENY_ALL` 提升。
