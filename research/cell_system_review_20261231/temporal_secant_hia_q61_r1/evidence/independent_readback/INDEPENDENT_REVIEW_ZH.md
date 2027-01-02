# HIA Temporal v5：独立原始字节与数学审查

## 结论

对 cell-rsi-d053-secant-q61-r1-local-002 的独立保存字节校验实际 exit 0，未见新的数值、前缀、ABI、精确比值或计数阻断。校验器未 import 原 runner/编译器，未执行 native；新增 HIA、模型、编译器执行和独立任务样本均为 0。

原主账本 1,838,512 B，SHA256 0493d25dbeb4827e321043b3dd4c95c03e20940c2f4652e73c33f4655c337324。原镜像 SHA256 caf5b0b1036637a27e99a7831e2fa2c14c1aeb2c34999ab4bca459f3f01f7a9b；修复后源码 b94076cd09ec32e6eef2a5ce75edee5a1e470e7b62809af0dc302a1e7e6ee667。本次 RESULT_INDEPENDENT_READBACK_R1.json 为 105,663 B，SHA256 e8fe61be0247f897dbb445c6a59d061f828ec2298b3c5edf5d47d02ac109539b。

## 来源与失败保留

local-001 的固定 selfhost 拒绝 finite_ratio 四返回声明，未进入内核数值阶段，内核调用 0；该失败与 B1/B2/B3 实物均保留。local-002 只改 finite_ratio 返回 N 两 limb、由 emit 调用原 drive_state 求 D。两版其余 13 函数相同；与旧 v4 的 11 个算术函数逐字节相同，编译器未改。

独立重哈希固定 Hepta dc7c2d68440cc030426054e19665b6f20a85290a 的 257 份源导出；42 个实际 loaded 模块匹配。两次构建的 B1/B2/B3 实物均等于锁定 bootstrap，实际 ELF text 与执行镜像一致。输入是 partial_source_export，不能称完整 clean checkout、产品模块构建或 Cargo native link 资格。

旧 Taylor 恢复副本曾多一个末尾 LF；发现后根代理按原 238,010 B / 412dff82a5d26d11335d908fba08d2304eeec1caf67524c4ebed40ab9a05ba61 精确恢复并另存恢复记录。本次读取的是原哈希，没有重写旧实验身份。

## 独立整数接纳

没有复制 HIA 长除法或原 expected 函数。对正分母 A、候选整值 Z 和残差 r=N−AZ，完整值 trunc0 的充要条件为：Z>0 时 0≤r<A；Z<0 时 −A<r≤0；Z=0 时 −A<r<A。先接纳 baseline S′，再用候选 u 接纳 cascade H′，从而校验 R′=H′−S′。这不会混同 target+trunc0(delta) 与整个值向零截断。

5,490 个主帧全部读完：5,460 成功、28 无效源拒绝、2 短输出拒绝。校验完整 88 B echo、192 B 回复、S/R 联合域、Q24 投影、error、active、0/204 轮、精确 N=(u−t)R 与 D=Fu、未使用尾部及拒绝输出仍为 0xA5。10 个原 observer 的 input/output/child stdout/receipt 匹配：8 成功、1 短输出、1 无效源优先拒绝。

F=2^37、M=2^64、T=86400000000。|S|≤M、|R|≤2M、|S+R|≤M 的联合域对两个凸组合滤波闭合。滤波分子≤2TM<2^102，分母<2^65；有限比值 |N|≤2(T−1)M<2^102，0<D≤FT<2^74，双 limb 必要。合法 warm joint 状态本身不认证完整前缀。

5,256 个转移与 204 个 seed 合计 1,072,224 逻辑轮；不是指令、CPU 或 NDU。原 FFI wall 161,394,720 ns 和 process CPU 175,533,965 ns 都与逐帧和一致，也不是 Cell/NDU 账单。

## 完整前缀和有限差

t/u 必须各自在整条前缀固定，驱动、间隔与 fresh seed 共同且与 τ 无关。令 cascade z′=a_u z+(1−a_u)y_t′、r=z−y_t，则 y_u−y_t=((u−t)/u)r 是精确有限差恒等式，无需小编辑或 Taylor 余项。t=u 时 r=t∂_t y_t；t≠u 时不能仍称同一 log-τ 梯度，也不是量化程序导数。

独立校验从右到左用完整输入乘积权重求 y_t、y_u；不同 τ 时由两条闭式轨迹反算参考 r，同 τ 时使用权重的 log-τ 导数。共 3,712 个完整前缀通过：112 条冻结 τ-pair 回放、32 条新合成 τ-pair 回放；672 个冻结同 τ 回复的全部数值字节等于旧 v4。

误差递推 B_t′=a_tB_t+1/F、C′=a_uC+a_u(1−a_t)B_t+(a_u+1)/F 与整值舍入展开一致。全域 B_t≤(t+1)/F、B_u≤(u+1)/F、C≤(3u+1)/F 成立。不能把 v4 的 C≤2m/F 移植到不同 τ 的 v5；原证明保留了反例。

精确有理估计 E=N/D 的 Q24 差半径为 B_t+B_u+2+|u−t|C/u；全域上界 706877906943/137438953472≈5.143213689319964 个 Q24 字。E 未再次截断；若再投影到整数必须增加对应误差。

## 同一保存面板的比较

| 口径 | 旧 v4 Taylor | 新 v5 有限响应 |
|---|---:|---:|
| 前缀比较 | 2,016 | 2,016 |
| 实际非零变化 | 950 | 950 |
| 实际零变化 | 1,066 | 1,066 |
| 确定正 / 负方向 | 1 / 3 | 475 / 475 |
| 方向未定 | 2,012 | 1,066 |
| 提示非零但量化不变 | 327 | 327 |

两边 84 条完整摘要均从保存字节和精确有理数独立重算，与原 JSON 全字段相同，所以 4→950 有原结果支撑。950 是输出变化方向确定数，不是目标收益、采用或任务成功数；1,066 个零变化全部保持未定。

16 条新合成历史对应 512 比较：325 非零、187 零；159 正+162 负=321 确定，191 未定中含 4 个非零变化；171 个非零提示的平台保留。全部 16 条摘要、驱动、间隔和最终请求身份重算一致，没有真实 owner 输入。

## 仍保留的边界

主账本未保存 guards 或完整 workspace；这些不变性是原执行 runner 的实际断言计数，本独立读回不声称重新看到那些内存字节。原 observer 的 source_unchanged 与 workspace header 也是原 child receipt 的观测。最大合法正绝对时钟前缀为 1→u64::MAX，dt=u64::MAX−1；raw 边界 dt=u64::MAX 属扩大算术域。

原 Cell cost receipt 和 owner charged NDU 仍为 null，adoptions 和独立任务样本为 0。真实接入仍须 owner 认证前缀、t/u/权重版本、动作反馈因果时刻、联合 checkpoint 和 LocalAttempt 持久 intent/observation，覆盖 decision、commit validation、cold recovery、candidate 全阶段成本。

共同输入假设不覆盖改 τ 后闭环输入随之变化的系统。没有证明比直接候选回放节省计算，也未证明通用学习、真实任务收益或 RSI。数学 R0 原 441 条逐历史结果丢失事实保留；本次未重造它的身份。原完整 archive 不修改，独立报告与校验器作为新证据单列。

