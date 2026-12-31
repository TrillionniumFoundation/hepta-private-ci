# G+ 八图 root_local_process 后继：最终独立源码差分审阅

## 结论和唯一身份

**ADMIT_CONDITIONAL_SOURCE_ONLY，must_fix=[]。** 本报告与已封 C441_REVIEW_ZH.md 合用，完成最终本机后继的源码审查，不代表运行通过。最终 MF 为3,430 B / SHA256 497e901fd84d8e88e6b33de6b37735aa7038870c77b8efe90df324f9cc3186e3，Git a91a57bdd2817781c867dbebed2ca2b51a801e3c。

完整源码 ZIP：528,007 B / dc3ab6de5b0d21b0a03d5251c1ea516a45477da7d5e8862757515d02e1b471d6，25成员、24payload、展开525,255B。作者 HANDOFF 为7b917dd010acd1256d94935928807150d1c41dd8，正式模板为5e281edfb78dcd6457122a3afd202dcacf35e514。旧c441源码、输入、审阅和其GitHub Actions合同均保持原字，不重标为本机实际。

本审阅没有运行Python、AST、import、数学/项目函数、本地命令、H、CI或云；仅Git读取、纯字符串/JSON/字节关系、CRC/SHA和immutable保存，没有tree/commit/ref/PR变更。最终13个活跃Python共110,186B，其中父完整12源已全文审，新/变三源另全文读并与最终字节对齐。

## 完整变更分类

16件父payload逐字相同：四as2/asr数学核、gplus_kernel、verify_gplus、case_input、finite_control、verify_control、RUN_FINITE、INPUT、MUTATIONS、两证明、SOURCE_DELTAS、SOURCE_READSET。四件变更是bounded_runtime.py、READ_SAVED.py、EXECUTION_CONTRACT.json、README.md。四件新增是local_origin.py、LOCAL_PROFILE_ZH.md、LOCAL_PROFILE_DELTA.json、PARENT_C441_SOURCE.zip.base64.json。没有遗漏或删除父payload。

两份活动源的每条声明替换均在父原文中唯一命中，重建完整最终文件相等。bounded_runtime最终相对已全文预读ed66版本只有首docstring的CI admission改local admission；local_origin和READ_SAVED与所读草稿逐字相同。Clock、emit、fail、dispatch逐字保持；saved从rebuild_mutation到文件末尾也完整同c441。

因此8图、41状态、60动作、81完整策略、450 point/252根的静态计算范围、全部16负例、非零Stop/setup/units输入、原风险和own-child/optimal分离均不改变。源级计数不是新actual调用次数。CONTROL_PROOF等旧证明的CI措辞只在运行身份上由新PROFILE明确替代，数学范围不变。

## 新来源接口的完整核查

新KEY为ndu-finite-gplus-control-local-29c21622-v1；producer/reader分别追加对应后缀，REQUEST/PROCESS/OUTPUT_MANIFEST/RECEIPT/root review使用独立local schema。数学CASE/RESULT/negative schema保持原字。reader显式只接受root_local_process，不冒称CI/H/Colab。

local_origin完整保存/proc/self/stat与boot_id、hostname、pid namespace、pid/start_ticks、argv、cwd、解释器、Python版本、flags和资源。stat按最后右括号分列，tail[19]正是字段22；pid/start_ticks严格整数拒bool。前后identity和调用/资源相等，但不把会变化的CPU计数等整个stat误要求相同。

自报PID/host不是外部调度认证。新代码和PROFILE都明确这一点：LOCAL_BEFORE/AFTER完整body→REQUEST和PROCESS pins→实际stdout receipt→根保存的真实exec/poll原件，才形成该次来源关系。reader自身的外部实际仍需根另外核对，不能自证。

启动shell逐字固定为set -o pipefail和timeout --signal=TERM --kill-after=5s 210s，随后python3 -E -s -S -B -u及全部绝对argv，再分别保存stderr、以tee保存stdout。实际exec_command请求必须恰为该shell，workdir=/、/bin/bash、login=false、非TTY和默认sandbox；未知参数拒绝。

