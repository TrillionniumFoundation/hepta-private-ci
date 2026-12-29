# a809 已回收 44 件原始资格证据：独立保存数据审阅

## 结论与范围

固定源码读取快照为 `a809850338fd53a8474991415adb501df5b9981e`。本次补齐此前缺少的大原件：44 件、4,348,993 字节，逐件与已发表路径及 SHA256 接合。审阅程序仅解析保存的 JSON/TSV/文本、核对字节、以 Fraction 比较保存数值；2,617 项全部通过。没有调用候选、Rust probe、SciPy/Decimal 求根、模型、训练、H 或测试。

**这关闭的是指定原件的读取缺口。它没有把原失败改判，也没有使所有历史 gate 自动成为 a809 全树或自然输出系统的资格。** 旧 range 最终 `all_passed=false`、旧 stationary 48 条 SciPy 失败、旧视频弱于 COPY 的结果均保留。

本报告的机器可核依据为 `CHECKS.json`、`OBSERVED_OUTCOMES.json`、`INPUT_IDENTITIES.json` 和原 `COLLECTION_INDEX.json` / `COLLECTION_PLAN.original.json`。全部 44 件正文仍在 Root 已完整恢复的 `/dev/shm/ndu_r344_live_282018/a809_originals/`，本审阅包保留完整索引与原发表定位，不再次复制整套原件。

## 1. 来源、覆盖与读取边界

原集合来自已封清单 `8b85cf412e4f84aaafe9671042368151cb81cfe1`，每行包含已经发表的远端路径、字节数、SHA256 及来源字段。Root 完成只读收集后提供本地原字。本审阅没有新增远端读取或复跑收集器。

| 原件集合 | 本次处理 | 可支持的结论 |
|---|---|---|
| enclosure v1/v2 的原请求、外层回执、失败文本、完整输入和资格行 | 全字节核对并与已读 Git receipt 接合 | v1 编译失败；v2 隔离 target 正常门与 128 行数值结果分别成立 |
| range v2 全输入、832 行输出、完整资格和原失败 | 完整读取；所有逐行结果及 schema 解释接合 | 科学 `passed=true`，原总门 `all_passed=false` 保留 |
| stationary v1 576 条原 SciPy root 及 864 条前缀日志 | 全部读取；逐条接合及两初始化配对 | 48 条原失败未被抹去，前缀不是只有成功记录 |
| stationary enclosure 新 576 条 Decimal root、54 组完整比较 | 全部读取；残差、原值和界逐项接合 | 新独立参照支持其声明的实方程误差域；旧 run 仍失败 |
| policy interval 全 54 条决策及 54×46 字段 wire | 全部读取；严格 margin、完整状态选择和保存值变化接合 | 36 个不同 model/baseline 对；66 个状态替换来自 18 个反转基线案例 |
| 旧自然视频与 baseline guard | 继承先前全文源审及完整已发表实际材料；本次不重算 | 原负结果与真实输出/有限 law 的边界不变 |
| 23,760,600 B 的 policy ELF | 按 Root 清单明确排除，未再次读取 | 只继承原运行时 ELF pin，不能声称本次完整验证二进制正文 |

此前固定目录增量为 127 对树、141 棵树、647 个变更文件、769 个相同子树剪枝。那是身份枚举，不是 647 件源码语义审计。既有 scoped source/actual 表包含 515 条阶段文件关系：149 条原字相同、10 条不同、356 条未在该有限源读取域内。这里保留这个限定，不把 hash 列表扩展成全文审阅。

10 条不同涉及各历史阶段的 `lib.rs`、旧 `stationary_ndu.rs` 及旧 `moment_ndu.rs`。当前文件已经在先前 a809 增量源审中读取；历史运行资格仍绑定各阶段的实际 before/after，不移贴到未执行过的当前全树。356 条 `not_content_read` 不是文件缺失或失败，而是本轮有限语义读取域之外。

## 2. Enclosure：初次编译失败与独立 v2

