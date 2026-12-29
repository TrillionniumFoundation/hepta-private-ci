# 同一立方方程的词求解器：Colab 实际结果与独立保存数据复核

## 实际结果及其条件

冻结源 `987378cc47d52ef76d5f65272cbe75b4e2e844959c6f99abb56c0b9be38ac0b4` 已在正式 private Colab CPU 路线执行并收集完成。实际 14 个不同 rhs、752 次词秩二分、808 次 solver 有理多项式求值及 808 次独立 checker 整数多项式求值全部保留。8 件实际输出共 164,102 B，包含完整 145,216 B 的 `SOLVER_CERTIFICATES.json`，没有用摘要替代轨迹。

新精确求解器语义的条件性付费上界低于 Stop，精确间隙为

\[
\frac{570609868251}{9007199254740992}.
\]

**此结果不把旧 b370 的机器 `BOUND_INCONCLUSIVE` 改为无条件排除。** 新求解器的整数实现没有调用旧 Python 浮点 `pow` 求根。它保留同一方程与同一外部费用，但属于新的数值语义；b370 的物理/head/codec 支持、基本 RNE、native 均值等上游条件仍未在本实验中独立资格化。旧机器程序另给出的更紧条件界仍依赖未资格化的统一 pow 误差前提。

本交付的独立复核只读取已经保存的字节、词及整数轨迹。复核方没有导入或执行待审 source，没有调用 solver、原 checker、DP、模型、native、codec、H 工具或新 Colab 作业。`ORIGIN_REVIEW.json` 记录 239 项来源与原件关系；`SAVED_INTEGER_REVIEW.json` 记录 6,789 项保存数据检查及 808 次对已记录点的整数交叉积复算。后者不是新根搜索，也不属于那次 Colab 的实际调用账。

## 三层来源关联

| 层级 | 原件与实际身份 | 本次核验 |
| --- | --- | --- |
| 冻结 source | MF `987378cc…`，24 payload、25 ZIP 成员 | 全部源文件长度/SHA、原完整 ZIP 的成员集合、CRC/EOF/字节；10 份 Python 仅 AST/compile |
| Colab 私有输入 | 原 b370 完整结果 + 4 个有限数学模块，共 48,017 B；入口另为 9,352 B | 与冻结源逐件相同；入口 hash、payload、job/kernel/session 和结果内 private-stage 身份相同 |
| 实际输出与收尾 | 6 artifacts + stdout/stderr；execute/collect 两个正式 H normal | 全日志原字关联、状态 complete/durable、exit 0、8 件完整原字、正式 owned release |

科学 child job 为 `92dbbba2-9665-40b9-a7e2-eb0b8cc166d3`。执行控制 normal 是 `1a2c07a5e5d-49c7-12914`；收集控制 normal 是 `1a2c080c06d-49c7-12a46`。两者完整 stdout 分别为 17,200 B 与 21,356 B，stderr 均为 0 B，`timed_out=false`、`output_complete=true`、`output_durable=true`。

`COLAB_COLLECT.stdout.original.json` 保留 `COLLECTED`、provider terminal `succeeded`、完整预期 artifact 集和 `effects.release.status=confirmed`。其 release receipt 的 `phase=released`、`owned_kernel=true`、`owned_runtime=true`；runtime、kernel、release 的 submit attempts 各为 1。没有通过局部 stdout 推断云资源已经释放。

输入 attestation 最终记录全部私有文件在 child 前后同字。child 自身结果中的 `private_inputs_after_child_checked_here=false` 仍保留；后置检查由 wrapper 完成，两者描述不同阶段，没有重写 child 原件。

## 固定方程与 14 个实际输入

原方程一直为

\[
F(y)=\frac{17}{16}y+\frac{1}{32}y^3=b.
\]

原 Stop、费用、support 和 objective 没有改变。新 solver 仅用精确整数/Fraction 与有限 binary64 词秩，寻找实根的最近偶数舍入词；原 floating-pow 程序未被替换或重放。

