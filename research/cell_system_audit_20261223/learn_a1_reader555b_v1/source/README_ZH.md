# A1 Reader 555b：独立执行候选（未执行）

本目录是原 A1 V2 的独立静态后继，不能用旧 Reader GO 启动。原两次 ROG Reader 任务的 cancelled/-15、无内层完整结果和未知取消来源保持原件；未知 collection 的官方 fence 也不将历史 unknown 改称零执行。本方案改用已发布 555b 的独立 Pocket 工作树、已观察的共享 target，以及显式 debug=0/incremental=0 profile，须获得新 GO 并等待 architecture 正式释放 target。已有缓存不能保证这次能复用全部依赖或在预算内完成。

24 个源码成员中，17 个与原 V2 逐字相同。六个有变化的旧成员仅为来源/准入/构建控制与文档；新成员为 lineage_admission.py。原 n=16、d=12、25 可塑参数、两生成 HIA 文本、ABI、两个数值 oracle、所有 cases、106 个原生调用计划和 52 次 Reader 前向计划均不变；Rust 例子仍为原 7,082 字节。

旧 V2 的两次 B3 编译已成功。本次仅传输并核对原库：eligibility 62,248 B / be34e0c89ed0d670de1922dc5969e2339743aa47c6c4367e7a34bbe5f8ca10c8，update 45,864 B / c6c4ed10821f92f5ded74ae07bc4d6840a66457d26c314b004dd51f8c7448300。原 HIA BUILD_RESULT.json 的 eaa110ec…身份和 f19bed0e…源码清单原样保留。新 Reader 回执只能绑定本目录新清单与实际 555b 树，不得伪装成旧 f19 构建。资格器与独立原件检查器分别验证完整新旧源集合、唯一允许差异、旧构建回执、原库与生成文本、新 Reader 的 tree/直接 pins/profile/例子及同一个新 GO。

工作树完整 Git tree 固定 ca426884ddc476d3f5e091b69c0751b9f1121537，全部已物化 10,702 个 baseline 文件逐字守卫；未物化树成员由精确 Git tree 身份绑定。这不是对任意动态依赖或攻击者并发修改的形式化完备证明。12 个直接旧 pins 中 11 个不变，worker-host lib.rs 为已发布 R1 re-export 增量；完整树还有 CJ05/R1 其他变化，不能只用 11/12 比例声称全部传递依赖相同。

冻结两条外层入口：一次 build（单 Cargo、内层 1,200 秒、外层 1,260 秒、4 GiB、CPU100%、nice15），成功后一次 qualification + retained check（600 秒、1 GiB、CPU100%、nice15）。源码/工具/环境覆盖键/目录配置/唯一 dirty 例子在前后核对。所有失败先保留，没有自动重试或换 case。build 保存 Cargo compiler-artifact 的 fresh 字段；它不预先宣称发生了多少重新编译。例子产物只有在本次 Cargo 成功、精确 manifest/src/executable 路径消息吻合后才准入。

原 build_hia.py 与 freeze_source.py 作为原始源码历史仍保留，新的执行合同不调用它们。新冻结器按实际 24 成员生成清单。原数值资格仍只使用人工数据与固定 artificial context；即使 555b 产品包含 R1，A1 例子并不加载 CURRENT，也不提交 parameter owner。UCI、训练、验证/独立测试与 RSI 收益均为零。以下保留旧 README 的历史正文；与新树/新阶段冲突处以本节和当前 PROTOCOL.json/LINEAGE_MANIFEST 为准。

---

# A1：真实固定 head 的 HIA 局部可塑性算术切片

这是执行前源码包。内容包括新的 eligibility/update HIA 生成器、独立 signed/Fraction 参考、原 Rust Reader 数值入口、固定人工案例、构建与原件核查脚本。源码冻结只生成HIA文本并盘点语法/静态容量；不构建、不运行native、不执行数值参考、不读取公开T/V/E。任何后续结果均保存为新的外部回执，不改写本包使旧预测变成实测。

## 本片的实际出口

输入为完整16×12量化序列和49参数head；其中query/key24个参数冻结，value/local/bias25个参数可变。新eligibility核输出25信用和query/key/完整136权重诊断。新update核执行16例的逐例RNE、批均值RNE、固定parent正则、最近格点更新与box投影。两个独立库的f0均为u32返回的buffer ABI；既没有复用旧两状态kernel，也没有套用H12的packed-u64返回合同。

真实串联案例先执行原公开evaluate_sequence_heads_v3，取得真实S；再由新eligibility取得真实phi，把完整S/phi/参数送入新update；最后把全部25个返回参数交原Reader，独立用原输出计算Brier变化。它必须同时保留对人工label1的改善和对相反label0的恶化。这个出口检查真实数字链，不能成为任务泛化、两代采纳或RSI的证据。

其余14个update案例是明确的人工ABI梯度记录，针对乘积舍入、批均值、正则、格点奇偶与边界。不能把它们说成14个真实训练样本。actual_chain重复16条只是固定batch算术资格，不是16个独立统计单位。

## 冻结门槛和固定数量

- 22种合法eligibility输入，另1次同输入长输出尾部保持检查。
- 15种合法update输入，包括三个各自同时覆盖正负偶/奇tie的阶段案例。
- 32个eligibility拒绝和36个update拒绝，共68次正常错误码，要求所有原缓冲区逐字不变。
- 总计106次计划f0，38成功、68拒绝；52次计划原Reader前向，分两个独立进程。
- 6项host材料绑定拒绝，新增native调用为0。
- 每次调用的编号、角色、输入意图、输出容量、状态均在CASE_PLAN.json中预定。失败不改case、不换seed、不自动重试。

