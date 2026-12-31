# R378 保存张量核验器最终独立窄审

已完整阅读最终 verify_saved_training.py（29,622 B，460 行，SHA256 96725eef0c117b8b7cb95894fa8ef679fb1c71bc42c58fca547518dc6cbfd564）、最终 saved_tensor_reader.py（6,337 B，995c97720f0eb5b06c0430fd888327ed0843697e63ff22d2cd2d969d3e7f8dc5），并完整读取 Root 唯一实际的 actual_v1/RESULT.json（2,935 B，0bb54638ec981e8e65d9251ecd5b9745dbc2b7c67ce363f74e5af4f42cff81d0）。源前后 pins 与实际阅读相同。此次独审没有运行 reader、verifier、模型、backward、风险或 H 求解。

## 原发现与最终修正

原19,329 B草稿和22,523 B修订的缺口已完整接合：

- 输出目录实际创建后才设置 OWNED；存在冲突不写旧目录。来源后核在 finally，最终 write/fsync/close/readback 错误附加到原失败，stdout 可保存结构化回退。最终回读不再增加已经序列化的检查数。
- 两个 incumbent 的完整 forward 记录接初值 fence、risk leaf 和保存 gU continuation；14 项覆盖为2个 incumbent＋12个 trial。
- gU/gF/d/5个gH接同一 arm 的固定 GRADIENT_POINT；gU/gH 的 complete、generation、actual_counts、stratum覆盖和日志 law_digest 接合；gF denominator 接原 old_value。
- CURRENT/GRADIENT_POINT 的 full_state 路径明确指向实际解码的初值文件。最终 CURRENT.g001 的 value identity、参数/缓冲 identity 和 fence 接实际 chosen tensor；不将旧 trial 文件的 g000 逻辑代号强改成 g001。
- 各 gH 的名称集恰为该模态的全部 active 名称且 shape 对应；交集求内积不再能静默略去非法缺项。
- 五层 strata 从原 baseline 的完整64+64机器MSE重新接合：图像64项，语音按精确提升silence MSE和ASCII key排序成四组16项，固定keys、分组均值/范围、互斥完备性均检查。
- 所有 forward 的MSE leaf有限且非负，并按原机器算序映射成同一 continuation：图像 −0.25−loss，语音 −0.25−0.5×loss。全局F门与质量门使用同一保存损失。
- risk/forward/cotangent labels唯一，原profile、delta=1、beta∈{0,0.1}及共同支持[-9/4,-1/4]显式检查。两个beta=0节点不伪称有sqrt区间；其余只核已有正区间的平方包围。
- upstream全零判断由保存张量实际计算。P的结论明确仅针对保存的严格正P，未独立重跑其norm/sqrt构造。

reader只改恢复后的ARCHIVE路径；82,788,141 B / ca8db37ec393acf80153bd41b4d0206b7f3b1ee3ce882a0f7636ee3ae47ee1a8的原输入身份不变。其三个允许的pickle globals仅用于固定已pin旧文件的CPU little-endian binary64读取，不宣称任意外部pickle的通用安全性。

## 算术及源语义

exact_dot对normal使用尾数和指数 e−1075，对subnormal使用−1074，符号XOR和统一整数幂累加正确；有限值由reader保证，零乘积略去不影响值。P multiplier用精确binary64提升，所得Gram/b是保存向量的精确有理内积。

候选按原两次机器操作 initial＋eta×direction 逐字节复核，未替换成fused运算或实数更新。gF与d分别接保存gU×denominator、P×gF。sqrt平方包围、signed density端点排序、中心化归一恒等式、F增益下界、原binary64 Armijo常数、五层质量门和first accepted index均相符。

保存无约束d0=PgF已严格满足全部收缩半空间；正定P和零乘子给该保存有限QP的唯一最优解。实际舍入方向的gF·d>0和5个h·d<0另以精确dot核对。这不是神经真实导数、Hessian或全段改善的证明。

本轮还复读了原ZIP内 stratified_replay.py（7,499 B /0bbc99dbea755b94a1be907810fecc7e23c5b9da00b7610bd9fc783bdbf79702）、stratified_risk.py（8,359 B /5d73930b0632bbe59289d17dfd1c40049a158efa9bb20bab4cce22a530a54987）和 stratified_contract.py（4,859 B /eb1e7ce94cf3921b90a5949dfbc95a7a162ea311e995dce60a6a3500bd377de6）。metadata在完整replay后统一保留，分组和固定菜单前件相同；没有重跑这些源。

## 已读取的实际结果

Root唯一实际 passed=true；first_error/output_error均null，cleanup_errors=[]。19,384 checks，975 tensor byte comparisons，414 exact dots，34 tensor文件、12候选完整状态、14 full forward、21风险节点及2,464风险leaf；0新模型forward/backward、风险求解、H inverse、isqrt。

两臂初值、gU、gF、5个gH、实际d及接纳状态逐字节相同，均选trial1。QP active set为空，实际上升内积为正且五个质量方向导数为负。speech.stem梯度全零，但“所有模型upstream梯度全零”为false，系实际张量判断。

这表明当前这一个保存点两臂没有产生不同更新，不证明QP未来无效或优于基线。范围是一轮固定train-only图像/语音task mixture，不是同一事件全模态联合law。MSE来自旧模型执行，本核验不从原输入重新证明预测损失，也不把保存autograd当精确实数神经导数。H_inverse_interval_proof=false、future_generalization_or_QP_superiority_claim=false及保存P限定均保留。

最终源和已保存实际之间未发现剩余阻断式不一致。原未执行草稿与此前发现记录不改。
