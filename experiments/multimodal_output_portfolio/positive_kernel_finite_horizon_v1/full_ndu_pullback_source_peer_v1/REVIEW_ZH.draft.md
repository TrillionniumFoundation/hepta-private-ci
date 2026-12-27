# 完整 NDU pullback 独立源码审阅草稿

本稿绑定已读取草稿，尚待最终冻结清单。候选导入、候选函数、NumPy 数值、模型、目标、native、H、Git、Rust 和 CI 均为 0。它不批准执行，也不把 AST 或旧 B2 成功当作新反传实际通过。

## 两项已修订问题

**LIVE-01：跨帧共同根。** 原 `execution.validate` 保证单个 Frame 自身身份，不能单独证明八个 paid Frame 与 aggregate 所用 root 来自同一输入和初值。新 `_validate_common` 绑定 input/initial tape 身份、encoded 原字、初值状态、共同四步前驱输出链、Stop15、paid action/sign、trace.initial、16 次 held input 和 kernel 特征。该修订针对新 API 前置门，不指称旧实际 B2 生成错误。

**RUN-01：CPU 硬上限继承。** 原监督器先把父 hard 降到 25 秒，再要求子设 110 秒，普通权限不能提高继承硬上限。作者保留原稿和 HOLD。新顺序为 fork 前父 soft20/hard110、子100/110，Popen 返回或失败后仅父降20/25。各进程原预算不变，不依赖提权。最终仍须按冻结清单核字节。

## 标量数学

正原权重总和 S，规范化概率 q、p，d=x+−x->0，m=q v-+p v+，Z=(v+−v-)/d。模型为 `(1+rho)y+kappa*y^3=m-A*tanh(Z)^2`，D=1+rho+3*kappa*y²>0。任意有符号种子 s 下，mean bar=s/D，Z bar=`-2*s*A*tanh(Z)*(1-tanh(Z)^2)/D`。两个 child bar 为 `q*s/D-Zbar/d` 与 `p*s/D+Zbar/d`；increment bar 为 `Zbar*(v+−v-)/d²` 及其相反数；原权重 bar=`s*(vi−m)/(S*D)`；rho/kappa/A bar 为 `-s*y/D`、`-s*y³/D`、`-s*tanh(Z)^2/D`。负风险符号、原质量除 S 与 d 的两端符号均一致。

Z 与权重无关仅用于同法二原子、两质量正且 d 非零，不能推广到一般多原子。没有假定保存 covariance 字等于1。P04 保留 law 与 increment 两条参数链，显式 affine Jacobian 不是标准化 sqrt 模型。负种子不作正性裁剪。

非退化区间固定192位向外舍入，精确点不舍入；下端floor、上端ceil 不缩小区间。严格根继承固定192步及端点不等式。这是实数表达式外包，不是整张 F64/IEEE 图误差或导数证明。

raw CE=`-LSE(ell-4v)/4`；normalized CE 加 `LSE(ell)/4`。共同 log 平移对 raw 的影响为 `-shift/4`，normalized 为0。value bar=s*alpha；raw log bar=`-s*alpha/4`，normalized=`s*(pi-alpha)/4`；外置 fee bar=-s，不除 C0 的D。log-softmax 使用同次温度 logits 的概率，None 为固定零质量支持。

共享输入同时进入 child/value 和 logit 时，两路累加。拓扑 forward/逆序每节点一次仍累加重复边。若同一 Q 作 value 与温度 a 的 softmax logit，合成导数为 `(a/4)*pi+(1-a/4)*alpha`。a=4 得 pi；a=8 纯构造可有负 partial、无穷范数大于1，不可把反馈策略全图称作固定策略单调收缩。a=8 不是实际 critic 温度。

有限图最多128节点/1024输入，每 CE 至多5项。本资格 context2 不能追认6/7项或N7。live N2 另存新实际 `-np.log(2)` F64 字并走 raw CE，不补造历史字、不强制其真实质量为1。

## 实际 MM4 ABI 与链式合并

已对照原 adapter/execution/actuator/critic、composed/readout/head/input/initial、kernel/native client。原 `StatePullback.full_state` 已含 psi/rho/kappa/A 状态链；新代码只合并一次，coefficient bars 单列诊断，没有重复加 psi。

每行合并 native 状态、kernel 特征、paid physics 与 generator sibling bars，再反传共同输出链、一次 root readout、一次 initial、一次 input。initial 的直接 embedding/missing 条与 bridge 各加一次。paid16tick reverse 不自动做 initial/input。原 head tanh 与 selected actuator raw 梯度沿原局部 ABI 分工。

kernel 消费 actor 返回的 boundary8/encoded5/clock2，旧 logits/actor_mass 不在该数组依赖中，因此旧 driver/actor 四块零梯度仅属于该调用图。kernel 参数固定，特征余切仍保留。live 要新鲜8 LINEARIZE/8 VJP，旧归档不能冒充 handle；reverse 入场即标已消耗，部分失败不能重试同对象。native wire/session、typed retainer 与实际总预算仍待未来独立 wrapper。

固定保存 hard payoff 的 output bar 按定义为0，不是 hard codec 梯度。光滑/仿射 terminal provider 须独立绑定值和四数组梯度；标量 helper 不自动成为完整 live provider。foundation encoder 未反传；pooling 纯例只证明固定 mask、活动归一化分支的局部公式。live 仍使用旧[-.35,1] adapter，未接新[-2/5,1] exact-real域。

training port 只取现有11新块，规范化后按原一次 projected proposal 构造，旧23块固定。规范化/投影是 optimizer 规则而非 NDU 导数。callback 留在真正调用 closure 中，不作为 typed request 数据。新候选仍需全硬输出及公平 Direct 比较，无自动采用。

## 静态计数与固定纯资格

以下是源码分解，绝非实际运行计数。

|项|数量|来源|
|---|---:|---|
|命名请求/返回/预期拒绝|89/80/9|SETUP1；P01..10为2/2/38/1/12/13/7/2/1/10|
|C0 point|69|39直接+5嵌套图各6端点|
|C0 forward/pullback|59/9|39+5×4；3+4+2|
|CE forward/pullback|37/13|6+6+5×5；6+2+5|
|control pullback|5|1+2+2|
|graph forward/pullback|11/3|6+5；2+1|
|inverse二分/多项式求值|26496/27048|69×2×192；69×2×196|
|FD比较/新增扰动 primal|22/44|18坐标+2 shared-Q+2递归共享输入|

P01/P02/P05/P09 含独立精确恒等式或初等有理范围，不仅比候选自给公式。两步 FD 是固定局部验收，不给出全参数空间 Jacobian 界；P07 不等于物理大模型全图资格。

## 保全与执行边界

完整 named request 在函数前，完整 return 在断言前保存；Fraction/Interval/tuple/list 显式区分，拒绝用 float 只保存hex。错误区分 actual returned、retained return 与 failure retention error，保留主异常。source/protocol前后、完整streams、结果解析错误与整ZIP成员SHA/CRC/EOF共同决定 receipt；archive失败不得成功。

child wall120/CPU100–110、outer wall150/CPU20–25、各AS512MiB、一核 affinity，不称聚合 CPU 上限。raw128MiB、单文件16MiB、控制预留8MiB、20000记录、空闲512MiB；门可真实失败，无自动加时/精度/重试。硬终止只留下已落盘前缀，不能保证被杀后补终态。

历史 `QUALIFICATION_PROPOSAL.json` 的 `harness_implemented=false` 仍在；最终交接应明确新的 `PROTOCOL.json` 是本轮执行合同，早期提案不充作当前实际状态。
