# R4 v2 路径与身份闭包独立增量审阅

## 1. 结论与生效对象

在本次明确的静态增量范围内，未发现尚未修复的新增阻断。生产者应使用 child-root 修订包 334808eca0628b6b82c4037f4bb07d80a5eff1f6；冷验载体必须再叠加附录 a5b9296e503f9b8398cbf1a4cf22fe522489bb18。后者只替换冷验启动器的独立身份声明，生产者源码、INPUT、PROCESS 和 staging 保持原字。

生效的关键对象如下：

| 对象 | Git blob | 字节 |
| --- | --- | ---: |
| 生产者 run_anchored_restoration.py | 65751830ba03a057b4e270a43654d402091d8e9d | 122333 |
| 子进程 solve_anchored_lp.py | 147600cec2c1cc5e8715b62e00b661c53835643b | 44660 |
| 数值核 anchored_norm_matrix.py | 261a52849f2c2caa0eebdec82b88da83e37fdea0 | 27658 |
| INPUT | 4a6d0ad7cec87af3758858c51896354a223cf4d4 | 37511 |
| PROCESS | 1e3b664369f9fd11cbd0013e85cac3b800aaf05f | 18684 |
| SOURCE_CLOSURE | 782736eb6be642399c91dd4a8767e77b3ebafa33 | 6684 |
| science_bootstrap.py | 27ab59d8a51a23ed87fb1af2aa1eacc40b77b907 | 3895 |
| 冷验源码 | 5c1c5b100cf377730cf9a6fc4c3f264ceddd0348 | 78485 |
| COLD_INPUT_TEMPLATE | 90bad1bf4913b4b767183286198ba45b9b0a9598 | 9066 |
| 最终 COLD_PROCESS_TEMPLATE | 4b6cf088fb949b02d490f74ea938673525adf423 | 11155 |
| 最终 cold_bootstrap.py | 44954e21bd27b94f644a7d74e8c5e4ff01eb80bb | 3892 |
| STAGE_PLAN | 9dc2ebdbd3326ceadb6d10c3cad110b0ee0977e7 | 25158 |
| stage_only.py | c46cfc7565c17ef22f9757b33eb05e71aa006ffa | 11380 |
| STAGE_PROCESS | 5b9efb0b65e4d418577cc18410fd0a15a4fca981 | 5223 |

这是一份源码与契约静态审阅，不是运行收据、科学可行性证明或 thetaF 接收。作者 T 未调用 H、操作系统进程、Python 导入/AST/编译、模型、VJP、求解器、科学脚本、项目测试或 Git ref；未修改任何候选正文或旧原件。

## 2. 必须保留的历史与两项新发现

原 R4 job 1a299bcff98-d253-4e08 的正常失败保留：fresh 48 VJP 和 2304 Gram 完成，child solver_calls 为 0，实际候选树尚未开始。内部半径 n=120 被构造成未约分的 [120,1024]，随后错误地交给严格外部有理数编码解析器。本人的原全链静态审阅未发现这一接口缺口，不能以本次修复覆盖该历史。

两项数值修复已经另行审阅：child 对内部整数先核 type(n) is int、1<=n<=127，再用 Fraction(n,1024)；core 用 pair(Fraction(n,1024)) 序列化。外部 canonical-pair parser 原字保留。此处不放松科学半径、原矩阵或任何外部输入守卫。

本次控制增量审阅又发现并闭合两个独立问题：

1. 初始 v2 包 a9c750305b5de7c32d6e363a76ac9a4ebc2629e4 中，parent 已使用 v2 根，而 numeric-fixed child 6b5649ab… 的 admit 第 232 行仍固定 v1 根。它会在 LP 请求准入阶段拒绝 v2。阻断报告 bca77fab2ba196662fcb49193cc49f3c0b98ec38 保留；ROOT 已说明该包未 stage、未执行。最终 child 147600ce…只替换这一根路径字面量，所有数值函数和严格 parser 与 focused 回归快照相同。
2. 334808… 的冷验 request_template.args[3] 已更新 INPUT 模板 SHA，但 bootstrap 对象仍声明旧 e67dab…；原作者 140 项检查遗漏了 inline-to-declaration 比较。本次独立算得正文应为 44954e21…，3892 B，SHA ea1735769abd593fc10581973f039004742c5baa1dc9bf04f65c96e0b3a816bd。附录 a5b9296e… 正常封存这份已经正确的 inline 正文，并把 PROCESS 的 bootstrap Git/SHA 两字段改正。旧错误声明和作者勘误 10ec97bf6e56ef90d519fa0f4f1add45ad46d70c 均保留。

