# 固定外部 μ 联合训练完整 profile：独立源码同行审阅

## 1. 结论与冻结对象

**结论：ADMIT_CONDITIONAL_SOURCE_ONLY。** 在本报告列明的完整活跃源码、父版差分、数学假设、保存关系和请求合同范围内，未发现需要修改冻结 `473a9052…` 源的确定必修阻断。该结论允许根继续进行本次实际来源、资源与执行准入，不是 producer、独立 reader 或模型质量已经通过。

审阅对象是 `/workspace/library-files/hepta_private_ci_29c21622_work/ndu_theory/fixed_task_joint_initial_profile_v1r1/source_package`；并列交付目录为 `fixed_task_joint_initial_profile_v1r1_delivery`。作者源未改动。

| 固定对象 | 完整身份 |
|---|---|
| SOURCE_MANIFEST.json | 196,649 B；`473a905213f93e0a7ba8ba12ca5b03360eda74fab61cf4e6169e030954e16904` |
| SOURCE_ORIGINALS.zip | 11,521,045 B；`b9ca58c1af1922e12010ecb84429a1c452b6973f36406514f6baf2829ba64800` |
| HANDOFF.json | 11,919 B；`251335ccd458415b7df38e10a6653b24a104daf527984dd4826ddfc6c24485eb` |
| ACTIVE_SOURCE_VIEW.txt | 496,269 B；`cf6006b70d26337b74cf27f0bfc7f26125a51dce36701932e6d628883b44fe3a` |
| SOURCE_TRANSPORT.gz | 3,136,899 B；`fac2ce88d9965548ea2f04cc2acb036427a36a75467f1c2e0d02a559c8103902` |
| profile | `ndu.encoder-shared-W.joint-TA.fixed-task-mu.initial-Gplus.max2.v1` |
| key / namespace basename | `ndu-encoder-joint-initial-fixed-mu-shared-W-29c21622-v1r1` |

没有调用项目函数、导入候选、执行模型/native/科学、查询 H 或云、写 Git refs。运行的独立脚本仅做本地原字读取、JSON/ZIP/gzip/base64 检查、AST 解析、差分重建和同行证据文件写入。原件 SHA、CRC、EOF、路径闭包及请求关系的详细结果见 `STATIC_METADATA_RESULT.json`；全文实际读过的 47 个活跃文件及其函数定位见 `READSET.json`。检查数量仅说明机械核对覆盖，不代替以下语义论证。

## 2. 实际审阅范围与父版关系

已逐文件全文审阅全部 **47 个 own active Python**：`source/` 23 个、`saved/` 20 个、`controls/` 4 个。完整读了 30 个已有路径的旧/新差分及两个新增 helper，读了理论、资源证明、接口映射、执行顺序、接受合同、self-review、18 项未执行的拒绝计划和相关 binding/review/normal 模板。保存了全文 readset 和每个变更路径的 before/after 原字。

完整源码档有 1,001 payload 加本版 manifest，共 1,002 成员、417 个 Python。所有成员与本地文件和 manifest 逐字核对，全部 ZIP 成员读至 EOF 并核 CRC。五个父树各自核其独立完整 manifest 和全体 payload，不能用新 manifest 替换旧身份：

| 父树 | 固定 manifest SHA256 | 在本版中的作用 |
|---|---|---|
| W | `b40d5d93e3138d610e4d5f268eb343ee888605ef69b2f309a8c79d22059eaf0e` | 普通 hard-codec paid-J、真实 shared-W 路径及纯保存辅助 |
| integration | `5cc537e372fb787190004780a2d638d00fd6de7fe2cea30f87deb8cf06bf2352` | 有限 joint/current-parent/reset 接口合同 |
| derivation | `7eb2ebd5e700d79544b39249e19d170d921811d381c9ada889ec9e55eafeb7e0` | 原四原子/初始层导数与误差传播来源 |
| joint_original | `f4cb89f7522f49060332c1ef4b922f842409444d7af86f7917549a2a9476a3ca` | 完整原联合 profile，原字保留 |
| fixed_mu_layer | `c09a964c324483256712ca1d34b37796d840b406a9732c80c318897247527e1b` | 固定 μ 理论及八模块 patch kit，原字保留 |

