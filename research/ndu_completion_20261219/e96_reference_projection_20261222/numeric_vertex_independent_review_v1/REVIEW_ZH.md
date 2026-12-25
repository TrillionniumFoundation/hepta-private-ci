# 数值 proposal 与原有理独立包含核：限定独审

## 结论与范围

对 numeric_core_review_v1 全 10 件完成全文读取，重点独立推导 numeric_vertex_work.py、numeric_vertex_proposal.py、dyadic_vertex_check.py 与 METHOD 的原问题、包含、对偶、修复和位界。未发现这些固定源码内的确定数学阻断。该结论不是实际运行通过，也不覆盖尚未交付的薄 I/O、资格入口、真实 runtime、候选字值形成或端点评价。

另读取并核对原 vertex_lp_work.py、vertex_lp_fields.py、vertex_lp_check.py 与 margin_simplex.py 的实际调用定义；总 14 件、68,379 B 首末全文、字节数与 SHA 相同。margin_simplex 本轮语义核对限 Arithmetic；旧 margin_certificate 作为既有固定依赖列在来源合同中，不声称本轮重新完整审阅。

没有 import、AST、NumPy 调用、LP、模型、原矩阵解码、资格、H 进程或 Git 操作。本报告写入仅保存静态审阅结果。具体全文读取身份见 READ_IDENTITIES.json。

| 关键原件 | 字节 | SHA256 |
|---|---:|---|
| SOURCE_MANIFEST.json | 1559 | fa261aea38b666e023ff77d077b45459abefeb0a9b1bb491b7c1d393f5bfb273 |
| numeric_vertex_work.py | 5948 | 71e40c20415160e73209a6ec4556cb97cd6296ae5cbb0e708932f219137e2829 |
| numeric_vertex_proposal.py | 7668 | d730aace9703c23d3bb3baf7430c837c8aee08866c463b8ffb3091e809489970 |
| dyadic_vertex_check.py | 11415 | 3f1945f93042621073fe608535f5bc5392cbf7431f0c05583a9767d098dbe377 |
| METHOD_ZH.md | 8233 | 28ce822e25440122cbf1c4deb648d5b38e9303529a0f8a638158165aaea4eeb6 |

## 1. 原始问题与浮点提议

旧 admit 逐个消费 2049 条记录：均匀根目标 g、三个各 512 行的 hard 组 H、512 个严格根行 R；96 列、完整 ID 顺序、seed、epsilon=1/512、eta=5、符号与 canonical Fraction 均保留。终止后还核无多余记录。bool 不可替代 seed/eta/epsilon 的整数类型。

闭问题是 max g·z，Hz<=0、Rz>=0、||z||inf<=1。z=y-w、0<=y,w<=1 完全覆盖该 infinity box：对任何盒内 z，可取 y=max(z,0)、w=max(-z,0)。没有引入 L1 盒或均值为零等式。

uniform_root 使用原目标；各行及 g 的正 2 幂归一仅供浮点 proposal。实际选择是最大正 reduced cost/有界比值启发式，不是精确 Bland 最优证明。RHS 小负剪裁、z 剪裁、系数 underflow、原单位 dual 转换均不能代替独立原行核验。全部数值行扫描、固定分组增行、256 活跃行/32 轮/4096 pivots/2e9 已预约元素工作上界只是有限工作门；耗尽为 unresolved。

strict_interior 另含 g 的正 margin，对非零 H 强制较强负 margin，对全部 R 强制正 margin。原零 H 可在数值辅助中省略，但独立核仍遍历该原行。辅助为零/失败不等于原弱 hard 问题不可行。全零 g 或零 R 也没有被辅助偷偷删除。

## 2. 160-bit 向外包含及全部原行门

对精确原系数 a 和精确 dyadic 点字 z，product 先经 Work.mul 检查返回值，再算 n<<160 与正分母的整数 divmod。Python 对负数的商是 floor，因此 lo=floor(2^160 az)/2^160，hi=(lo 的整数分子+非零余数标志)/2^160，确实包含原 az；负号没有反转 ceil 的含义。

每个坐标区间在同一 2^160 网格精确相加，所以 interval_dot 包含原有理点积。scan 对全部 1536 hard 行用 upper<=0，对全部 512 root 行用 lower>0，并对原 g 用 lower>0。跨零、恰好不分离的边界均不通过；不会用 32*TOL 接受。保存点的 canonical finite binary64 字被转成精确 Fraction，盒门也以原有理数核。

primary 与 interior 各自完整扫描；最多增加一个精确混合点的完整扫描。没有因某个 group 已失败而省略后面的原行。失败提议保留全部不满足的索引/极值和目标区间；选中见证保留所有 hard/root 区间。这里不把负提议的摘要冒充已保存每个精确点积。

