# learned8 → Walsh native NDU：独立正反向闭环审阅

## 结论与实际审阅范围

本次对已发布 442 的十模块原文作本机字节绑定，并全文审读其中八个正向、目标、反向和参数模块；另对照 427 的目标、物理反传、native adapter、叶扩展及费用源。范围内未发现必须修改已冻结十模块的确定性数学缺陷。这个结论是源码审阅，不是 learned8 全树数值资格通过；没有执行模型、native、codec、目标读取、FD 或 VJP。

所读主包为 `repo_audit_adaptive_readout_v1/REVIEW_PACKET_V1.json`，97,452 B，SHA256 `53c1201d7c2ceaa19b1672cf0b07abf5de0cf4e41055f8f1db84bac91daa236d`。原 427 包为 `root_published_walsh_context/STAGE_427_SOURCE.json`，795,741 B，SHA256 `e6657929778668a4d406b1d9bf7fe7d5dff3c11d2937884828ce9feae1a82c50`。逐文件身份和所读函数在独立 JSON 中列明；442 发布事实来自 root，未新请求 Git 或更改任何 ref。

新目标模块与 427 的逐字差异仅为 core 导入及说明文字。learned8 正向/反向的必要新增都在 readout、composed、Owner/Tree、adjoint 和参数枚举中。十模块中的两份 pure8 参考/夹具在本次仅作字节绑定，不把本审扩成对其执行结果的复核。

后续实现必须保留四个边界：

1. 本入口只允许 `FIXTURE` 与 native `recursive_ndu`。`evaluate_actual`、`evaluate_proposal` 和 native `external_ce` cotangent 仍拒绝。
2. 保存 M 是已含旧完整路径费用的独立输入；它不随本次新头输出更新。external CE 只能按这一明确口径作诊断，不能作为新硬输出风险可行性的证据。
3. objective 默认给零 head bars。完整生成参数反向必须在其后将固定连续叶扩展注入一次，再进新 adjoint。
4. `work()` 继续拒绝未标定的新 tariff；参考 15/16/34/52 和显式 root 资格费并非实际硬件成本标定，也不是新增在线预算 consumer。

## 1. learned8 的实际算子与局部 VJP

每个样本有八个 cell。将 active40、age8、escape1 合为每 cell 的 49 个质量词，记为 m[i,k]。旧后八维读出为

    o[j] = 2 * sum_k w[k] m[j,k] - 1,

其中 w 是原 active/age 中点权重与 escape 权重 1。新 owner 的 potentials 形状为 `(8,8,49)`：第一维是八个输出通道，每个通道使用全部八个 cell 的质量；不是输出 64 个新特征。

    u[j] = (1/8) * sum_(i,k) Phi[j,i,k] m[i,k]
    f[j] = (1-lambda[j]) o[j] + lambda[j] u[j].

前八个归一化 boundary 特征保持原字。参数是 3,136 个 Phi 与 8 个 lambda；因此模型从 826,119 增为 829,263 词，从 20 块增为 22 块，输出仍是 16 维。

设后八维传入 cotangent 为 s[j]。对每个 node 和 batch，实算术链式法则给出：

    bar_Phi[j,i,k] = lambda[j]/8 * sum_rows s[j] m[i,k]
    bar_lambda[j] = sum_rows s[j] * (u[j]-o[j])
    bar_m[i,k] = 2*w[k]*(1-lambda[i])*s[i]
                 + (1/8)*sum_j lambda[j]*s[j]*Phi[j,i,k].

boundary 条为前八维 bar 乘原 `2/SPAN`。实现中 `legacy.pullback` 接收后八维乘 `(1-mix)` 的 bar；新矩阵乘法产生第二项，分别切回 active、age、escape；两块参数梯度按全部节点相加。式中没有应当再除一次 batch 或节点数的平均：目标已有其 context 倾斜权重。

