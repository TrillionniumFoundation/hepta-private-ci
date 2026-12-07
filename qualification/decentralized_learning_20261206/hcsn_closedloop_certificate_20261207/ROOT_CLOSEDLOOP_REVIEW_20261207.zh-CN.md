# root 独立复核：HCSN 原生全步到真实非线性闭环

本次复核完整阅读 CLOSEDLOOP_PROOF、certificate.py、intervals.py、check_arithmetic.py、独立 independent_replay.py、原始 CERTIFICATE_RESULT / INDEPENDENT_REPLAY_RESULT，并进一步完整阅读独立 anchor-binding check.py 与实际 ANCHOR_BINDING_RESULT、capture EXECUTION。它继承已完成的原 native 3840 全步源码/精确算术审查。root 没有重复执行数值实验；下列运行数字来自固定实际收据，推导核对另行说明。

## 被证明的对象

参考系统使用原文件实际保存并转成 FP32 的参数、输入、物理表与 dt，之后以实数 tanh、Bernoulli 函数、线性解算和自身状态反馈推进。它不是固定 recorded drive 的开环 rate tape，也不是未离散连续 PDE 的精确解。实际 8-cell 网络来自三个既有父本、每个4条 train 序列、40步，共480 network steps /3840 cell steps。没有新鲜测试质量、目标读取、训练或 weight edit 性能结论。

每个单元包含26 active bins和2 age bins。联合 active/absorbing resolvent 与 reset/age 映射建立非负 column-stochastic 全步算子，因此固定控制下对半L1非扩张。age基向量反例排除了未经额外条件的严格一步收缩；不能把“非扩张”改写为任意网络无限时稳定。

## 主推导与实现一致

whole-step局部缺陷同时保留求解残差 rho、population 更新缺陷、age shift和escape mass缺陷。其半L1界包含所有项；完整质量残差恒等式也在主程序内用区间核验，未沿用已经被反例否定的 solve-only 上界。

rate 变化由原生实际 rate 与 exact-real nominal rate 的区间差得到 generator 半范数，并乘实际 active mass 与 dt。direct whole-step eta 与 native eta + rate nu 是对同一对象的两个合法上界，所以逐步取 min 不削弱证明。

闭环 raw feedback 用固定源系数 c=W_rec F 的 oscillation 乘旧状态误差，再加 midpoint 绝对值乘实际 FP32 mass drift；质量误差项没有丢掉。控制差同时受全局 Lipschitz、范围60以及真实 tanh 两端区间约束。每一步递推为旧半L1误差 + whole eta + h beta × 控制差，并可取非负状态与单位参考质量给出的质量上界。实际首状态逐位等于 reset+两零age，所有后继 before/after 严格连续。最终 readout 另含实际 FP32输出相对真实线性读出的算术缺陷和居中质量项。

所有主比较以 Q256 整数向外舍入完成。乘除四角、负号、ceil、exp range reduction/Taylor尾界、Bernoulli零邻域/对称恒等式及tanh饱和分支均与声明范围相符。输出中的十进制近似只用于阅读，不参与认证。

## 独立实现与实际结果

第二实现不导入 certificate.py / intervals.py，使用 Fraction 精确源系数和120位 Decimal exp 的双侧输入包络加 next_minus/next_plus。Python 3.9 官方 Decimal 文档明确 exp 的 correctly-rounded ROUND_HALF_EVEN 语义以及相邻数语义；正确舍入实现/运行环境是该独立实现的显式依赖，不等于硬件证明。官方文档：https://docs.python.org/3.9/library/decimal.html 。

实际独立复核211008次 exp enclosure，3840 nominal drive、3840 ideal-feedback drive、3840 whole-local defect、3840 rate perturbation、7680两种半径递推、12个最终readout；全部通过。内部112.374273125秒；主证书22.0239425秒，二者是不同执行，不把它们当成模型推理成本。

主证书给出的最大上界：
- whole local eta：6.443565305680696e-8。
- rate rounding nu：1.6120087851563763e-7。
- 实际drive与nominal exact-real drive算术差：2.988565843879036e-6。
- global / tanh tightened state半L1半径：1.724382731691973e-5 /1.1283273844258312e-5。
- global / tanh tightened最终readout误差：0.001758477258785115 /0.0012584308122987225。
- 最终readout自身算术缺陷：9.59761012850624e-7。

这些是严格外包上界，不是实测真误差。12条轨迹均低于预先声明的数值状态1e-3 /输出1e-2阈值；该阈值并未证明任务预测误差、margin或教师能力。

## 参数/输入来源补强

主结果记录 capture anchor SHA 后，独立 replay 重新验证该SHA，能够锁定一致的结果对象；它单独不证明 anchors 原先来自指定NPZ。对此另做一次只读标准库检验：原 INPUT_MANIFEST be0f310e… 绑定 NPZ/git blobs，解析18个原始.npy members，以 Fraction 将原始 binary64 words 精确 RN-even 到 binary32，匹配795个参数和2400个输入bits；再比对2688个最终native state bits。11个 ties/subnormal/符号零/最大有限值控制通过，0 forward、0 fit、没有导入 NumPy/模型、没有解码目标成员。

该检验源码 SHA bede069b1fd706510098a4cee113d137f4bc08f76afdf6e7db560a45b7402866，实际结果 SHA8040fb4c9fa972f71f2a3f7d95f423b4a3b552373adc9a907e9aa897a1db1c39。capture EXECUTION SHA42db1600eac58f8cf6d6d81720f54bb86abf2c3bb09444cb4453396d4a99fade 记录固定 capture.py 和事先协议95d932d0…；capture输出747740bd…是生成后的内容身份，不是输出存在前的预先承诺。CAPTURE_RESULT 的原kernel protocol 字段与新增闭环协议应在交付说明区分。

## 结论与剩余边界

在指定的冻结源/实际3840步/声明exact-real闭环对象内，未发现破坏上述数值证书的缺口；此前“只有固定rate tape，未闭合feedback”的范围缺口得到具体补充。来源链依赖保留的文件、执行收据和受信执行主机；不是远程硬件attestation或恶意主机完整性证明。

不能据此关闭任意输入/权重、无限时间稳定、任意weight edit、训练收敛、连续PDE离散误差、通信量化/过期消息、真实任务margin、foundation model或PoUW。下一步将实际消息量化/age扰动作为额外控制差项纳入同一反馈递推；若数值上界过宽或超出预算，应如实保留失败。
