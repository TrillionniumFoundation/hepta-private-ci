# 同当前目标、64 raw 保护与原预算的严格排除证书

独立精确核一次返回 NO_SAME_TARGET_UPDATE_WITHIN_BUDGET。问题固定为 128 维冻结特征、3 个 readout 行（0、2502、4797）、12 个 teacher columns、64 个保护 columns。目标为当前存储 F32 更新的 T=D_c A；epsilon=1/5000；预算 N=||D_c||_F^2。

## 精确结论与范围

实际精确证书的 2q 为 3572165180707325174991084136937527135343714819680443 / 3653754093327257295509212081790707549139831357440000；原 N 为 655086278669748542289 / 1180591620717411303424。2q 位于 [0.977669840242, 0.977669840243)，N 位于 [0.554879661327, 0.554879661328)，严格 2q>N。

平方范数预算下界至少为原预算的 1.761949316908 倍，相应范数半径下界至少为 1.327384389281 倍。这是一个严格对偶下界，不是新 epsilon-box 问题的最优值或 KKT 证明。它只排除本固定问题内的更新，不排除仅约束 target token、改变其它层或使用条件 Cell field 的方案。[精确 case](runs/reused-dual-exact-once/CASE_reused-joint76-v1.json)；[只由已完成证书生成的整数展示](CERTIFICATE_PRESENTATION.json)。

对任意满足 D A=T、|D B|<=epsilon 的 D，令 S=Lambda A^T-Z B^T，平方完成给出 ||D||²/2 >= <Lambda,T>-epsilon||Z||_1-||S||²/2=q。核直接计算全部 384 个 S 元素，没有建立 Gram；S 非零，因此不把此证书称为所有预算都不可行的 Farkas 结论。

## 原 F32 到 generic 核的完整绑定

原 INPUT.json：64865 B，SHA256 72f9c02af86a475055e34025f993fbc1145aac04396d433923d771f08cf50e6b。其 capsule：42008 B，SHA256 77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8。独立 binder 验证 6 段、83 个行 payload SHA，解析 10496 个有限 F32 words，独立计算 384 个更新差值、384 个范数项、36 个 teacher 内积。

派生问题为 312467 B，SHA256 1232050126b28ae7b72a98683bf3580103b0a85cc39170f509f4ee763ef1b7b9，与 generic 结果的 problem_sha256 一致。generic 重新验证 T=reference_update A 和 N=||reference_update||²。

generic 原件仍保留 original_f32_source_binding_checked=false 与 PROVIDED_RATIONAL_MATRICES_ONLY。F32 来源由外层 ACTUAL_BINDING.json、派生问题 SHA 和完整 RESULT.json 承接，未修改 generic 字段。[binding](runs/reused-dual-exact-once/ACTUAL_BINDING.json)；[完整结果](runs/reused-dual-exact-once/RESULT.json)；[派生问题原件](runs/reused-dual-exact-once/DERIVED_PROBLEM.private.json)。

## 唯一候选的来源与计数

旧 Schur producer blob 28dd1ff473c174bcd5f04c4637d868893a91549c 的列序为 protect32、teacher12、exposed32，原更新为 J K_joint^T。因此 Lambda=J[:,32:44]，Z=-[J[:,:32],J[:,44:76]]。完整原见证 2778927 B，SHA256 7dabb75f9ca4d16675b3b6fda055dc914668eedbdc5d1797c8dcabed1d4b3031，blob 6934367c8e3eef6d619513bc5095032826b6e3d8。

228 个 canonical 有理数各转换一次至最近的 2^-48 格点，半格取偶数。456 次源整数解析、228 次 canonical gcd、228 次 divmod、228 次规范化 gcd、228 次误差检查、192 次符号变换。实际最大源整数 4957 bits、临时整数 4999 bits，实际 ties=0。候选包 10456 B，SHA256 ceaac6769cb94e851391295823d1aeb2fcc60075381d777fa823083e3ceb6718。

提案不计算新 T/N/S/q，不使用旧 objective 作证据，不重解 Schur，不执行 floating sweep 或模型。独立 binder 未使用 producer 的 A/B/T/N，亦未消费旧 F64 wanted target。[提案 receipt](runs/reused-dual-proposal-once/PROPOSAL_RECEIPT.json)；[唯一候选](runs/reused-dual-proposal-once/ONE_REUSED_DUAL.json)。

## 资格和完整 child 成本

| 阶段 | 固定工作 | wait4 CPU | 含回收 wall | 峰值 RSS |
| --- | --- | ---: | ---: | ---: |
| 精确核软件资格 | 41 组，36 verify（16 返回、20 指定拒绝），18 F32（12 有限、6 拒绝） | 0.301772 s | 0.568970743 s | 21588 KiB |
| 单次提案 | 13 literal rounding + 4 拒绝；228 真实乘子一次转换 | 0.125131 s | 0.162762583 s | 21052 KiB |
| 单次实际精确核验 | 独立 F32 binding 一次，generic witness 一次 | 0.971198 s | 1.030032563 s | 19820 KiB |

41 组全过，85 events，真实 capsule reads=0，使用独立 Fraction/gcd/标准 F32 decoder。实际 binding 为 112207 integer operations、1 rational operation、0 Euclidean gcd divisions、最大临时整数 302 bits。generic 加格点 precheck 为 70773 rational operations、834405 integer operations、282 Euclidean gcd divisions、10606 输入 rational entries；最大存储整数 172 bits，临时 323 bits。charged_bit_work 是计费单位，不是 FLOPs/CPU instructions。[资格原件](runs/exact-controls-r1-once/QUALIFICATION.json)。

所有三次 owned launch 均一次返回、exit 0、源码/输入 bookends 全过、已收 wait4 terminal、cleanup kill=0。表中使用 parent 的完整 child 成本；worker 自报成本明确排除最后写结果和进程退出。单 CPU、nice>=15、AS256MiB、FSIZE4MiB、FD64、CORE0；generic CPU20/25s、外层60s；actual CPU90/100s、外层140s。[资格 outer](runs/exact-controls-r1-launch/OWNED_CHILD_RESULT.json)；[提案 outer](runs/reused-dual-proposal-launch/OWNED_CHILD_RESULT.json)；[实际 outer](runs/reused-dual-exact-launch/OWNED_CHILD_RESULT.json)。

## 已修复竞争与未扩大声明

派发前 peer 发现 wait4 已回收但终态未写入时的异步信号窗口。旧 launcher 与 cleanup v2 原样保留且未派发。新 launcher v2 屏蔽 SIGALRM/SIGINT 覆盖 wait4+终态写入；最终清理先屏蔽再取消 alarm，保持到成本/终态落盘。新 cleanup v3 在初次 wait4 任意异常时 UNKNOWN 早退、不发 killpg。五个假对象控制全过，真实 wait4/killpg/launch=0，假 usage 不当成实测成本。[修订](SUPERVISOR_R1_TO_R2.patch)；[假对象控制](CLEANUP_FAKE_CONTROLS.json)。

root 先检查 Hepta Colab/Kaggle，报告三 Colab 候选 ready=false、三 Kaggle 候选401后授权本地；不据此宣称云端成功。旧56-family UNKNOWN、原Colab prior UNKNOWN均未重发，由root另行reconcile。本结果不证明一对输入输出可唯一反演全模型权重，不证明一般去中心化训练效率，不证明暴露64点之外泛化；不宣称所有blocker或20小时已完成。
