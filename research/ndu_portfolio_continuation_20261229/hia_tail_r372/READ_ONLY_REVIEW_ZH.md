# HIA 尾部预算门 v2：独立数学与源码只读审阅

状态：READ_ONLY_SOURCE_REVIEW；不是 import、编译、native 或性能 PASS。
审阅目录：/workspace/scratch/282018167c22/ndu_r372_hia_tail_gate_v2。
原 v1 保留；Root 报告其正常 importer 拒绝 E_HIA_SSA（compute 参数重用入口全局 SSA 名）。
本审阅未代作 importer 重试，未执行 baseline/candidate、工作负载或模型。

## 1. 已全文读取的原件

| 文件 | 字节 | SHA256 |
|---|---:|---|
| baseline.core.json | 4028 | f12afd48f5216211c1fe1a679835259426603371766cb7dc3f4da19017cb134e |
| candidate.core.json | 3914 | 2773900417e01abfbc1aa60e098906eb31eb1e5911ffa1285f9dbc36925c3fd5 |
| WORKLOAD_LABELS.json | 4621 | 492d61de5c2a4d47787bc3d9046c4487251da4fe585b94de715007c6badcd114 |

原 v1 baseline 3989 B / d6acf4854a7455291a39ab1b3c53b387f0a22baffe0c05bf000b65bcc2d46f9e；
candidate 3875 B / 18d3e3a38df93b10a399623053b06dd4e8b179c4141632c81d6878811b3806cb。
v2 只读结构比较：把 compute 的 in_n/in_d/in_en/in_ed/in_bn/in_bd 及该 block 内引用反向改名后，
两个 JSON 分别与 v1 结构相等；labels 字节相等。这里只运行 JSON 读取、结构比较和摘要，非候选求值。

## 2. 合同与守卫

输入为六个 u64：n,d,en,ed,bn,bd。N=65535。
有效域为每个输入 <= N，d,ed,bd > 0，n <= d。
所有原语按声明的 u64/unsigned 比较与 wrapping 整数语义解释。

entry 的五次 bit.or 生成六输入按位 OR。因 N 的低 16 位全为 1、高位全 0，
OR <= N 当且仅当六个输入都 <= N；这不是可任意替换成其他上限的技巧。
其余比较与 bool.and 恰好构造上述有效域，未遗漏分母或质量条件。

有效 branch 按原次序传六实参到 compute 的六个 in_* 参数；
无效 branch 只到 invalid，返回常数 2。
所有乘加都位于 compute，不在 entry 的 eager ops 中。因此在所声明 CFG 语义下，
无效路径没有计算危险乘加。该判断是源码控制流检查，不代替正常 importer/后端语义资格。

compute 的参数现有独立 SSA 名，ops 输出名均不同，未发现该 v1 重复定义问题仍留在 compute。
函数形参与 entry 参数同名的特殊入口规则仍以真实 HIA schema/importer 为准；
本审阅没有凭源码宣布 v2 已通过该 gate。

## 3. 精确整数等价与溢出界

有效域中 baseline 左边为 (n*ed)*bd + (n*ed)*bn；
candidate 左边为 (n*ed)*(bd+bn)。
右边都为 (d*en)*bd。代数分配律给左右比较结果相同。
即使一般 wrapping 环中分配律也成立，但把 unsigned 比较解释成实数分式仍需下面无溢出事实。

N^2=4294836225，N^3=281462092005375，2*N^3=562924184010750 < 2^49。
n*ed 与 d*en <= N^2；bd+bn <= 2N=131070；
baseline 两个左乘积各 <= N^3，和 <= 2N^3；
candidate 左乘积 <= 2N^3；右乘积 <= N^3。
全部严格小于 2^64。因此每次 wrapping 操作在合法路径等同普通非负整数算术，
而不只是最终结果碰巧相同。

比较结果为 left <= right 时返回 1，否则 0；select 两个输入都是常数，不含危险表达式。
等号应接受，已由源与下面纸面期望共同覆盖。

## 4. 与尾部预算充分条件接合

设 τ=n/d，e=en/ed，b=bn/bd。
正分母使本比较精确等价于 τ(1+b) <= e。

在上游证明的外部合同成立时，e=ε/(α B)、b=β W，
尾部影响 <= α τ(1+βW) B，所以返回 1 足以保证该项 <= ε。
必须明确 α>0、B>0 才能使用此编码；B=0 的零影响情况应在上层单列。
βW>=0、ε>=0 已由非负整数表示。若输入是实数界的编码而非精确有理数，
需对 τ、βW 向上包围，对 ε/(αB) 向下包围，不能最近舍入后直接当证书。

