# Matrix-free adjoint 参考实现与有限自检：独立源码审阅

## 结论

**ADMIT_CONDITIONAL_SOURCE_ONLY；本轮未发现确定 must-fix。** 该结论覆盖最终实现和自检的全部 697 行、两个接口合同、README、manifest/HANDOFF，以及独立附加的 CI 30 行差分。没有执行 Python、AST、import、自检、数学函数、本地命令或 H；没有读取或声称任何该候选实际运行 PASS。

参考实现精确对应固定 A、固定外部前向 V、固定 nu 的线性伴随与误差界。它不求解模型前向值，不验证 A 真是某个模型 Jacobian，不验证完整参数导数 b，也不资格化 HIA/native、浮点后端、训练收益或运行性能。

## 1. 唯一冻结来源

| 原件 | bytes / lines | Git blob |
|---|---:|---|
| matrix_free_adjoint.py | 11,316 / 314 | 7efd3b17d60aa1a4d2ea1374c9028442e48703a9 |
| self_check.py | 18,485 / 383 | 4a34c446d78951cde9de87378ecde1c7eef44d34 |
| SOURCE_MANIFEST.json | 2,781 | 08c5c2ececa617d980d177f8db72e3b83dac104d |
| HANDOFF.json | 4,666 | 5bc7cb8249918c622685a95ac97d384e16b6c485 |

Manifest 声明 SHA256=24ae3436dc71fc183a40fd0d7224ddb27094bccfc8f025bf2d8d8676dca9a262，9 payload/65,441B；本审按完整 Git 对象和 UTF-8 长度逐项连接，未冒称另行计算其 SHA256。两个父理论原件为 aa7acb2f35a74c48f6967e1b75e46d6db494c536 和 e39043a7981694961564a912f4cae6a0b47bc97e；继承此前已完成的数学 peer，本轮检查代码到这些命题的对应关系。

[完整 14 件原始 Git 返回](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/791b21a59e08a1489e3f0e3648b529cdd0e1d129) 包含全部9 payload、manifest、HANDOFF、旧 self_check 8b390、CI 新旧原件。原3件读取封套曾将实现描述性标成 matrix_free.py；最终 manifest 和本次完整映射明确实际文件名为 matrix_free_adjoint.py，与 self_check 的 import 一致，源码字节未改变。

旧 self_check 8b3904859bf3ef1b339ff0ab83a080f2074e6c09 完整保留。删除最终稿新增的两条 ensure 后，全部文本恰等于旧稿：分别检查 (I-A)^T adjoint=nu 与 (I-A) primal=rhs。其余字节、8图、44负例、算法未变。没有把旧版自检说成已执行通过。

## 2. 图准入、数据不可变与边界

integer 对 fuel、n、child、节点/原边数、parameter_count 要求 type is int，拒绝 bool；exact 仅接 exact int/Fraction，拒绝 float/bool。共同 kappa 显式 0<=kappa<1，即使全 Stop/无 Flow 也不会落入负 kappa 空量词漏洞。节点至少1，n至少1；全图 nu 非负、精确总质量1，允许跨多个 fuel 层。

prepare 先检查每条原始边：负权不能用重复边抵消；child 越界即拒绝，零权也不豁免 child 类型/范围。重复 child 精确合并、去零；Flow 非零边同 fuel、规范行和不超 kappa；Reset 规范化后恰一个权1、严格低 fuel 的 child；Stop 拒绝任何显式边，包括零边。两个同 child 的半权 Reset 合并成单位边合法，向不同 child 各半权则不合法。

Graph 将原 list/pair 转成新 tuple/frozen Row/Layer；可变原对象后改不影响规范图。只对非空 fuel 标签排序，不遍历 0..K；因此 fuel 空档不新增虚构访问。K=max(fuel) 给可能较松但有效的 C_K，不把实际层数偷换进原界。

这些是正常 API 数据边界；返回的 Result 是受信内部数学对象，不是独立验证任意伪造序列化 Result 的消费者。

## 3. 迭代、残差和强化尾界对应

令 B_k=A_kk^T。处理高 fuel 时，低层 incoming 尚未求值；同层完成后才将每条 Reset 的 answer 加给严格较低层。故每层实际 u_k 等于原 nu_k 加已完成高层的截断 Reset 入流，没有使用精确高层解，也未做层内重归一。