### 2.1 原失败保留

`actual_enclosure_v1/gates_v1` 的测试编译报 6 个 E0432，包括 enclosure 和 stationary 示例的根导出解析失败；原最终回执为失败。恢复的 `just-test-outer.stderr.log` 为 3,867 B，已发表内层 stderr 为 3,866 B，两者精确相差末尾一个 LF。两份原件及其不同 pin 均保留，不能称字节相同。

v2 使用新的隔离 target，冻结源没有因此改变；实际顺序为 TEST、FIX、build-probe、scientific-qualification，四个 child exit code 都是 0，88 个 Rust 测试通过。这里没有补造 FMT 阶段。原 99 件 source before/after 相等。恢复的 request argv 和外层 stdout 已逐字段接合原完整 receipt。

### 2.2 完整数值记录

64 个冻结输入各做 solve 与 fixed 两种模式，共 128 行；每行 11 项 gate 都通过。保存输入重建 wire 与完整 `RUST_INPUT.txt` 相同。原 qualifier 使用 exact-Fraction moment 对照 256 次、100 位 Decimal root 64 次；非零比较 allowance 为 `1e-70`，精确零例为 0。它不是任意精度函数库的形式化正确舍入证明。

记录的点求解显式工作计数总和 21,006，enclosure 检查点总和 80,752。它们是原实现声明的计量，不能称 CPU 指令或真实总成本。

正常 solve 的最大报告误差上界是 `1.3270430506107763e-13`，最大保存的实际 root 差约 `5.724e-16`。全部模式混合后的最大误差约 `2.8784` 来自故意使用远离根的 fixed anchor；其报告界约 `2.9188` 覆盖该误差。不能把这个 fixed-anchor 数字误当 64 次正常求根的误差。

完整资格原件：232,596 B / `112ff76ae12f39f25635aa885734587da192dac070abfede501e607fff063af6`。可复用路径是 `moment_ndu_enclosure.rs`、`interval.rs` 及 `qualify_enclosure.py` 的已限定实方程包围接缝；模型误差、离散化误差、估计 law 的误差仍是另外的输入条件。

## 3. Range v2：科学通过与外层 schema 错误并存

完整输入有 256 个 base cases、832 个 probe queries、192 个导数比较。原 8 个超出旧准入范围的 profiles 被旧 probe 拒绝，声明与记录一致。每个 query ID、输出字段、导数输入索引和阈值均逐行接合。

保存的最大 root/mean/variance/residual 误差分别为 `1.5796530885648155e-14`、`4.440892098500626e-16`、`2.220446049250313e-16`、`4.440892098500626e-16`；最大导数差 `1.0705769604157922e-11`。原阈值为导数 `2e-7`、其余 `2e-12`，单调/收缩违反量均为 0。原环境记录 Python 3.14.4、NumPy 2.3.5、SciPy 1.16.3；这是实际保存环境身份，不是本次重新导入结果。

`QUALIFICATION.json.passed=true`，但 `FINAL_GATE_RECEIPT.json.all_passed=false`、`error_type=AssertionError` 必须保留。正常 TEST/FIX/build/science 四个 child 都为 0，76 个 Rust 测试通过，85 件源 before/after 一致。失败来自外层读取 `all_passed` 而科学报告字段为 `passed`。后来的 `POST_EXECUTION_SCHEMA_REVIEW.json` 明确是只读解释，`additional_scientific_executions=0`，没有替换原终态。

`all_roundoff_error_bound` 仍为 null，training 为 0。此实际给出固定有限输入的 F64/Brent/FD 对照，不能替代统一舍入证书或自然 law 的正确性证明。

## 4. Stationary：48 条旧失败与新的 Decimal 参照

### 4.1 原 SciPy 失败不能消失

原 18 模型 × 16 固定策略 × 2 初始化，保存了 576 次 coupled roots。`POLICY_ROOTS.partial.jsonl` 实际有 864 行，组成是 576 条 `coupled_root` 加 288 条 `initialization_comparison`，不是 864 次 root，也不是缺失前缀。

