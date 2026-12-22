# 512 对照的计算路由

采用原 ROG 数值环境，经 HeptaRuntime H process_start 调度。本地 /tmp 只承载源码、审查和工件处理，不是本次科学计算的备用host。

本次比较新F64矩阵与旧保存输出的逐字/argmax差异。旧生产者有完整稳定profile：ROG CPython3.14.4、实际解释器与映射库SHA、相同thread/device环境、CPU0亲和、-I -S、Python标量乘积和math.fsum。新程序开始和结束必须严格吻合9a53c44c…的完整稳定元组；记录包含原字profile及来源SHA。

普通Colab/Kaggle会话同为binary64，也不自动具有同一Python、libm、映像与执行细节。直接替换会同时改变读出参数和数值生产者。云端替代需另立明确epoch，并预算匹配的基线重算或证明，不能放宽本协议profile。这里没有宣称云平台不可用，也不新分配、登录、安装或附着未知owner会话。

用户优先使用HeptaRuntime Colab/Kaggle的要求仍适用于合适的后续大型计算。这一事件仅新增512次7×7小读出，固定10秒CPU、20秒模块guard、30秒supervisor、256MiB、2MiB逻辑输出，无新encoder、神经尾部、Actor、DP、fit、native或GPU。原小读出事件约0.48秒CPU只是历史记录，不是新事件的实际消耗或完成承诺。

三个准备job只逐字复制34个固定输入和未执行源码，均durable exit0；最后观察尚无output目录。这不表示当前live ROG已经通过新程序的profile门。原552 FAILED和所有既有UNKNOWN保持原状态，不被此事件替代、重试或关闭。科学执行仅由单独根批准和冻结协议授权。

