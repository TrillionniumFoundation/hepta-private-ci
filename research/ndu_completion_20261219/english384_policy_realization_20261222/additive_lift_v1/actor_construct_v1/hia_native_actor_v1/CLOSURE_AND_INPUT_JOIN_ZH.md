# HIA additive actor：实际输入接合与源码闭包后继

本包是 f38027aef14698c84cc24301abfe2d2f0ee1a396 的 source-only 后继。旧包、原模型与旧执行证据均保留。没有执行 Python import/compile、HIA admission/emission/linking、原 Reader、打包器、native child、模型或训练。

## 已经完成的具体接合

- 父 e8e4620c38ddad64a57a8fc54aed027fb85b82b7 的 28 件命名依赖和 5 件实际传递源码/pyproject 均已完整读取、核对每件 Git blob ID 和 whole bytes/SHA256；加上先前 3 个 producer 原件，36 件直接父来源合计 450498 B。
- 另从已接受 77011ea3854b924778c3a0ed8cbda9a2bf85baf7 保留 46 件未改源。现在 private project 82 文件共 1006916 B：77 Python、4 ABI JSON、1 真实 pyproject。
- 原 _implementation_hash 全 36 个命名 Python 原字齐备。源表不删项；native source owner 的选择器、原资源目录判断与原 helper admission 均未改。
- Root 提供的十件实际输入胶囊 8aaa2cf430b0aea53ab1997dc8fb2a5abc8d77f9 已完整核对。PUBLIC_240 为固定 240×800 Q24 + legal4；其 target/四分数/八投影是 Root 从已接受原件联接的比较字段。
- actor_numeric_interface.py 仅用公开胶囊，不补造 state/history/P。原两个数值参考函数仍直接调用；状态型 selector 调用数明确为 0，相同纯 mask selector 计 240。
- 新 actor_fixed_inputs.py 将十件 whole pins、原六项 HEAD identity、顺序与实际注册入口固定。只生成两个新的原生输入文件，不改原件、不重新量化/导出。
- Core、AUTHOR_CORE、actor_emit.py、actor_native_child.py 与首包原字相同。numeric 后继是 3 hunk，+76/-36，已对旧全文正反重构相同；补丁随包。

## 怎样复原私有源码

bundle 的 project/ 下 82 个成员按相对路径落在真正新项目根。actor/ 放六件本轮程序/源码；reference/ 放五件原参考来源。实际输入另按 ORIGINAL_INPUT_PINS.json 从 Root 已完整取得的 8aaa2cf... 十件胶囊原字材料化。无需再取大联合图或整个 4 MB actor capture。

Root 的外层必须在导入前检查全部固定源码并把真实 project/、actor/、reference/ 放到显式受审 import 路径。不得通过伪 __file__、空 pyproject 或共享安装修改定位资源。parent-death linker helper 的原 _run_logged 自己将 cwd 固定为实际 hepta 包的项目父目录，并调用原 hepta.hia_agent_exec；该源与 __init__ 均已齐备。子进程执行入口的 import 路径由外层真实设置，不能假定 -I 会自动加入 project/。

无需 import-all；包内有些原模块本来只在特定 native owner 分支加载。这里没有运行编译检查或添加 stub。

## 精确运行入口

1. actor_fixed_inputs.admit_actual_inputs：十个 named 原件；调用原 canonical 与两个注册函数。
2. actor_fixed_inputs.save_native_inputs：create-only 的 ACTOR_PARAMETERS.bin (25632 B) 与 ACTOR_INPUT_ROWS.bin (1543680 B)，共 1569312 B；要求 whole readback。
3. actor_emit.emit_actor：原 HIA verifier → emit → compile(shared)，后者内部再次 emit+whole equality；只生成/链接，不执行目标。
4. actor_native_child.main：已准入配置指定准确 ELF/两输入 pin，独立 owned child 加载一次，按原序 240 次真实六参数调用，全 483 行 stdout 保留。
5. actor_numeric_interface.parse_complete_native_stdout 与 compare_fixed240：只在真实 H0/full/durable/双 EOF、全源/运行时、ELF与原始流均准入后比较。每个输出的全部四分数与所选槽均须相同。

每阶段仍需 outer 真实计账、只读前后身份、有限写入/输出和失败前缀。上述函数不会把回调返回当作 H 身份证明，也不提供绕过外层的授权。

## 仍缺的实际绑定

当前不是 dispatchable 包。以下实际字段必须由 Root 选择原环境后填入，不能由静态源码预填成功：

- Linux x86-64 实际解释器、stdlib/DSO/linker 原路径与全 pin；
- 本进程原 native selector/environment 与已选 owner 的真实 manifest、image、source-resource；
- 独立新根的材料化与 source/runtime before-after；
- 完整外层 request/key、各 H/Owner 终态和输出上限；
- 新 Core admission、object、ELF、240 个实际 target 返回及原参考结果。

SOURCE_CLOSURE.json 中的 43 个静态选择器名称只是源码指针，不是已观察的环境值。若实际选择某个未闭合分支，必须停在该依赖的真实不足，定向补该 owner 的源码/资源；不删除环境变量、不改选择、不假定缺省、也不读任何凭据或未知目录。

已明确的条件源码边包括 native continuation、execution observation、agent resource、artifact publication 的辅助模块；它们是否需要取决于真实选择。未调用的 interpreter、assembly/source-map 入口和 Windows/macOS launch 分支不属于此次 Linux direct API 路径。所有条件边界在清单中逐项说明，不能把“36 名称完整”夸大为“所有动态选择均已实际准入”。

## 预算与结论

原候选预算不变：发射共享 work≤150s / 候选 H180s；单 child work50s / 候选 H60s；内存候选512 MiB。生产者原 Core/正文/object/frame caps 不变。它们尚不是冻结的实际 H request，也不证明这些资源足够。

未来参考工作为1920原HEAD、2949120投影乘法、30720控制乘法、960control returns；纯mask selector 240，原stateful selector 0，flow/teacher/fit/encoder/rollout均0。新 HIA 本体有效行逻辑3200MAC与12RNE，不冒作原 Reader 的计数或实际机器指令/墙钟。

仅当未来全部240真实返回及完整身份通过，才能声明此固定原生实现的有限数值一致。旧181证明不适用；不预言通过、普遍refinement、score校准、性能优势、科学clock/费用准入、Rust/Cell或生产采用。
