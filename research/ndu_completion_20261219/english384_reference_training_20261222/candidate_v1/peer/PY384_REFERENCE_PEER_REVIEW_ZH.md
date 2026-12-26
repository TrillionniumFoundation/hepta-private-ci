# Python384 参考实验独立源码复核

## 结论与范围

在本次完整读取的固定源码范围内，未发现需要在首次执行前修改科学核心的确定正常路径阻断，也未发现策略使用隐藏 case ID/未来标签、teacher 按隐藏 world 单独求最优、或训练状态与实际控制状态错位的确定问题。此结论是静态复核，不是 Python 语法编译、模型调用、训练成功、质量通过或资源足够的证明。

受审核心 INDEX 为 5ee437e8294a95509ce62a5b2cb0add24f0513a7（5237 B，f40c451a1cb792f57c70540cb2cc70e178b5de9c64ce5c337e77b673a7ab0669）；最终交付 INDEX 为 e194198bdc2ee3eba4b5535ced7fff6d5288404f（25925 B，a0dac76e82aebf2494be04c3eafdd540e01b27647f07215790fa63ef48914009）。最终 11 核心原字未变。

全文语义读取覆盖 7 个新 Python 文件、8 个继承支持/模型来源文件中的 Python 实现及模型 JSON、四份核心 JSON，以及最终相关执行、训练、格式和预算合同。另完整读取原 Rust Reader 数值核 898bca71741669dd388f1b8bf5bd68297c3509e9 和 head loader e43151b177892914b9c1c00534ba3678431ac7ba。39 个交付 payload 共 677540 B 均完整取得并核长度/SHA；这与“每条历史实验均独立重审”不同。NUMERIC_BINDING 的 182 项目录及先前 Root 接受记录只作本次原件身份/接口检查，不扩称独立重审先前 observer 的整个 H。

本轮没有 Python import/compile/exec，没有 fit/forward/候选 API，没有 H/宿主查询/网络获取模型，没有 PEN/UJI/CAL 实验数据读取，没有普通 ref 写入。辅助 JS 仅作文本、完整 SHA、清单接合、加法补丁重构和固定循环整数计数。

## 1. 可见信息与 teacher

- render_english_pair_data.py:48–85 固定 16 个族、每族 8 个 world，按整个族划分 fit64/cal32/test32；full = prefix + 空格 + continuation，故当前 full 文本保留已观察 prefix。两个重复 world 的原质量未删除。
- english_pair_fit.py:12–79 对全部 64 个 fit root atoms 按当前左右完整可见文本、history、P、完整名义 budget、logical_ticks 和 paid_mask 分组。episode ID 仅索引，未进入条件键。相同 child group 在条件平均中按其原 atom 重数重复，随后才取合法动作最大值，未把逐 world 的 clairvoyant 最大值当条件期望。
- 5 个 history 的菜单大小 4/3/3/2/2，合计每 case 14 个合法标签，即 320 Ready 行、896 个合法动作标签。无未付费的重新读取/会话 restore。
- teacher 的外部目标是明确的 f=0 条件期望特例；终端成本已经包含路径累计 encoder、task reader、决策和 preference 次数，Refine 直接运输 child 的完整累计值，不再重复扣祖先费用。
- owner 预先持有 suffix，源码也公开生成标签；本包只约束实际策略的数据流，不承诺恶意 owner 隔离或全局秘密标签。minilm_start.py:401–425 的“首次解析科学使用”表述保留这一限制。
- 校准三个策略与测试三个策略均在训练结束前固定。cal 负质量不触发重新训练或选择，但技术 cal 完成后仍按预注册执行 test 诊断，这是合同已经声明的行为，不是偷换成 cal 接受门。

## 2. P 与训练/实际状态接合

english_pair_math.py:161–194、english_pair_fit.py:155–190 与 english_pair_reference.py:218–254 的状态时点相同：

