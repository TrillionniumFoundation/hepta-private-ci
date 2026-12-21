# 连续原轨迹：HIA 门控 → 原 HIA MEM pair → 原 CellOwner（静态方案）

状态：只读既有源码后的下一片方案，未拟合、未新调用 HIA、未创建 DB。执行前置是固定1536输入的 head 资格及独立verifier真实通过；其source freeze为4fdbbb2b34e1902e84822637f49d905e086f6f416755187bccc5d39fcf8829ef。本文件不把稀疏位置资格补称连续状态集成。

## 固定输入和两个策略

使用旧学习实验同一 scientific MANIFEST 472b4f4bf3ef9919918840d3d5ea703144eca15e5940a62f46b96f5f939ef414；固定seed_index=0、episode_index=0，六family全部纳入：hold_suffix_iid/shared、mixed_iid/shared、noise_shift_iid/shared。每条512步，从index0到511完整顺序，不挑有利保持片段、不强制初始WRITE、不按原结果改位置。

每步一次真实五行HIA head，只读取原四维obs_q24。前三行动作：稳定argmax H/W/R；另一个原候选是在top-two gap≤Q/8时转HOLD。两策略分别用独立pair状态，决策不能看payload、历史、MEM、真事件或目标。实际执行共享一次head结果；独立部署成本另列每策略一次head，不能把共享测量说成两策略分别零门控成本。

总计6条观测序列、3072个真实head调用；两策略合计12条pair序列、6144个宏事件。它们来自一个固定seed，属于功能资格，不是12个独立统计单位，更不替代原8配对seed的总体结果。原保持改善与mixed/shift失误都保留，不能因HIA逐位一致就改写旧实验的负面结果。

## 真实既有接口

原pair工作树：
/home/qian-qi/hepta-cell-8250-pair-source-v1/workspace/

已实际只读：
- scripts/hepta_cells/native_persistent_pair.py：1f34021537893034518f90ec0d6312616c16892994ae15c411d03fd7a2e75c0d。
- scripts/hepta_cells/native_persistent_runtime.py：b1e3b400fb569b6270b3dddf59545332d4125fa12a202879da5246519893806d。
- persistent_memory_pair/CONTRACT_ZH.md：153fdfe7ea4c0ea171e35f6f6ba8c9ff817a7b089c0a2f9bc7aedd3cab0cc6c7。
- pair_fixture.py：d08eb26daaca4c66b6320841ae5b128848965247cab1edf6c9569129827b12d7。
- verify_owner.py：29cd4bb3d996356f99b2ce98fe5888982295bb5505ea756b1ce8fda922ad8d85。

复用其原CellOwner、population exact-type约束、MEM/frozen路由和NativePersistentPairComponent，不用伪造StepResult、替代owner或把wrapper identity塞进原pair context。原MEM库路径根为/home/qian-qi/hepta-cell-8250-mem-v2/build；library=libcell_persistent_register_q24.so，SHA22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8。下一源冻结必须再绑定原BUILD_RESULT、173-call QUALIFICATION及九份数值源，不能只凭本方案宣称重新资格。

## 每步直接连接

读取原payload_code后精确转value_q24=code×8192；该值只交给MEM，不能进入gate。把native action直接映为：

| native action | global_reset | write |
|---|---|---|
| H=0 | false | false |
| W=1 | false | true |
| R=2 | true | false |

每步read_first=read_latest=true，实际执行两个READ以核完整轨迹；这比旧pair仅capture时READ更贵，必须全部计费。使用当前owner_epoch、完整source_pair_digest、递增macro_sequence及原payload精确类型。gate参数/输入/输出hash、选中action、生成macro、owner request/receipt与两份checkpoint串成逐事件证据。

first首次WRITE才写；latest每个WRITE严格RESET→WRITE；两个独立width=1寄存器，不能合成一个width=2实例覆盖latest。二者由一次原owner settlement在同一SQLite事务提交。宏全部计划、容量、预算与输出大小在首MEM native前预检。只在完整宏边界验证present一致；latest RESET→WRITE中间态可以暂时不同。

head是无持久状态的外部数值计算，本最小方案不把它谎称纳入pair的SQLite原子事务。原pair组件不会验证一个外部gate receipt的真实性；本片通过冻结驱动器的数据流及独立轨迹核验连接两者。若后续要求生产环境由owner强制gate因果绑定/全链请求去重，需要新的明确composite合同与admission，仍是独立blocker，不能通过伪造context或绕过exact-type检查解决。

## 冷恢复、重放和未知结果

正常轨迹可分独立进程：先完整执行32步并关闭owner；冷进程确认原checkpoint和原尾request receipt，显式重放该已提交macro，原pair增加0 native；随后继续32..511，所有新事件只执行一次。回放使用已持久化、已验证的原gate结果，不能先重算gate再把成本声称为0。

出现只有head before、没有可靠after时保留unknown并停止；不得悄悄重新评估以得到完整记录。head已有完整结果但MEM intent未决时，仍按原owner规则保留旧pair和完整reservation；不能把局部native返回当durable readback。保存原pending后停止，禁止自动重派发。旧pair的中途RESET故障与旧epoch拒绝已是独立既有证据；新组合若要对这些边界作新结论，需要另冻固定故障夹具，而非重贴旧PASS。

## 独立验证与成本

执行端不加载真event与期望provenance。离线checker从原输入和已记录的native动作，按RESET分段直接选最早/最新WRITE下标，重建value、present、provenance；另外与旧两策略保存轨迹逐步比较。任何错误均保留，不替换episode。还逐项核原owner receipt、SQLite state digest、macro sequence和全部kernel revisions/epochs；只读SQL观察不冒充免费模型READ。

每条策略轨迹N=512，令R/W为预测RESET/WRITE数，F为first实际新写数：

MEM native = 2R + F + 2W + 2N；
原owner work = N + 2×MEM native。

本片action互斥，因此每宏至多5个MEM调用；可保留原fixture每宏budget16，另记录实际work和保留预算，不能把预算上界当实际计算。全资格head3072次，MEM上界30720次；实际总调用逐项计，最坏上界33792。原head每成功调用40个dot乘法+10个bias缩放，两个零辅助行也计成本。

分别报告gate FFI、MEM FFI、组件、owner roundtrip、SQL观察、日志/归档、整进程wall/CPU/RSS。两个raw checkpoint136B，其中数值8B、metadata128B；原MEM单次三个ABI buffer224B，原runtime ctypes allocation323B（包括guards与三个NUL）。这些不能与head payload196B简单相加冒充完整系统RSS。

所有新轨迹按family/policy/固定步段分文件，源与原数据不改；DB与冷恢复原件保留，无损封存并通过500KiB单blob策略发布。没有新训练或测试选择，也没有由此得到通用长期记忆、七细胞全系统或RSI证明。
