# Q15 有限整数数值门：证明、实现与资格边界

## 1. 交付范围与来源

本改动给既有统计门增加两套有限整数合同，其中分桶合同保留 47-op 原表达及等价的 60-op、55-op 后继；通过不授权采用。 统计对象、跨轮次错误预算和独立完整 episode 要求仍见 [原理论第 2—6 节](RSI_ACCEPTANCE_SEQUENCE_THEORY_ZH.md)。
原 [reference.py](reference.py) 与理论文件保持逐字不变，基线为 `7793fef9df928a396c66a1069e90c6e85d68b4f3`。 两文件 Git blob 分别为 `9fa3307b712d7ea02a2f211458d4f7f6e2aa712e`、`f0b9255d3d5181bedf03c487f25fcef76bf840a9`。
本文件记录源码、数学审查、CPU/Colab 执行与各表达的实际 HIA 结果；47/60-op 分桶表达的 lowering 仍为 unknown，55-op CFG 已通过原完整资格门并完成原生评估；这证明本有限门的资格，不证明性能或 RSI 增益。

## 2. 固定接口与量化

| 项目 | 精确见证版 | 无位移分桶版 |
|---|---|---|
| 源码 | [native_q15.py](native_q15.py) | [native_q15_bucket.py](native_q15_bucket.py) |
| ABI 顺序 | `(t,K,n,A,d,k)`，6 个 u64 | `(t,K,n,A,d)`，5 个 u64 |
| Core | 单函数、单 block、42 ops | 单函数；47/60-op 为单 block，55-op CFG 为13 blocks |
| 对数系数 | 经核验的 `k=ceil(log2 Q)` | 内部算出的 `kbar∈{8,16,32,43}` |

共同固定 `alpha=1/20`、`S=32768`、`1≤t≤65535`、`1≤K≤64`、`1≤n≤32767`，并令 `Q=20t(t+1)K`。 这是原参考域的子集：原参考允许更多 alpha 和至多一百万个样本，不能把本版当作该整个域的替换。
`prepare` 继续调用原 `gate.validate()`、每条 `interval.validate()`，核对冻结样本长度并拒绝重复 ID。 未决样本保留完整区间；完全未决的 `[-1,1]` 使用下界 `-1`，不删除、不换成零收益。量化定义为

\[
 A=\sum_{i=1}^{n}\lfloor SL_i\rfloor+nS,\qquad d=\lceil S\delta\rceil+S,\qquad g=\max(0,A-nd).
\]

输入域要求 `0≤A≤2nS`、`0≤d≤2S`；正常调用返回 u64 的 `0` 或 `1`。 非规范 u64 输入在调用前拒绝；规范 u64 中的非法有界域在 Core 内 trap。
下界向下、阈值向上取整。截断前的量化均值差不大于原均值差，两者差严格小于 `2/S`。 这些标量不证明它们确由对应冻结样本产生；调用者仍须保留输入来源与 owner 的因果记录。

## 3. 精确见证版为何蕴含原有理数门

先以 checked subtraction 核验 `1≤k≤43`，再计算 `p=1<<k`、`half=p>>1`。 核验 `half+1≤Q≤p`，即 `2^(k-1)<Q≤2^k`，所以不可信 k 被唯一确定为 `ceil(log2 Q)`。
`Q`、位移次数和所有乘法操作数均先得到范围约束；精确版仅在下式成立时返回 `1`：

\[
 2g^2\ge 3knS^2.
\]

右端严格为正，通过必有 `g>0`。令原均值差 `h=mean(L)-δ`，保守量化给出 `h≥g/(nS)>0`。 故通过蕴含 `nh²≥g²/(nS²)≥3k/2`；余下须证明原参考的有理上界 `H≤3k/4`。
仅证明 `ln Q≤3k/4` 还不充分，因为原参考比较的是覆盖 `ln Q` 的有理上界 H。 沿用原理论第 5 节，令 `U_m(z)` 为 m 项和加几何尾界，`0≤z≤1/3`。
有 `U_1(1/3)=2/3+1/36=25/36<3/4`，且

