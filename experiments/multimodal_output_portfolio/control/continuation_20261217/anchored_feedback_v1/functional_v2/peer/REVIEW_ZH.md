# Anchored functional v2：独立静态追加审阅

结论：未发现阻止 ROOT 按冻结新管理身份进行一次固定功能调用的静态问题。本结论只覆盖 runner、INPUT、PROCESS、CONTROL_DELTA 四件；不把源码审阅写成运行通过，不声称新 CPU5 会消除停滞。

## 已读与完整身份

已全文读 runner 214 内容行（Git 62f41afc4cc90e43a7bde7173563674a369c0afc，10199 B）、INPUT be1bb8ce7e4ad86171e8e2b0cdaedf7f60f2a5f5、PROCESS f75fe2ba33309767fab1e730503833bdf51d73e6 和 delta a5039634a66d224bc0f71e4a8e150bb6015e17f5。四件均正常 Git 全文读取并独立重算 bytes/SHA256/Git 身份。

逐项反向替换全部七组声明（取消 timer 的替换有两处），整个 runner 与旧 8b9e48118c574dfedc4cd0860336d3ccc77b659b 逐字相等。INPUT 的完整递归差异仅 runner 的三个身份字段及 affinity 的 0→5；PROCESS 的完整差异仅新 namespace、派生身份、affinity 和明确保留首次失败/当前观察的追加记录。详细原字段列表保存在 METADATA.json。

原完整十八件静态 peer 279e327621f55fb5a45ae68afb479132061541b0 保留。kernel da83ea30476329cf4bb751005b7e6295ee08c425、最终 tests 772ff7b10c30a37dfdcab285afa2d0421d446490、全部14项菜单、8次合成 autograd、2次有限差分及所有功能断言没有改变。

## 控制流与预算

新增 faulthandler 使用标准库，15秒一次 traceback，不重放请求、不退出进程、不改变模型数据；成功和可捕获 Exception 分支都在关闭原20秒 ITIMER 后取消 traceback timer。三个 stderr 标记分别在 Torch import 前、import 后、固定请求前，读取 process_time/monotonic；无候选分数反馈、额外前向或 VJP。

CPU5 与 INPUT 和 PROCESS 一致，仍单核、100%配额、nice15；工作10 CPU秒/20 wall秒、RLIMIT 12/13、服务30 wall秒、1 GiB/swap0和线程配置原值。新增观测消耗属于原预算，没有增加独立执行额度。实际 cgroup/CPU5 载体的配置和终态仍由 ROOT 独立验收，本追加审阅不替代该实地门。

## 精确保留的失败边界

faulthandler 注册位于 try 前，因此注册本身若失败，不能保证发布 runner FAILURE；外层硬终止或发布阶段异常也不保证四件正常输出。这与“可能保留诊断前缀”相容，不能将缺失 traceback 解释为未进入某代码段。timer 取消不会撤回已写到 stderr 的 traceback。15秒 traceback 的有无、单次采样和三个 marker 仅用于定位观察边界，均不是确定导入死锁、CPU竞争或 I/O 根因的证明。

PROCESS 明确保留原 job 1a29715d2a6-d253-26b4 的 timeout 与仅 ADMISSION 前缀，并将后续 CPU0/CPU5 采样限定为新调度选择依据。此处首次运行数字仅核对冻结控制文档与 ROOT 提供的记录，没有再次读取远端日志或重跑旧作业。

只进行了字符串反向重建、JSON 字段比较和内容 hash；未 import/AST/compile/执行 runner、Torch、功能测试、H 或项目代码，未移动 ref。
