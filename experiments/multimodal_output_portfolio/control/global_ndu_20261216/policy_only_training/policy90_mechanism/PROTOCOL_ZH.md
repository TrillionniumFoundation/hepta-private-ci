# policy90：固定 TT 状态上的后验机制验证候选

## 1. 状态与目的

本包仅源码/文本冻结；未 AST、import、Torch 求值、RNG、训练或执行验证。
root 独占最终资源准入与唯一实际执行。原 actor147、旧 85 维 λ500 参数、训练结果与所有旧区间/失败原件均保持原身份。
这是看到既有 heldout Q 后设计的结构机制检查，不是 fresh quality、泛化或新的 policy improvement 实验。
新模块不接收 Q/target，也不读取未来输出；原 Q 只供外部 verifier 检查返回的概率。

唯一新增可见特征为
\[
\chi=z_0\tanh(n_T),\qquad z=\text{原 encoder 输出},
\]
其中 n_T 是最近 TEXT 段 count，不是累计 count 或“曾命中”标志。
原 feature 顺序为 encoded[2]、tanh(gap)[4]、tanh(barrier-gap)[4]、
tanh(latest-count)[4]、post-policy remaining/B、step/H，共 16 维。
新 feature 在其后追加 χ，逻辑权重为 17×5 加 5 维 bias。

## 2. 真实源码与布局

原 actor Git blob 为 39a098712a83959c9484a92588299a60b7d1aa37；
原 bridge 为 9934243e291e1d5f78091b75c786f09694052bb7；
原 count/gap kernel 为 607ec103d97a4abb6fa4805a658b5abbfb5fc996。
verifier 正常 import 整个 actor。actor 正常 import 整个 bridge；
bridge 自身原代码核 Git 身份后 compile 全部原 kernel。没有 AST 函数抽取、替换 _policy 或模拟原实现。
本门不调用 physical、decode、sample、log-density、rollout 或原 _choose；只按实读 _choose 的 Fraction 归一化定义解释返回权重。

新参数布局：0:80 是原 16×5；80:85 是 χ 行；85:90 是 bias。
正确零扩展是 old85[:80] + zeros(5) + old85[80:]，不是在 old85 末尾补零。
数学上它嵌入全部原 85 维策略；冻结 ψ、相同合法集和相同费用下有 sup CE90 ≥ sup CE85。
若新增 feature 有新的实际收费，此弱不等式也需按新费用重审；本检查不测端到端策略收益。

数值执行保留原 `base16 @ weights16 + bias` 次序，再无条件加 `chi * extra5`。
不通过 extra=0 分支跳过计算，避免消去新增五个坐标的导数。
模块接受原 actor 的 list gaps/counts 与 tuple 容器，在有界入口转为 tuple；不修改调用者状态。
verifier 向两端实际传原 list 形式，λ40 构造显式指定 CPU。
这有助复用原运算路径，仍不预先声称逐 bit 相同：±0、库实现与舍入须由实际结果记录。
extend85 本身是可微嵌入；若后续要独立训练五个新增参数，应由调用者创建完整 90 维叶参数。
当前门全程 no_grad，不测试/声称新的 autograd 或训练闭环。

固定 λ40 构造仅六个非零系数：
χ 行 TEXT=40、STOP=−40；encoded[0] 行 TEXT=−20、STOP=20；
AUDIO 与 IMAGE bias=−40；其余为零。它不是 checkpoint，不作参数搜索。
原 85 维 λ500 用 e0c7e6ba4d206f49d80087a2fd2826401fa26883 的完整 85 元素，
包括 33 个非零项，避免只用全零权重掩盖映射错误。

## 3. 固定输入与状态重构

20 个原 TT 数据文件按 ab63af13eaac67db88c3b530bc5dab12de389ade 逐 bytes/SHA256/Git 核验；
它们属于原 commit 60203a185844d76a0b9f99ce1b9e0b37145f3a0d，共 785629 B。
16 个 prompt 的顺序与原件保持；每个 9 bins × 8 counts，共 1152 个已声明抽象状态。
其余 4 件是原 result、child receipt、parent receipt、artifact manifest，保留 provenance 而不重新生成。

