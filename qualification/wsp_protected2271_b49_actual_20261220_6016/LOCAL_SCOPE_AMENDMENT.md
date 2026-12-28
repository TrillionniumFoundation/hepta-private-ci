# Protected2271 唯一本地封套修订（未执行）

科学worker、原16输入、N24/80位外向包含、eta=.5/mu=2^-16、2271/7515、99变量4690行、最多一次LP及一个F32候选、零模型/训练/DP全部保持原SHA。
此次问题从未进行云plan/execute。正常Colab private-input接口存在且输入合格，但本轮尚未完成private-stage全链资格，原两个unknown不动；不会将本次记作Colab结果或unknown换平台重跑。

沿用已实际完成paired2288的资源封套，bootstrap保留raw三引号并在准备时对解码原文静态compile。科学源码导入前CPU45/46、wall60、AS1GiB、FSIZE4MiB、NOFILE64、CORE0、affinity1、nice15；父封套spawn后另限10/11CPU和512MiB，不声称aggregate硬隔离。仅一个child；意图、Popen、exit/stopped/timeout分开。

输出固定普通/tmp任务目录；workspace先create-only durable claim，实际启动和最终封套终态另写入小型持久文件。/tmp消失不会移除durable claim，不据此再开同科学任务。源码与16输入仍在workspace、完整Library副本已保存。输出地点变动不改变科学core。输出空间准备门要求/tmp至少32MiB可用；这不是quota修改。

仅find_spec确认现存numpy/scipy/threadpoolctl路径，没有import这些包、安装依赖、执行helper、区间、模型或LP。全部source AST及嵌入bootstrap compile-only。若任何科学终态unknown/失败，追原身份并保留，不重试，不恢复/覆盖已有claim。root完整审阅与唯一admission仍是执行前门。

静态v2仅修正缺失status的失败封套写入及core alias summary体积；v1未执行。core v2数学与12数据不变。执行/tmp根和workspace durable claim保持同一科学身份，不因此获得第二次机会。