本核没有验证真实尾质量、全尾 payoff/continuation 区间、完整输入/策略可行性，
也没有验证 critic、law、encoder、h 的导数界或机器误差。
ε 必须为扣除其他误差后的真实剩余额度。
budget、utility cost 与风险时钟不能由这六个数的算术相等自动识别。

n=0 时有效输入恒接受；en=0 且 n>0 时恒拒绝。
此处 τ=1 仍可使用粗充分界 τ(1+βW)，只是比完整尾块的精确宽度界保守；
不是必要条件，返回 0 不能证明真实尾误差超预算。

## 5. 34 项逐项纸面期望

令 N=65535。表中 L=n*ed*(bd+bn)，R=d*en*bd。
以下是按整数式的独立纸面核对，不是实际运行记录。

| 名称 | L 或拒绝理由 | R | 期望 |
|---|---|---|---:|
| zero_mass | 0 | 0 | 1 |
| all_mass_zero_risk | 1 | 1 | 1 |
| zero_epsilon | 1 | 0 | 0 |
| half_equal | 2 | 2 | 1 |
| above_half | 4 | 3 | 0 |
| below_half | 2 | 3 | 1 |
| risk_equal | 140 | 140 | 1 |
| risk_above | 140 | 136 | 0 |
| risk_below | 140 | 144 | 1 |
| all_max | 2N^3 | N^3 | 0 |
| max_den_below_half | 65534 | 65535 | 1 |
| max_den_above_half | 65536 | 65535 | 0 |
| large_risk_above | N(N+1) | N^2 | 0 |
| large_risk_equal | N^2 | N^2 | 1 |
| max_equal_zero_risk | N^3 | N^3 | 1 |
| max_zero_mass | 0 | 0 | 1 |
| unequal_den_equal | 120 | 120 | 1 |
| unequal_den_above | 144 | 120 | 0 |
| unequal_den_below | 96 | 120 | 1 |
| smallest_grid_equal | N^2 | N^2 | 1 |
| zero_mass_den | d=0 | — | 2 |
| zero_epsilon_den | ed=0 | — | 2 |
| zero_risk_den | bd=0 | — | 2 |
| mass_exceeds_one | n>d | — | 2 |
| oversize_n | n>N，且 n>d | — | 2 |
| oversize_d | d>N | — | 2 |
| oversize_en | en>N | — | 2 |
| oversize_ed | ed>N | — | 2 |
| oversize_bn | bn>N | — | 2 |
| oversize_bd | bd>N | — | 2 |
| all_zero | 三个分母为 0 | — | 2 |
| all_oversize | OR>N | — | 2 |
| u32_max | bn>N | — | 2 |
| json_exact_max | bn>N | — | 2 |

20 个有效案例中 13 个接受、7 个不满足；14 个非法案例返回 2。
所有 34 项与 labels 中的 expected 一致。
最大 JSON 案例是 2^53−1，可由二进制64精确表示；本菜单未覆盖所有 u64 文本输入解析，
例如 2^64−1 仍须由正常 ABI/序列化合同负责，不能用本菜单宣称它已测试。

## 6. 成本与范围

baseline 的有效 compute 有 5 次 mul.wrap、1 次 add.wrap；
candidate 有 4 次 mul.wrap、1 次 add.wrap，少一次乘法，其余有效域和比较相同。
无效分支没有该节省，因为两者均跳过 compute。
这是静态原语计数；实际 HIA 证明器、成本政策、native emission、固定 34 运行和性能结论
均需 Root 的正常 gate，不在本次只读审阅中预填。

## 7. 审阅结论

在所述 u64 CFG/unsigned 原语合同下，v2 数学谓词、输入守卫、合法路径无溢出、
baseline/candidate 源级等价及 34 项纸面期望均相容，未发现新的阻断式数学错误。
v1 的实际 SSA 拒绝保持为失败证据；v2 仅修名字，不回填 v1 为成功。
当前仍未独立建立：正常 importer 接受、编译器正确性、native 运行、真实尾部数据或端到端 NDU 改善。

## 8. 保存合同

本审阅只保存完整报告及已读取三原件的身份索引；不改 Root v1/v2 源。
执行数：0 candidate、0 HIA import/compile、0 native、0 model、0 provider。
唯一辅助操作为文件全文读取、SHA256、JSON 结构比较。

