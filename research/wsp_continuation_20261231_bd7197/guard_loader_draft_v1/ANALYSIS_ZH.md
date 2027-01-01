# v5 输入守卫失败：已知事实与后续修复草稿

## 真实终态

v5 的原始科学规则已经完整返回。原字报告的 SHA-256 为 `8b66ddbb6467619ea9654f552173469a5a97785b4848cb7352262325a307bb60`，报告包含 1536 个精确参考历史、122880 次参考事件更新、1474560 次假设更新及 1536 次固定种子重放。最终机械校验和 q 容差门为真，HCSN/EWMA 理想 q 决策歧义均为 0，最大 q 误差上界为 2.286035893523952e-15，最大读出包络上界为 7.805105014948466e-15。两个候选的有限面板质量仍不通过。

适配器在完成原函数后执行严格输入门，发现四次被拒绝的任务内未绑定读取尝试，因而失败。真实叶子退出码和外部退出码都为 1；叶子已回收，绝对截止检查通过；本轮科学阶段到失败清理耗时 109.15774568800043 秒。不得将原规则 report 的 completed 改称 v5 owner 成功，不得修改现有冻结、源码或失败收据。

已保全到 Git 的 29 文件子树为 `0fb892699f6b32dddf6447a3e13db8f8199ace07`。768 对和 6 族证书在运行时确已落盘并被计数；环境随后离线，全文逐对证书和 6018759 字节完整 ZIP 尚未迁出工作区，不能假装已在这个子树或 Library。

## 四次拒读的证据边界

原守卫只存计数，没有保存路径。因此历史路径是 UNKNOWN。不能把“可能是四个模块的 .pyc 缓存探测”写成实际观测。

可核对的机制是：Python 3.12 文档说明 -B / dont_write_bytecode 阻止写入字节码缓存，并未提供跳过所有缓存读取的合同。官方 CPython 当前源码的 SourceLoader.get_code 先尝试读取缓存，捕获 OSError 后可以回到源文件；PermissionError 属于 OSError。因此被 guard 拒绝的缓存探测可能被导入流程处理。这个机制支持缓存假设，不证明本次四个历史路径。当前官方源码的主分支也不能冒称本宿主 3.12.16 的 stdlib 原字。

原 guard 的拒读分支先加计数再抛出 PermissionError。Python 审计钩子的正常合同允许该异常终止对应操作；它不是 OS 系统调用沙箱，也不覆盖源码已明确排除的解释器、库、OS 文件或继承整数文件描述符。

## 后续草稿的作用

`frozen_source_loader.py` 为明确注册的包提供仅源文件加载器：保留现有 open guard，只读取已冻结路径，读回后再次核 SHA-256，再以 assertions 开启、dont_inherit=True 编译。它不把 .pyc、任意未知路径或当前目录加入允许列表，不降低零拒读门。已加载过的目标包和未注册子模块均拒绝。

`import_mechanism_fixture.py` 只创建一个四模块玩具包，对照标准加载器与仅源文件加载器。它没有导入实际原验证器，也不运行 NumPy、模型、exact_joint、读出或随机数。设计目标是观察新的玩具缓存探测和检验后续加载器，不生成或补写缺失的 v5 历史轨迹。

两个文件当前均为**未编译、未执行草稿**。恢复执行环境后可先运行这一独立纯导入夹具；其结果不能重定性旧 v5。已有全量数值报告的资格由独立已存证据审查决定，不通过重复 1536 行计算解决这一输入门问题。

## 一手资料

- Python 3.12 sys.dont_write_bytecode / sys.addaudithook: https://docs.python.org/3.12/library/sys.html
- CPython 当前导入器源码（仅机制参考，非宿主版本原字）: https://github.com/python/cpython/blob/main/Lib/importlib/_bootstrap_external.py
- CPython 当前 FileIO 源码（仅机制参考）: https://github.com/python/cpython/blob/main/Modules/_io/fileio.c