## 3. 原单位非负 dual 的有效上界

任意 lambda,nu>=0，令 v=g-H^T lambda+R^T nu。闭可行 z 满足 g·z<=v·z<=||v||1。因此无须相信数值 dual 最优或精确满足 stationarity。

原单位缩放 lambda_original=lambda_scaled*2^(eg-ei) 的指数方向正确。数值裁去负 multiplier 或转换溢出后使用显式零 multiplier 仍可给有效上界，但可能很松。独立核只消费保存的非负有限字、唯一升序原行索引；最多 256 项，其余为零。

upper_bound 的 H 项使用 old_interval-product_interval，R 项使用 interval 相加，符号与 v 一致。每坐标取 max(|lo|,|hi|) 再相加给 U>=||v||1>=P。若选中见证的 L=g 点积下界>0，则 L<=g·z<=P<=U；U-L 是保守 gap 上界。只有 L=U 才能称闭问题精确最优。U=0 加零方向可行给 P=0；零 root 行单独排除全部 root 严格的一阶方向。数值容差停止、未证实与不可行证明没有混并。

## 4. 固定 dyadic 修复

只有 interior 已被完整严格核验，才可沿它与未过 primary 的线段尝试一次修复。只有 primary 的 g 下界大于 interior 的 g 上界，才请求正 alpha；否则保持已核 interior。

对 hard 取 -upper、对 root/g 取 lower，所得 a 为 interior 的非负/正单侧界。若 primary 单侧界 b<0，alpha<=a/(a-b) 是有效的线性充分限制；若 a=0 则限制可为零，不暗中放松 hard。所有限制与 1 取最小后，ceil(limit*2^20)-1 正是严格低于 limit 的最大固定网格分子。

混合用精确 Fraction，仍在原 infinity box。再次完整包含扫描才采用；若外包不能分离，按冻结规则回到原已核 interior。没有把正一阶见证说成 RN-even 后 8 个有限字值槽必过，也没有改变实际五门。

## 5. 位数与工作上界

输入分子/分母各<=16384 bits。有限 binary64 multiplier 分子<=1024、分母<=1075 bits；盒内字值的分母<=1075。固定 2^-20 混合给坐标分子/分母<=1095。单系数乘积返回 Fraction 最坏<=17479 bits；分子左移160最坏<=17639 bits。

96项同网格行和、256项 dual 坐标和及96个绝对坐标和只增加有限 7/8/7 位。修复的 a、a-b 在同网格；其比值可在整数分子/分母中取消共同2^160，仍小于18000位，乘2^20亦然。所有已登记返回 Fraction 和直接检查的整数小于18000的保守界成立。正2幂 source scaling 是另一个作用域，分子/分母可能达到32768位，源码仍调用 Work.checked，不能纳入 checker 的18000界。

该界不包含 Fraction 内部 GCD/比较/临时交叉乘积、全部 Python 分配或硬件指令。原32768返回帽、700m原登记标量帽、500k原解析帽未提升。完整 admit 使用196704条 Fraction 记录；finite word 的 checked 构造另外登记，未冒充 parsed_records。

| 独立核最坏注册标量项 | 保守次数 |
|---|---:|
| 三次2049×96点积，每项1 mul+两个add（各2 sub） | 2950560 |
| dual 起始96个 g 包含乘积 | 96 |
| 256×96 dual 项，每项最多5个注册操作 | 122880 |
| 96个绝对上界的求和 | 192 |
| 2049个最坏修复限制，每个sub+div | 4098 |
| 网格缩放、complement、96坐标混合、最终gap | 387 |
| 合计 | 3078213 |

这覆盖声明的 checker_registered_scalar_upper=4000000。包含乘积总数<=3×2049×96+96+256×96=614784；修复的另一次整数 floor/ceil 另记，不混入该乘积数。数字是静态全分支上界，不是实际账单或已经执行的计数。

浮点部分的 reserved_element_upper 是声明的稠密元素工作预约，并另列 coefficient/dual conversions、clipping 与阶段事件；不能称全CPU或实测FLOPs。薄入口仍须记录实际 wall/RAM/完整失败，不保证在拟定900秒内完成。

## 6. 未扩大的证据

本轮没有实际解原三 seed；没有新 witness、qualified slot 或端点收益。后继 source/数据/runtime 首末门、保存提案再读后的独立核调用、有限资格、原件完整保存和资源终态需由薄入口/Root 实际完成。

原 exact LP 的33504位失败保持 incomplete；本核使用新方法不回写它。若得到新 reference 见证，实际96 bias字值、q+律、root CE/quality/pixel/Armijo/MAC及固定epsilon鲁棒诊断仍是各自独立的原门。此次未提出必须修改这三个冻结核心的代码项。