`mix == 0` 的正向直接保留旧输出词，包含 signed zero。与此同时仍计算 u，以取得端点的真实单侧 mixture 导数 `u-o`。此时 Phi 梯度为零，mix 梯度一般不为零。全部 mix 为零时实现跳过向质量 carry 加零数组，有利于保留旧 state bar 的浮点路径。`mix == 1` 同样是受约束端点，只能把向盒内的方向用于方向导数；内部资格用 mix=1/2 不证明全部端点导数。

域上同时保留旧 State 准入、新精确 F64 质量 L1 门以及实际输出门。每 cell 的原词绝对质量和不超过 `1+2^-28`，且 `|Phi| <= 1`，所以理想实数 u 的绝对值不超过该门；实际 F64 混合输出另检查 `1+2^-24`。没有剪裁、重新归一化或将允许的小负质量称为严格概率。零混合兼容性是两种准入共同域上的输出词兼容，不是宣称新旧所有拒绝域相同。

## 2. 它改变哪些路径，哪些路径保持原定义

`core.forward` 在每个 node 运行新 composed，再只把 `features[:,:8]` 交给 actor。事件 kernel 消费 actor 的 15 维可见特征：boundary8、encoded5、clock2。native C0 从完整 state 的前八个 boundary 重新构造其系数特征。三者均不读取 learned 后八维。

因此，在原 20 块、embedding、packets、kernel 和费用都固定时，单独改变 learned Phi/lambda：

- 改变 head 的输入与连续 head 输出；
- 不改变 QVI state/trace、actor policy、事件 p、physical reach 或 C0 的系数映射；
- 不扩大 actor 所能区分的状态类，不自动解决商状态充分性或路由信息瓶颈。

如果 G 和 M 都完全冻结，新增 readout 两块与该目标没有梯度连接。为了检验 learned8 的 NDU 梯度，后续资格使用已保存 G 作为截距，并在新非零混合基树处冻结一个连续叶函数，而不是把新 head 输出重新称为旧硬质量。

    G_path(theta) = G_saved[path]
       + sum_modalities <c[path,m], H[path,m](theta)-H[path,m](theta_base)>.

旧 `make_extension` 对 N2、全部 21 路和四个完整 head 固定系数，每行四模态总 L1 为 1/64。系数与 anchor 只能构建一次，四个扰动必须复用；若每个扰动重设 anchor，就会把实际叶导数抹掉。新叶值仍须实际通过 `[0,1]` 门。

在 base 上 G 恰等于保存 G，不能把这种重新锚定后的数值当 learned8 已提升硬质量。hard argmax、round、serialize 与 reward 没有进入这条可微链。

## 3. 递归 NDU 正向与全部费用位置

令 P 表示代码中的单位价 F64 词。每 node 的动作值是：

    Q_emit = G - 9*P
    Q_a = F_state^-1(nu - A*tanh(Z)^2) - 18*P,  a in {A,B}
    V_node = -(1/4) log sum_a exp(log_policy[a] - 4*Q_a).

native 两原子先按实际 raw 质量归一化计算 population C/B，Z=B/C；不能在保存词上强置 C=1。它对 p 的 pullback 包含 raw 权重变化和两个 increment 的变化。非线性 cubic 左端是 `(1+rho)y+kappa*y^3`。

在根，dynamic 的 base_init 是 7，static 是 6。每行先形成原 base_init、setup、copy 的固定费，再加 Tree 中显式资格费 e；只在根扣一次：

    U_row = V_root - (base_init*UNIT_PRICE + setup + copy)_F64 - e_row
    J = context_CE(U_row).

Emit9 没有再次进 row_fixed，Refine18 没有移进 cubic 右端，也没有再次在根统一扣深度费用。这与原 427 算术相同。PRICE、乘法和 float(Fraction) 的实际词及先后顺序应保存；不能用名义的 9/2000、18/2000 偷换成整个 IEEE 图的精确实数费用。

`walsh_readout_math.fee_check` 从保存的 `obj.values[()]` 独立减原 base/setup/copy，再减 e，并重算 context root/tilt；不是对已净值加回 e 后检验。它同时核 `fee_bars['extra_initial']` 与负的实际 NDU context tilt 原字相同。其 math.exp/log/fsum 对照是有固定容差的独立数值检查，不是 outward 区间证明。