对 f4 原 466 payload 的完整集合比较为 **436 路径逐字不变、30 路径有差分**。本版另加 `source/fm_initial.py` 与 `saved/fmr_initial.py`。这不是“只有 30 个总成员”；新增完整父树、理论和 provenance 也属于新 manifest。完整 unified patch 从固定旧/新 bytes 独立重建后与交付 patch 全字比较。

八个数值/消费模块均与 c09a 的 `source_next/` 或 `saved_next/` 原字全等：`fm_initial`、`jw_adjoint`、`jw_projection_bridge`、`jw_value`、`fmr_initial`、`jwr_adjoint`、`jwr_mixed`、`jwr_value`。本版对它们没有偷偷插入新的数学实现。其他活跃变化包括身份、五父树完整验证、fixed-task evidence 和消费关系，不等于额外模型算子。

本轮没有重新全文证明五父树里所有原始数值算子。对其完整原字身份的核对与对新接线的全文审查是两种不同证据；原 primitive 正确性、误差资格和旧 actual 仍保留各自来源，不能扩大为本轮新证明。

## 3. 固定 μ 数学：证明与实现对应

### 3.1 固定的是两个外部请求的权重

外部请求顺序固定为 `d5b3e58e…`、`3236ca17…` 两个原 packet，μ=(1/2,1/2)。它不是同一个请求内部的可训练 latent 律，不是总体任务分布的估计，也不是由本轮 encoder 输出重新选择的权重。

`fm_initial.fixed_law`/相应验证按完整 profile、两 packet 顺序、参考时钟、μ、h₀=1/2、β₀=1/4、Φ=id、c₀=0 形成固定身份。旧 ν(W) 从实际 embedding 的既定词计算，继续作为归因诊断；它不再决定新的正式初始目标或初始直接梯度。起点仍为原 B 的 W `3b564a94…` 和固定 head `5eeea514…`，不 adopt 后来普通 W 运行选择出的权重。

### 3.2 固定 μ 的闭式及 q 必须重算

令两行值为 V₀,V₁∈K=[−1/16,1]，d=V₀−V₁，m=(V₀+V₁)/2，A=√(1+d²/2)。本层代入原风险算子得到

\[
U_\mu=m-\frac{A-1}{8},\qquad
q_0=\frac12-\frac{d}{16A},\qquad q_1=1-q_0.
\]

证明：μ 下方差是 d²/4；h₀=1/2 给 σ=A，h₀β₀=1/8。对两坐标求导即上述 q。由于 |d|≤17/16 且 A≥1，

\[
111/256\le q_i\le145/256,\quad q_0+q_1=1.
\]

两 q 严格为正，所以声明盒内原风险算子已坐标单调，其单调化 G⁺ 与 G₀ 相等。不能将这个结论外推到任意 h、β、值域或负质量。

进一步，

\[
\nabla^2U_\mu=-\frac{1}{16A^3}
\begin{pmatrix}1&-1\\-1&1\end{pmatrix}.
\]

因此在该盒中 Uμ 凹、平移现金相容、对值的 ∞ 范数为 1-Lipschitz；沿线段积分 Hessian 得 \(\|\Delta q\|_1\le\tfrac14\|\Delta V\|_\infty\)。固定 μ 下总微分为

\[
dU_\mu=q_0\,dV_0+q_1\,dV_1.
\]

**不是保留旧 qν 后删除一个标签。** 新 `jw_value` 用 μ 全量风险区间重新求值；`jw_adjoint` 经 `fm_initial` 用 μ 重新求初始 q。`saved/fmr_initial.py` 与 `jwr_value/jwr_adjoint` 独立从保存的 μ、两行区间及原字重建对应关系，不消费 producer 的“已经重算”布尔值作为证明。

### 3.3 删除直接 dν，同时保留 signed-zero

旧可训练初始律有 \((g_0-g_1)d\nu\) 直接项。本版没有仅将其系数改成 +0 后继续做浮点加法；`jw_projection_bridge.py` 对 through-origin embedding 直接复制，原 `embedding[0,0,0] += direct` 操作被移除。相应 `jwr_mixed.py` 核完整 embedding bytes，包含 −0/+0 的原字区别；两直接种子只是固定正零的诊断字段。