初稿103次计划保留在drafts/；在0数值执行时加上product_ties、batch_ties、regularizer_ties，才形成最终106次计划。数学核未因这些案例变化。未使用公开任务数据选择任何资格案例。

## 数学与信任边界

ARITHMETIC_BOUNDS_ZH.md逐项给出i64乘积/前缀和/除数界、负数RNE及RNE((2θ−g)/2)的必要性。其结论有明确输入域和可信编译执行前提。有限资格不等于对整个B3或全部机器输入的形式化证明。

完整head有49参数，可塑部分25；200 B仅是25个逻辑信用值。实际eligibility返回1736 B，update输入5584 B、返回592 B。workspace=0不代表没有内部栈、host复制、诊断输出或整个进程的内存。当前eligibility会重复计算权重，未声称比反向AD或强LSQ基线节省CPU。

正常拒绝的零写不涵盖坏指针、重叠、并发修改、进程被杀或掉电。Host必须持有live私有且互不重叠的buffer，保持库/源不变。kernel验证完整域并回显opaque身份；host的SHA绑定不构成生产授权。新结果不包含R1 CURRENT读取、owner提交或参数采用权。

原Reader数值入口固定使用79744739890e7f8c48455d95602b6e18e09a2fe1的公开Reader及锁文件。它是新的实际构建产物，不复用旧P1 CLI作为Reader。R1正式owner/CURRENT→普通stage的纵向采用仍属于后续A2，不能以本次new head constructor代替。

## 文件分工

- ABI_V1.json：全部word区间、身份含义、错误码及固定profile。
- emitter.py / generate_eligibility.py / generate_update.py：只生成新HIA文本。
- signed_oracle.py / fraction_oracle.py：互不导入，均不导入native或production数学实现。
- learn_a1_reader_numeric.rs：只调用原公开Rust Reader，不复制它的算术。
- cases.py / CASE_PLAN.json：人工输入规则和固定调用序列。
- wire.py：纯编码与完整字节绑定；人工身份不授予真实调用权限。
- build_hia.py / build_reader.py：分别验证原B3完整来源及新Reader确切工作树/锁。
- native_child.py：一次f0，调用前fsync intent，调用后保留完整原字节。
- qualify.py：原始资格、两个参考、实际Reader、成本与失败留痕。
- check_retained.py：只重读原件，独立重算数字和实际参数消费，0新native/Reader。
- freeze_source.py：只做AST/text生成与源清单，不做资格。

## 执行方式与先决条件

由root先完成全部源/ABI/案例/runner静审，再发与实际SOURCE_MANIFEST_V1.json SHA匹配的execution-go JSON。permitted_phases可分开授权build_hia、build_reader、qualify；本包不自行创建GO。例示命令中的目录必须指向已逐hash核对的副本：

    python3 -B source/freeze_source.py --output-dir freeze-v1

完成静审后，HIA构建使用REFERENCE_PINS.json中确切的原compiler-root、B3.image.bin和RECOVERY_BUILD_RESULT.json：

    python3 -B source/build_hia.py --compiler-root <verified-root> --bootstrap <verified-B3> \
      --recovery-receipt <verified-receipt> --source-manifest freeze-v1/SOURCE_MANIFEST_V1.json \
      --execution-go ROOT_GO.json --output <new-build-directory>

Reader构建需root创建新的干净797447工作树，materialize原codex-rs、docs/modules与bazel支持目录，独占单Cargo槽：

    python3 -B source/build_reader.py --workspace <clean-exact-worktree> \
      --target-dir <authorized-target> --cargo <verified-cargo> \
      --source-manifest freeze-v1/SOURCE_MANIFEST_V1.json --execution-go ROOT_GO.json \
      --output <new-reader-build-evidence>

该脚本只create-only增加一个research example，不改Cargo.toml、Cargo.lock、CJ05、R1或既有生产源。读取/构建失败留原件，不静默更新base或依赖。其1200s是构建失败上界，不是运行时间承诺或科研耗时目标；具体资源与队列由root统一安排。

两个构建成功并获qualify授权后：

    python3 -B source/qualify.py --hia-build-result <original-BUILD_RESULT.json> \
      --eligibility-library <exact-copy.so> --update-library <exact-copy.so> \
      --reader-build-result <original-READER_BUILD_RESULT.json> --reader <actual-new-binary> \
      --source-manifest freeze-v1/SOURCE_MANIFEST_V1.json --execution-go ROOT_GO.json \
      --output <new-qualification-directory>

随后仅重读保留产物：

    python3 -B source/check_retained.py --artifacts <qualification-directory> \
      --source-manifest freeze-v1/SOURCE_MANIFEST_V1.json --output <new-independent-check-directory>

## 原件与成本

每个native call都有精确INPUT.bin、EXPECTED_CALL、TRANSPORT begin/exit/stdout/stderr、F0_BEGIN/F0_RETURN和CALL_OUTCOME。已记录intent但没有完整合法返回的项保留unknown；不存在“异常后自动再试一次”。Reader一次phase若未产生完整返回，只能报告已知上界，不能声称未执行任何前向。

构建、两库、Rust工作树/锁、真实二进制、全部源码和原始输入均独立绑定。总wall、coordinator/child CPU、各进程最大RSS、FFI边界耗时和原件写入量分列；没有同时总RSS测量就不把各峰值之和冒充实测。所有失败保留为单独版本/尝试；任何格式差异不覆盖已测身份，格式后不机械重跑已有native。

## 下一片

A1通过后才能进入R1真实参数材料→CURRENT/owner→ordinary stage→Cell消费的A2。后续公开数据训练仍须等待已冻七臂、独立T/V/E、完整成本与两代selection/next-use。即使连续两代θ得到采用，固定improver本身仍只是自动学习；本片不提供RSI结论。
