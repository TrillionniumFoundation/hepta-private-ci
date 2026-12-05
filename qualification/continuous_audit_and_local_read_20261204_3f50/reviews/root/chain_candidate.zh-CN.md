# Root 对 Chain LocalRead candidate 与 F1 修正的复审

结论：候选层最初的两处模块引用构成确定的静态编译阻断 **F1**；该层按原样保留为 HOLD。独立的两路径后继将引用改到真实定义模块，**F1 SOURCE_LEVEL_CLOSED**。整个候选组合仍 **NOT_FORMATTED / NOT_COMPILED / NOT_RUN**，不构成真实跨仓训练、采用或效用证明。

## 1. Root 发现与最小修正

`load_local_selected` 实际定义位于 `cell::q24_readout::local_read_selected`，可见性为 `pub(super)`。原 `selected` 模块没有此定义或 re-export。候选生产调用错误地使用 `selected::load_local_selected`，新测试也使用了 `super::super::selected::load_local_selected`。

Root 向作者指出真实定义/调用不一致后，作者冻结两路径后继：生产改为 `super::local_read_selected::load_local_selected`，测试改为 `super::super::local_read_selected::load_local_selected`。模块可见性覆盖公共祖先下两处调用。对每个后继全文执行逆替换都精确恢复原始文件，未顺带改变逻辑。

原八路径 manifest SHA256 `7fe17eba03aa29e729b39173e4e36d8c20e662057862059f6082469e347e6ace`；后继 manifest `8def457af8982c1a7c0c1fd9015f22e6d098aaf0f90a8d9aea974b0038b817b4`，完整后继 patch `c7b201cc5f91149cd1b22860ac50a95c4d6b146c8ab324c890f1078636b2a79d`。未运行的错误不记作一次 native 编译失败。

## 2. 入口和权限边界

新显式 API/CLI 仅允许 LocalRead family，原 Ordered wrapper 继续选择原 Ordered decoder/loader。closed enum 只有两个已知分支。准备调用要求同一 existing cache 配置，selected handle 必须只读；它在原 `with_selected_boundary_guard` 内读取真正 current selected model、snapshot 与 execution boundary。

packet 的 binding bytes、parent artifact 完整 bytes 和 parent generation 必须等于当前选择实际读取的内容。此后从 `let closure = selected.model().closure()` 起，完整 closure、cache 写入和原 boundary 校验尾部与旧实现逐字相等。prepare 只生成候选数据，不调用 observe/decide，不承认远端权限或任务收益。

CLI 保留原 private operator-file、policy/floor、read deadline、same cache 与 output 约束。从 `check_deadline` 起全部原 helper 逐字相等，包括 early platform refusal、ASCII basename 与保留前缀、parent 身份、no-replace rename、完整相同 bytes 的 retry、nlink 和 owner 验证。写 cache 或最后检查失败可能留下前缀；成功 rename 后 late error 可留下完整输出但没有成功 JSON。原语义不承诺回滚或把取消等价为宿主静止。

## 3. HQLX0001 数据合同

全文读新 9,342 B wire，以及 Hepta serializer 的字段定义与原语义来源。两边 37 个 metadata 字段顺序、六个 HistoricalAuthorization 字段顺序、domain、magic 和四段 frame 结构一致。

上界由 `8 + 4×4 + 16384 + 8192 + 2×1048576 + 32 = 2121784` 精确复核。parser 检查每段非空与上界、checked cursor、canonical metadata、deny_unknown_fields、完整末尾与 domain checksum，并复核实际 binding/parent/candidate 身份、next generation、冻结辅助参数和 action 确有变化。

历史字段中的 principal 使用 LocalRead 原 framed JSON tuple，不套用 Ordered 的 byte-concatenation domain。source profile 以真实 parent artifact/hash/generation、LocalRead schema/feature space 和声明的 action semantics 复算。此处证明的是包内声明一致；checksum 没有认证 exporter，声明的 teacher semantics 也不证明 teacher 来源。

current_authority、adoption_permission、transported_training_history_verified、task_utility_verified 均必须为 false。当前 numerical profile 必须是原 Dual，未来 OneHot 一律拒绝。数值一致性、来源授权、远端训练真实性、采用许可和有用性没有被合并。

## 4. 两项真实 owner/cache 测试定义

全文读新 13,036 B 测试体。第一项构造明确标成 synthetic 的 packet，覆盖 canonical/profile/domain/四种权限或效用声明、绑定配方、principal/source profile、truncation/trailing 及辅助 bias 变化拒绝。第二项使用原真实 TCA1 owner 和 TCL4 cache，验证错误 family、非只读 handle、错误 cell/执行边界/预算、prepare 不采用、cold reopen 的相同 version bytes，以及随后独立 fixture operator 采用后旧 snapshot 拒绝。

这些测试并非 Hepta 真实训练 packet 的 handoff；合成 metadata 明确不声称 authenticated history。原测试 support 只是放宽到模块父范围供子测试复用，未复制另一个简化 owner。

## 5. 完整身份与补丁复核

Root 重新解析并计算十个实际 raw Git tree 对象（文件含 Git header），以及 commit `1966d20f49ba03bec19faa52c93a76f590f9de96` 原 raw commit。根 tree 为 `9920486393462e161498322731b566fd3b1eb71b`。

selected11→candidate8→correction2 共三层的原路径逐次核完整 before/after、mode、SHA256、blob；新路径必须在同树不存在。三份完整 patch 逐字重构；最终十五个路径与作者组合 map 相同。没有从目录名推定原代码，也没有声称整个远端工作树当前可用。

`ROOT_SOURCE_READBACK.json`：25,631 B，SHA256 `386686ba48995b03321ce705df1813d1d123781e4628bb6f4e879b6c347185af`。

剩余端到端条件包括：同源原格式/编译/测试资格，Hepta 原 journal 的实际 packet，经真实 selected parent 导入、独立 operator adoption 后使用，以及有关 source/current-use 的实际权限来源。当前新 OneHot 尚未跨越 Worker 和该 Dual-only packet 域；不能用两个数字相同的 64 维接口替代这些条件。
