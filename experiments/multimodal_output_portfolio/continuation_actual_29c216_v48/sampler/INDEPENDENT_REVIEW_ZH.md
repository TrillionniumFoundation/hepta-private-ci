# Input-only categorical sampler：独立完整源码审阅

## 结论与精确范围

**结论：ADMIT_SOURCE_ONLY_FIXED_EIGHT_WITH_SCOPED_GC_INTERFACE。** 对冻结 MF `2b7a2ca5079639d29be7957a6ba31e6e997449a9982332f612e7bef98c01f2ed`，本次完整读完八个新 Python 模块、六个继承算术模块、九个 GC/Full94 源码副本和相关证明/协议，未发现必须修改冻结源的确定执行阻断或所述条件下的数学错误。可以由 root 按冻结模板办理一次八组纯算术资格；本报告没有运行该资格。

GC 接口的意见是源码接线范围的接受：它从已经真实生成的完整九节点 row 选择一条已有分支，并调用一次真实 compose；不等于该接口已经实际执行，不等于已实现只生成选中 child 的在线算法。固定八组资格不调用这个接口，也不运行模型、codec、native、target 或系统随机源。本报告不把 AST、文件数或证明篇数当作性能、容量、自然质量或全局最优证据。

作者包保留原字。本次仅运行本目录 `audit_metadata.py` 做文件、ZIP、base64、AST/compile 元数据检查；没有导入任何被审模块，没有调用 sampler、Q192、资格函数、模型、codec、native 或 H。

## 一、身份、继承与全文范围

被审主包完整源 ZIP 为 91,572 B，SHA256 `6c0f9e4147efd5d6a62fcccf1da6f0a87ec6d89ae1e0c61e5a0b3be09808fdab`；MF 为 5,996 B。独立检查了 38 payload 加 MF 的全部 39 件：本地源前后原字、完整 ZIP 成员唯一性/CRC/EOF、packet 逐项 base64 解码及其 SHA/长度都一致，未发现额外源或符号链接。

23 个 Python 文件全部 AST/compile-only，零警告；其中八个新文件包括空 `sampler/__init__.py`，六个 `vendor_q192` 文件与已冻结 f3148b9c 父源逐字相同，九个 provenance Python 是手工语义参考而非本新入口的执行依赖。另核 13 份 provenance/reference 与它们声明的实际来源逐字相同，并把 six-kernel 条目回接父 manifest。886 项记录是身份/EOF/AST 等元数据关系数，不是 886 个数学测试。

完整全文范围及 SHA 见 `READ_SCOPE.json`、`SOURCE_READ_PINS.json` 和 `METADATA_AUDIT.json`。额外全文读了实际 `natural400_media.py`，用于确认 compose 的输入、四个完整 head、序列化/解码顺序和目标隔离；该文件的独立身份列在 READ_SCOPE，不冒充新包内文件。

## 二、整数 CDF：支持、原字、随机条件与 TV

### 2.1 给定词之后的参照律

`sampler/prepare.py` 从完整有限 little-endian F64 词取精确有理数，检查 log 盒 `[-256,256]`，用精确最大值平移。它调用的 Q192 exp/log 核来自六份未改源；没有用 libm 点值替代区间，也没有把新计算冒充旧 native 返回。

终端输入是 94 个保存 logits，不再乘温度；action 输入是旧 `log_policy`，不再次乘 inverse temperature。event 的原 q/p 词与 H 的保存 event-log 参照被明确分列。源码保留 exact-word-real 参照与有限机器计数之别，未外包上游神经计算或 IEEE 舍入的误差。

继承核按有向整数区间进行：Taylor 正项/几何尾界、六次平方、负指数倒数，以及 atanh 级数的正尾界。宽负指数再用固定缩放和有向平方，与数学上已知 `[0,1]` 相交。最大项对应精确 1，故总下界正；极小尾部允许下界为零，上界必须正。新 FixedMath 缩紧了操作数和 exp/log 调用上限，未放宽原端点/整数界。

### 2.2 全支持分配与采样

设 `M=2^128`，正整数权重为 `b_i`，`B=Σb_i`，固定原顺序的累计量为 `B_i`。源码实现

\[
C_i=i+\lfloor(M-n)B_i/B\rfloor,\qquad N_i=C_i-C_{i-1}.
\]

`C_0=0`、`C_n=M`，且相邻 floor 之差非负，因此每项 `N_i≥1`。全部合法类均保留，没有因小指数或整数尾部删除类别。`draw` 只接受恰好 16 bytes，按 big-endian 取 `[0,M)` 内整数，以半开区间定位唯一类别。没有 modulo 偏置、拒绝重抽或按目标改选。

严格服从 `N_i/M` 的概率结论以前提“该次随机字条件均匀”为基础；源码和文稿没有把 `os.urandom` API 名称、固定测试字或哈希承诺当作熵/独立性证明。资格只使用固定字和边界，不调用系统随机源。

`law.validate` 重建分配并核完整 law 内容、原身份、类别次序、整数/十六进制表示与分区端点；非法修改不能靠保留旧 identity 通过。记录前先保留请求，完整返回再 ACK；错误不制造合法抽样返回。

