# 真实半步公共 DAG 伴随验证：独立静态审阅

## 数学与作用域结论

已全文审阅初版 verifier Git `785bc81377028a4e89482687b0644a93073d4553`（52,828 B，1,034 内容行），并逐字复核原有限图核 `12d44ff17840810bf24348e1d89343cb5563cf9f` 和二输入桥 `9ec11c09d1b2016801296f6d8518a77df92aaa7b`。最终载体/合同及微增量须在本报告后段另行绑定，不能把初版针当作最终执行源。

已读科学段未发现公式或菜单计数错误。它验证的是**一个已独立接收的真实半步 checkpoint 所保存的固定公共 DAG、终端 Q32 值、三分配律，以及连续分配律的 formal actor 坐标链**。它不重新运行模型、解码器、生成器、共享参数 VJP、LP 或旧 toy 测试；也不把 formal logits 当作 F32/tanh/神经参数的真实导数。原半步仍是 partial restoration，不产生 \(\theta_F\) 或重新选择旧候选。

这里的“无新精确逆搜索”特指保存的 Q80 证书只核两端。原 binary64 有限图核依然按既有算法计算 5,696 个隐式局部值，不能把本功能验收描述成完全不做隐式数值计算。

## 1. 输入与真实固定图

固定 checkpoint 为 d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b，标签 lambda_1_2。每个 context 有73个原物理叶、9个物理 actor，8个 context 共584叶和72个物理 actor。root 公共类为8个 singleton；child 公共类共56个。source 把每一个 child class 的整个9叶物理 occurrence 一起核对，不把隐藏创新拆成额外公共条件。

对全部三种 law 和三种 profile，构造：

| 组成 | 数量 |
|---|---:|
| 原物理 terminal | 584 |
| 公共 child group branch | 56 |
| context root branch | 8 |
| prior 为1/8的虚拟 mean root | 1 |
| 全部节点 | 649 |
| 全部 branch | 65 |
| 全部边 | 648 |

三种 profile 的实际系数为：

| profile | \(\alpha\) | \(a\) | \(b\) |
|---|---:|---:|---:|
| mean | 0 | 1 | 0 |
| recursive mean-variance | 1/4 | 1 | 0 |
| implicit cubic | 1/4 | 9/8 | 1/64 |

源码使用 Profile(beta=1,cubic=1/8,dt=1/8)，确实给出上述 \(a,b\)，而不是旧 Q16 toy 的1/32。虚拟 cohort root 固定为 mean，不把它也计为 implicit。

原F32正 policy words记为 \(r_j\)，先精确正规化 \(p_j=r_j/\sum r\)。连续律为 \(q_j=(1+11p_j)/16\)，legacy 分配为五动作各1份再 Hamilton 分11份。fine64 使用 \(2^{60}\) latent 份及相同 floor mixture。独立构造全部物理 leaf probability 后与原 assessment 和独立 receiver 两处完整列表相等。

保存的四模态质量只作已接收数据使用；逐叶重建 \(g=\sum q_m/8+\min q_m/2\)，按深度扣一次10/64、15/64、19/64费用，再作精确有理数的 Q32 ties-to-even。该导数验证以重建的 terminal \(\phi\) 为固定连续坐标，不对质量 codec 或Q32求导。

## 2. 局部伴随和完整两层 mass 通道

对 \(p_i=w_i/W\)、\(\mu=\sum p_i x_i\)、\(v=\sum p_i(x_i-\mu)^2\) 及
\(aR+bR^3=\mu-\alpha v\)，令 \(D=a+3bR^2>0\)。正确导数为
\[
 A_i=\frac{p_i[1-2\alpha(x_i-\mu)]}{D},\qquad
 B_i=\frac{(x_i-\mu)-\alpha[(x_i-\mu)^2-v]}{WD}.
\]
源码的独立 interval 实现正是此式；原 core 的 influence-center 表达与之代数等价。以 \(w_i\) 作乘法 logit lift，导数为 \(w_iB_i\)。\(WB_i\) 是 simplex 切空间上的中心化 cotangent 代表，不应称作任意非正规化概率扩展的唯一梯度。