\[
 U_m(z)-U_{m+1}(z)=\frac{2z^{2m+3}}{1-z^2}\left(\frac1{2m+1}-\frac1{2m+3}\right)\ge0.
\]

所以 `U_24(z)≤25/36`。写 `Q=2^a y`，`1≤y<2`；非二次幂时 `a+1=k`，得 `H≤(a+1)25/36=25k/36`。 二次幂时 `y=1`、剩余项为零且 `a=k`，同样成立。实际 Q 含因子 5，不会恰为二次幂。
因此 `H≤25k/36<3k/4`，新通过蕴含 `nh²≥2H` 且 `h>0`，满足原 `evaluate` 的数值条件。 该蕴含没有新增独立性、计分真实性或跨任务分布保证；这些前提仍由原理论与 owner 承担。

## 4. 无位移分桶版与保守代价

分桶版在 Core 内计算：`Q≤2^8` 取 8；否则 `Q≤2^16` 取 16；否则 `Q≤2^32` 取 32；其余取 43。 由已核验的 `Q<2^43` 得 `kbar≥ceil(log2 Q)`；以 kbar 代替 k 后，新通过蕴含精确版通过，再蕴含原有理门通过。
它消除了 caller 提供 k 的 ABI，也消除了当前独立 scalar lowering profile 不支持的位移操作。 该算子选择只说明可尝试现有验证路径；实际 lowering 资格仍须真实回执，不由白名单或 CPU 测试替代。
`32/17` 首先是本域内 `kbar/ceil(log2 Q)` 的最大比值。固定 Q 与 n 时，对量化后每样本平均正间隔 `m=g/(nS)` 的阈值比为 `sqrt(kbar/k)`，最坏 `sqrt(32/17)≈1.372`。固定 Q 与 `m>0` 时，连续样本量下界从 `3k/(2m²)` 变为 `3kbar/(2m²)`，比值至多 `32/17≈1.882`；这里固定平均间隔，而非总 g。整数取整、可实现的量化样本与 `n≤32767` 仍须另行满足。
例如 `t=K=1,n=4,A=6S,d=0`：精确版 `k=6` 恰等阈值而通过；分桶版 `kbar=8` 返回 `0`，这是预期保守拒绝。 这里没有测得速度收益；两版 workload 的接受数量来自不同测试分布，不能据此比较策略能力或收益。

### 4.1 同一合同的 60-op 后继表达

后继新增 [native_q15_bucket_guard.py](native_q15_bucket_guard.py)、[test_native_q15_bucket_guard.py](test_native_q15_bucket_guard.py)、[build_native_q15_bucket_guard.py](build_native_q15_bucket_guard.py)，原文件保留。 公开函数名仍为 `rsi_acceptance_q15_bucket`，5u64 ABI、合法域、返回值、trap 集合和分桶阈值均不变。
8 个域比较先读取原 ABI 字，7 个 `bool.and` 合取；`select(valid,1,0)-1` 的一次 checked subtraction 是唯一 trap 指令。 guard 前仅计算定义良好的 `n*65536 mod 2^64`。n 非法时其域谓词必为假；n 合法时该乘积精确，故 A 的上界核验等价。
guard 后才对 t/K/n/A/d 分别做 `&65535`、`&127`、`&32767`、`&2147483647`、`&131071`；在原合法域每个掩码均为恒等。 这些显式位界保持 u64/bool，避免当前独立 profile 未列出的 u16；t+1、Q、gap 和 gap² 都在 guard 后以 u64 计算。
较大值 select 保证 gap 的 `sub.wrap` 不下溢；因 `3S²` 为偶数，`2g²≥3knS²` 严格等价于 `g²≥kn*1610612736`。 后继最大左端为 4,611,404,547,745,644,544，右端为 2,269,322,743,382,016，均小于 signed i64 最大值。
后继 Core SHA256 为 `9519ebf732839a466044014a2be82b705a19ef29d97a5ab273715f69ab6218fb`；原 512-case workload 连同 expected 的全部字节不变。 objective、cost_policy、CONTRACT 也逐字保留；合并 trap 是一次等价表达变更，不继承旧候选的编译或证明资格；实际结果见第10节。