其中 48 条 `success=false, status=5, passed=false`：模型 12、13、14 分别 19、13、16 条。其保存方程残差约 `6.94e-18` 至 `4.16e-17`，仍不能依据小残差把 SciPy 的原失败字段改为成功。原科学 child exit 1、完整资格 passed=false、reference_failures=48；77 项 Rust 测试通过是另一件事。

### 4.2 新参照的内容与误差域

新 stationary enclosure 正常门 93 项 Rust 测试和四阶段 child 成功，107 件 source before/after 一致。新资格独立产生 576 个 100 位 Decimal root，外加 48 个线性情形 exact-rational 检查；这应计为新的参照工作，不是读旧 root 免费得到的结果。

每模型三种 anchor/policy 共 54 案例：正常近似值及选中策略；同值但反转策略；零值 anchor 及正常策略。每组 14 项检查全部通过，原 18 个 v1 输出另做高精度复核。`prior_v1_run_passed=false` 原样保留。保存 Decimal residual ≤ `1e-80`，比较 allowance `1e-65`。

正常组最大值误差约 `5.9975e-11`，上界约 `8.7820e-11`；反转策略最大真实损失约 `0.4614063`，上界约 `1.0645848`；零 anchor 最大值误差约 `0.3060092`，上界约 `0.5520202`。故意坏 anchor / policy 是覆盖上界的压力案例，不能把各组的最大数混成同一种精度声明。

Decimal 原件为 454,929 B / `a75a3dac2091900bdc24d24488ed526dcd7d610edb845a735abd15d4c84aa9ee`；完整资格为 183,232 B / `1006af4ab898f4bbb0d5b5100c208fed5d0578cf353007e8c625b231d9f06717`。

## 5. Policy interval：实际安全替换，不扩展成自然策略收益

54 条原决策和每条 46 个 wire 字段完整接合；seal 在读取 policy-value oracle 前已完成，`oracle_policy_values_parsed=false`。每例目标宽度为原 F64 `1e-10` 的精确 dyadic 值，严格替换 margin 为原 F64 `1e-12` 的精确 dyadic 值；不能把它们改写为未经说明的无限精度十进制常数。

本审阅按原完整 advantage 区间重建每个状态的选择规则：只有 alternative lower 严格超过 margin 才替换。54 例都以 `target_width` 停止；71–141 sweeps，201,162–418,082 个显式 operations，原帽为 512 sweeps / 2,000,000 operations。保存宽度历史单调，完整策略值变化与复用的 Decimal roots 精确接合；没有重新求值。

正常基线 18 例不替换，反转基线 18 例共替换 66 个状态，零 anchor 18 例得到与正常组相同决策及宽度轨迹（除 case 和 elapsed 字段）。因此这是 54 组 anchor 案例、36 个不同 model/baseline 对，而不是 54 个独立学习问题。新原执行包含 144 次 scalar reference root；policy roots 复用先前 576 条，`new_policy_root_solves=0`。完整原 99 项 Rust 测试、114 件源身份和各阶段回执在先前审阅及本次接合中保留。

严格选择的最小正 lower 约 `3.29095e-5`，最大约 `0.10918`；保存模型策略值逐状态非下降，在反转基线的完整系统中有真实正增益。它说明已给定的有限模型、费用和条件 law 上区间策略改进可用，不说明自然视频、生成器或在线系统已经获得相同收益。training=0，natural_model_calls=0。

决策原件 694,747 B / `fe12ceb6dfbec486d925e155593ba3593121078995f7cd15eb633c46f9acf17d`；wire 原件 308,889 B / `bbd846ed29de3374f1ec35d7fd15b944350b6c38db8a4bb04460cf72a999f454`。原 ELF pin 有记录，但本次未读取该 23.76 MB 文件。

## 6. 自然输出与强基线：保留既有负结果，明确下一可实现接缝