在每个 bin 预先固定严格内部的中点：
487501/2000000、117/160、39/32、273/160、39/16、39/10、507/80、57/5、22。
转 F64 后仍用 Fraction 精确检查落在原 bin 内，保存实际 binary64 word。
不选择有利 g，不细分网格，不调用 Q producer/CDF/LP；原 bin 包络保留。

教师 ψ 按 d8ea2c973d72c2362a78d46c56ec4dc8f3cc894c 初始化：
147 个零、encoder identity、decoder 每行 (0,0,0,4)、bias−2；
policy slice42:127 换为原 λ500。
每个 prompt 只用原 _encode_once 计算一次 encoded、barriers 和未访通道 initial gaps。
原 TT state 为 step=2、总剩余6（含decoder reserve2）、free=4；
第三 policy 费用1支付后，传原 _policy 与新模块的 remaining=3，legal=(TEXT,AUDIO,IMAGE,STOP)，mask23。
TEXT gap 为当前 bin 代表；其他 gap 为原未访 initial gap；counts=(n,0,0,0)。
仅重构状态，不执行前缀 TT、不把这些代表当来自新的 rollout。
已保存 q 属于冻结理想实数 law 的整个 bin；F64 encoded/initial gap 的物理误差没有因此得到认证。

## 4. 两组固定验收

G1：全部 1152 状态各调用一次原 _policy、一次 policy90(zero-extension)。
记录两端完整 features、5 logits、legal indices、legal log probabilities、probabilities 的原 F64 words；
记录各比较项 torch.equal、word equality 和最大绝对差。原前16 features 须 torch.equal，
其余比较固定 rtol=0、atol=1e−12；即使通过容差，也只有实际全部 word 相等才能报告逐 bit 相同。
新 χ 须等于 encoded[0]×原 feature[10]；不能加入 target、未来量或额外特征。
old 返回后立即将其 words 放入有界 pending_pair，新端返回后补齐；整行 JSONL flush 后清除 pending。
常规捕获异常的回执保留该半对/完整对与已完成前缀；不得 drop、重采或调容差重试。
若操作系统强制终止且未生成回执，只保证已 flush 前缀与父原件，不声称尚在内存的返回词已持久化。

G2：仅原 prompt00/bin0/count0、count1 和 prompt10/bin0/count0、count2，
额外各调用一次固定 λ40；预期 winner 顺序为 TEXT、STOP、STOP、TEXT。
总计 16 encoder、1152 old policy、1156 new policy（含4 repair），2308 policy calls；
0 physical/decoder/rollout/Q/CDF/LP/RNG/native/VM/训练调用。

令返回的 F64 positive weights 为 w_i，精确定义
\[
p_i=\operatorname{Fraction.from\_float}(w_i)/
       \sum_j\operatorname{Fraction.from\_float}(w_j).
\]
这是原 _choose 使用的“表示权重归一化分布”，不是声称有限 uniform 采样器或 F64 physical law 已精确。

取 Rhi=20086/1000>exp(3)，r_hi 的 winner 权重为20086/23086，其余为1000/23086。
verifier 先用原完整 Q box 严格证明 singleton winner 对整个 box 是 P_Rhi 唯一最优：
winner.upper < 每个 other.lower，且 Σ r_hi,j q_j.upper < 每个 other.lower。
因此 t_hi(q)≤t_exp3(q)。对实际返回 p，精确有理上界为
\[
p\cdot q-t_{e^3}(q)\le (p-r_{hi})\cdot q\le
U=\sum_{p_j-r_j\ge0}(p_j-r_j)q_j^+
  +\sum_{p_j-r_j<0}(p_j-r_j)q_j^- .
\]
不运行 LP；只是固定符号的线性 box 上界。明确核 p∈P_Rhi、strict winner 与 U≥0，
但不由此声称 p∈P_exp3，也不声称左端必非负。
冻结通过阈值 U<19/193200=γ/4（γ=19/48300）；
q≥1/3 与 η=7/10 给单侧 CE 差≤(10/7)log(1+3U)≤30U/7，后者用 Fraction 保存。
原实数 λ40 证明的 e^−12<1/160000 与本机器判据分别记录，不互相替代。