1. Ready 时 critic controls 在本次 8 个 critic heads / 4 个 control 输出 reserve 前读取。
2. 第 d 次 refinement 完成后，encoder 已用 2+d、critic 已用 8d、control 已用 4d、decisions=d；这与 all_preferences 的 nominal_budget(history) 相同。
3. preference 调用中的 held/used 分别和训练名义状态有差异，但 preference 预算字段本来就不在声明的 32 controls 内；其余实际读取坐标同值。完成 settle 后下一 Ready 的完整名义账也一致。

P 是两维受限 Q32 effort/history 表示，使用 32 个固定控制量；它不读取标签或新的真实偏好信号。由于完整历史菜单与 J 不依赖 P，重建 teacher 与 P0 teacher 的逐项 Q 相等是合理的固定合同。P0 仍计算 drift 并收费，仅把实际 P 设零，避免把其比较收益混入免费少算。

三次 fit 都是固定 200 次更新、固定步长/ridge、零初值。L1 径向缩放不是欧氏 L1 投影；最终文档已明确，不可援引经典 PGD 最优性/收敛定理。teacher 和 critic 使用同一 fit64 数据会有经验拟合与选择乐观性；本包没有把训练 residual 解释成统计误差界。

## 3. 全 384 维、typed head 和真实数值核

原 frontend 88b674fb5da2102d04979affca2e7eb6fe9bddd9 固定 English L6/384 PROFILE 与 ENCODER_SHA；原 encoder 4d5bd376f006ffae458822005bc27584421a1874 对模型/Tokenizer 原件全读核 pin，一次 CPU constructor，batch1、mask mean、F64 L2 输出。frontend 保留完整 384 个 F64 BE 字及逐坐标 exact RNE Q24，没有随机/hash 特征、截断或未训练降维。

english384_head_export.py:61–123 与原 loader 的字段、text/causal 枚举、64 KiB 上限及参数形状相合。两任务头使用同一训练分类器但独立 Cell ID；critic 拆成 8 个独立 384 宽 side/action 头和 4×32 控制表，没有将 800 维塞进原 Reader。

Python head 与原 Rust score_head 在此固定受限配置下代数一致：
- 单个 active text row，distance=1；
- query=key=0，attention weight=Q24；
- value=local=相同 dot RNE，relation=value；
- relation+local 为偶数，故 Rust 的有符号整数 /2 和 Python //2 不产生负奇数差异；
- 最终偏置、clamp 和单行输出相同。

全部四个 dot loop 确实执行，包括两个零权重 loop。权重精确 dyadic L2 门、RNE 半 ULP 和整数 L1 门在导出时再次执行。对同一 Q24 特征的精确实线性形式，(sum |x|+2)·2^-25 的已声明界分清系数、bias 和最终 dot 舍入；它不覆盖原 embedding 量化、额外 F64 reduction、teacher/critic 统计误差或分类 margin。

此源码一致性不能替代未来实际 Rust/Cell 逐字资格。原 13 项、真实完成/use-grant、原 native paid Emit 均未由本包执行；其状态仍为空/未完成。

## 4. 固定计算账

按固定循环独立复算：

| 工作 | 上界/固定值 | 来源 |
|---|---:|---|
| 真实 constructor | 1 | minilm_start.py:607–614 |
| fit / cal packets | 256 / 128 | acquire 的 side×level |
| test baseline packets | 128 | 32 条、每条两 prefix + 两 continuation |
| test learned / P0 packets | 各 64–128 | 至多两次 refinement |
| 成功整轮真实 forwards | 640–768 | 三固定策略相加 |
| task heads | ≤576 | fit256 + cal128 + test≤192 |
| critic heads | ≤5376 | fit2560 + cal1280 + test≤1536 |
| 所有参考 heads | ≤5952 | 上两项之和 |
| 四 projection 乘法项 | ≤9142272 | 5952×4×384 |
| preference 更新 / 乘法 | ≤512 / 32768 | 每次两行×32 |
| control 输出 / 乘法 | ≤1536 / 49152 | 每次4行×32 |
| 三次拟合更新 / 矩阵调用 | 600 / 1200 | 每次 fit 200 / 400 |
| task dense 乘法项 | 39321600 | 256×384×1×400 |
| preference dense 乘法项 | 6553600 | 256×32×2×400 |
| critic dense 乘法项 | 409600000 | 320×800×4×400 |
| 三 fit dense 项总和 | 455475200 | 不含 reduction/norm/转换等 |