### 2.3 两层 TV 上界

令指数区间为 `[L_i/S,U_i/S]`，`S=2^192`，取中点比例 `r_i=(L_i+U_i)/Σ(L+U)`。由归一化的 L1 三角不等式，源码使用的

\[
TV(r,p)\le \frac{\sum_i(U_i-L_i)}{2\sum_iL_i}
\]

成立；最大项保证分母至少 `2S`。整数分配误差另外精确计算

\[
TV(\widehat p,r)=\frac{\sum_i|N_iB-Mb_i|}{2MB}.
\]

文稿的统一上界 `(3n−2)/(2M)` 也安全：mandatory-one 项的 TV 不超过 `(n−1)/M`；累计 floor 残差的相邻差各小于 1，给出不超过 `n/(2M)` 的第二项。这是安全上界而非紧界。两层误差相加并截到 1 符合 TV 的范围。

event 的 q/p 精确归一采用整数共同分母，指数近似项为零；它检查 p 的原 `[1/16,15/16]` 域及 q 等于整数 RN64(1−p) 的原字。机器计数没有被塞回旧 Rust wire，也没有删掉两个 ambient raw-weight 分量。

## 三、递归误差与训练语义

### 3.1 CE 界

同一 payoff 盒宽 R、温度 4、两个 law 的 TV≤ε 时，平移到 `[0,R]` 后指数位于 `[exp(-4R),1]`。有界函数期望的 TV 不等式、正分母与 log 单调性给出

\[
|CE_p-CE_q|\le \tfrac14\log(1+(e^{4R}-1)\varepsilon)
\le\min(R,(e^{4R}-1)\varepsilon/4).
\]

`error_bounds.py` 用 `k=ceil(4R)` 和 `e<3` 作全有理安全上包；R=1 的 `20ε` 是安全松界。源码要求真实相同 payoff 盒及归一参照，不把旧 F64 CE 差直接当严格区间结果。

### 3.2 固定两原子 C0 界

本式只在固定 a>0、κ≥0、A≥0、正 span d、固定费用与共同 child 盒内适用。两个正质量归一后的两点回归斜率为 `(u_+−u_-)/d`，与质量无关。因此固定 child 时换 law 的值误差至多 `Rε/a`。

child 敏感度分子为 `w_-+r/d` 和 `w_+−r/d`，其中 `r=2A tanh(z) sech²(z)`。绝对值和由

\[
q_{safe}=\min(2AR/d^2,4A/(5d)),\quad
L_C=(1+2\max(0,q_{safe}-w_{min}))/a
\]

控制：第一项来自 `|tanh z|≤|z|`，第二项安全覆盖精确全局界 `4A/(3√3d)`。w_min 必须同时下界两种 law 的所有正质量，连接两个 child 的线段必须留在同一盒。源码/文稿没有仅由概率正推断 C0 单调；严格共同条件未建立时，不准把当前一般公式升格为已执行 whole-box 证明。

CE 对 child 的 sup 误差为 1-Lipschitz，故按有限 N2 图逆序加上 law 误差、取 child 最大误差是正确组合；固定费用只扣原位置，不重复加一遍。当前实际 native 的正性/残差门及 psi state 链仍保留，sampler 没有替换该 worker。

### 3.3 理想梯度与机器 law

Full94 的结构证明只针对固定 `T_bias[0,:]` 族：指定字符的完整 payload/payoff、physical state、其它 logits/numeric 输出、policy/event/psi 与费用均保持该族的独立性。在这个限定实表达式中，终端概率梯度和风险倾斜链式法则成立；它不是任意 encoder、共享 W、动态支持或输出反馈系统的证明。

有限 CDF 计数是离散的分段常量映射；本包明确没有把 softmax 梯度当作该机器映射导数，也没有 STE。理想梯度只能提出候选。只有同一 exact-word-real 定义的完整 root 区间满足 `trial_lo−base_hi > E_trial+E_base`，才证明两个有限 law 的对应递归参照值改善。现有 F64 端点上升、局部正方向或本次八组合成资格不能自动代替该不等式。

raw J 的 `−log(Σexp ell)/4` 被保存为值定义中的总质量偏移，未删掉也未作为硬件现金费；H event-log 与 C0 q/p 两种参照没有偷换。单条 prior 样本的 reward 不是这里非线性递归 NDU 的无偏估计，本报告不补造此结论。

## 四、94 输入端点与 GC adapter 实际边界

`gc_retained_route.sample_and_emit` 的真实前置对象是已经全部生成并经旧 `gc_forward.validate_row` 校验的 row。原 source/owner、root input、policy identity、全部九节点、原资源及费用通过原接口关联；新的 source manifest 字段仍是调用方实际环境准入的输入，不能仅凭 64 字符字符串自证环境。