这使“删除 dν”具有实际词级含义，避免对 −0 加 +0 而造成不必要的字节变化。它没有删除每行值经 encoder/W 的路径，也没有删除内层事件律的 dp/dW。

### 3.4 初始归因不再偷换成生成质量

`fm_initial.comparison` 与独立 reader 保留每行 V、正式 fixed-μ 总差区间、旧 ν 的诊断包络。正式参考权重两端相同，初态重加权贡献恰为 [0,0]；fixed-old-μ 下游贡献与总变化使用同一有向区间。这是固定有限外部任务的指标，不能从两行总 U 上升推出每一模态、每一行或总体语义质量均上升。

## 4. 内层联合律、真正 current-parent 与 reset 路径

### 4.1 四原子律没有被 fixed μ 改掉

`jw_law_risk.py` 的四原子顺序仍为 (--,−+,+−,++)。两原 kernel 实返概率 u,v∈[1/16,15/16]，D=u(1−u)v(1−v)，c=−D/2，

\[
p=((1-u)(1-v)+c,\ (1-u)v-c,\ u(1-v)-c,\ uv+c).
\]

求和为 1，两边际分别为 u、v。两个对角项可写为 uv[1−(1−u)(1−v)/2] 及 (1−u)(1−v)[1−uv/2]，均至少 1/512；非对角项不小于相应独立项。相关性来自明确的联合概率，不能把“同一个 seed”当成该 law 的实现。

内部风险层仍 h=1/4、β=1/2、折扣/转换系数 α=5/4。值域直径17/16、σ≥1 给 qᵢ/pᵢ≥15/32>0，因此该声明盒内单调角点包络有依据。p 对 u,v 的解析导数保留，列和为零。reader 核四原子概率/权重、边际及内部 q/g；fixed μ 只改初始二原子参考层。

### 4.2 每一步从实际当前父状态继续

`jw_transition.py` 使用当前 physical/cache，actor 返回完整 15 词；actor/kernel 的参考 clock 词为 depth/2 与 (52−7−18·depth)/52。现金/资源路径余额另有自己的账，不把参考 clock 替换成实际余额。

每个父节点只取得一对 T/A kernel 信号；四原子各按固定两个符号调用原 `_drive`，用同一已保存 actuator 的 `drive_raw`，把两个 drive 乘固定 a=1/2 后相加。每个分支从同一实际父 physical 和本行 initial-tape body 连续执行 16 次 q.step；再以 mask=5、原固定 gains、duration=1 调用原 ActiveStep。I/V raw/output 仍按对象别名 carry，不凭文本标签重造。

`jwr_joint.py` 全文核到以下不可替代 operand joins：atom 与固定 ATOMS[atom] 的精确 tuple/signs；两 drive 请求与固定共同 actuator.drive_raw；q.step 参数与该 row initial_tape.body；完整 actor 输入与返回，以及两个参考 clock 词。它不只检验 trace 内部自洽。

### 4.3 reset 不重新初始化整个任务

reset 取当前端点同一个 W 的 root400 origin，恢复 physical 并重新组成 cache；raw/output 从 reset 前当前节点 carry。origin 与 carry 是两条不同来源链。reset 不重新收费 root/common4，不清空 horizon、history、physical ticks、路径预算或已发生费用。

反向时 reset 子节点对 root physical 的 cotangent 进入同一 W-dependent origin 的累计 bar；它不被 detach，也不错误接到 reset 前父 physical。`jw_adjoint` 的 readout/input pullback 在汇总后分别按实际根 tape 走一次。reader 对 reset 两链、当前 row、W、ACK、history 与相应完整输入/输出词进行独立消费。

### 4.4 条件伴随的范围

所选 Stop 没有虚构 hard-codec 导数。所选 flow 的子值 q-seed、内部 law 的 g·dp/du 和 g·dp/dv 都进入真实保存的 kernel/flow pullback；16 个 q.step 与两个 drive 的 a=1/2 权重按原逆序传播。固定 actor clock 的 bar 被记录，但不冒作离散预算/深度的导数。