### 4.2 同一合同的 55-op 显式 CFG

新增 [native_q15_bucket_cfg.py](native_q15_bucket_cfg.py)、[test_native_q15_bucket_cfg.py](test_native_q15_bucket_cfg.py)、[build_native_q15_bucket_cfg.py](build_native_q15_bucket_cfg.py)，仍使用同一5u64 ABI、函数名、8个原始域谓词、完整512例及原 expected、objective、cost_policy 与 CONTRACT。 不改写前三种表达或其失败回执。
域谓词先读取原始字，非法输入直接 `overflow` trap；合法分支才应用恒等掩码并计算 n*d。 由于合法 n≥1、kbar≥8，右端严格正，故 `A≤n*d` 可等价地直接返回0；其余路径的 `g=A−n*d` 严格正且无下溢。
三个含等号的 Q 分界保持原桶归属；四叶分别传入常量 `kbar*1610612736`，共享比较仍为 `g²≥n*(kbar*1610612736)`。 55个操作、13个基本块中不含 select；这是同域、同接受集合的表达变化，不是阈值放宽。
源码 SHA256 为 `41617fef952e28135820305978ed108323472fff384785db91fe46208f16139b`；输入 Core SHA256 为 `d2c69400b6b3e042a47799e62845c52e6c7490ca8ae4e52f87fdab54f24a7490`。 独立实读源码审查确认原始 guard 支配、trap 分类、早退、叶常量、边参数及位宽；该审查没有新运行 native 或 SMT。
原60-op第五义务查询已按原 SHA 实读：Core 的分桶与饱和差含嵌套条件表达式，而机器路径中右端已有分支常量。 这给出尝试显式 CFG 的具体依据，不能证明原超时原因或一般化的性能收益；本固定表达的独立资格结果见第10节。

## 5. 位宽与先 guard 后运算

| 中间量 | 有界域内最大值 |
|---|---:|
| Q | 5,497,474,252,800，严格小于 `2^43` |
| A、n*d、g | 2,147,418,112，严格小于 `2^31` |
| `2g²` | 9,222,809,095,491,289,088 |
| `3knS²` 或 `3kbar nS²` | 4,538,645,486,764,032 |
| signed i64 最大值 | 9,223,372,036,854,775,807 |

合法路径的乘加由 guard 与上述位宽推导保证精确；60/55-op 版的 guard 前乘法允许非法 n 环绕，但合取域检查仍必拒绝。 饱和差先用 select 取 `max(A,n*d)` 再减 n*d；原版使用 checked subtraction，60-op 后继使用已证不下溢的 sub.wrap，55-op 则在正差分支才相减。
`n=32768` 会让最坏左端达到 `2^63`，不能不经新证明直接放宽该上界。

## 6. 已完成的源码与 CPU 证据

| 候选 | CPU 测试方法 | 去重 Core 诊断用例 | returned / trapped | 接受 / 拒绝 |
|---|---:|---:|---:|---:|
| 精确见证版 | 6 / 6 通过，无 skip | 512 | 414 / 98 | 176 / 238 |
| 无位移分桶版（47 ops） | 6 / 6 通过，无 skip | 512 | 472 / 40 | 211 / 261 |
| 合并 guard 后继（60 ops） | 4 / 4 通过，无 skip | 相同 512 | 472 / 40 | 211 / 261 |
| 显式 CFG 后继（55 ops） | 4 / 4 通过，无 skip | 相同 512 | 472 / 40 | 211 / 261 |