旧自然视频仍是 HCSN test MSE `0.044803937066985634`、MLP `0.04452796672883285`，COPY-last `0.0031474688191347367`，train-mean `0.04488698614443156`。HCSN 选中 step 0；MLP 选中 step 50。原 HCSN 的 selected-checkpoint-trained gate、MLP 的若干真实路径梯度/干预 gate 失败，没有被这批 Bellman 材料覆盖或改判。已看过的 test 继续称 diagnostic，不转称新 holdout。

先前 baseline guard 的 160 个 exact cases 与 54 次 replay、0 次替换保持其原范围；本次 policy interval 的 66 个替换不应替换该负面对照。两者固定 law、基线、实验问题和输入不同。

直接可用的下一接缝已形成独立残差源与 owner：原 split、指标及全部 baseline 不动，neural 为 `copy_last + residual`，残差初值零；合法 COPY 分支跳过神经图。零残差只保持 RGB 值，神经执行仍有费用和时钟。本次仅完成 SOURCE_ONLY 封存，尚未派发；254 F / 204 B、28 rollout、2 decode、2 额外 Stem 的菜单没有扩张，`ndu_choice=null`。

source blob `43371c72cff5b8c2c6a8f16429c1b281ca2589ee`；owner blob `dd1a08d18e4d9ce4852777ea5551d622aa41d6d8`。必须取得独立完整实际输出后才判断残差候选的外部 MSE。自然 NDU 收益另需可追溯的公开信息、条件 joint law、COPY/continuation 的真实费用与公共时钟，并保留 STOP/完整 Emit 的执行边界。不能凭零初始化、训练 loss 或有限模型区间通过直接推断。

## 7. 尚未被本证据关闭的实现条件

1. **自然质量优于强基线尚未成立。** 当前明确的自然视频证据支持 COPY-last 更好。残差候选给出可执行修复，但资格状态仍 UNRUN。
2. **从有限已知 law 到真实输出的 law/成本/时钟接合仍独立。** 现有 interval policy 算子可复用，不必另写通用 solver；需要真实条件原子、公开历史和同一次完整输出/成本绑定才能调用其策略结论。
3. **数值误差域必须逐算子声明。** range 的 observed F64 对照、enclosure 的实方程包围、stationary 的 contraction/residual 上界和自然统计/模型误差是不同层。Decimal 高精度比较 allowance 不是对所有库操作的形式化舍入证明。
4. **历史 stage 资格不能自动覆盖 a809 所有依赖。** 源身份表保留 10 条版本差异和 356 条读取域之外记录。追加材料使指定 actual 完整，不等于对整个仓库重新运行或全语义审计。
5. **计量与后端范围不扩张。** 显式 work 不是所有 CPU/bigint/IO 指令；本报告不授予 HIA 浮点/生成器或端到端训练资格。原 ELF 只按已有 receipt 绑定，本次不声称重新核其正文。

## 8. 审阅过程自身的可追溯修正

本地第一版保存数据检查器误把 partial JSONL 预期设为 576 行，真实文件有 576 root + 288 initialization-comparison。第一次检查因此失败；原检查源码、失败前缀及原 exec 响应存于 `lineage/`。读取已冻结 qualifier 后，改成按 `kind` 分组并逐条核对两类原记录，完成 2,617 项检查。没有更改原证据、改变科学阈值或重跑任何科学入口。

本次另外一次只读目录定位使用了错误的 CATALOG 层级，得到本地 FileNotFound；随后定位到既有 `saved_audit_v2/CATALOG.json`。封包器初次还假定该清单的全部 318 行都有 local 字段；实际 25 行为继承源身份，只有原 blob 而没有 local，故产生 KeyError。原封包器和错误已保存，修订只将本地输入匹配限定于具有 local 的 293 行；25 行继承身份及原覆盖统计未删。这些属于本地读取/封装错误，不是上游实验失败或科学重跑。

本包所有结论都限于保存原件。Root 仍是唯一 H 和普通 ref 发布者。