这里条件于保存的 hard quality、合法动作集合及所选 policy。源码采用区间下界做有限选择，不自动证明该 policy 是数学 Bellman 真最优，也没有把固定 a=1/2 升级为所有连续 portfolio a 的最优。primitive VJP 的统一误差仍未资格；新的精确有理层只能给其自身包络及种子量化界，不能替底层 primitive 补证。

## 5. shared W、两候选和两个严格门

`jw_projection_bridge.py` 将原 paid-J 的五列/两行完整 current embedding cotangent 与新的 fixed-μ U through-origin cotangent，按明确顺序作 6,144 个 RN64 J+U，再各作一次 RN32 落地；没有额外除以 2。八个实际 Torch 输出来自同一 W 与同一 live forward 图；这批种子只消费一次，产生一份 768×512 F32 shared-W bar 和其完整 F64 提升。它训练共享 W，不运行 foundation tower 的反向。

`jwr_mixed.py` 同时连接原五列、原 native/row/owner、完整 current embedding、所有 mixed 词、八份实际 RN32 种子和唯一 W-gradient 返回。没有仅根据“有梯度”字段接受，也没有把 native 二原子局部 VJP 本身当成 W 的全部反向。

两个步长固定 1/512 与 1/8192。两个 proposal 都必须从同一 current W 和这一份新 bar 生成，且发生在任何 trial score 之前。它们依次经过精确代理式、RN64 中间和 RN32 W 落地、完整实际词变化点积、6,144 个输入坐标漂移 ≤1/1024 的门。零变化、非正 slope、输入漂移失败都可以 HOLD，不证明不存在其他改进步。

每个通过输入门的 trial 必须重新生成完整普通 N2 与完整 joint 图；普通 hard codec/target/paid-J 沿原链求值。两个正式接受条件独立：

1. 原普通 paid-J 的保存二进制词对应的精确有理增益严格大于零；
2. fixed-μ 的 trial 下界严格大于 current 上界。

区间不分离保留未知/HOLD，不能说下降。最终只在实际通过双门的有限候选中选 paid-J 较大者；真平局按既定先后，current 在零增益时保留。四模态 H 不另设全升门，允许的下降需完整保存。没有外部 adoption，comparison、selected local owner 与部署是不同事件。

## 6. target、hard codec、全保存与独立 consumer

### 6.1 原硬目标没有被 A 的随机 law 替换

`jw_codec.py` 在每个实际 current W 节点使用固定 head 的普通硬输出组合；四模态完整 payload 都保存，包括 Stop。目标 cache 的三个原 export 正文每 run 只按原流程读取一次。每个端点要求 joint 全图 pre-target seal 及普通 N2 全图 seal 都先完成，才发生该端点原 release；至多三个端点、三次原 release。

这与在线无目标推理不同：当前实验仍使用既有 hard-oracle 表/目标来源，源码与报告没有把 target release 记成新的盲测。

### 6.2 不用摘要取代完整 retained 图

`jw_retention` 保留完整 MM4 typed 结构、对象别名、dense bytes/stencil 与完整 CAS。原结构上限保持；大的完整 readback 以独立 sidecar 保存，C.keep 只保存其完整 descriptor/cutoff/returned-before-validation 关系，reader 再检查整份 sidecar。不是删掉图或把 partial 标成 full。

`jwr_retained.py` 按整个 ZIP 所有成员 SHA/CRC/EOF、完整报告命名空间、compressed CAS pin→解压 raw SHA/EOF、entry graph、alias/order、逐 ACK→原 return→关闭 frontier 连成完整链。每个 pre-target sidecar 都接回实际完整前缀和最终 INDEX。缓存有硬限，缓存不免除每一 pass 的原字审计。

### 6.3 源/normal/环境与物理来源门

`jw_sources` / `jwr_sources` 核本版及五个完整父源，保留实际 B、A 数学源、旧 58b6、F、V6 replay 的各自身份及非 Python 数据依赖。它们不能由逻辑同算法的路径替换实际 provider 身份。producer/saved 的 source-before/source-after 分栏，各自核加载模块路径；reader 自身只准入 own saved 与 W/saved 纯保存模块。

