# Unit F64-dyadic 九 limb HIA Gram：真实资格通过，性能目标未达到

**这版新内核在固定域内通过全部66项native资格、20项host拒绝，以及两父10次真实输入调用；包含编码、保护性检查、解码和相同序列化后，仍比本轮较快Python bigint基线慢3.07–3.12倍。** 这不是高效分布式训练完成的证据。原三Gram R2的11–12倍慢结果与原full-Gram48+4完整保留，没有复跑。

本目录里的 candidate/THEORY_ZH.md、candidate/PROTOCOL_ZH.md和 PRE_RUN_* 是实际执行前冻结的原件；其中“尚未执行”描述当时状态。执行后的结论以本文件、RESULTS.json及独立peer为准，不修改旧协议来适配结果。

## 真实结果

同一ROG、单核affinity、nice15、同一两份原B32×32整数输入、unit weights、E124/den248。每算法每父一次warmup和4次measured；warmup计入成本、不混入中位值。

| 父版本 | native总wall中位 | rowwise bigint | columnsum bigint | native/较快Python |
|---|---:|---:|---:|---:|
| configured_parent | 4.244188 ms | 1.3820985 ms | 1.425755 ms | 3.0708288881 |
| latest_retained | 4.270883 ms | 1.3672015 ms | 1.4160265 ms | 3.1238138636 |

两个Python baseline来自原R2字节相同的7378B reference模块；函数体、原globals和原range验证保持原样，不向基线额外加入odd53工作。native路径包含源验证、packed编码、两份存活guarded allocations、一次FFI、完整allocation检查、九limb规范解码及bounds。三种方法使用相同decimal JSON序列化，表中均已计入。

原始30条warmup/measured记录在 COST_SAMPLES.csv；10个FFI窗口在 NATIVE_WINDOW_COSTS.json。每个实际结果的全部528上三角值相等、序列化字节相等；两父40652B/40653B wide输出SHA也精确匹配旧R2冻结结果。这里只读比较旧结果，没有新R2调用。

## 已完成的范围

新主入口接收odd尾数≤53bits、shift≤123且bitlen+shift≤124的规范有号源，m≤32、k≤33。它是一般124-bit域的严格子集；例如2^124−1被新host编码器拒绝。有效性使用零、符号/抵消/借位、耦合shift、top limb、固定随机源与非对齐等24项；42项拒绝包含packed域、长宽、末项非法、null、address-wrap、exact/partial alias。

只有主入口 pft_unit_f64_gram9 导出；两内部helper有生产者前提，不作为consumer API。新SO71152B，SHA93a33778547d0d1b8af9bfe3660e2c0bc4ef0755ebddede83d840f75a645fd55。编译闭包固定Hepta4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05、55源；实际wrapper owner为该闭包的unselected hosted Python reference。没有self-hosted compiler声明。

原始档案保存了所有152份完整input/output allocation，不只是hash。独立只读peer复核：

- ZIP全部SHA及299成员、9,932,621B来源原件。
- 24有效、42拒绝对应的完整allocation与2536个已存资格整数。
- 10真实调用的独立odd53编码、全部5280个已存真实输出整数及wide表示。
- 四阶段原result/terminal、资源、递归成本，以及全部stored样本中位和比例。

peer没有重新计算Gram，也没有加载或执行native。静态算术peer和两份实际peer在 independent_static_peer/ 与 independent_actual_peer/。公开JSON是白名单投影，原件SHA标出；H原回执、B数组及allocation原字节只保留私有档案。

## 完整资源成本

| 阶段 | 新native | 递归children CPU | observer wall |
|---|---:|---:|---:|
| prepare | 0 | 0.411990 s | 0.458515 s |
| build | 0 | 1.362760 s | 1.393877 s |
| qualify | 66 | 0.487333 s | 0.845542 s |
| actual | 10 | 0.433594 s | 0.530778 s |

本版本共76新native、44 bigint Gram、1新build，0模型加载/forward/训练。四阶段递归children CPU合计2.695677s，observer自身CPU另0.00233568s；四阶段observer wall求和3.228712401s，不包括MCP传输等待。worker成本已包含在递归children里，不能再次相加。后续打包另计CPU0.407228392s、wall0.446501303s。原始运行工件检查约8.74MiB，加最终metadata预留后仍在16MiB门内。

正常HeptaRuntime H请求、各阶段OS终态、result SHA和唯一reap均通过。实验是独立ROG同宿主成本profile，不称Colab admission。所有参数和资源在执行前固定，没有为了通过结果放宽域或预算。

## 现存计时能说明什么

按已存4个measured样本求和，FFI窗口占native总wall的71.2238%/70.8801%，共享序列化约4.42%/4.40%，其余host部分约24.35%/24.72%。FFI中位分别3.0206945ms、3.033969ms，仍高于本轮最佳Python完整路径。

这些是现有字段的窗口分解，不是新增profile。FFI包含ctypes边界、byte wrapper和native核心，不能据此把约3ms单独归给ABI或某条核心指令；host剩余窗口也没有把编码、分配、guard复制、解码逐项拆开。短CPU字段可能为0或出现量化，不能当作零CPU成本。当前只有4次测量/算法/父，不主张统计显著性或跨host普遍性。

本版本证明了该受限F64 dyadic域可以经固定HIA编译链形成可绑定、可逐字节核验的九limb原生运算。它没有证明比强Python更快，没有完成全768×224物理先验，没有替代Typed/source验收，也没有解决全模型权重可识别性或高效去中心化训练。后续只能据真实瓶颈继续独立研究；本轮不追加大批测量。

## 文件入口与历史

RESULTS.json保留全部聚合结果和原始样本；FROZEN_PROFILE.public.json是私有实际协议的明确投影。candidate/中的11份源/文档逐字节等于执行输入。build_public_result.py和verify_saved_phase.py只读生成/核验原件，不进行新Gram/native工作。PUBLIC_FILES.json是完整公开白名单。

上一版结果见 ../hia_unit_trigram_cost_v1/READOUT_ZH.md；本版保留它的负性能结论，不把输入域改变或跨轮观测包装成已达成通用加速。