以上闭环假定本次资格的所有费用对参数方向固定。若未来费用依赖 state、Phi、mix、动作或实际工作，必须另将 fee bar 乘该费用函数的导数并合并一次；现在的物理 adjoint 不会自动发现或加入这些新依赖。数据依赖但事前可见的当前 fee 可以放在 C0 外；依赖未观察后继的费用不能先平均后按同一外扣式处理。

## 4. NDU 信用、20 个 scalar state bar 与完整 carry

根信用是实际 context posterior gamma。每个 node 的 action posterior 为

    tau[a] = exp(log_policy[a]-4*Q[a]) / sum_b exp(log_policy[b]-4*Q[b]).

当该 node 收到信用 c 时，动作值 bar 为 `c*tau`。Emit 的 gross bar 就是 `c*tau_emit`。actor 的 log-policy bar 是 `-c*tau/4`，再经过原 floored-softmax 的真实 Jacobian；不能将 physical path reach 或 external posterior 额外乘进 NDU 信用。

native adapter 对继续动作收到的标量 bar 返回：两个 child bars、p bar、完整 400 state bar、当前 fee bar。其 feature bars 已经包含在 full_state 的前八项，objective 不再把 `pulled.features` 加第二次。按 native C0 的当前定义，剩余 392 个直接系数 state bars 为零，但 learned readout 的质量条和物理 carry 一般不为零。

N2 动态树有五个内部 node、每 node 两个继续动作，因此一次反向有十个 batch、二十个 scalar native 返回。它们不是二十棵树或二十份完整全局反传。每个 scalar 的 400 项应保留；两个动作的局部 state bars 累入其父 node。objective 返回 **全部 21 节点** 的四数组映射，末端/无直接系数种子的项保留明确零数组。

新 adjoint 的每 node 合并顺序正确：

1. 从 objective 的完整 state_bars 拷贝四数组作为局部 carry。
2. 四个 head 的 pullback 给 feature bar；actor/kernel 的 boundary 特征 bar 只加前八维，encoded 条进入共享 xbar。
3. 新 readout.pullback 恰一次，加入全部 active/age/escape/boundary 条，并累加 Phi/mix 参数梯度。
4. 20 条物理边按逆深度回传 child carry，body、held 输入、driver_raw 偏移条各累计一次。
5. 根 carry 汇齐后调用一次 Walsh initial.pullback；其 encoded 条与共享 xbar 进入一次 input.pullback；直接 embedding/missing 条最后各加一次。

`composed.pullback` 是一个独立便利接口；本全树 adjoint 已显式执行 heads.pullback 和 learned readout.pullback，调用者不能再额外调用 composed.pullback 来重复同一路径。22 块 flatten 已正确增添 readout 两块，并保留原 20 块；冻结 kernel 参数不在这个训练参数集合中，只返回其输入方向条。

要检验两条输入链相加一次，必须保存 input.pullback 的原始返回副本，然后才允许调用者原地加 direct 条。回看已经被原位修改的同一对象不构成独立相加核验。

## 5. 外部 CE 是另一条明确的前向诊断

当前提供给 objective 的 M[path,row] 已含原完整路径的 base/init、Emit/Refine、setup/copy；physical mixing 使用保存的 log_reach 加 log_policy_emit。只在混合后的每行 CE 再减新 e：

    C_row = -(1/4) log sum_path exp(log_reach+log_pi_emit)*M_path - e_row.

对这些 M 不能再扣原 row_fixed 或各路径 9/18 费用。新 `fee_check` 直接从全部保存 logmass/M 重建这一式，而不是从净 scalar 反推费用。这里保留原有限 log 词，没有把其浮点和悄悄归一为另一个 law。

原 native 入口明确拒绝 `which='external_ce'`，因此本包没有可用的 native CE 反传。源码保留的旧 CE 分支不能视作已被当前入口资格覆盖。若未来单独启用：M bar 应是 `-global_path_tilt/(4*M)`，再接真实 M 的参数导数；actor/kernel 走完整物理终止路径信用，不能复用 NDU 的 C0 信用或系数 state bars。