测试文件为 `test_native_q15.py`、`test_native_q15_bucket.py`、`test_native_q15_bucket_guard.py`、`test_native_q15_bucket_cfg.py`。 覆盖真实阈值前/等/后、u64 极值、非法见证、非法域、完整样本与重复标签、保守量化；前两套各含 100 组原有理样本比较。
分桶测试另覆盖各桶边界附近的合法 Q、精确版通过而分桶拒绝，以及全部 workload 接受必蕴含精确门接受。 60-op 测试逐例比较原 512 个 expected；另测 256 个任意 u64 输入、256 组正阈值偏置下的前/等/后点及定向 wrap/截断非法值。
独审日志重跑实际 exit0：10,173 个定向边界全一致，返回0/1/trap为5691/1443/3039；与512例可能重叠，不相加为独立覆盖。 55-op作者测试复用相同10,173例，对比新CFG、旧47/60-op与独立整数 oracle，全数一致，未新增独立样本数量。 Core 诊断解释器是 CPU 上的独立运算实现，不是 HIA 编译器或 native executor；512 例不能证明全部输入的 lowering 正确。
两份自包含 CPU 包已本地真实执行退出0，随后在 两个独立 Colab 请求 分别实际6/6通过；云端 Core/workload 摘要与冻结值一致。 精确版 Core / workload SHA256：`16974d43496f225eec9c2fc8056f48c677719734f42b22da835032ad6eb85fa5` / `86db616f7dc7ee989cc5ab53493bd799f1f822648ceabd84bc14348a8d0a2d67`。
分桶版 Core / workload SHA256：`a0ede1646ee2a85daa465597007049eecd1fe2b86ffb1637bd607a895f5ace96` / `9b82dcc82d0f51505542f3e2797bf9c9a042ea23e5079e45e2be62c83da31c9a`。

## 7. 复现命令与证据位置

从完整仓库根目录运行；每个输出目录必须事先不存在，禁止覆盖先前回执。

```bash
python3 -B -m unittest research.cell_system_review_20261231.rsi_acceptance_r0.test_native_q15 research.cell_system_review_20261231.rsi_acceptance_r0.test_native_q15_bucket research.cell_system_review_20261231.rsi_acceptance_r0.test_native_q15_bucket_guard research.cell_system_review_20261231.rsi_acceptance_r0.test_native_q15_bucket_cfg -v
python3 -B -m research.cell_system_review_20261231.rsi_acceptance_r0.build_native_q15 --output out/hepta_q15_exact_review
python3 -B -m research.cell_system_review_20261231.rsi_acceptance_r0.build_native_q15_bucket --output out/hepta_q15_bucket_review
python3 -B -m research.cell_system_review_20261231.rsi_acceptance_r0.build_native_q15_bucket_guard --output out/hepta_q15_bucket_guard_review
python3 -B -m research.cell_system_review_20261231.rsi_acceptance_r0.build_native_q15_bucket_cfg --output out/hepta_q15_bucket_cfg_review
```

每个 builder 生成 Core、workload、objective、cost_policy、CONTRACT、SOURCE_MANIFEST；manifest 记录源码与输入文件 SHA256。 其中未执行native的字段描述生成阶段；后续资格由绑定同一Core/ELF的实际HIA回执另行记录，不回写旧输入清单。 工作区曾离线且临时文件系统重建；旧源码从本轮私有执行检查点及持久原件按原 SHA 恢复。
源码位于 `research/cell_system_review_20261231/rsi_acceptance_r0/`；运维路径仅保留于本轮私有执行检查点及持久原件。 其 `evidence/inputs/` 含后继 Core、完整原 workload/expected、完整目标、合同与 SOURCE_MANIFEST；`baseline_inputs/` 保留 47-op 原输入。
其 `evidence/cpu.{stdout,stderr,status.json}` 是后继实际 CPU 日志；`DELIVERY.json` 保留原26文件摘要，新增 `INDEPENDENT_REVIEW_RECEIPT.json` 绑定五份逐字独审文件。 独审原件位于 `evidence/independent_review/`；run manifest 明确标为 `independent_diagnostic_log_rerun`，不冒充首次 stdout 留档。
55-op 的单独冻结清单保留36个原件，补充清单另绑定实际 schema/profile 检查与独立源码审查；均不是 native 资格。 现有轻量 CI 只追加一个显式数值模块；本地按相同模块列表实际20/20通过，原30项 owner测试、pins、权限、范围均不改动，不把本地结果写成新 GitHub Actions 结果。
早期未落盘 builder 的 ModuleNotFoundError、ENOSPC 和文案修正不算通过；旧源码、旧失败和新候选分别保留。 完整 checkout 按 AGENTS 执行 `just fmt`；上述 Python 数值证据不声明 Rust 测试结果。

