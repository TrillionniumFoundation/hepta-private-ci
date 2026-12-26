# 共同 robust LP 的最小执行集成说明

状态：新的 SOURCE_ONLY 执行准备；尚未 dispatch。此前两个科学进程的失败、一次依赖诊断和唯一旧 LP 及候选均不重放。本次是另一个明确的新数学问题，不是为修复旧收尾而重试。

## 源码闭合

数学方法和两个新模块保持根节点已读的原 SHA。METHOD_SOURCE_ONLY_ZH.md 与 PROPOSAL_SOURCE_ONLY.json 中“入口尚未生成”的文字描述首次 source-only 交付时点；本增补及最终 PROTOCOL_FROZEN.json / LOCAL_ENVELOPE_FROZEN.json 绑定现成新入口。初稿继续保留，不用它代替最终执行合同。

旧 13 个 helper 继续原字引用，不复制或修改旧源。新 worker 只增加两个模块的固定加载顺序、共同余量阶段和一次新联合 LP 调用；新比较与原 46,686 后验仍调用原完整 helper，唯一 RN32/存储语义保持。新 parent 仅改 key 与 schema 身份，独占 claim、一次 Popen、CPU 继承、独立 wait4、超时及失败保全逻辑保持原字。

新 key 为 wsp601614-six-root-Q147-joint-robust-lp-20261221-v1。旧 V2 的一次 LP 不重置；新请求最多再新增一个 LP、一个候选。累计科学成本按各原请求分列，不能称全过程只发生一个 LP。

## /proc/self/maps 的调用方修复

原 lp_runtime.py（9bffa65ae6fcbeaa4fad480681e217fdcc30bc3932d748b4adbee671ead5c522）不变。安装 audit 前，调用方计算 current_maps=os.path.realpath('/proc/self/maps')，要求其严格等于 '/proc/%d/maps'%os.getpid()，只把这一个当前 PID 路径追加到输入允许集合。原字面 self 路径和全部原源/runtime allowlist 保持；没有放开 /proc 目录、其他 PID、网络或进程。

实际别名与限定范围写入 PROC_MAPS_CALLER_BINDING.json。此修复沿用已实过的 W caller 逻辑；W 的通过不是本请求完成证明。新请求仍要完成自己的 before/after 来源、fenv、零 denial、所有关闭流、完整索引和父层 wait4。

## 全部验收与资源

child 45/46 CPU、wall60、1GiB、worker alarm58/coop42、one highs-ds time20/maxiter1000 不变。parent 在 Popen 前 soft8/hard49，之后8/10；AS soft512MiB/hard1GiB 至 spawn，随后512MiB；父wall90。输出使用新的 /tmp 执行根与 create-only claim；运行前 ≥192MiB 空闲门保持。

数学负结果可作为完整科学结果；但关闭流、ending source/runtime、denial 或 manifest 失败仍令整个请求失败。不会用存储门通过覆盖控制层失败，也不会用 solver status 覆盖精确存储门失败。

固定旧常量/trust的复用条件必须先成立。新候选无论新比较或几何是否拒绝，仍对同一末点完整运行原 46,686 后验。没有新 Actor、body、B点积、DP、native、训练、标签选择、clip 或邻居修补。

## 输出容量

OUTPUT_CAPACITY_PLAN.json 从上一 V2 的实际 OUTPUT_INDEX 原字提取 baseline 7,982,132B，仅作已观察格式的容量基准。新 A/b 与 solver inequality 两数组的维度增量、18,251 个各≤2048B完整 reserve 记录、147 个各≤1024B坐标记录、另2MiB新增普通元数据额度按静态上界合计。旧完整页、warnings、返回数组、末点、所有失败及代价不删除。

普通输出 hard gate 仍62MiB，terminal总reserve仍2MiB，总64MiB。每件≤1MiB，每页≤512KiB、≤256条；新 reserve记录≤2048B。实际 foreign solver 若返回不符合已资格结构的超大对象，原有保全上限仍会拒绝并保留前缀，不能伪称无界完整收回。父层66MiB work和80MiB archive hard门均保持。

## 原负结果报告的装配范围澄清

原 single_lp.py 对每个新行系数和 rhs 都要求 F.from_float(value)==原 Fraction，V2 已经过该门。因此原报告第3节的“浮点约束装配”不应理解成已观察到系数或 RHS 转换损失：这次 A/b 转换是 lossless；未分解的是 HiGHS 浮点残差/可行容差与后续 RN32 各自对8条弱边界的贡献。没有重新计算原连续末点的 exact 行值。本说明只纠正解释精度，原报告与全部数值、失败结果不改。

当前新 old RHS 本来是一般有理数，且新 old/new 行又加入精确 E，因此新源码需要向上 F64 包含；这不表示原首轮新 rhs 曾经非精确转换。
