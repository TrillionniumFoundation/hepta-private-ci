# Typed 初值 V2 独立静态审阅

结论：PASS_STATIC_WITH_ACTUAL_RESOURCE_AND_SCIENCE_GATES_PENDING。两源码差分与两项结构命题成立；未发现本范围静态阻断。
本轮没有 AST/import、Torch 初始化、forward/backward、codec、RNG、区间程序、模型/训练执行、H 或 ref 操作。

## 1. 精确范围

| 对象 | Git blob | 实际审阅 |
|---|---|---|
| model V2 | 91620b4daa31f7d36a7846b03a01f93424516f66 | 全文 209 行 / 9,560 B |
| worker V2 | f6e0d6c34c785af1c5bcb9ad8aa2d7ff1f9f60cb | 五处精确差分及上下文；原 V1 已读范围复用 |
| 证明与合同 | 25fd296de12dbc5d001589b8d80a057c87985447 | 全文 108 行 / 7,852 B |
| 五源 manifest | e3c5e4d2685bbb7696bb94e24d880c0a88d23baa | 全文 35 行及全部 tuple |
| EXACT_DELTA | e5359783637e551f74bd2e414fec41b74c393a82 | 全文 104 行与独立双向重放 |

旧 model 为 ba632fa504946c2a1f5d90898bc90dbe1fe1b085，旧 worker 为 2e63e87a3420cf9753f15137d477eae175240d0f。
七个 model 替换、五个 worker 替换均在原文唯一命中，独立正向重建等于最终 V2、逆向重建逐字等于 V1。
新 model SHA256 54501976bc57e7fa046dc2f57297f57abee4628d1e1d06222a467f1fe04df48c。
新 worker SHA256 f599aed6e3ebc1e331f2180c7048fcbe8b158128d8a650548b641b8187349a1f。
codec 7f2c83f45169bc53bdc63029402d00bc070f9ceb、tree 15d0c6b38aeb922751cbaf5d9e2ab8a167adfa16、strict e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40 原针未变，本轮不重跑或冒称重新全文审计它们。

## 2. 真实接口和初始化

initial 仍收 (4,768) F32 表示与四个 0/1 mask，输出仍 16 维；固定 text/image/audio/video 顺序。
新 adapter_w=(4,4,768)、adapter_b=(4,4)，每模态独立线性映射、tanh、乘其 mask 后按原次序拼接。
合法有限 bank 输入下，缺失模态四维块为零；该方法没有把 target、ID、split 或私有创新引入 actor。
policy/flow 仍另收原 mask，head/advance/soft proposal/实际 bytes 反馈/整数行/费用/严格门未改。
初始化使用同一个显式 CPU Generator；adapter 仍抽旧 (16,772)，只取每行前 768 列再重排，丢弃 64 个旧 mask 系数。
后续随机调用形状和顺序未变；bias 零、text EOS 0.5、policy_w 零和 flow1 观察列 21:37 置零均保留。
这只核静态调用计划，没有实际比较 generator 状态或 F32；V1 与 V2 的初值、生成 law 和目标值不保证相同。
worker 仍单次初始化后 deepcopy 四 arm，保留原初始 Q32 law SHA 相等门、四轮全部 proposal 和 hold，不放宽失败处理。
checkpoint/layout 与 report 增加 FUSION 身份，并保留 static_output_feedback。参数字节 hash 不能单独代替这两个执行语义字段。

## 3. 结构证明独核

模态交换反例成立：全 present、单位输入 (e1,e2,e3,e4)，只令 W0 首行取第一坐标，则交换 text/image 前后首坐标分别 tanh(1)、0。
所有所用权重在原 [−4,4] 内，因此 V2 消除的是“所有参数都被迫交换不变”，不是每组权重或每对真实数据必然可分。
加 policy_w[0,0]=4 后，交换前首 logit=1.5 tanh(4 tanh1)>9/8，其余为零。
有理四阶和为 300993/98304>3，故 exp(9/8)>3、首概率>3/7、floor(11p0)≥4，最终首动作 count≥5。
交换后均匀行经稳定 tie 得 (4,3,3,3,3)，两整数 law 不同。该推导为理想实数/精确行构造，不是已执行的 Torch/F32 严格误差界或质量改善。
任意固定 4×768 的 Wm 核维数≥764；取核内单位 v 与 −v，线性像同为零，经过同 bias/tanh/mask 后相同。
所以有限维压缩别名仍存在于理想输入域；真实 encoder 像集是否包含该对或当前 16 输入是否碰撞仍未观察。
V2 不是 V1 的零扩展；单模态四维预投影与 V1 先跨模态混合的类之间没有自动包含，不能推出最优值单调。

## 4. 计数与资源边界

独立整数复核：adapter 12,304、flow 1,968、policy 115、heads 812,736，总参数 827,123。
一份 F32LE 是 3,308,492 B，17 份 56,244,364 B，比 V1 少 4,352 B；manifest 的两新源身份逐项匹配。
其余 224 棵实际树、17,024 次实际 head、2,016 次 policy、16,352 叶、28 严格 batch、4 oracle、16 proposal、128 代表媒体计数不变。
这些计数不含全部 surrogate 神经调用；17 份参数大小也不是全内存/RSS 或全部梯度原件大小。
原 96 MiB 输出、512 KiB final reserve 及父资源提案未放宽；四次小 linear 的实际开销不同，参数减少不能保证 600 秒完成。
全部 prefix payload 和梯度数组仍未保存，不能把更小参数文件当作完整执行可重建。
原严格接受门仍只能在同一 V2、实际完整新树上证明固定训练集目标改善；没有总体增益、全神经最优或部署接受新主张。
新版本的完整自然输入、64 encoder bank、实际资源及唯一正常训练门仍待 ROOT 另行准入；旧失败与 V1 原件保持不变。
