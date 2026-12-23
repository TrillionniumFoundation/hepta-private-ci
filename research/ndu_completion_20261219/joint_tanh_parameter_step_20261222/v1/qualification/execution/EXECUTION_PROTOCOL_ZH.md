# 联合一步单次执行合同

本执行器只启动已冻结的 joint-step 资格一次。源码/源码publication/执行publication在首次科学import之前核验；任何缺件、额外源文件或不匹配立即失败，不改合同。
科学源9件及freeze、5个原代码references、原/新runtime身份文件由SOURCE_FREEZE绑定。metadata_actual是由真实H146c2原件派生的消费回执，不冒充原工具输出；原件单独保留。
Runtime使用原venv入口Python3.14.4/NumPy2.3.5，-I -S -B且optimize0，显式fresh outer/child cache；不新安装、导入Torch、模型或RNG调用。
outer启动前输出和child_cache必须absent；outer_cache是新建空目录。源码目录只由普通文件create-only stage，禁止binary_write在封闭目录产生锁文件。
inner gate仅把已通过execution freeze的outer源身份加入其加载模块覆盖；内层科学调用该门时不传额外源。执行Owner必须是原a242cbb4…完整字节。
outer总H预算180秒，CPU100%、512MiB、nice10。outer准备最迟首次入口30秒内实际Popen；science absolute deadline=launch前monotonic+120，Popen耗时也扣入。
Owner.wait_leader只取得剩余时间；等待返回后若已到deadline保守判timeout，即使此刻leader已0。不得重新给120秒或凭内部RESULT抢认成功。
science内部115秒工作闹钟预留写出，全部科学输出和stdout必须120秒内。只有完整17/193/210、3原主case/8primitive/6envelope、原工作账、身份首末相等且inner真实0才可成功。
主接受数量不设下界；三个非正/NULL不是工具失败。implementation断言/输入错误/I/O/timeout则保留首错与部分产物，并实际非零。
父调用已审Owner：Popen创建同一组，WNOWAIT保留leader直到一次group清理；kill、Popen.wait(5)、adopted drain(5)三个阶段分别try，某项失败不能跳过后项。
严格保留actual_child_exit与最终ECHILD、observed[]；不猜PID、不信内部SystemExit、不取消无关进程。不进行第二次资格或更换key重放。
所有journal写/flush/fsync错误永久锁存，emit不向外抛出，也不跳过cleanup；最后flush/close失败仍阻止通过。三阶段cleanup即使记录失败仍尝试。
初次snapshot/output/journal创建或最终RESULT/MANIFEST/stdout写出可仅留下H实际非零及部分文件；这不保证每个失败都有完整RESULT。
outer尾部须在首次入口175秒前落完整RESULT/MANIFEST/stdout；H180秒保留最后操作回执空间。最终通过还须root收真实H succeeded/exit0、无timeout/cancel、完整持久确认、stdout/stderr双EOF。
请求固定一次key ndu-joint-step-282018167c22-qualification-v1；未知仅观察原identity，不重投。
本文件和所有driver当前SOURCE ONLY，发布/真实回执/字节stage完成后由root统一启动；无Git写入。