| 输入范围 | rhs 词或来源 | 个数 |
| --- | --- | ---: |
| 正负零 | `0000000000000000`、`8000000000000000` | 2 |
| 正负最小次正规 | `0000000000000001`、`8000000000000001` | 2 |
| 正负最小正规 | `0010000000000000`、`8010000000000000` | 2 |
| 正负最大有限值 | `7fefffffffffffff`、`ffefffffffffffff` | 2 |
| 精确 ±1 根对应 rhs | `3ff1800000000000`、`bff1800000000000` | 2 |
| 精确 ±2 根对应 rhs | `4003000000000000`、`c003000000000000` | 2 |
| b370 保存的均值上界 | `3fe979e8eedc899a` | 1 |
| 未资格化 pow 前提下放宽的残差 rhs 上界 | `3fe97a68eedc8a2a` | 1 |

`range_only` 与 `original_gain_box` 两个域在这次原件中给出相同的两份派生 rhs，按保存的 `uses` 共用证书。两个域不是各执行一次 14 点实验；总量确为 14 次独立 solver 调用、14 次实际 checker 调用。

程序的源级定理使用 F 严格递增、正有限 binary64 词秩单调及精确中点判定，给出全有限 rhs 下最多 63 次词秩二分的界。**这条全输入声明来自已审源码与推导，不来自对 14 个点的穷举。** 本次 actual 只证明这 14 份记录真实产生、保存，并通过各自规定的核验。

## 保存轨迹的独立复核

复核完整读取每个 certificate 的原 rhs/sign、全部搜索行、端点残差、精确中点及其残差、选中词、输出残差、RNE 残差词与操作计数。每行必须延续前一行的 low/high，middle 必须等于已保存端点词秩的整数中点；全 752 行均有对应的已保存比较结果。

对每个已有记录点 `x=n/d` 和 rhs `r=rn/rd`，本复核直接检查

\[
\frac{(34nd^2+n^3)\,rd-32d^3rn}{32d^3rd},
\]

并把精确符号与原 `exact_comparison` 相比。没有根据该符号生成新的求解输入或开展额外搜索。端点必须已经相等或相邻；中点比较与 ties-to-even 必须给出原输出词。正负零输入符号保留，精确输出残差的 zero 语义与其 RNE 字一致。

残差词和两种费用减法的舍入另以**所给结果词的两个相邻词中点区间**检查，边界恰等时检查偶数尾位；没有调用生产者的 `rne()`。保存的有理分子/分母必须为规范约分文本。实际被检查的整数交叉积最大 4,305 bits，低于源码 8,192-bit 上限；这是这些已保存点的观测，不替代源级全域界。

汇总中 14/752/808/808 与 `CUBIC_BOUND`、`PROOF_CHECKS`、`CALCULATION_STATE`、证书各自计数一致。12 个固定边界用例与冻结 `CASES` 的 AST 字面常量相同，另外两个证书只由两个已保存上界产生。

## 新语义条件界与旧程序条件界

原 b370 输入完整保留为 `parent/B370_REACHABLE_BOUND.original.json`，21,311 B / `3b40180a827e92bd3dd2bc7f5b8b742f19efe389493bac3b5bab6e68e2bd70d7`。其已保存 DP distance=6、text quality upper=13/19 被用作原前提；没有再次求字符域或 DP，也没有重新算 native 均值。

两域本次共用以下关键词：

| 字段 | 原字 |
| --- | --- |
| 均值上界 M | `3fe979e8eedc899a` |
| 外部费用 c | `3f92e68c4189374c` |
| Stop | `3fe702eec2e8da9a` |
| Stop 的前驱 | `3fe702eec2e8da99` |
| 新精确 solver 的根上界词 | `3fe7999e49f58679` |
| 新语义扣费后的上界词 | `3fe70269e7e93cbf` |

新语义上界的精确值为 `6476578349989055 / 9007199254740992`，条件性 Stop gap 为 `570609868251 / 9007199254740992`。两个域均保留状态 `CONDITIONAL_STOP_EXCLUSION_FOR_NEW_SOLVER_SEMANTICS`。此计算保留原费用的一次减法，并已由相邻词舍入区间核对。

旧程序的另一条结论为 `CONDITIONAL_ON_UNQUALIFIED_UNIFORM_POW_BOUND`。它假设相关区间内原 `pow(y,3)` 相对精确 `y^3` 的统一绝对误差不超过 `1/512`，并加入原成功残差门与基本操作余量。原记录的条件性 Stop gap 是 `76889051425 / 9007199254740992`。**本实验没有证明这个统一 pow 前提**；边界用例没有运行旧 pow，有限点也不能替代整个区间的该前提。