n=1 直接 answer=u。n>1 先保存 t=B_k u，仅在 Flow 目标集合 J 初始化字典；delta=t，再重复 delta=t+B_k delta。循环结束后一次物化 u+delta，恰为 sum_{j=0}^{n-1} B_k^j u。只存 J 仍完整：J 之外的所有正幂坐标必为零。

所有层结束后，_residual 独立扫描完整规范 A 的 Flow 和 Reset，计算 r=nu+A^T lambda_hat-lambda_hat。前述 Reset 入流和全图残差相抵后，各块 r_k=B_k^n u_k>=0；它不是两个近似迭代器之差。规范图满足非负同层收缩和严格降 fuel，所以 resolvent 存在且非负；lambda_hat<=lambda，||lambda-lambda_hat||1<=C_K||r||1。

共同 n 与仅传播未截断高层入流，使不同层 r_k 对应互斥首次人工截断前沿。继承已审强化附文可用 sum||r_k||1<=kappa^n，代码核 norm<=tail，并返回 C_K*norm 与 C_K*tail。若全图无正 Flow 边，所有层直接完成 Reset 传播，残差恰零；代码跳过 n 轮和 kappa**n，返回 ZERO_FLOW_EXACT，而未声称有正 kappa 时零等于 kappa^n。

纯 Stop、纯 Reset、kappa=0、fuel 跳跃、初始 nu 跨层均被上述归纳覆盖。任意有符号 candidate 用完整 r 的 l1 范数和同一 resolvent 界，不误用非负尾界。代码未接受各层任意 n_k，却继续声称共同 n 的强化界。

## 4. VJP 与复杂度

contract_vjp 先验证 Result 类型、callback 可调用、参数维度，再恰调用一次 callback(result.lambda_hat)；该参数是完整 frozen tuple。异常直接传播，不重试。返回仅作维度和 exact scalar 检查。它不会证明 callback 包含同一 V/theta 下所有共享参数、law、费用及隐式 H' 路径，亦不证明 B_b。gradient_error_bounds 因而只在外部完整 b_i 的范数上界成立时给 B_b*C_K||r||1 和 B_b*C_K*kappa^n。参数化 nu、前向 V 误差、b 误差、额外初始风险层均须另接，不能由本接口“维度通过”推导完整训练梯度。

规范化开销使用 E_raw，不漏掉重复/零原边；非空层排序为 O(L log L)。给定规范图，Flow multiply-add 恰为 (n-1)E_F；Reset unit-add 为 E_R；最终节点加法 N；完整残差另扫 E_F+E_R 边和 N 个坐标。目标初始化仅 J，复制 (n-1)|J|；非空块 |J|<=E_F，故算术复杂度 O(nE_F+E_R+N) 成立，未引入每轮 nN 全向量清零。

零 Flow 时也跳过大幂；有 Flow 时尾幂的算术乘法可并入这个粗界。Fraction 位长、gcd、大整数乘除、字典最坏行为、图构造、外部 AD/VJP 成本、O(P)输出空间均未计作已给性能保证。MAX_COUNT 是表示范围，不是允许任意巨大正 Flow 输入在固定时间/内存内结束的承诺。

## 5. 独立自检源码与准确计数

dense A 直接由 RAW edges 累加，未调用 prepare/transpose_action 得到预期矩阵。独立 Gauss-Jordan 分别求 (I-A) 和转置系统；最终版本分别代回原方程，再核 primal/adjoint 双线性恒等式。有限截断另用 dense 全向量层迭代，同层全坐标求和；独立 full residual 来自原 dense A。它与生产稀疏 delta 实现不同，避免只比较同一函数重算。

| 固定图 | n | 主要边界 |
|---|---|---|
| stop_only | 1,4 | 纯 Stop |
| zero_flow_multiple_fuel | 1,5,2147483647 | Reset、多层 nu、零 Flow 跳过巨大 n |
| sharp_flow_tail | 1,2,5 | 单行强尾界等号 |
| sharp_reset_propagation | 1,2,5 | Reset 链+C_K传播等号、零候选后验等号 |
| duplicates_and_multiple_fuel_seed | 1,2,5 | 重复 Flow/Reset child、跨层 seed |
| gapped_fuel | 1,5 | fuel=1,000,000 与0，不枚举空层 |
| same_layer_cycle | 1,2,5 | 同层循环 |
| kappa_zero_n_one | 1,9 | kappa=0、零边与多层 |