## 8. Blocker 对照

| 原缺口 | 本改动关闭的部分 | 未关闭的部分 |
|---|---|---|
| 原有理数门没有有限整数出口 | 两套有限 ABI、Core builder、边界证明；55-op已通过完整资格门并执行原生评估 | 原参考整个域的替换、真实统计样本与采用链 |
| 调用者可提交错误对数系数 | 精确版验证唯一 k；分桶版内部计算 kbar | 标量来源是否对应冻结样本 |
| 量化可能反向批准 | 下界向下、阈值向上；新通过蕴含原通过的证明与回归 | 原观察是否合法、成本是否完整 |
| 样本缺失或重复标签 | prepare 复用原验证，拒绝缺失与重复 ID，保留未决样本 | 不同标签背后重复 episode 或条件依赖 |
| 当前证明 profile 缺位移 | 无位移55-op通过既有完整资格，保留原版与目标 | 原42-op位移表达仍 unsupported；未扩大证明 profile |
| 独立 lowering 第五义务超时 | 同域55-op在原60000ms预算内五义务全部满足，原 expected、目标、pins不变 | 47/60-op旧 unknown保留；不推广为任意程序或平台证明 |
| r3 源码、venv 与 helper 缺失 | 原固定 HEAD、精确 Z3 与7个原 helper 文件恢复，原pins实测匹配 | 持续环境可用性、其他安装或平台 |
| 真实调用与采用链 | 输出始终是数值资格，不建立平行 owner | 权限、冻结轮次、激活、迁移与后继真实调用 |
| 证明递归学习改善 | 为后续预声明比较提供有限数值工具 | 独立任务流、改进器版本、总成本、保持约束与多轮效用证据 |

## 9. 原 owner 的责任边界

现有 Owner 幂等重试回执补丁只修复存储一致性：结果须绑定 session、sequence、epoch、model、core，核验形状、有限数值和规范编码。 它没有认证任意一致改写后的数据库，也没有证明样本真实性、独立性、权限、预算或 RSI 收益；本数值门不扩大其权限。
采用须继续经过既有 owner 的当前权限、候选资格、状态迁移、激活与实际后继调用；不以返回 `1` 代替这些步骤。 t、K、n、阈值和成本定义须事先冻结；不得重置 t、事后改 n、删除失败结果或把恢复查询当作新样本。

## 10. 实际资格、失败与环境恢复

| 回执 | 42-op 精确版 | 47-op 分桶原表达 | 60-op 分桶后继 | 55-op 显式 CFG |
|---|---|---|---|---|
| HIA 编译与 encoding | 已编译；encoding proved | hia-direct 编译；encoding proved | hia-direct 编译；encoding proved | hia-direct 编译；encoding proved |
| 独立 lowering | unsupported：当前 profile 不含 shifts | 前四义务通过；第五 timeout→unknown | 前四义务通过；第五 timeout→unknown | proved，五个义务全部满足 |
| native evaluate | 未执行 | 未执行 | 未执行：完整资格门未满足 | 已执行，完整终止；unchanged |
| Colab CPU | 6/6，512例，约1.07秒 | 6/6，512例，约0.474秒 | 未声明新云端执行 | 未声明新云端执行 |