对固定 branch DAG，逆序累加所有父节点到 child 的伴随；每条 raw-weight 梯度乘其父节点总伴随。虚拟 mean root 已含1/8，后续 global cotangent 不再除8。

特别是一个物理 leaf mass 同时作为公共 child group 的内权重和 context root 的该 group 外质量。源码逐叶相加
\[
 \frac{\partial J}{\partial P_i}
 =(\text{global inner raw-weight derivative})_i+
   (\text{global outer group-mass derivative})_G.
\]
STOP 初始叶只走 root 的直接 raw-weight 通道。这一项在 actor_chain 的内组/外层相加中保留；没有把外层 group probability 固定而漏导。

原 Q80 local certificate 逐项复算输入、normalizer、mean、variance、RHS，再核 lower/upper polynomial，且保证 bracket 在[0,1]、宽至多一格。外根分别对 child 下端和上端计算已有证书，再用本 profile 在公共域的单调性传播全局包围。没有把原证书中 comparisons=80 读成新执行了80次搜索。

## 3. 公共 alias 与 floor-mixture 链

物理 leaf probability 使用固定两次创新的1/2权重。对每个公开 actor occurrence，按这些精确 product path 先算五动作 \(q\) sensitivity。若多个 occurrence 属于同一个公开 actor，源码**先求和所有 occurrence 的 sensitivity**，再使用其共同的原F32 policy words。

设求和后 sensitivity 为 \(s_j\)，则
\[
 \frac{\partial J}{\partial r_j}
 =\frac{11}{16\sum r}(s_j-p\cdot s),\qquad
 \frac{\partial J}{\partial z_j}\bigg|_{p(z)\propto r e^z}
 =\frac{11}{16}p_j(s_j-p\cdot s).
\]
两条链和 normalization gauge 均正确。源码没有将 floor-mixture 的 \(q\) 当成原 softmax \(p\)，没有直接错用 \(q_j(s_j-q\cdot s)\)。

finite difference 用 \(r_j(1\pm h)\)、\(h=2^{-16}\) 的乘法坐标。该路径在零点的切向与 \(r_je^{z_j}\) 的 formal logit 一致；两者有限步路径并不相同。报告必须保留源码已经写出的 multiplicative-raw tangent 解释。其数值中心差分在一个context上算出，再除8一次，与已含全局 prior 的解析 cotangent比较。所有 aliased occurrences 同时扰动，未只改一个物理 occurrence。

FD 的 value evaluator 重新从物理 law weights 建局部图，不使用被检梯度产生差分数值；解析期望另由原Q80值包围和有理导数构建。但它与 direct/bridge 共用原 finite-value 核，因此不是对该 value 核的独立全算法替代。精确证书包围对原值另有核对。EPS=2^-40、FD容差2^-26 是预先固定的有限样本验收精度，不是所有参数、步长或节点数的浮点误差定理。

Hamilton/fine64 的 actor 链被明确跳过；它们仅检验固定已分配权重下的有限图导数，不声称整数 allocator 对 logits 的导数已验证。

## 4. 固定调用数的独立纸面核对

9个 law/profile case，每个有65 branches。direct graph、explicit local、bridge各一次，每个case合195 local，因此共1,755 local。连续律三个profile各做64 actor×5 coordinate×2端点=640个context FD，每个context有7 child+1 root=8 local，因此FD共15,360 local。合计17,115。

implicit profile的全图三law，每种评估路径只有64个implicit branch，虚拟root为mean：\(3\times3\times64=576\)。其FD为\(640\times8=5120\)，总计5,696；源码5,705仅作宽于精确成功数的保守过程帽，未把虚拟mean根算成隐式调用。