21 是 **记录在8图 runs中的正 solve 次数**。另有 invalid_cases 和 mutation 检查各1次合法 setup solve，所以成功 solve 静态总数23；另10次 solve 拒绝，总 solve 调用33。44负例分为 prepare23、solve10、VJP参数/返回7、B_b2、signed candidate2。不能只写“全部调用21”。

按源码调用位置，contract_vjp 共29次：21正例、7负例、1抛异常行为例；其中4个参数错误在 callback 前拒绝，实际 callback 预计25次（21正常、3非法返回、1自身抛错）。这只是静态预定计数，actual 和成功断言数均未填写。

负例保存完整请求和实际 ValueError 原因；被拒 float 以原 hex 表示，bool 不伪装成 int。额外检查原可变 pair/list 修改后规范图不变、frozen assignment 拒绝、失败 callback 仅调用一次。无 Flow 的 dense 对照也先检查零块并跳过巨大 n，未留下隐蔽的21亿轮 oracle。

全部检查通过之后才构造 SELF_CHECK_PASSED_AFTER_EXECUTION JSON；完整输出最大2MiB，超帽或异常不能输出成功对象。本包不是失败日志/资源监督器；未来外层负责保存 stdout/stderr/退出状态。有限8图/44负例不是全域穷举证明、浮点资格或性能基准。

## 6. CI 30 行差分静态附审

CI 候选 5b15d8960c758e374776931fccee2db825a68a10（12,594B/327行），父 a37c11e515baeaf8f10ca149d7244e471c8a23ea（10,737B/297行）。独立文本比较确认：只在 scope 的 checkout 后插入两步，共30行/1,857B；删除该连续块后，其余每个字符等于父稿。没有修改原 triggers、权限、其他 jobs、aggregate 或既有预算。

静态连接如下：

- checkout 使用 PR head.sha 或 github.sha；新增步骤再次要求 git rev-parse HEAD 等于同一 env SHA。
- git hash-object 将两个工作树原件分别固定到实现7efd和测试4a34；python3 -B 运行同目录 import 的两个标准库文件。
- 新增步骤 timeout-minutes=2；数学进程用 timeout 的60s TERM及5s KILL宽限。scope原5分钟限制未改；未新增小时级任务或新workflow。
- 数学 stdout完整重定向为 runner临时JSON文件，成功后 cat；source SHA256清单先完整记录，成功返回后 --check 核同。
- always() 保全步骤沿用既有 upload-artifact 固定 ea165f8d65b6e75b540449e92b4886f43607fa02，上传source SHA清单及JSON，14天；不将截断/失败JSON解释为PASS。
- 新增数学步骤不读 secrets、不下载依赖、不启动子任务；checkout/upload仍是平台网络操作。原workflow其他位置仍含原有token/secrets和网络，不能把整个workflow称为无网络/无凭据。

一个必须准确表述的范围：set -e 使数学 timeout/异常时跳过后面的 SHA256 --check 和 cat。此时 always upload 尝试保全已存在的前置清单与stdout文件，stderr留在CI step日志；并没有失败路径的独立后置SHA清单或单独stderr artifact。正常成功则确实先后核源。这不使失败成为成功，也不是本次数学实现的must-fix；若后续要求所有失败均有后置source/完整stderr独立原件，需另立更强collector合同，不能据本30行宣称已具备。

本审阅未创建/启动workflow、没有CI实际结果或资源实测；root后续实际记录必须独立绑定候选head与这两源码。

## 7. 交付与批准边界

完整语义覆盖：两活跃源697行、两JSON合同、README、MF/HANDOFF、CI新增块及全文父子差分。父理论为之前完整数学审阅的同字原件；本轮再次取全字并连接其保存Git原封套，不把重新取字节冒称另一次新定理推导。9 payload全部完整取得、长度与manifest吻合，两个父原封套body逐字等于对应理论。

无修改作者冻结源；旧8b390、原CI、最初读取封套均保留。所有实际仍null；源码准入不升级训练、原始模型、NDU完整b、HIA/native或机器浮点资格。本报告、读集、精确差分和原Git返回只通过获准immutable blob保全；本地未落盘，Git tree/commit/ref/PR未写。

审阅结论是：在明确exact Fraction固定图与外部完整b的条件内，未发现需要阻止这份有限参考自检执行的确定源码错误。任何实际PASS应由未来真实退出状态、完整JSON/日志和来源同一性独立给出。