42-op ELF SHA256 为 `81deede148a1796a4a6212be30d722da7e6accddf2b3cc9cb73f305522404104`；47-op 为 `e1c00d445d1dfa11a5883837757e66ee5b0712ac8b1b908c569da6aec32aaca6`。 60-op ELF SHA256 为 `222662578568f077a22d4391a10101c1e835e55fdc5bda9cba92a5c219b80183`，HIA canonical Core 为 `a25e872054ebd28795507d49a262bbd3d8b27c34b749fc625e2e549504adb50d`。以上 HIA 原件身份与第6节输入 JSON 摘要分别记录；编译/encoding 不能代替全输入语义证明。
47-op 第五义务由 Z3 4.15.4 实际运行59.225秒，在剩余约58.75秒预算下 timeout；原 `bucket_native_detail.json` 保留 unknown。
60-op v3 的 context 为 `ctx-1d1e03d4b09041bdb092e2df19d7600d`，SHA `2d79cdffa207b51adc36a479d4d718b0d59a9b6dd5c486c8987e48daee36cb0d`；原 native verify job `1a2d552b907-2493-823` 已 completed。
Core admission 与行为等价两项为 proved，但行为等价是同一程序的自反 identity，不能当作相对原表达的改善证据。实际 native checks 为 encoding proved、lowering unknown；adopted=false。
新验证总耗时60.050660秒；前四义务满足各自 sat/unsat 期望，第五 `core_to_final_image_return_abort_and_caller_bytes` 在59300ms限额下耗59.334778秒，reason_unknown=timeout。
模型计数为 Core terminal paths2、machine terminal paths33、decoded instructions298、symbolic steps1181、最大观察栈704B；它们是诊断数据，不证明超时原因或可优化收益。
原13,097B verify stdout SHA `7f2e2b043faca4fe1477cc6c7121fab7999b2c608e5478146f4c395580db6184`；完整 lowering detail SHA `4c5eef171d83d3aa5dc71138d1a7951987dcf3f5bde0e01673a6974254469ae1`。
第五义务原 SMT SHA `3f42cd4f24407653dbe216e7a6d34153c1d45739c8ff41cb329fde0abbdd20fb` 已由原验证保留并实读；第4.2节55-op是在其基础上提出的同域等价表达，不能把旧 unknown 写作 pass。 60-op 首次 candidate 请求因旧 context 的10分钟截止被 `E_HIA_BUDGET` 拒绝，未导入、未运行。
新表达式单独登记同600秒/120秒预算（具体字段以原回执为准）、`max_candidates=1`；原 context 和四项 required claims 未放宽。 后续 context job `1a2d5363edc-2493-546` 权威 failed/exit127，r3 的 venv/python3 与两个源码工作树缺失，仅剩 .git；再一次 v2 因原 native-helper bundle 缺失终止。这些环境失败不是数值反例。

只恢复当前固定安装：Hepta `e8e4620c38ddad64a57a8fc54aed027fb85b82b7`、Runtime `2d6af0fc259986e2a048c1fc783b800fe987805f`。 写前核只有 .git、index 无 staged 修改；两仓库 fsck 通过，固定 HEAD restore 后 clean。原路径隔离 venv 使用 Python3.12.3/pip24.0，仅安装声明的 `z3-solver==4.15.4.0`。
原 source-pair checker 实际 exit0，source_bytes_checked=true、changed=[]；随后逐字恢复原 bundle、三 manifest 和三 image，共7文件，源码/image SHA均逐项匹配。 带原 helper 选择的真实 worker manifest 再次 exit0，worker/backend/catalog/native_helpers 四 pins 与原安装完全一致；原 state-root/artifact-root 均存在，未改服务配置、权限或 profile。
环境及 helper job 分别为 `1a2d5493561-2493-713`、`1a2d550a2c6-2493-7d7`，均权威 succeeded/exit0，原始步骤、失败、成本、来源及运维路径留在本轮私有执行检查点及持久原件。 `RECOVERY_RECEIPT.json` SHA256 为 `e412aeff65e545dcc5186bf368e6788bc791dd7ec6242fe7e8e59eaa3ade4101`；`HELPER_RECOVERY_RECEIPT.json` 为 `78a8d8f9220d3952cf40b98a8f39e5d9dfa23b75155be733702dec17d44c5780`。
二次实读文件仍在；恢复动作本身只关闭已观察的运行前提，不获得 native 资格。旧 venv 记录缺失，不声称逐包重建旧环境，也不保证别的会话不会再次清理。