四态通过只证明这些代表上的结构修复/返回权重机制。
它不证明其余1148态改进、全部新策略 root CE严格提高、优于 static STOP、训练会学到此参数或自然输出质量提高。
χ 会同时改变其他状态及早期占用，不能把共享90类当可独立覆写任意状态的矩形反馈类。

## 5. 环境、文件与实际资源口径

现成候选解释器：
/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python。
历史依赖 receipt110a2c8d5b7336fb2930ce6204e71fada9b3f927记录 Python3.12.3、
Torch2.14.1+cpu、NumPy2.4.6及14个wheel的完整SHA/metadata。
本包另保留原 CPU lock289f1d16a94510d97255b08926dca12d01303c1f；
实际 import 必需 Torch/NumPy 及它们已安装依赖，不 import torchvision/PIL/einops。
本门不安装、不下载。历史5import峰值322490368B不是本门实测，也不保证本门通过。

root 须在父监督下设置 child RLIMIT_CPU=(30,31)、RLIMIT_CORE=(0,0)、
一核 affinity、nice15，全部声明线程环境=1，在第一次 Torch import 前生效。
verifier 正常 import 后再次检查版本/threads，并在第一次 encoder 前检查 deadline 与峰值 RSS。
每状态前检查、发布后再检查。RSS≤1GiB是 Linux ru_maxrss 观察门；不宣称 RLIMIT_AS=1GiB 或专属 cgroup硬隔离。
AS真实limits写入报告；任何实际系统隔离需要父监督另行记录。

父 whole120s 包含 import、全组、序列化、hash 与最终回执。父传 remaining-seconds，
child用本进程START+remaining作局部门；父原绝对deadline始终权威，局部重基不延长父窗口。
本脚本是 child validator，不创建/监控进程组；root复用现有 parent 模式，负责超时kill/reap、
最多2秒cleanup及最终group_absent。没有此父回执，child complete不能单独宣称整个资源门闭合。
CPU/import/输出任何失败均保原件，不能自动放宽资源或改固定工作量。

sources/ 与 inputs/ 采用完整清单、无额外文件/pyc/符号链接的 fresh namespace；
manifest在两目录之外，由 root 以预先固定 SHA256 授权。
通过 -I -B 正常 import；原源码前后复核并记录实际 __file__。
这依赖可信稳定host/caller，不是对恶意并发写入的持续认证或 Python反射隔离。
独立 source identity 不等于原 Q 外包或安装环境的重算证明。

输出目录必须全新。states.jsonl≤1572864B，verification.json≤262144B，
全部新输出≤2097152B；root预留其余空间给stdout/stderr/父回执且核最终任务包络。
原输入/源码另计，不把已存785629B原件偷计成新的输出。
JSONL中的 F64 word 是 big-endian8bytes的小写16hex字符，完整保留±0；
各行布局在源码固定：[prompt,bin,count,gword,oldoutputs,newoutputs,equal,bit_equal,max_abs]，
outputs=[features,logits,legal,log_probabilities,probabilities]。
实际是否 fit、导入/执行耗时和机器误差尚未测量。
报告 complete只表示本后验机制检查；accepted 始终 false，不回填原 trial。

## 6. 策略概率与真正 portfolio

无额外约束的 simplex 有 min_p Σ p_a U_a=min_a U_a；
当前 bounded-odds P_R排除Dirac，共享85/90又耦合各状态，所以不能把该等式作为受限类的解。
随机选一个动作的 partition 为 Σ p_a E exp(−ηR_a)，不从未共同执行动作间的反相关得到对冲。
若任务实际执行可加收益的物理组合，则 E exp(−ηΣw_aR_a)依赖联合law。
例如 R2=−R1、R1等概率±1：各半真实相加得0；随机选一个仍±1，CE=−log(coshη)/η<0。
这里不假设模态质量/embedding可线性相加；物理资源分配 w 与策略随机化 p 是不同控制变量。