因此原 b370 的 `BOUND_INCONCLUSIVE`、原 primitive 契约未独立资格化、旧程序的机器排除尚无无条件证明，全部保留。也未据 5 个值反演完整 NDU 图。`cubic_adapter.py` 仍只是未来新 C0 接线接口，本次没有调用；现有 C0 的其它诊断/VJP 或输出生成没有因本实验而自动得到资格。

## 实际资源、时间与费用范围

正式 private profile 是 `private-ml-cpu600-as16g-art96m-v1`。实际 child 记录为 Python 3.13.18、单 CPU affinity `[0]`、nice 15；RLIMIT_AS=16 GiB、RLIMIT_CPU=550/560 s、FSIZE=4 MiB、NOFILE=64、CORE=0。`cgroup_enforced=false`，没有宣称聚合 cgroup 内存/CPU 配额。内部源码仍按 work 480 s/CPU 500 s、closing 至多 60 s/总 540 s、外层 600 s 合同执行。

`CALCULATION_STATE` 的内部采样 wall 为 **0.14586964299996907 s**，CPU 为 **0.130765334 s**。源码位置表明该采样在前三件结果已写入、fsync 和全字读回后，但在 `CALCULATION_STATE` 自身写入及最终 stdout 之前；它不是整段云 provision/执行/collect 的总耗时。router `evaluation.elapsed_seconds=12.779` 是资源 readiness/evaluation 观察，不能混称为 solver 执行耗时。

没有本次新模型、native、codec、target loader、旧 DP 或 transcendental 调用；这不抹去旧 b370 的实际生成/DP 来源成本，也不把小子任务时长当整条训练/推理性能。没有加速、净收益、训练收敛或自然质量 PASS 的宣称。

## 原件与保存完整性

| 实际文件 | Bytes | SHA256 |
| --- | ---: | --- |
| `CUBIC_BOUND.json` | 7,595 | `76c451955b16209ce5f6dfce401edfa5303c33d180c587c981ba638a423fbc98` |
| `SOLVER_CERTIFICATES.json` | 145,216 | `80176377b73b03c3f968ed6895f8ebc0736f9440bc57abf804385c533e273f2e` |
| `PROOF_CHECKS.json` | 7,182 | `06c353369f1d7b62309d74d065e751194dcb87e12c5386b991cc17bb48b64273` |
| `CALCULATION_STATE.json` | 1,003 | `2279071530f2f81c70628d7901e8ccf32d23818ee075c9116232b25f6d2182f9` |
| `hepta-input-attestation.json` | 1,449 | `f7095442d387c5a674c00377da5e3767ee3a54b7270781e996860ec5226df085` |
| `hepta-process-resources.json` | 1,081 | `fd0bd237adcac327ad7bf2b484335e8ca2367607577f22422dc5a22ddedfddbc` |
| `stdout.log` | 576 | `158577e540f157995d7e1ee0599fce4da8568466689ec74a7e06d69e59364a2f` |
| `stderr.log` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |

证书正文由 3 个原 binary-read 分片按同一个 version、连续 offset、各片 SHA 与最后 EOF 拼接，整文件与上述 SHA 相同。其余 7 件保留原 read_multiple_files 封套及原 text，逐件 EOF/长度/SHA 相同；该工具声明不是跨文件原子快照，此处不把它升级为原子快照。终态 collection manifest、child stdout、state 输出 pins 与实际文件组成了额外关联。

所有 `service_originals/` 文件保留原 wrapper；解码以其中原 `content[].text` 为准，没有从较窄数值表示重新构造原件。`source/SOURCE_ORIGINALS.zip` 是原 25 成员 source ZIP，不是重新封装后的替身。源码审阅报告按原字保留，覆盖的另一项 durability source 审阅不被混入本次 actual 成果。

这份独立保存数据复核与其紧凑归档没有新 H/Colab/科学执行，也没有 tree、commit 或 ref 操作。不可变 blob 的保存只保全此交付，最终 Git 发布由 root 完成。
