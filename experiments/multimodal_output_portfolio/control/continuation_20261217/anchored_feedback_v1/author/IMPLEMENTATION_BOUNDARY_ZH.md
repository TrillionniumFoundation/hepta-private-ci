# 最小实现与后继预算

已静态实现feedback kernel、287行真实图接口、14合成请求和有界功能runner。功能包不导入真实graph；10 CPU/20 wall工作帽，12/13 CPU发布软硬帽，30 wall进程帽，CPU0/nice15、1GiB实际cgroup/swap0。没有随机菜单、GPU或额外gradcheck。

真实后继至少有原8 train图：608 heads、72 policy、64 advance、584叶代理；48 native VJP即39701904 F32 words/158807616B；48 feedback references、288 backward；720 bin means、501760第一步raw样本；mask后的48norm/scale、2304新G^TB；theta_bar相对theta0的exact半径；有限LP；三个完整F32 checkpoint和24树/1824 heads-codecs/288实际quality位置。

上述是静态计费而非性能实测。旧180CPU/250wall、1GiB/单核预算不会因本包自动增加。完整新driver/INPUT冻结时ROOT必须明确实际预算；超时保留prefix，不减少菜单或自动重跑。可先在独立有穷任务保存fresh梯度，再由独立数据任务消费，但不能据分段准备写成一次科学已闭合。

本包尚无full-pipeline driver，不准据此派发真实gradient或candidate。开始前仍需具体锚点来源、剩余rho、48保存合同、新矩阵/系数接收和所有无thetaF失败出口。合成功能成功不能替代这些工作。