抽样前先计算所有合法行动的原 path 预算。Stop 的现金为 `static_total[15]+critic`；paid 为 `dynamic_root+current[m]+terminal[m]+critic`，原 terminal 已含 P。选中事件沿原 minus/plus 的同一实际 signal 和 parent-visible actor feature；q 是明确记录的新 RN64 `1−p` 表达式，不伪装成未取得的旧 native 返回。

`ascii94_media.freeze_support` 从输入 packet 的固定第一个 missing text slot 冻结 ASCII33..126 全支持，不用 target、质量、目标长度或 posterior 筛选字符。选中节点原 94 logits 逐字交 sampler；只覆盖该窗口为一个唯一最大字符，其它文本窗与三份 numeric 输出保留。

已逐行对照实际 `natural400_media.compose`：其读取 packet 的可见值/缺失位置，检查全部四个完整 head，按输入已有长度逐模态序列化、解码、检查 visible；不调用 exact_reward 或 target。sampler 只调用一次 compose，实际 Recorder 应有 13 项：1 compose +4 serialize +4 decode +4 visible。完整 emitted 返回与账本先保存，再核选中字符、原 packet identity、4 heads/4 payloads 和 `target_accesses=0`。

Stop 消费 32 随机 bytes，paid 消费 48 bytes；这是两/三次 16-byte draw 的记录，不代表随机独立性实测。sampler 的整数/区间算术及随机源工作明确属于新增实际工作；原已经完成的八分支枚举不退款，原 path tariff 不被按采样概率缩小，也没有声称已测新硬件价格。

该 adapter 不调用 C0，不读目标，不生成新 observation，不执行 Bayesian 更新或第二次 continuation，不拥有或释放调用方 live row。调用方仍须负责已取得资源的正常和异常清理。本包包含的是接口源码；完整 GC 环境/typed sink/entropy/生命周期的首次实际联合执行没有发生，不纳入八组合成资格的通过范围。

## 五、固定八组账与资源终态

纯源码逐项核对 Q01–Q08：94 等词、94 交替极值、五行动、二行动 mask、精确 q/p、所有分区边、六拒绝、CE/C0/N2/接受条件的有理例。手工检查其中 3/4–1/4 event 的整数 mandatory-one 偏移、C0 的 `23/224` 和严格间隔 `19/300`；未调用这些函数求值。

成功路径的计数闭合如下：

| 项 | 源码固定数 | 范围 |
|---|---:|---|
| log law / exact event law | 4 / 1 | 94+94+5+2 个指数权重；event 无 exp |
| exp interval / exp point | 195 / 390 | 每权重两端点 |
| log interval / log point / ln2 | 4 / 8 / 4 | 每 log law 一次 normalizer |
| 分区端点 | 394 | 5 个 law、197 类，每类首末两个整数 |
| 完整 draw | 10 | 每个 law 的全域首末字 |
| 预期拒绝 | 6 | 非有限词、q/p 不符、字长、law 篡改、Stop 禁用、零权重 |
| 完整 JSON 记录 | 448 | 390 权重 +8 normalizer +9 log-prepare +3 event +22 draw +16 group |

最后一行包括失败请求已保存的四条前缀，没有把拒绝路径当作完整成功 draw。资格结束再次检查 448，Math 累计操作≤400,000，每 law≤100,000。所有这些是固定源码合同，实际返回仍待 root；未用本次审阅补填 passed。

runner 的 work=120s、close=30s、总上限150s、CPU100/120、AS256MiB 保持冻结值。第一次工作截止先进入不可逆 closing，设置绝对 `min(entry+150,close_start+30)` 硬 timer 再抛异常。后续任何阶段不重给 30s；终态保留 timer 并直接 `os._exit(0/1)`，到期硬退出124，不留下解释器 finalizer 宽限。

每记录 create-only、file fsync、父目录 fsync 后返回 durable ACK；原完整记录前缀可保留。源码对 Journal 总16MiB/600项/单项512KiB、结果3MiB、metadata256KiB、STORED ZIP32MiB 等分别拒绝超额。SIGXCPU 默认终止明确只保证此前已耐久前缀，不承诺完整 receipt。

异常会记录 primary 并清 passed；source-after、index、process 或 archive 保全失败都阻止最终成功。receipt 成功必须合取 primary 无、保全错误无、完整 archive pin 有。实际完整 ZIP/normal/source/记录的最终读回仍是 root 的下一步；本 source peer 不把写入端 SHA 自动当作未来传输完整性验收。

## 六、需要保持的实际声明边界

没有要求新增数学、环境或访问门，也没有要求修改冻结源。后续报告应保持现有三层分别陈述：

1. 本次是完整源审和原字身份/AST检查，零科学执行。
2. root 将执行的八组只是固定 synthetic arithmetic qualification，不是自然媒体或 GC sampler actual。
3. GC route 真实 joint 运行、随机条件、严格 law 误差到某个实际 root 的输入来源、共同盒及完整值区间，需要该次实际调用方证据；不能由此次条件公式或过去别的 profile 的 PASS 代填。

当前没有需要作者先修复的确定阻断。原参数族、有限图、费用、随机条件、IEEE 与理想梯度分界必须在实际结论中原样保留。
