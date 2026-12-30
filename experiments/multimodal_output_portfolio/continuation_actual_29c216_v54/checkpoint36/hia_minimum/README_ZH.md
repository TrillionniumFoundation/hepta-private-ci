# 精确 225/340 位联合律：现有 HIA 整数核接线

## 结论与交付边界

本包给出可送入现有正式 HIA 工具的十份 primitive Core JSON、逐核固定 workload、一次请求构造器，以及只依赖真实标量返回的组合源码和独立保存整数消费者。**当前只完成源码和元数据核验；十核的 Core admission、原生发射、独立 refinement、实际 workload、adoption 与 lease 调用全部未执行。** 所有实际能力引用和根审字段在模板中保持空值或 false。

最小路线只需四核：`grid56_decode`、`mask_top`、`compare128_fold`、`cdf_rank_step`。它能把合法 binary64 概率原词精确解为 2^56 网格整数，并对已按原参考构造且绑定来源的 CDF 完成四/六 limb 的原生分类。完整 225/340 位权重多项式仍由外部已准入原参考提供；本包不称已把整条联合律计算搬入 native。

另六核是加减与乘法基础。`octet64` 的静态操作数为 63，但证明路径/求解时限尚未资格。它不属于最小派发集。若该核实际返回 unsupported、unproved 或超限，必须保留该结果，不能改用未声明的 buffer profile、右移或扩大原 proof 白名单。

## 固定来源

| 项目 | 本次读取的不可变版本 | 用途 |
|---|---|---|
| 官方 Hepta | `632c7a928a762b2de842fed56f4d658ad07ff675` | Core 语法、typed opcode、直接 x86 后端、独立证明边界、Agent 服务 |
| 官方 hepta-runtime | `28bcc3cf2a51cd0614c21a414a2e81b784299f82` | 当前源码中的 HIA MCP 请求/执行协议 |
| 保存的已安装目录 | `provenance/saved_installed/` 的完整原件 | 已有安装能力证据；不能代替本轮 fresh discovery |
| 原 225 参考 | MF `5b59505e9d594a9e701151b61fe6d0d44ab2b2500ad0e1ae281b5541104b3d6f` | sampler `2dd38ba3…` 与 checker `bdcad73d…` 完整原字 |
| 原 340 参考 | `provenance/reference340/SOURCE_MANIFEST.original.json` | `four_modal_law.py` 的 `50b2ac11…` 与 checker `e4403c05…` 完整原字 |

完整 Git 路径、blob、长度在 `data/UPSTREAM_COMPLETE_SUBTREE_PINS.json`；已取正文的 SHA-256/Git blob 在 `data/UPSTREAM_RETRIEVED_FILES.json`。完整 Core admission 44 文件、checker 53 文件、native 静态 37 文件与四个 ABI 资源的原源码清单逐项接到相同 commit。动态选择的本机 native helper、Python、Z3 binding/共享库、linker/loader 仍须实际构建/证明回执绑定，Git checkout 身份不能推导它们已安装。

已保存安装目录和本次官方 catalog 的完整 SHA 均为 `e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9`。这只闭合 catalog 字节；不等于所有安装实现和当前 Git 源一模一样。详见 `ISA_AND_SOURCE_AUDIT_ZH.md`。

## 小核 ABI

| role / 导出名 | 参数 → 返回 | Core ops | 地位 |
|---|---|---:|---|
| `grid56_decode` | u64 原词 → u64 网格整数，域外为 0 | 25 | 最小 |
| `mask_top` | u64, bool(is340) → u64 | 4 | 最小 |
| `compare128_fold` | u64×4, bool(lower_lt) → bool | 8 | 最小 |
| `cdf_rank_step` | u32(rank), bool(below) → u32 | 4 | 最小 |
| `adc64` | u64 a,b, bool carry,high → u64 | 10 | 可选 |
| `sbb64` | u64 a,b, bool borrow,high → u64 | 10 | 可选 |
| `mul32` | u32×2 → u64 | 3 | 可选 |
| `pack32` | u32 low,high → u64 | 5 | 可选 |
| `octet64` | u64 raw,index → u64；index≥8 为 256 | 63 | 可选，证明容量未核 |
| `pack_octets32` | u8×4 → u32 | 13 | 可选 |

全部为单函数、单基本块、零 effects、单标量结果、最多 5 个参数，未使用 borrowed buffer、移位、除法、余数、浮点 op、外部调用或循环。生成器只构造 JSON 源树；作者没有让这些树进入 verifier/VM/compiler。固定 fixtures 是源码中的显式整数，不是候选计算的运行结果。

