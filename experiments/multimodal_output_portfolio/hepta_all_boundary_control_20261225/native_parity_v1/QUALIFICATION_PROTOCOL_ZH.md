# HCSNC002 全边界原生执行资格：执行前固定协议

本片验证已训练模型的有限数值执行与字节绑定，不训练、不选模、不读取benchmark行或confirmation。原科学源固定47f47a91152ccacad4de113a776370326c1e2c13，原生阶段1–3固定04e50d405438a5a01dfd5446d3c0ced364d8cec8。

## 模型与原件

预先固定cold/joint/seed17和warm/joint/seed17两个实际Colab 240步checkpoint。每个都必须提供两段原ZIP、原公开执行收据、120/240步NPZ和原summary。导出器检查原ZIP全manifest、源与输入identity、240步全参数/m/v/history、120前缀与previous摘要链，不重跑优化。六个内层参数数组与三个controller数组共885个F64字、64个normalizer字全部原样导出。

HCSNO002内层source_checkpoint字段在本绑定中的明确意义是原120步直接前驱；warm direct祖先仍完整保留在规范run identity及其摘要里。HCSNC002另绑定完整240步NPZ、前驱、规范run identity、内层输出envelope。expected_binding由核验过的原件生成，作为独立输入交给原生decode。摘要相等本身不证明模型已训练；训练事实来自保留的原记录。

## 固定输入与模式

复用此前明确合成的四个checkerboard观察图：全零、可见位置固定模17梯度、全可见像素1、可见位置等距梯度（包含0.5/255和1.5/255的ties-to-even边界）。所有缺失像素为0，输入不含标签、目标、奖励或未来状态。

每图9种模式：sampled、greedy、七条static路线Emit/A/B/AA/AB/BA/BB。因此每模型36个、总72个580字节HCSNI002请求。token变元固定0.37；sampled两个控制变元固定0.37与0.73；其余模式两个字段固定0。观察图、模式与变元不得根据输出调整。

sampled/greedy可在真实模型上提前Emit；本协议不伪称72个请求覆盖了训练模型下所有sampled路径。新增Rust均匀策略构造fixture另外验证七条sampled路线、0/1/2段greedy和错误变元拒绝；这与真实训练模型来源分别报告。

## 执行与判定

先按AGENTS执行scoped `just test --locked -p codex-hepta-neuron`，保留首次失败与被测全crate清单。probe构建后逐请求独立进程运行：`hcsn_qvi_all_boundary_control_probe model.hcsno control.hcsnc expected_binding.json`，stdin为固定请求，stdout原JSON逐一保全。不得把Python参考输出充当原生输出。

独立比较使用原冻结NumPy lazy inference，比较完整400维终态、当前边界8、42 logits、token law、64 image值、实际token/u8、真实routes、初始化/actor/head/tick计数与预算。每次decision的完整state_before、actor15输入、logits/policy及前后费用也逐一核对。连续数值固定scaled误差容限1e-10（绝对差除以max(1,abs(a),abs(b)))；身份、模式、动作、计数、账本、token与u8要求精确。实际PNG由独立比较器从原生u8做L/8×8编码解码并核对，不将裸u8称作PNG。

Rust和NumPy的归约以及exp(log_softmax)实现存在ULP差异。比较器必须报告实际控制与token变元到各自CDF阈值的最小margin；本协议没有对任意极贴阈值uniform的逐字同路证明。若固定请求动作不同，保留失败，不换请求、不调容差、不据此宣称普遍等价。

probe和独立比较完成后才做scoped fix/fmt，并保存最终与被测字节的差异；按AGENTS不在fix/fmt后重跑本批tests/probe。新依赖、Cargo.lock与MODULE锁变化预期为0。任何结果只授权研究资格，AuthorityPosture始终DENY_ALL。