cal 的 96 条是保存特征上的名义策略路径，catalogue 物理计算另计；test 的 96 条才是新的 live reference 路径。没有用 cal cache 冒充 test forward。循环计数不是物理 BLAS FLOPs、能耗或账单。

本包独立 wall/memory/read/write 硬帽保持提案，不因静态上界而声称 540 秒 work、3 GiB 内存必然足够。原 Epoch 与 main I/O 分表，构造器直接读取另记，库内隐式 I/O 未宣称受这些显式计数覆盖。

## 5. 失败、费用与持久化

english_pair_reference.py:184–284 将 trace 放入 state 后才开始；encoder、critic、preference 先预约，未完整返回保留 held。每个 task 输出的参考费用在调用 head 前 settle；左输出未返回不会进入右输出。它明确是新的 reference fee/order，不是原 NativeGenerationWorker 的付费完成语义。

minilm_start.py:428–499 逐 encode 先持久化 intent，保留原 frontend partial，独立累积实际 normalization/tokenizer/forward/pool 次数。意图文件不当实际 forward 成功。任何首错停止后续科学工作，未见自动 retry、替换行、免费 restore 或隐藏失败后继续拟合。

put 使用 create-only、完整写入、fsync、完整 readback，source/AUTH/model/CPU 和 loaded Epoch 均有首末门。最终 RESULT 之后仍可能出现 manifest、fsync、free-floor 或 stdout 错误；代码/合同要求 H0 + final summary + RESULT + 完整 OUTPUT_MANIFEST + 所有原件，不单凭 RESULT.passed。即使清理失败也不把失败重新分类为技术成功。

## 6. 最终闭包与已接受 observer

最终部署为 22 源 + freeze，共 23 文件 / 222792 B；其中 14 Python 只在未来材料化阶段 compile-only。本轮未执行该语法门。

独立静态接合 88 项全部一致：39 payload 全 SHA、11 核心原字、bundle 每项正文与 native map/freeze 原字接合、23 总字节、14 Python 数、AUTH 空槽、真实 observer H 身份、7 模型成员总 23516451 B、182 runtime pin 目录，以及固定计算项。11 个新文件 additive patch 精确重构为 +2368/−0；反向回到不存在，不覆盖旧工程或失败原件。

继承 MiniLmEpoch 的 preflight 在第三方 import 前核完整允许目录，_module/_maps 仍严格拒绝未绑定加载对象；只把两处原资格 source-policy roots 换为本次新根。原 numeric 文件/版本/alias 未改。当前会重新做自身 before/after，不能把 accepted observer 的 constructor1/forward0 当数值成功。BLAS 投影只解释原身份来源，不证明所有未来 lazy loads；未知加载仍真实失败。

未独立复验原 observer 全部历史 11 个输出，也未完整语义审阅 INTERFACE_BINDINGS 列出的每个生产 Cell/generation/NDU 源。那些未来生产路径不纳入本次“无确定阻断”结论。

## 7. 一个不阻断执行的文档差异

EXPERIMENT_PROTOCOL_ZH.md 的 AUTH 段及 MATERIALIZATION_CONTRACT.json 的 expires_at_ms 描述称每次 encode 都要求至少余下 600 秒。实际 minilm_start.py:353–364 的 check_authority 在入口/收尾要求 now+600000 < expiry；encode:430 只要求 expiry > 当前时间。

最小必要澄清仅是文档改为“入口/收尾检查 600 秒余量；每次 encode 检查尚未到期”。无需为了此措辞新增/放宽科学门，也没有据此修改冻结源。本次 review 采用实际代码语义；Root 仍应给覆盖材料化和整轮的有效期。

## 8. Root 调度边界

Python384 只可按待批准的单次 request 执行，所有本轮 actual 槽仍 null。新 HIA Q52 11 请求链是独立工作：其 300 秒 context 有效期应在全部源码普通发布、完整审阅和调用对象冻结后才开始。创建 context 后不应再用该窗口完成源码封存；本审阅没有创建或重用任何 HIA context。