若需poll，后续只能是同一严格正整数session_id的空write_stdin。最多24条原始返回，每份request/response完整读取并核pin，另写入reader输出。唯一成功terminal必须strict-int exit_code=0且是末件；终态后不能夹其它操作。所有response.output UTF8按序连接，须逐字等于完整tee stdout，stderr完整为空。缺页、截断、异session或任意其他异常不能靠passed标签通过。

工具metadata单独允许有限wall-time浮点，拒NaN/Inf、溢出非有限和重复键；数学JSON仍拒全部浮点。实际normal完整argv/source/input/review串接，未使用PID自报替代外部原文。正常请求模板所有approved/actual仍false/null，仅根可在实际来源具备后另写真实review。

## 保存、资源、失败和独立性

Python资源保持work120s、close<=60s、absolute180s，CPU90/120s、AS256MiB、一CPU、nice>=15、FSIZE4MiB、NOFILE64。新capture前后检查其真实值。外部shell是timeout210s、kill-after5s，不声称工具恰在210s返回；合同明确external_memory_cap_bytes=null，没有不存在的工具级512MiB限制。Python AS也不被说成shell/tee的总内存上限。

文件<=3MiB、原80MiB/128件帽不变；新增完整来源原文算入同帽。已注册完整producer成功库存62件；24返回时reader成功库存最大87件。24份request各<=64KiB、24份response各<=1MiB，完整stdout累计<=1MiB。数量和帽是源码推导，不是测量或完成保证。超时、内存/字节/算术位数拒绝必须保旧失败，不能删负例/前缀或更改目标获得通过。

原工作/关闭逻辑逐字不变。work信号先发布不延长的close deadline再抛异常，普通失败也先close再保全；源前后与完整body保存仍在。硬关闭可能只留下已fsync前缀和外部日志，缺最终close不准入。文件fsync不等于任意掉电环境的完整持久性证明。

reader仍完整扫描producer namespace，核精确全库存、MF/receipt/process/RESULT、原输入/registry/root review、源原件及source-before/after，最后再次完整读SHA/token/EOF和目录token。成功与失败库存严格分开。外部原件全字另保在reader输出，不能用一份摘要替代完整exec/poll或日志。

数学独立性仍为producer as2/raw moments，reader asr/pairwise C/端点平方；新模块不构根、不调用producer，不引入另一数学路径。共享case_input、Fraction和控制I/O的边界保持原报告口径。

## 全包、正常请求与最终剩余条件

最终24payload逐件bytes/SHA核到完整Git原文，16/4/4分类完整；精确替换与合同等135关系通过。完整528,007B ZIP又独立核25成员CRC/SHA/local-central/EOCD/EOF及所有MF正文，共258关系。正式normal、handoff、最终catalog/源pin等56关系通过。合449项纯元数据关系；它们不替代前述源码和数学审阅。

正常请求中的两角色、owner_shell、external_original_contract与冻结EXECUTION_CONTRACT完整相等。根须将ROOT_*占位填为真实绝对路径/已核pin，使用独立实际review，并保完整实际工具request/response，不把模板null自动改成“已观察”。

完整父c441载体作为新源成员原字保留；其21成员先前独立ZIP核对仍有效。新完整source源原字、原Git封套、所有元数据检查和本报告均另留immutable。没有修改作者包、旧报告、旧输入或旧actual。

最终剩余事项是根自己的源/normal审批、首次有界producer、完整实际退出/日志/原件准入，然后fresh reader及其独立外部生命周期和完整回收。这些发生前actual为null。作者/本审阅者均未运行候选数学核。结论只支持此固定八图、本机来源的新有限实验，不支持564图、训练次数、真实encoder、共享actor全局最优或HIA原生资格。

最终判定：ADMIT_CONDITIONAL_SOURCE_ONLY，must_fix=[]。