reader 全档入口仍核真实 request/start/status/logs 四份 normal 原件、完整 stdout/receipt、binding/source identity、whole archive/report pin。`full_source` 允许本版原 ZIP 的 16 MiB 帽和 32 MiB 展开帽，不误用旧 B helper 的 8 MiB ZIP 帽。本版 own payload 为 1,001，也实际小于继承 source tree 的 1,024 帽。

消费者不调用 producer、exp/log/cubic/codec/native/model 或 target 评分函数。其风险区间重核使用独立有理/整数实现：中心二阶矩的另一形式、整数平方界、相邻浮点区间与 ties-even；它重核保存关系和新精确层，而不重放 primitive 数值算子。独立性不等于全算法形式证明。

### 6.4 源/producer/reader 成功三者分开

producer/source 安装、metadata 生成、科学工作、reader 完整关闭是不同资格。SOURCE_ONLY、process exit0、局部数值接受不能相互代替。实际 reader 若 source_after、完整输入再读、archive 或 receipt 写入失败，最终 receipt 保持失败；不为 inner semantic pass 追认整体 PASS。

## 7. 完整有限计数、资源与失败边界

计数为三个完整端点的上界；输入门提前 HOLD 时实际值更小，必须按实际返回核对，不能补齐预期记录：

| 项目 | 固定上界 / 来源 |
|---|---|
| joint 节点 | 每端点两行、每行 ≤62，总 ≤372 |
| 普通 N2 节点 | 每端点两行、每行9，总54 |
| 总节点 / 四模态 payload | 426 / 1,704 |
| q.step | joint5,376 + 普通768 =6,144 |
| roots / common4调用 | 12 / 48 |
| ActiveStep | ≤720 |
| 同一个 native worker | HELLO1 + current8 LINEARIZE + current8 VJP + trials16 LINEARIZE + QUIT1 =34命令、24contexts |
| W 反向 | 1 次八输出共同反向；不为两个 trial 各重用旧图 |
| joint 被选条件反向 | 两行累计 ActiveStep≤40、kernel≤20、readout≤10 |

官方路径 tariff、所选路径费，与全量 oracle/保全的实际墙时/CPU/磁盘成本分开。有限图并不提供持续运行时间保证。

| 过程 | 工作 / 关闭 / 绝对 / normal | 主要资源 |
|---|---|---|
| producer | 14,400 / 1,800 / 16,200 /16,500秒 | CPU15,300/16,200，AS6 GiB，normal8 GiB，单 allowed CPU，nice15 |
| saved consumer | 同一14,400+1,800/16,200/16,500 | AS6 GiB/normal8 GiB；完整报告与输出另需7 GiB free |
| source分片及安装 | 180+60/240/300秒 | CPU150/180，AS512 MiB/normal768 MiB |
| metadata | 300+120/420/480秒 | AS3 GiB/normal4 GiB |
| current observer | 60+15/75/120秒 | AS512 MiB/normal768 MiB；只 NumPy 导入，不模型/项目导入 |

producer 声明 72 GiB free；raw≤30 GiB、evidence≤32 GiB、run metadata≤2 GiB、最终 archive≤35 GiB，报告/索引另有128 MiB帽及保留空间；单文件、capture 数和 file 数都有有限上限。32+2+35+0.125=69.125 GiB 的同时保全核算留有余量，但它是磁盘帽，不是 Python RSS 证明。

**仍待实际验证：AS6 GiB 能否容纳整图、对象/CAS引用、完整索引和峰值中间态。** 静态成员数/展开字节或过去普通 W 的资源统计不能证明这一点。达到任一帽应失败并保留已写前缀，不能减图或过滤返回以通过。本报告不建议自动扩大 deadline、内存或改变数学。

入口在参数解析前启动绝对 clock；切入关闭取 min(原绝对截止,当前+关闭窗口)。原异常、保全错误、source/input再读错误各自保存；没有自动科学重试。正常返回须完成原件、目录屏障、回读和最终 receipt。SIGKILL、硬截止或持续 I/O 错误只能保证此前已 fsync 的前缀，不能保证最终完整 ZIP，这个限制在消费者输出中明确。

## 8. 安装、14 normal 与 root-only 入场

