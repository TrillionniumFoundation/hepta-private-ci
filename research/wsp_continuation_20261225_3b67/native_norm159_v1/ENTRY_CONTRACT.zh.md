# 两阶段入口合同

此目录是准备成果，尚未 stage 到 ROG。`H_*_REQUEST.template.json` 不是可执行请求；其中批准字段和最终数值协议字段必须保留为待绑定状态，不能用空字串、零 hash 或旧 LDL 身份补齐。源码准备不授权编译或执行。

## 1. 原字传输

未来 source-only stage 只允许 create-only 地复制冻结清单成员到 `<RESEARCH_ROOT>/native_norm159_v1`，目录0700、文件0600；不改既有 Hepta source、依赖、support、旧服务目录或已保存结果。stage 应核所有成员的长度/SHA与相对路径范围，并再次核将复用的311 package、204 support、121 active dependency closure。若既有目录或文件冲突，不覆盖。无 Hepta import、reference import、case generation 或编译。

原 `native_lsq159_qualification_recovery_v2` 的完整 source/dependency 身份用于预声明，不代表本阶段已经读核当前远端状态。协议提供完整期望映射及原保存阶段的来源。正式批准须绑定可信 stage terminal、stage 原 RESULT 与本次精确请求原字。

## 2. 编译资格

`COMPILE_PROTOCOL.json` 为原字冻结的 compile-only 协议，historical `execution_authorized=false` 保留。根审查后另建 `ROOT_COMPILE_APPROVAL.json`，其 approved=true、operation_key、protocol和runner pin必须逐项匹配，并将它的实际大小/SHA填入模板的唯一占位参数。

只允许原 compile key 一次调用；输入是已冻结 NORM159.hia，dummy ABI context 的三个长度0缓冲不执行。记录 source admission、native emission、encoding rederivation、真实安装身份及新核 Core/native hash。所有 source、dependency inventory、linker和控制原件前后核对，关闭自有 service/journal，保存完整可信终态。任何不确定仅查询原job，不另起新key。

编译阶段允许的计数为1 import、1 Core admission、1 emit、1 encoding rederivation；oracle、Core执行、native执行和模型均为0。编译成功不标记数值合格，也不使原语成为部署权限。

## 3. 数值协议的唯一后填来源

`PROTOCOL.draft.json` 当前 status=`prepared_requires_compile_binding`，驱动会拒绝它。compile-only可信完成后允许只作以下来源绑定：

- `expected_compiled_kernel` 从实际 BUILD_RECEIPT/NORM159.so 绑定 Core hash、native hash及字节数。
- `original_evidence` 追加 compile协议、完整 RESULT、BUILD_RECEIPT、CORE_VERIFICATION、ENCODING和native原件的实际pins。
- 将 `pending_compile_binding` 替换为带可信 terminal来源的 `actual_compile_binding`，将 status 改成 `frozen_not_run`。
- 另存最终 `PROTOCOL.json`，保留 draft；最终请求填实际新协议hash和根独立批准原字pin。

其余菜单、算法、资源、来源、scope与计数不得因编译或数值效果改变。最终协议必须再由根审阅；不能以源准备协议中的“需审阅”文字当批准。

## 4. 唯一数值入口

正式 `QUALIFY.py` 首先检查隔离解释器、协议单次读取原字、批准原字与 runner pin，再创建全新的 run_q1。它核全部来源，然后从已核缓存字节加载 CASES/REFERENCE，构造一次26例，独立求26个期望。source after不会改变已执行的定义。

通过官方 ToolClient/Session 做一次新服务的 source admission与emit，核新核实际身份与单独compile结果一致后才 evaluate。两轮Core、两轮native都是同26例：共52+52，无warmup、无额外探针。每条实际状态、输入身份和三个完整buffer的长度/哈希须与独立oracle一致；每个Core ledger必须绑定10M policy且ticks≤3,220,827。

数值入口仍会执行1次import/admission/emit/encoding以在独立新服务中建立合法artifact链；它与前一compile-only阶段合计2次source admission，不能合并隐藏。独立oracle不写入运行workload的expected字段；先保全测量和cost，再作逐条比较，因此失败例也可审。

## 5. 资源与终态

compile父CPU20/25、alarm35、外层45；qualification父CPU60/65、alarm90、外层105。两者AS1GiB、cgroup512MiB、1CPU、nice19；单文件8MiB、产物32MiB。数值context总60秒、native预算10秒、child AS256MiB；由既有runner规则导出的child hard CPU至多60，兼容父hard65。不是把父CPU限额当作所有子进程累计CPU限额。

失败保留原key、已保存oracle/测量/日志/数据库；完全没有进入阶段时才可报计数0，已派发但无完整证据时计数为null并保存实际prefix。`status0/verdict1`、source unchanged或外层exit0任一单项都不足以替代所有门。资源失败不允许自动加额；异常或kill可能没有最终RESULT，外部可信终态仍须保留。

## 6. 原始准备记录

HIA emitter只生成过一次源码。driver来源派生执行过两次，均仅字符串变换/AST：第二次补compile的dependency inventory/linker after与总artifact门；第一次文件原字在 `preparation_drivers_v1/`。源拷贝一次错误地选择pre-overlay buffers文件，被精确身份门拒绝，未复制该文件；随后使用已合格overlay的正确原件，两份先前正确拷贝保持同字。记录在 SOURCE_COPY_PREPARATION_FIRST_FAILURE.json。

这些是source准备记录，不是失败科学重跑。到本次freeze为止，菜单构造、Fraction oracle、Hepta import/compile、Core、native、模型和训练均为0。