在本次固定 M 诊断中，单独改变 learned Phi/mix 或 head 参数既不改变路径 law，也不改变 M，因此 external CE 对它们的形式导数为零。这不等于新硬输出风险不变，只是当前 M ABI 的定义。故本次不能用这个 external CE 值自动接受新生成器为硬 CE 可行。

runtime 的新同 owner static 提案已显式发现并处理一个必要差别：保存 dynamic-root M 含 16 单位费用，而 static 应含 15。名义实数合同下应使用

    M_static = M_dynamic_root * exp(-4/2000).

所读 `static_moment_translation` 先核两种 Fraction 总费用差恰为 -1/2000，再保留一个实际 F64 exp 和两个乘积；新 e 不在这里收费，仍只在 root 扣一次。这个符号与单位正确。它是新声明的数值诊断变换，不是从旧 M 原字精确恢复一个未保存的 static 硬评分，也不是整个旧浮点 exp 图的外包证明。

静态 G 可直接取同 owner 新非零 base 的根连续 G；先逐字核 static 与 dynamic 根状态、readout 和四头。原 `integration_math.extension`/`attach_leaf_bars` 固定遍历 21 路和 N=2，不能直接把 static 单节点树传给它们。当前矩阵没有 static VJP；未来若加入，需单独明确根-only 叶接口。

## 6. 成立条件与资格覆盖限制

上述反向是以下条件下的有限计算图实算术链式法则：输入/owner/tapes/source 身份固定；全部原语在受测方向上存在所用导数；质量域和参数盒准入；正事件质量与正定 scalar C；child 保持 ContinuationBox；implicit 根唯一且分母正；同一次 native primal/factor 被对应 VJP 消费；clock、kernel 参数、费用和叶扩展系数按协议固定。物理 upwind/分支等原语只在其已声明导数范围内使用，不能由本次源码审阅推广到任意分支切换。

两次 h 与 h/2 的联合方向 FD 仍是同一个方向，可能存在块间抵消；它不能独立证明 22 块所有坐标、完整 Hessian、硬 codec、encoder 权重更新或自然数据泛化。missing 是离散可见 mask，不做伪连续 whole-tree FD；返回的 ambient missing bar 只作明确链式输出。

在所读暂行计划下，6 dynamic+1 static 共 127 node、254 node-row；五个有 C0 的动态树共 100 LINEARIZE，基树一次反向 20 VJP；static 和零 mix 兼容树均不新增 C0。forward readout 的额外 796,544 个乘法与 794,512 个加法是该固定数学计数，不能当 CPU 指令数或测得运行时间。每个 node 的 learned dots 即使 mix=0 也实际执行，不能把兼容树记成零计算。

完整执行 closure 尚需冻结实际 baseline capture/frames 身份、保全适配、总 wrapper/capture 计数和资源合同。本审已读 runtime 的两源计划与说明，但它们不是最终可启动包。缺实际原件 locator 时必须拒绝；不得猜 capture 名、重建旧 Tree 或补 seal。源审未发现需要修改十模块的确定问题，不替代这些未完成入口及实际数值门。

## 7. 最小后续接口清单

- 原同源 N2/20 块/Walsh 三数组/kernel/packet 的恢复与 saved-baseline 投影只读绑定。
- 新 readout owner 与零混合兼容树；不改旧 owner、初值模式或源。
- 非零 base 上构造一次固定叶扩展；五树复用同系数/anchor。
- native recursive cotangents → attach_leaf_bars 一次 → learned adjoint 一次 → 22 块 flatten。
- 保存二十个 scalar full_state 返回、21 个四数组种子、全部参数/输入 bars、费用独立重建及原实际 stdout/stderr。
- static 只用根叶；旧 net M 的一单位显式诊断转换；仍拒 hard evaluate/proposal/native CE 梯度。
- 新 readout 的额外真实工作与旧参考价分别记录，保持 `work()` 拒绝，未新增 RunStart 或生产权限。

审阅全过程仅读取已存源码、比对文本/身份并保存本报告；无数值执行、无源改动、无 Git ref 操作。