Colab 完整回执保留于本轮私有执行检查点及持久原件，云端 Python 均3.13.18。分桶 job `2bda942b-4e32-4e55-91a7-fb864efdaeca` 单次提交，最终 COLLECTED/provider succeeded，9件产物齐全，自有 runtime/kernel 已释放。
首选账户两次 plan 的 inventory 冲突均保留；另一次独立请求的首次响应 unknown 后只读取原 job，未重提。云端回执均为 arithmetic/Core 诊断，native_hia_executed=false。 合入 commit 与格式化结果由集成者追加；不得用环境恢复、云端成功或后继候选覆盖本次 unknown。

55-op 新 context 为 `ctx-055de75e17bd4fa3af8107f504ec88bd`，SHA `71e24b336df2e3d815727e3cc70e6d91be2f3206ea727891c8c7f79b1d663d2c`；canonical Core 为 `6be7cdae240008c0fea8bce4eb8129fb9536dde4a0b90e6e043191b29a1cacd6`。 实际 ELF为13,736B，SHA `5e8e71a1df23a8e6e319547e181906eab4ee5a9ef53d8fa5a81d0502d3d1221b`；四项 required claims均proved，其中Core行为等价仍仅为自反identity。
原 native verify job `1a2d574dc68-2493-acb` 实际完成，完整lowering detail SHA `b6b4459c26c209ef6204fbf5a5bdc3d520f85355e66f77fa851a2c04e7fda23b`。 Z3仍4.15.4，整体60000ms限额未提高；验证总耗时1.485861秒，最后全输入义务在59522ms剩余额度下以unsat完成，耗0.908511秒。五个义务分别满足原sat/unsat期望，无unknown。
诊断为Core/machine terminal paths各10、431条decoded instructions、548个symbolic steps、880B最大观察栈；这些是该固定候选的实际记录，不是一般化性能结论。 独立证明限于回执声明的顺序Core/x86/ELF模型与SysV AMD64调用者、有效栈及loader/abort前提；没有证明整个HIA语言、Python检查器或完整硬件ISA的健全性。
随后原native evaluate job `1a2d5754106-2493-ad3` 的完整evaluation receipt为completed，planned_workload_complete、report_complete、termination_confirmed均true；baseline与candidate是同一ELF，outcome=unchanged、net_optimization_benefit_proved=false、adopted=false。这些完成字段不代替逐例原件与成本审读。
measurement artifact SHA为 `94ea6d4a98142e9e6636e9b668ed8e890affa66b725fa603a4c7e6a5e64ace04`，1,945,686 B 原件已完整读回并核 SHA256。冻结的512例两侧均为472正常返回（261个0、211个1）和40个真实trap，逐例ordinal/input/status/值相符；normal report planned/completed/measured=472，warmup=0、repetitions=1，两侧各41个原subprocess终止确认。artifact_bytes目标为13,736→13,736，improvement_ratio=0，unchanged且未采用。

full_cost_ledger artifact SHA为 `1d4ad879d5369ade4bd992dd4bc73a666ae4dbebd456037c21d84f9214645bac`，1,966,144 B，31页原件全部读回并核摘要。8,860条全局记录中，精确本context的4条准备调用合计5,096,003,873ns，evaluation至report另25,971,370,996ns，合计31,067,374,869ns。native_child=16,069,534,742ns是嵌套耗时，不再相加。unattributed discovery/read=4,161,536,388,450ns属于共享历史前缀，不能归给本候选。外部discovery/model wall/model tokens均null，future_execution_count=0、adoption_wall_ns=null，full_search_cost_complete=false、net_optimization_benefit_proved=false。完整原件和失败成本记录保留；本次只读采集没有重跑原evaluate，也没有补零未知成本。
两版 objective 继续要求 `core_admission`、`behavior_equivalence`、`encoding_check`、`lowering_refinement`。`authorizes_adoption=false`；数值资格、CPU/provider 执行或 native 正确性均不能单独证明 RSI。