安装器不是科学入口。六个连续 gzip part 分别 ≤512 KiB，解出的全部 source ZIP 先整 SHA、namespace、所有成员 CRC/EOF/manifest/AST 通过，才 create-only 写新源码。每文件 fsync、显式 fchmod0444、有限目录自底向上同步一次；stage0 另同步 ROOT.parent，避免只同步新 ROOT 本身而漏掉新目录项。全源写后原字与模式再次核对，部分失败不删除、不覆盖旧 source/parts/result。

14 份正式/模板请求逐一核对：6 stage、1 install、1 observer、4 metadata、1 producer、1 reader。六 stage 的内嵌 `-c` 安装源码与独立安装文件完全同字，stdin 与其完整 packet 同字；最大 normal 710,583 B，最大 stdin 700,502 B，均没有被截断。全部 key 唯一且归属新 namespace。

producer 与 reader 的 source-bound 模板仅填入当前 MF；binding/input 及其 SHA 仍 null。producer review 的10项、reader review 的6项，以及 passed，均保持 false。metadata final 只有根提供完整 review 的真实原字及 SHA 后才能生成正式请求。不能以此同行报告、旧环境快照或旧 producer 成功代填根标记。

科学 normal 依赖原 desktop venv/native/输入与完整源；云迁移需要独立物理/逻辑来源桥和当前资源资格。现有小型 CPU600 profile 不等于云所有档位的全局硬限；本版自身也没有完成跨主机迁移，不能仅改 host 名启动。

## 9. 具体问题、说明与真实未闭合项

### FM-D01：继承理论文稿含 patch-kit 状态语句，非执行阻断

`THEORY_ZH.md` 与 c09a patch kit 原字相同，其中若干处仍说“完整 profile 尚未组装”并使用 `source_next/` 命名。该语句准确描述其父理论交付阶段，不能当成本版 assembled source 的状态。当前 README、HANDOFF、完整 source manifest、执行序列和 provenance 明确本版已组装且 actual 仍空；故本报告不要求原位改冻结源。引用时应标为继承理论原文，并以本版身份/README 判定组装范围。

### 不构成源码阻断、但禁止升级的结论

1. 本版新 producer、reader、当前资源/外部来源门尚须真实执行与根准入；本轮同行没有填 actual。
2. 6 GiB 地址空间、14,400秒工作窗口和72 GiB磁盘在目标运行上的充分性尚无本版实测；有限帽只保证拒绝/前缀设计。
3. 新精确区间/RNE种子重核不构成底层 Torch/native/400-state primitive VJP 的统一误差资格。不能把条件伴随称为原 hard-codec 目标的普通导数。
4. fixed μ 的初始单调/凹性仅对声明值盒与固定参数成立；固定两个外部任务不保证总体质量、语义充分性或全部任务上的改进。
5. 两个固定步长、max-lower policy 与固定 a=1/2 不是全参数/全 policy/连续 portfolio 的全局最优算法；HOLD不证明无改进。
6. 18项 REJECTION_CASES 只是源码计划；本同行没有执行这些控制样例，不记为已通过测试。
7. 完整父源身份核同不是本轮重新证明全部父数值程序。保留旧 primitive、环境、真实原输入与历史失败各自边界。

没有发现需要放宽 shape/bytes/source/target/quality/clock 门的理由，也没有建议删除证据或重用旧 science key。

## 10. 交付与可复核方法

本同行目录保存：独立元数据核验脚本及结果、47个全文 readset、30路径 before/after、原完整 SOURCE_ORIGINALS.zip、原 patch/身份/理论/资源/合同、14份完整请求，以及本报告。全同行包另有逐成员 FILE_MANIFEST、ZIP 整 SHA/CRC/EOF 回读记录与 HANDOFF；immutable 是源级审阅成果，不是新的模型执行结果。

复核者可以仅对这些保存 bytes 重算 manifest/ZIP/AST/diff/normal 关系。禁止把 `VERIFY_STATIC_METADATA.py` 的 metadata passed 用作科学 accepted；数学与接口判断以本报告明确的假设、源码路径和范围为准。根仍独占实际 review flags、调度与 refs。
