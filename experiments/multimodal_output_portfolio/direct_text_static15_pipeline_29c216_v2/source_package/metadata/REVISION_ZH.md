# v2 最小修订及异常语义

v1 已完成一次原ROG源码准备（1a2b955db69-49c7-13b3），尚无科学执行。其 Python3.14 stderr 的329B SyntaxWarning由根保全；v1源与原件均不修改。

新148个source payload仅3件变化：execute_once.py与run_fixed.py各将末尾return从finally退一层，runtime_contract.py仅profile、owned root/output及operation key升v2。其余145件逐字相同，包含94原继承和37保存输入。原201调用/458完整typed、752词/8payload、费用、参数、数据、精度和全部预算不变。控制JSON wire schema仍v1，科学profile为v2。

正常路径及已捕获异常仍按原passed返回0/1。若try中有未捕获异常，或finally中途出现未捕获异常，Python先完成可完成的finally后传播异常；移动后的return不会被执行，不能把该异常覆盖为成功退出。保存代码本身没有重新排列，PROCESS/receipt/两档与正常进程终态的联合门原样保留。新源码未抑制任何warning，stderr必须0的门原样保留。

静态把旧函数AST中的唯一最后finally Return移到Try之后，核与新函数完整AST相等；83源AST/compile和Return-in-finally结构检查通过。没有执行候选、错误注入或模型。作者Python版本见FINALLY_CONTROL_STATIC，不将本地compile等同实际ROG3.14准入；新source-only normal应完整保留stdout/stderr并再次确认。

新source-preparation key为ndu-direct-text-static15-source-29c21622-20261227-v2，科学key为ndu-direct-text-static15-first-29c21622-20261227-v2，owned root以-v2结尾。原v1已装source不覆盖；根唯一发新版本请求、发布和实际科学。