最终冷验 PROCESS 4b6cf088…与中间 973639af…除 bootstrap 对象外解析结构完全相同，请求正文逐字不变。不得再使用 334808 的 cold.bootstrap_unchanged 声明作为有效身份。

## 3. 差分、源码与子进程闭包

完整重建了 334808 所列 11 份前后像差分以及冷验附录 2 份差分，共 13 对、48 个 hunk。每份均核行号、删除原文、顺序及正反向全文相等；270 项检查均为文本元数据，不是科学程序执行。

20 份科学源码共 538851 B 均从正常完整 Git 文本重新核 bytes/SHA256/Git 身份，并与 INPUT、SOURCE_CLOSURE、staging destination 逐项一致。父源码硬编码的 19 个 helper pins 与 INPUT 全部一致；父自身由 INPUT/PROCESS/bootstrap 完整绑定。20 份源码内旧 video-null-tail-v1 根路径及同名旧 namespace 均无剩余命中。冷验源码也无旧 producer/cold v1 根。staging 中 34 个旧根只读源/证据来源是明确的受针复制输入，不能把它们混同为旧科学实际输出复用。

child admit 230–274 行现在使用同一 v2 root，依次绑定：

- actual_one/lp_request/INPUT.json 的唯一规范位置与完整 SHA；
- cfg.task_root、固定 SciPy 版本、options/caps、三 lambda 菜单；
- 当前 source/solve_anchored_lp.py 的完整来源；
- 当前 actual_one/ANCHORED_MODEL.json 的完整模型原件；
- 已固定解释器和与父相同的 cgroup；
- 独占 actual_one/lp_child 输出，已有目录即拒绝。

因此修复不绕过准入，不把历史保存 A 当成本轮 fresh A，也不增加第二次 LP 或自动 retry。相对于已审 numeric-fixed child，唯一代码变化就是 root 字面量；父源码只联动该 child 的 SHA，其他正文原字保持。

## 4. 数学菜单、三个参数角色和实际接纳均未变化

最终 INPUT 除 parent/child 的身份字段外，与初始 v2 全结构相同；lp_child 除 source pin 外完全相同。此次变更没有改动：

- 原 theta0 677ddee8…作为唯一总参数距离原点；
- rejected full93 acac6818…作为 proposal、fresh VJP、基底和原 signed b 的生成原点；
- ROOT retained quarter 129e5fc1…仅作为原 H/S filter 参照；
- fresh 48 个完整 F64 VJP、48 个新稀疏 video 列、2304 个新收缩；
- 一次 LP、一个 D、固定 1、1/2、1/4 三候选完整评估；
- 每候选原三 law 共 96 项 kappa，text 等式、四保护块、原 theta0 球及 domain；
- 未 selected 的所有词和 D=0 词直接复制原字，包括负零；
- 原 exact H/S 筛选、固定 rank、proxy 与 invariance sidecar 不替代真实门；
- thetaF 必须等待独立三候选 cold 与 ROOT 接收，当前未预填可行标签。

旧 v1 全链文本中未变化的部分沿用已列明的阅读边界；本次没有以修改一个根路径为由再声称全新独立数学证明。

## 5. 资源、载体与 metadata staging

生产者保持 work 180 CPU / 240 wall，publication 189 CPU / 250 wall，RLIMIT_CPU 189/190，1 GiB、swap 0、CPU5、nice15，direct-H timeout255。child 的 12/20 工作与 15/25 出版限额包含在同一 parent+child cgroup 总预算中；HiGHS 仍仅一次，4秒/10000迭代，固定 options。原 source 菜单与所有 output cap 不扩。