其余精确菜单：
- certificate local：每context 7 child+2 root端点，共 \(8\times9\times9=648\)；
- implicit 两端多项式：3 law×8 context×9 local×2 =432；
- explicit local：9×65=585；
- FD方向：3×64×5=960；context FD值：1,920；
- actor law重建72，leaf law重建24，terminal重建584。

这些是源码循环的纸面计数，没有执行 verifier 或原核。

## 5. 出版与资源边界待最终载体绑定

初版工作30CPU/42wall、出版总35CPU/50wall、512MiB地址空间、4MiB单件/8MiB总输出、2M有理乘积及8192bit帽。它会完整保存精确实际计数和失败前缀，不以旧partial参数收据代替新DAG验收。CPU/内存/墙钟是否实际通过只能由ROOT唯一运行后的终态证明。

初版已发现一处具体失败保全问题：工作乘积帽触发后，PUBLISH=True 的 emit 又检查同一已耗尽乘积帽，会使仍有出版时间的 FAILURE 无法落盘。建议只在工作阶段检查此科学乘积帽；出版仍保留独立总CPU/wall/字节帽，原超限counter不得抹除。最终源码是否采纳及其精确delta在本报告最终增量中记录。

ROOT当前决定使用统一两件载体：实际存在的结果/失败前缀归档和carrier回执，不为成功或早停伪造不存在的科学case。这部分须审最终 entry/INPUT/PROCESS 后另行确认；此段不预填已通过。

## 6. 最终源码增量与全部具体合同

最终独立审阅绑定如下，均已正常 Git 全文读取并按完整字节核对：

| 对象 | Git blob | 字节 |
|---|---|---:|
| verifier | 35bd894ef472073f38f168574a318ef6349d86f6 | 53718 |
| 初版到最终的完整delta | 6b3236e09983963f074fa08b5fde0796fc56481b | 2320 |
| INPUT | 67268954006cd33016a8dfc3072819746e6f81e8 | 4550 |
| 唯一调用的薄entry | afd18f165db8c85302deee31bf57d97cb8fdfae5 | 10261 |
| PROCESS | 1d3c6633821414f319b3bd26026711d295e03a78 | 7062 |
| WORK | d8779d18de0187fb48da93feda5812a2d2da2969 | 4511 |
| MENU | e001c7be8e013a8d91015757bf557af2077824bf | 2321 |
| THEORY | 27bb81a7fb15cf92287f233520a9aa161b94ee17 | 9282 |
| private manifest | 6016aa65ae7f0d7b600f7b3c054a51c11dab5bf0 | 3758 |
| source closure | 4e75e573671c12224ab2ffa5db5409ed2243b1f9 | 5796 |
| 当前 private protocol | e5653e658f56e6eacdb22a832d95342df09b687a | 15695 |

最终 verifier 为1,047内容行。4个hunk、16加3删的完整补丁正向还原最终源、反向还原初版，均逐字相等。其科学函数、profile、case/FD菜单和成功计数没有改变。实际变化仅为：

- 使用entry传入的单调时钟起点和进程CPU绝对起点0；只重设剩余总墙钟，不给source或归档重开预算。
- CPython>=3.10、binary64 radix/mantissa/exponent及nearest-rounding声明的前置门。
- 工作乘积帽只在工作阶段阻止科学工作；mul在下一次乘法前拒绝超出2M。出版仍检查CPU/wall和文件字节帽，不能新增科学乘积。
- 原未完成、正常与出版失败路径保留；没有占位伪造科学case。

这修复了第5节指出的出版门相互阻断。最后一个成功工作check发生在PUBLISH=True之前，因此不会借出版模式跳过整个科学菜单的完成验证。

## 7. 实际数据schema、来源与入口

