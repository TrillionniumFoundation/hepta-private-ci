# R8 模块拒绝诊断：SOURCE ONLY / Stage A

## 固定父件与范围
父科学发布44204128046093579d807f25f9e99a7b19596fc2，freeze d69c7a76b2b2f90412b526f0303f0337cadd5eda9480f54f1868c3f35612542a。
R7 loaded_closure.py 18367B SHA2aec87a7e8aafecabb30834ed87ff51ee1bbee7ea6f1549ff5d66499a8d6fe13；worker.py 20110B SHA69b1290ef059d0f1e5a806bad3cfb0532eb086bf6f5ed42af5c47d8be8a8a769。
原R7完整183件、failed1、正常release0与null主计数保持。具体被拒模块没有保存；运行时生成临时.py仅为假设。本修订不给该假设赋予实测身份。

## 最小变化
在与原代码相同的一次sys.modules采集后、原模块校验循环前，保存完整模块名到原始__file__映射；None与原虚拟文件名原样保留，记录admission_checked=false。
前置list(sys.modules.items())、getattr、映射构造及16384数量门仍在diagnostic try外；这些失败保留原worker异常链，但不承诺完整模块快照或module rejection记录。本批严格覆盖映射已成功构造并通过数量门后的快照写入及原R7模块loop，不能泛称捕获所有模块观测失败。
每个快照以独立JSON、完整bytes/SHA绑定。保存失败或超原预算时不执行模块校验后续步骤；失败仍导致worker拒绝。
_loaded仍使用原strict resolve及原全部归属规则；只把本次实际使用的resolved_path传回诊断上下文。resolve失败为null，不以词法路径或猜测替代。
拒绝记录包含label、阶段、module_name、original_filename、resolved_path、原异常类型/规则、完整快照身份与其持久化状态；原异常重新抛出，规则文本不改。
拒绝JSON只含失败内容；该JSON自己的bytes/SHA及写入成功状态由内存诊断及后继worker RESULT提供，避免自引用或预先宣称落盘。
拒绝记录落盘失败永久锁存，不能吞掉原拒绝；worker在close前先将内存诊断挂入RESULT。即使close随后异常，诊断字段仍保留在结果候选中。
任何module rejection或诊断I/O/预算错误均使worker passed=false。这不是新接受路径。物理I/O故障不能承诺全部文件持久，须报告persisted=false、原异常及锁存错误。
native maps/device路径及SYSTEM_ROOTS、official owner/RECORD、版本、来源、模型输入/生成、文件总预算、时钟均不变。完整观察仍只在原全部校验后标记成功。
新增快照/拒绝记录与原观察共同使用原单件8MiB/累计32MiB上限；保留官方128MiB新文件与8MiB流上限。额外I/O/序列化在原总时钟内，可因剩余额不足更早拒绝，未声明零开销。
原结果字段保留；新增loaded_closure_diagnostics为观察资料。diagnostic_reserved_bytes表示预留/尝试写入字节，不冒充持久化文件字节。
阶段只覆盖本次已知sys.modules拒绝点；maps失败没有冒记为某模块失败。每次快照label含imports/abi/meta/ready/generation，沿原实际调用顺序。

## 预声明有限回归合同（尚未实现/执行）
12例：2个原有可接受fixture、10个指定拒绝/故障fixture。每例新owned目录；不import Torch/NumPy/模型，不下载、不分配GPU。
仅用候选LoadedClosure实际方法处理合成sys.modules映射；maps读取固定为空合成输入，不能称真实OS/native maps资格。
1. 已知trusted普通.py：快照完整、身份独立重算、原_loaded通过，无rejection。
2. None与原“<”虚拟文件名：快照完整保留；原跳过语义不变，不新增物理文件权限。
3. owned/tmp内新建普通动态.py：从未执行，原系统根/归属门拒绝，记录实际module/raw/resolve与原规则。
4. 不存在的.py：FileNotFoundError原样传播；raw存在，resolved_path=null，快照已持久。
5. 指向不允许普通目标的链接：记录实际resolve目标；不放行链接或目标根。
6. trusted声明哈希与实际字节冲突：原official_distribution_member_bytes规则拒绝，保留精确路径。
7. .pyc文件名：原no_unbound_loaded_bytecode拒绝，resolve尚未执行为null。
8. 快照write/flush/fsync故障：尚未调用_loaded；原I/O错误传播，persisted=false及拒绝记录可追溯。
9. 拒绝记录写入故障：原不允许路径异常仍传播，内存拒绝与永久I/O错误保留，不改为成功。
10. 拒绝后close身份失败：诊断先存；静态核worker挂入RESULT的顺序，实际close错误不能抹去拒绝资料。
11. 累计32MiB剩余额不足：拒绝写入/后继校验，不增加限额；fixture只设状态，不生成32MiB文件。
12. Unicode模块名/实际文件名位于不允许根：JSON无损、UTF-8快照SHA可重算，仍同规则拒绝。
回归须由后继独立源码精确实现并冻结；这里12/2/10是计划，不是实测。旧16例不重跑，不改原结论。

## 执行门
本批仅生成源、unified diff、AST与身份清单；没有候选import、枚举fixture、模型、native或provider调用。
root审阅并发布修订源码、回归源码/外层/完整来源闭包后才可授权对应一次回归。新Colab仍需具体请求审阅；本批无资源分配。
建议Git独立目录research/ndu_completion_20261219/omni_module_rejection_diagnostics_r8_20261222/；保留父件/修订，不覆盖任何R7来源。
