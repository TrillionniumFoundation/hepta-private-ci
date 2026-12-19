# 有限树有理组合器：正常 Colab CPU 包装版

状态：新的准备源码，未运行、未 AST/import、未 H 调用或改 ref；旧 desktop proposal 原字保留。
源 finite_ndu_residual_composer_colab.py 为 Git f01f3dca59b31fbb6bd1986b5964dacf289e067e，332 行 / 17,855 B。
SHA256 740bf6455b38bd4c0554eb45d9082e95fa1671f1b404c347c7d3981e05bdd3c3。
原数学源 b0c6f86768fcf54ba68b7035663de4dd96038672，原合同 b757b17ad74c279c257dd8b5c01c70d0f4285f25。
本文件仅替换原合同中的环境、路径、参数及普通请求方式；式(8)/(9)、输入域、unknown、10解析例和12拒绝含义全保留。

## 1. 为什么是新包装身份

已收 continuous_signed Colab v2 reception f1a6a7cb8bfcf65ef376b252a2f5d13624e94057 显示实际 Python 3.13.18、/usr/bin/python3、额外未消费参数数目1。
它和 desktop 的 Python 3.12.3、固定 /home 路径、唯一 SHA 参数合同不同，不能假称原 b0c6 一字不动可直接执行。
六个精确替换：输出目录、报告 schema、source 的可选预期参数、首次观测 SHA 条件、实际 SHA 返回、prepare 的真实环境/未消费参数/来源声明。
19 个其它顶层函数逐字相同，包括 compose、examples、verify_case、reject_examples、全部有理运算、输出和 main。
两个修改函数为 source 与 prepare。末尾仍以第一次真实观测 SHA 再核 source，不改 sys.version/sys.executable/ABI。
参数只记录 max(0,len(sys.argv)−1)，不读参数值、不外泄值、不作为数值输入。
首次源码身份来自完整实际文件；normal router 的 source intent 与 ROOT 正常字节回读负责绑定预期 SHA，不能把自报 SHA 本身当授权。

## 2. 原有计算和资源保持

仍是合成式(8)/(9)的固定有理算术，不调用连续 solver、真实 critic、模型、RNG 或网络，不创建子进程。
已知数用十进制字符串有理对；同 query/critic_checkpoint/objective 等十身份、缺失字段拒绝、null unknown 传播完全不变。
假设只是声明；conditional_tolerance_met 不认证这些声明，global_NDU_or_model_claim/owner_authorized 一直 false。
正常输出15件，最多16件；每件131072 B，累计业务原件1MiB，普通写入保留64KiB末尾余量。
内部共享20秒 checkpoint/alarm、总4096计数、保留Fraction1024 bit、输入256 bit都原字。
新正常 plan 的远端代码窗口为30秒；子进程 AS=256MiB、CPU soft/hard=10/12秒、FSIZE=1MiB、CORE=0。
只在正常 router 的独立 code-file 子进程施加上述限额；不得在持久 notebook/kernel 内直接调用本脚本或伪造版本来绕门。
源码要求真实 Linux/x86_64/CPython3.13.18及 /usr/bin/python3；平台或继承限额不匹配即拒绝，不扩大预算。
affinity 取原 allowed set 的第一个CPU、nice只降低调度优先级；记录真实结果，不宣称物理CPU/内存配额已证明。
1MiB业务 cap 不等于H/adapter独立日志cap；collect 同样 max-bytes=1048576，若连日志超过本次收件门，保留远端失败事实，不静默丢成员或自动扩额。
每件create-only/fsync/失败partial、manifest排除自身和report、pre-final成本及最终publication失败语义沿原合同。

## 3. 正常路由与新目录

沿已成功的 hepta-compute 正常 CLI，配置 host=rog，executable=/home/qian-qi/.local/bin/hepta-compute。
新 request-id 为 ndu-finite-ndu-residual-composer-colab-20261218-v1，不复用 continuous_signed 的请求或任何 unknown 作业。
CREATE_SOURCE 仅四个已支持字段，写 /home/qian-qi/ndu-finite-ndu-residual-composer-colab-20261218-v1.py，expected_version=absent。
normal plan 选择 provider=colab、account=qiqian、accelerator=cpu、timeout=30，并逐一声明15个artifact路径。
源码的 ROOT=Path.cwd()/finite_ndu_residual_originals_v1；cwd及源均须正常绝对路径，目录已存在时拒绝，不能覆盖前次原件。
plan先正常evaluate并核返回sourceSHA/资源/入口；旧Colab成功不代替本新plan准入。
execute / inspect / collect 使用同一request-id。只有ROOT启动；unknown先同ID正常inspect，terminal直接collect/release，不自行再派发。
外层H管理CLI分别90/600/90/300秒，这是plan/execute等待/inspect/collect通信窗口；不把它们解释为新增远端科学计算时间。
管理CLI的MemoryMax=256MiB、CPUQuota=100%、nice=5沿已用请求；这不是Colab有效cgroup额度的证明。
collect只读完整15个业务文件和normal logs，保持末尾report/manifest及任何失败前缀，完整性由实际返回决定。

## 4. 本次仍待观察

新normal plan/execute/collect、环境实际版本、15文件身份、10解析例/12拒绝和真实成本均未发生，本包不填预计结果。
当前 continuous_signed v2 的8解析例/到期宽区间事实只作为已观测环境及normal路由参考，没有被组合器消费为全局误差界。
即使本组合器将来passed，也只有固定算术/域门通过；真实uniform r/κ/β、边界、类差距和owner当前可行性仍须独立建立。
没有科学复跑、候选执行、AST、H调用或Git ref操作；本包仅正常Git原字保全与精确文本差分。