## 根代理可立即审阅的最小正式序列

1. 用当前正式服务重新取得 manifest/backend/profile 原件，核对普通 hosted x86 scalar refinement 路线；填 `templates/CURRENT_BINDINGS.template.json` 的实际值。旧 opaque ID、epoch、generation 和 lease 不复用。
2. 只启用模板中四个最小 roles。保全 `data/OBJECTIVE.json`、`COST_POLICY.json` 和四份 core/workload，共十个原始 artifact。
3. 对每核完成 context → candidate → verify Core → emit shared → verify native（encoding 和 lowering）→ evaluate 同一 native 的自比较 → 经根明确许可 adopt 新非生产 slot。一个核走完再创建下一个 context。
4. 每步由 `controls/MAKE_REQUEST.py` 构造完整原请求；它不发工具。将真实返回填入绑定，再构造下一步。根负责全原始工具返回、ELF、proof、measurements、cost ledger、adoption 的实际准入。

例：

```bash
python3 -I -B controls/MAKE_REQUEST.py --binding /absolute/actual-bindings.json --step artifact --artifact grid56_decode_core --output /absolute/new/request_grid_core
python3 -I -B controls/MAKE_REQUEST.py --binding /absolute/actual-bindings.json --step context --role grid56_decode --output /absolute/new/request_grid_context
```

每个输出目录必须不存在，输出是带 `tool` 与完整 `arguments` 的 JSON。真正 tool 只发送 `arguments`，不要把说明字段混入 schema。请求键固定为 `ndu-exact-joint-law-hia-v1/...`，unknown/accepted 只能对账原键，不能另起键重放。

最低正式操作数为 **38**：十 artifact，加四核各七步；不含 fresh discovery/read、异步原键对账、回读分页和后续公共 lease 调用。四份 workload 共 37 cases，warmup=0/repetitions=1；在所审 hosted evaluate 实现的完整成功路径中分别执行两遍 VM 和两遍 native，即各 74 case observations。必须以真实返回核对，不把这个计划数写成实际成功数。

`artifact_bytes` 自比较的预期结论为 unchanged，不是加速、改进或净成本收益。外部 model/discovery 费用保留 null，`external_costs_complete=false`。当前 admission 阶段 `expected_invocations="0"`，后续组合单独列账。

## 组合范围与精确计数

`source/composition.py` 只通过外部 `invoke_retained(role,function,args)` 获得标量结果，没有 Python 回退算术结果。Python 仍承担列表/顺序、输入门、调用和结果接线，不能称单一原生 sampler。

- 225：1 次高字 mask + 3×(2 次 compare fold + 1 次 rank) = **10** 次 native 调用。
- 340：1 + 15×(3+1) = **61** 次。
- 两者各一次，另对全部 2+4 概率词作实际 native decode，共 **77** 次 invoke。若只取得四个公共槽位，各 acquire/release 一次，则共 **85** 次公共操作。这个 future outer 尚未派发，也未被本次 formal workload替代。
- 四/六 limb 加或减均为每 limb 两次实际调用：8/12 次，返回完整 limbs 与最终 carry/borrow。
- 单个 u64×u64→两 limb 的可选组合为 **70** 次实际返回，详见证明。它不等于现有 opcode 提供 u128 或 mulhi。

独立 `source/saved_consumer.py` 检查每次实际标量返回、链上操作数、完整 CDF 概率词→精确权重→全部阈值、四/六 limb mask/比较/rank、最终分类；也可核完整加减和 70-call 乘法链。它明确返回 `native_authority_checked_here=false`：formal proof、adoption/lease、archive 全原字/CRC/EOF、root actual normal 仍由根完整准入。没有把仅数学消费者当作全运行的独立准入器。

## 当前未闭合项

新十核实际均为 null。尤其尚无 new Core admission、ELF、all-input refinement、原生 workload、adoption 或组合执行。原 225 Python checker 的已运行资格不转成 HIA 资格；原 340 reference 的状态按其原件保留。本包未取得或声称随机源资格。

完整 native 权重多项式及其连续多字乘加仍是后续实现项；当前 scalar CDF 的正确性不等于权重生成已 native。buffer 方案的 ISA 存在与 scalar proof 适用域不同，不能互换。任何后续改变 profile、符号域、预算、Core 源或权重生成路线，都需要新的明确版本和实际资格。
