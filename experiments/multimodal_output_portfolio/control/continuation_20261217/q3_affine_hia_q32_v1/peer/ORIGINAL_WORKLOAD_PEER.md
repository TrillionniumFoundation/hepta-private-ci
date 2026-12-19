# HIA affine 135：原 workload 的独立静态审查与两个接口阻断

审查对象为 package 41fa567a39eef8aa8c03368c3d9af744a68502d9；这是 ROOT 已报告 emit/encoding 成功、reference baseline 子进程 exit 1 后的补充静态审查，不是执行前通过或实际 native 结果。
本审未发 H/HIA 请求，没有运行 Core、候选、解释器、AST、LLVM、模型、codec、Rust、CI，也没有写 tree/ref。

## 明确阻断
原 WORKLOAD_512.json 705465c5faf54c4958562835b425197c3a851314 的零基 case 452、453（原文第 456、457 行）为 affine_u_q32 的 xp_below 用例。
两者 arguments 分别为 [0,-1099511627777,0,0,false] 与 [0,-1099511627777,0,0,true]，只有 5 项；冻结函数签名要求 xm,xp,right_fee,left_fee,profile,upper 共 6 项，缺少 profile=0。
原 SELECTION_AND_ORACLE.json c0218b3a8de8dd851b78008014a93d7bb71ba737 同样缺项。因此它们是调用参数拒绝，不是已进入函数的 bounds trap，原“512 接口全部正确”的结论不可成立。
这与 ROOT 报告的 reference baseline exit 1 / no report / 0 native cases 相容；未读取该实际错误原件，不据此断言这是其唯一根因。保留原 workload、原 oracle、作者检查与实际失败，不覆盖或改判。

## 已独立核实的范围
全文读取 Core 135 行、合同 75 行、来源账；完整取得并独算全部 8 件准备原件及实际 2,151,122 B / 4,795 行 H2 trace 的 bytes/SHA256/Git 身份。
issued grammar 原件 057c4874d37f9a42ae0bf749680987f18ae1dd97 与正常 hia_read 回执正文逐字相同，completed、next_cursor=null。语义细读第 1–229、562–758 行：primitive v1 的 JSON 字段、entry/block 参数、局部 SSA、边参数、signed checked 运算、trunc0 div/rem、bool/select、ret/trap、标量 native ABI 及资格范围；其余仅全文身份核，不声称全 831 行语义复核。
纯 JSON 局部引用/类型检查得到 2 exports、6 blocks、68 ops（U 24+32，Z 9+3），显式跨块参数齐全、函数内 SSA 不重名、guard 先于 checked 算术；这不是正式 verify_core 或后端证明。
独立检查全部 512 原字样本的字段、参数数目、整数 token、i64 范围、bool 位置与 expected；仅上述 2 例不合签名。其余 510 例为 472 returned 与 38 bounds trap，精确整数预期一致。大 i64 保原 decimal token，未经 Number 重编码。
独立按预先固定 cohort/tree/profile/node/action 次序选出 96 唯一 generation 行，核原行 SHA、全部映射与 384 个 Ulo/Uhi/Zlo/Zhi 端点。没有按结果择行。又逐行以保存 xi 分数核原 U/Z 恒等式及原区间包含，不重跑递归树、head 或 codec。

## 数学及实现结论
四 profile 的 (wm,wp,D) 为 (1,1,2)、(31,33,64)、(32,32,65)、(31,33,65)。
右端同费先进入 xi 后加权/折现，左端费在结果后另扣；Z=4(xp−xm)，不重复扣费。U 下/上界分别用两 lo/两 hi；Z 下界用 xm_hi,xp_lo，上界用 xm_lo,xp_hi。
signed div/rem 朝零商配负余数减 1 / 正余数加 1，分别给 floor/ceil。合法域 |xm|,|xp|≤2^40、fees≤2^32、profile 0..3 下，|N|≤70,643,622,084,608<2^47；|Uraw|≤1,108,101,562,368<2^41；|Zraw|≤2^43，checked 中间量安全。i64 极值由比较 guard 先拒，不求 abs。
未见此 Core 声明域内的算术或局部类型阻断；完整 512-case workload 因两处 arity 错误不可标通过。最小修正仅在两例 upper 前补 profile 0，同步 oracle 映射，不动 Core、expected、顺序、样本数或资源，由 control 独占修正。

## 独立检查及限制
检查原件 c070dd65a0eee05d9a7d47fccb0ae0372b4c291b：436468 B，SHA256 f2f8d1fc03a6e595cb14e1dc77a161d5e3ed4cd3eb4383316f3ca08a9c683bc7；5,284 个自有纯数据谓词，5,282 真，2 个 arity 假。
自有 reader 初次把已排序 JSON 键与未排序的 expected-key 列表比较，产生 branch_edge 假警；已修读者两处键序，保留前后身份和错误原文，未改候选。第二次停止于 case452 是本次真实发现，不撤销。
ROOT 报告同一 13,800 B 机器码 emit 与 encoding 通过，但 reference baseline exit1/no report/0nativecases；这些只作为 ROOT 提供的当前状态，未冒称本人核实际回执。
静态整数界及有限 expected 不证明 VM/native 执行、通用 backend refinement、性能、连续 BSDE/critic/owner 界或生产授权。unsigned 单函数 refinement 不能用于本 signed 双函数。后续须对修正后 immutable workload 正常验证和实际评测，保留旧失败。