对INPUT中的11个依赖全部取得完整正常Git正文并核 bytes/SHA256/Git。既有缓存的两个reference模块、旧ROOT/RESULT也按同样针重核；不是用一个文件名代替完整身份。对实际JSON做的是schema/菜单/字段静态检查，没有运行本verifier的moment、概率或梯度循环。

确认了实际ROOT半步收据、RESULT、参数index1、原677d范数原点、40档案详情、8个singleton root、56个child类和空cross-root child alias的字段形状；也核了原8项合成测试确为6通过、2Torch跳过，不能把后两项写成已执行。实际第一text child class包含18个物理叶，后续各类9叶，与source从整个occurrence构造alias的逻辑相符。原assessment的Q80 local及root lower/upper证书字段均真实存在。未从本次schema检查声称重新解码了媒体或复算17个尚未满足的质量位置。

静态闭包为13个输入、2,941,946 B。verifier的两遍完整输入读取合计5,883,892 B；entry另外读取source和INPUT共58,268 B，合同已分开列出。两个入口都只使用官方inputs/work布局，不打开原报告里记录的旧desktop路径。临时调整sys.argv与runpy只调用一次固定verifier；没有 subprocess、网络、Torch、NumPy或SciPy执行路径。

独立全文读过当前protocol的declaration、stage_before_child和child_bootstrap。官方协议确实把inputs放在work的同级，并将attestation置于work内；它设置单进程45/46CPU、60wall、1GiB AS、4MiB文件帽、单CPU亲和及nice15。新entry仅降低到512MiB和36/37CPU，合作性总预算35CPU/50wall。该协议显式不提供cgroup/aggregate-quota证明，本peer也不外推此类保证。当前账号ready属于ROOT的当次只读观察；本文不新增认证或分配保证。

## 8. 载体成功与失败的具体含义

entry的225行已全文审阅。它先核固定source/INPUT字节，再一次runpy调用；source正常时必须恰有14个原文件且原manifest完整绑定每件字节。只有source exit0、全原件正常、归档完成且carrier正常，外层才返回0。原source非零退出码保留；提前失败或硬杀没有完整载体时，必须保留外部原终态，不伪造成功。

固定声明仅DAG_REPORTS.tar.gz和DAG_CARRIER.json。归档包含固定namespace中实际存在的全部文件，普通USTAR记录、确定的mtime和gzip level6；不存在的case不合成。source已有完整RESULT但运输失败时，carrier仍把source_exit与archive_complete分开，不能将外层失败归因成科学负例。

原科学目录受理帽8MiB，单原件4MiB；完整归档另有4MiB帽，carrier另有64KiB帽，合计受理上限12,648,448 B，private inputs/系统attestation另列。归档超帽明确失败，不删除报告凑限。完整记录读取及归档压缩共享原总35CPU/50wall；没有额外隐藏归档进程或加时。

这些上限是预先固定的验收预算，不是性能测量。本次未执行任何source或carrier，不能预报实际CPU、输出压缩比或云分配必定成功。硬终止、文件写入异常、出版时间耗尽仍可能留下不完整载体，合同已明确处理为未完成。

## 9. 最终独立静态结论

**最终source、两个原reference模块、entry、INPUT、PROCESS与菜单之间未发现阻断性的公式、schema或控制流不一致。** ROOT可据当前完整冻结身份自行作唯一正常计划/调度；本peer不调用官方运行工具、不执行引用模块、不移动ref，也不将静态审阅标成实际验收通过。

本包不改原半步PARTIAL_RESTORATION、79/96及thetaF=null；不把9个固定图的参考精度验证扩大为真实827123参数的全链导数证明。后续仍需同theta的tensor构图、anchored feedback与完整canonical alias、目标VJP以及真正共同可行点上的公平目标臂。旧UNKNOWN轮次与历史失败未重放或重分类。

全部事实来源与字节针见SOURCE_READSET和STATIC_METADATA；调用数、梯度链及scope判断为本次独立静态推导，实际运行结果留给ROOT按原件接收。