science_bootstrap 36 行全文已读，其完整字节等于 PROCESS.request.args[3]。它核完整 source/INPUT/20helper pins和新根独占状态，仅对自己当前新 H unit 设置 MemorySwapMax=0，核 memory.max/cpu.max、绑 CPU5 后 exec 固定原解释器。没有 RuntimeMaxUSec 设置、历史 unit 修改或独立第二科学服务；失败保留非零状态。实际环境准入仍须 ROOT 执行，静态通过不证明该次主机资源已满足。

stager 240 行全文及 STAGE_PROCESS 全文已读。它只作 stdlib 文件/身份操作，不导入科学源码；所有新文件独占创建，旧源和证据只读，两遍原件 postimage 核对。计划准确为 40 个新文件/1159069 B、21 个外部只读文件/26693549 B、145 个 bank 消费闭包文件。8 个运输文件共 278507 B，其中 6 个 content-addressed preuploaded_input 与最终全文针逐项一致，另 2 个为 plan 和 stager。完整读取预算公式为 1 plan+3*40+2*21+2*145=453 次，上限 60468517 B。145 是消费闭包，未声称整个物理 bank 目录只有 145 件。

如果 ROOT 已经在新根另有 staging 状态，仍应按独占创建规则和实际前像决定受控更新，不能盲重放 create-only stager；T 未观察或改动远端状态。

## 6. 冷验边界

最终 cold source 5c1c5b…数值逻辑未变，保留全部三 checkpoint、24 树、288 质量坐标及 3 份完整 invariance 报告比较。COLD_INPUT_TEMPLATE 与最终 PROCESS 仍 execution_binding_complete=false；11 个允许绑定字段及后三个 argv 占位完整保留。只有实际 producer 的 job、原完整 terminal、manifest 和 RESULT 可填这些位置，不能把旧失败或 focused 回归当作新科学结果。

cold_bootstrap 39 行全文已读，完整 inline-to-file 身份已修复闭合；其记载的 frozen INPUT 模板 SHA 为 40fc89286e85f6cab3b3cd821d9a03afaab655119ee59d77956d6a3c99574e62。它使用实际 concrete INPUT 字节/SHA及 producer job 参数，保持 90/140 工作、99/150 出版、H155、1GiB/swap0/CPU5。此次未创建、填充或执行任何实际 cold INPUT。

## 7. focused 正常回归的引用方式

已正常全文读 ROOT_ACCEPTANCE 1de2ef8a15a35d0c2946a1e0851d426e42bef248，6105 B，SHA f3b43851ea8bb0a4b8768abe77a7fe94c194c3497047913e798b90bf07ba4361。ROOT 报告 job 1a299d57b6e-d253-5059 normal exit0，完整 10 payload/758906 B，原子身份及 23 项接收检查通过；规范化 view 只改变 48 个等值有理字段。三次 original_model、一次 prepare_lp、135 个内部边界例、19305 独立乘积，solver/model/VJP/codec/candidate 为 0。

上述是 ROOT 正式回执的事实引用；T 没有再运行或独立重算它。focused 的 child 快照 6b5649ab…不调用 admit，故该回归不能单独覆盖 child 根路径问题；本次完整路径/身份增量核对补上这个静态环节。原失败、focused 正常回归和未来 v2 科学运行是三个不同状态。

## 8. 检查范围与交付限制

本轮新增元数据为 270 项完整差分检查和 567 项源码/控制/运输闭包检查。检查数不是程序功能保证。本人的第一轮运输字段辅助循环误选了不存在的 preuploaded_path，运行零项；在发布前读取真实 schema，改为要求 preuploaded_input 恰有六项并逐项核全文针/路径，遗漏在静态记录中保留。未修改作者源码或计划。

最终无新增阻断的结论仅针对这里列出的生效源码和契约。初始 v2 包及中间冷验身份声明均不成为有效执行入口。ROOT 仍唯一负责实际 staging、环境准入、新科学运行、三候选 cold 接收和 ref；尚无新的科学成功或 thetaF 结论。
