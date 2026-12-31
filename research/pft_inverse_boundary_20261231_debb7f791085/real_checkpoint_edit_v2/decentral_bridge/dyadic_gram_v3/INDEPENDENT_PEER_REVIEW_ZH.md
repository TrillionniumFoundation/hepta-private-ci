# Dyadic V3 与绝对目标重定位独立审阅

审阅为静态数学、数据门和资源界核查，未重复模型或数值实验，未修改 V1/V2。

## 身份与结论

dyadic_gram.py：10411 B，SHA256 c0b6e712efb824ba2efabee391d24992192ceae4ed2f27e3f2657fdf35da0a13。
check_rebase.py：3542 B，SHA256 96338b3bb5b93cfd7dd477fc2091c135c840924e6f88d4d9e34023757a76f23f。
rebase 文档：4331 B，SHA256 617e9d71e4cd78af91a336f2ac26710b3671912964b1ed68fa0f042a9cf8d3a3。

在原始源与上下文准入成立的条件下，V3 的整数 Gram、位数证明和主 loop 预算成立；未发现错误接受或隐式提高4096位上限的路径。额外 dyadic/lift/公共分母门会保守拒绝部分 V2 可处理的输入，不能把拒绝称为数学无解。

## 数学与位数证明

令 X=[A,r]=Z/2^sx，w=N/2^sw，N≥0，则完整 augmented Gram 为 Zᵀdiag(N)Z/2^(2sx+sw)。左上块、最后列和右下角分别为 G、g、c，源码提取方向正确。

取 Lᵢ=maxⱼ|Zᵢⱼ|，包含 target 列，B=ΣNᵢLᵢ²。非零整数行 Lᵢ≥1，所以 |NᵢZᵢⱼ|≤NᵢLᵢ≤NᵢLᵢ²；二次乘积同样受该项控制。任意有符号前缀和绝对值≤ΣNᵢLᵢ²=B。零整数行的乘积为零。这个界覆盖所有 loop 中间数，不依赖最终抵消。

B 不自动约束单独的 lifted Z/N 或计算 B 自身的中间数；源码分别用预移位检查和原 Work 乘加处理，正确。B 计费不被跳过。gram_exponent<4096 正确，因为2^e的位长是e+1。最终 Fraction 规范化只缩小分子/分母；参考 V2 的中间分母整除公共 D，分子受 B 控制，因此原 canonical Fraction 位数语义得到充分保证。

原 Work 的失败路径仍可能先形成越限候选再拒绝；不能表述成失败路径也不生成超过4096位的候选。

## 零权与预算解释

解析保守拒绝例（没有新增执行）：A=[[2^2048]],r=0,w=0 时 V2 的 weighted products 全零；V3 majorant 先平方，4097位候选被拒绝。A=[[2^-2048]],r=0,w=0 时公共 Gram 分母指数4096，也提前拒绝。两例均符合显式更严格 profile。空数据仍被原行数门拒绝；A全零但r非零不能当作零增广行，源码包含r，正确。

设 p=n+1，T=p(p+1)/2，loop 确为 m(p+T) 次乘法和 mT 次加法。n,m≤32时内部p≤33，最大36960次 loop 算术；B 构造另计2m乘法、m加法。_reserve 在进入 loop 前计入原 work.arithmetic 并检查原预算。completed 仅在整段 loop 完成后更新；中断时 reserved 是上界，不是完成量。

位移、比较、规范化单独计数。验证调用减少是算法变化，不能声称 V3/V2 工作轨迹或完整接受集合相同，也不能把逻辑计数直接称为 CPU/网络加速。应区分观测 Fraction 峰值、lifted integer 位数和 majorant 上界。

## 数据与聚合门

原 validate_context、完整 raw A/r/Ω digest、维数/样本数/非负权门、原 _structure、完整 DataNormalStat 精确等值均保留。decode 沿用 canonical schema/fields/digest/rational 检查；encode 再验源；aggregate 检查完整唯一贡献及有序 raw roster，prior只加一次。输出显式 V3 profile，没有模型或旧 V1 solution 接受路径。

缓存哈希只能保持已经验证内容的身份，不能替代首次源证明、真实 feature 计算验证或物理 worker 身份。

## rebase 核对与措辞

固定 B、特征和度量，z=t+v：
b_new=b_old−Ht；
c_new=c_old−2b_oldᵀt+tᵀHt。
若改用 b_new，常数必须写 c_old−2b_newᵀt−tᵀHt。实际文档和代码使用旧 b，符号正确。

这是原点平移，不是任意线性换基；z=t+Tv 时还需 H_new=TᵀHT、b_new=Tᵀ(b_old−Ht)。H^-1b_new 只适用于无额外活跃约束的二次问题；有约束必须平移完整可行集。

check_rebase.py 非零 p 示例的“仅遗漏 λMt”注释不精确：wrong_b=g−St，correct_b=g−St+λM(p−t)，差为λM(t−p)。置零还去掉旧 λMp。实际公式和反例正确，可用审阅说明纠正措辞，不必伪装原源 SHA 已执行新版本。

有限资源实现仍须对平移后的r/p/b/c重新准入；代数恒等式不保证任意t通过4096位与消息/工作门。文档“完整H/K或投影A”中的H又容易与Hessian H混淆，宜明确称原始特征矩阵及保护K。首次源验证、F64舍入检查和实际父位移绑定仍不可省略。

结论：无阻止小块实际V3对照的正确性缺陷；范围、保守拒绝和计数语义应随实测报告共同保留。

