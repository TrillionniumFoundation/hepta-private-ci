# 源码审阅与冻结范围

当前为首次执行前的候选：0 次控制执行、0 次 batch head、0 次模型 body、0 次训练。只允许在独立审阅该 MANIFEST 后进行一次 owned 原运行。旧 v1 与旧结果不改。

## 已复核原件

- 原 network.rs（8906B，SHA256 249e799bd92716d00b1717f381a1773a24f57e8a137894bb54f991a8acbf4d93）完整读取；features 前4是 upper boundary 归一化均值，后4为末状态；head 从 weights[76+i*10+c] 与 bias[156+c] 顺序分离乘加。
- 原 data.rs（3086B，SHA256 5bf6d63c5fad8f6947a42e0f68f51d45c954eb4e2326d409f8d1440578855aed）完整读取；strict greater 保留首最大类。
- 原12份输入及 SHA 不变，INPUT_PINS 另加入旧 RESULT.json 44527B / 9ed8cd214c817341ebba40c8c56170bccd8d8f7ac9dabbda288d8875bd189773，后者只在两次 seal 后解析历史成本。
- reference_core.py 是 v1 codec_core.py 原字节，SHA256 45c3144618425e43ab4df7ecab4c1a391039d511acb31139d695793db32775ac。其 exact arithmetic、静态 head bound、greedy、pack/unpack 与12原控制复用，不篡改旧结果。
- 新 runner 的输入读取、格式/身份约束、计时、oracle 校验、完整流写入和 wrapper 多为旧公开源码的机械复用。新增热路径集中于 fast_codec_core 的整数 bin、正确舍入 dyadic、binary64 margin 和误差组合；新增9控制在同文件后部。
- 新 wrapper 为旧 owned wrapper 的独立源码副本，只有 driver/schema 名称替换；资源合同不扩大，不新增已知 Mac 不支持的 RLIMIT_AS 设置，不重跑 v1。

## 需要独立检查的实际新增逻辑

1. round_dyadic 正常数 ties-to-even、有效数进位、subnormal 与最小正常数边界，以及负非零下溢 -0。中点整数最大位宽/指数来自 finite binary64 endpoints、b≤16，2200位/-1200..1024门足够而有限。
2. Axis.quantize 在源 float 比端点更细的 dyadic 尺度下仍以整数交叉尺度求 floor；hi clamp 不增加量化误差；常量、b=0、范围外拒绝。
3. 静态 Γ=max_c(2η_c+Σ|W_ic|d_i) 的完整 decoder 与双 head 项，预算 δ−Γ，不沿用旧单 η。
4. 每行 gate 只比较新实际 binary64 scores 的精确整数比 margin，不访问原 prediction/logits；严格等号拒绝，mask 仍完整无损。
5. v2 wire 独立 magic/version；46字节 header、每个完整 context、raw fallback 与 padding 都计入。checkpoint 预安装不包含在本特征消息账本里，已明确写明。
6. 先封存所有 stream，再执行无 Fraction/无 oracle 接收器并封存全部逐行结果，最后才读原 oracle 和旧 RESULT。独立 rational audit 逐项核 bin、correct-rounding bytes、decoder误差、head误差、总δ及动作；该审核不参与模式选择。
7. 相对于旧每臂 encoding+decode-and-audit，分别披露新 encoding、receiver、audit、保存输出、planning和总费用。任何“更快”只能是这次原运行的观察，不能写成网络加速或旧资格延续。

## 代码和验证阶段边界

这是一套可独立审阅的研究运行原件，不修改生产 Rust/owner/API，不新增依赖。新数学核心与完整审计 driver 分层；原 source 副本和 wrapper 机械复用单列，以便审阅者只核实际变化。源码冻结时可以进行标准库 AST 语法解析与 SHA/字节验证；不 import 候选模块、不执行控制、不读新数据或运行 batch。

固定325d根 AGENTS.md 已读取：Git blob faa57cc0db48123e1011f1eb47692cd3bbbcfc3a。无适用于此新 research 路径的局部 AGENTS；保留“不用 __future__”、不触 sandbox 环境规则。当前私有冻结目录不是 production 工作树，Rust测试/fix/fmt资格没有被借用。若后续源审需改代码，保留本冻结版本和差分，科学仍保持0直到新版本明确获准。

## 未提供的资格

没有 native/HIA、跨机器消息、未知样本、body改动、可训练权重编辑、真实任务收益、分布式采用或 PoUW 声明。所有 rows 已曝光；本次只研究固定函数的有界有损消息和本地参考实现成本。
