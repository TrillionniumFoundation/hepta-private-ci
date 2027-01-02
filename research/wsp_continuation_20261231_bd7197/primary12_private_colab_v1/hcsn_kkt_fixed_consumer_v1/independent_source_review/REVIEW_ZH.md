# 两份固定 HCSN KKT 字段消费者：独立源码审查

## 结论

本次完整源码审查通过，source 与 metadata eligibility 为 true；**实际科学执行许可仍为 false**。原包、预算、输入与 Git refs 均未改变。审查固定于 CI 树 3737b1357c9101d131dcaaa50ef69ccf69bc8876，freeze SHA cc06f1cb282a53c1902dfead5910e68bbc999da1c6567b94f2970f30d330edce。42 个交付叶、41 项 manifest、15 个冻结成员以及16成员源码 ZIP 全部逐字节核验。

## 科学接线与计数

原 C.score 的完整函数文本与原 contract blob 28db3748d48f2669de7ad006f31d31dd0965be20 一致：F64 设计向量乘原 F32 字段 widening 后的两行，再取 row1 − row0。正分数动作 +1，其余有限分数（含正负零）动作 −1。五个指标函数逐字相同；没有概率校准、C.summarize、Brier、ACT、金融收益或 NDU 调用。

新调用严格为384×2 TRAIN 加64×5×2已曝光表示，共1408。旧 parent/current/mixed 的384×3+64×5×3=2112个分数及payoff直接复用，新增baseline C.score和1920 parity均为0。704个设计SHA核验同一已保存输入。

708项为354条保护行对两个新字段的动作观察，不是再次执行379条精确约束或父锚预算。current是保护动作锚，原zero-q parent是预算锚；保持原错误动作不算修复。

70项是7比较×5设计×2家族的配对汇总。每家族16个独立seed-pair、每对两条依赖镜像；总体仍是32独立对、64已曝光流，不是70独立对或64独立样本。不做显著性检验、候选选择或新holdout声明。

## 标签与旧分数顺序

完整归档与混合JSON原字会被读取、哈希和词法扫描。预测前仅语义解码TRAIN的features/row_id/split；label/latent值被跳过。固定原保护sign/roles/margins属于已曝光合同元数据，另行读取，不能由此称本任务盲测。旧预测表只投影身份和设计SHA，旧分数与已曝光评价表在新seal之后才完整解码。

两张新增预测表逐行flush/fsync，384与64行完整后关闭、哈希并写PREDICTION_SEAL，读回一致后才evaluate。后置完整旧JSON解析也会包含未选用的旧字段数据；2112表示被选用复用的评分/payoff，不是所有解析数字或score_value校验次数。entered/returned/raised与落盘行数分开，中途已返回的调用可能尚无完整行。

## 运行库、生命周期与失败保管

实际门仍要求原CPython3.12.3 venv和NumPy2.3.5。名义启动路径、prefix/config、导入路径及runtime文件绑定；owner使用sys.executable。NumPy实际导入来源/build单独记录。AFTER runtime/diff和source/input AFTER（含入口）先保存再比较。不声称完整OS/FENV或所有迟加载库身份已证明。

owner仅创建一个worker。ALRM/XCPU/TERM在spawn及PID/PGID登记期间屏蔽；worker安装处理器后解除继承mask。首次WNOWAIT必须在spawn+30秒内，持有leader时先清理进程组再reap；reap登记也屏蔽信号。最终日志各≤1MiB；含manifest/terminal的全部证据≤8MiB、256文件。工作28/worker总30秒、CPU20/22、AS512MiB；owner成功44/alarm48秒、CPU10/12、AS256MiB；准备中的provider为50秒、1CPU、768MiB、nice15。它们仍需Root实际观察确认。

预测早期失败时评价表可能尚未创建；硬退出可能没有内部terminal。全部结论需结合真实外层退出、已写前缀、计数及缺件，不从内部intended_exit推断成功。后置collector仅保管整个已存在任务namespace及Root提供的精确外层观察，不自动取得未提供的provider日志或整个host运行库。ZIP4MiB/原件20MiB/512项超限保留原目录并报不完整，不触发科学重跑。

## 审查实际边界与后续门

本次完整阅读当前12个冻结Python源、协议和请求，核原评分/指标文本，并只运行独立标准库字节核验脚本，exit0（chunk a4629f）。没有目标AST/compile/import、私有行/数组读取、C.score、模型、RNG、solver、H进程、SDK/VM/native或ref修改。作者AST记录仍为作者证据，没有冒充本审执行。

Root仍需新source/五输入物化、当前runtime元数据成功、INPUT_FREEZE/config和最终准入；再核此前verifier和baseline的原外部成功。新科学必须单次、独立namespace、实际外部exit/子进程reap/计数/postcheck/全保管闭合。源码通过不升级原F32 FAILED，不证明质量、收益或全局最优。
