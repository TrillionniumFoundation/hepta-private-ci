# 关闭期不可吞掉的截止

这是独立新载体修订，不更改 c886 的科学源、保存读回器或任何数学合同。旧 c7fd 保留完整source-only身份，没有被覆盖，也不因新修正追认为可运行的旧actual。

旧版工作期和关闭期共用抛`TimeoutError`的SIGALRM handler。关闭期的prefix-preservation异常捕获会将这次alarm记入错误后继续执行state保存；一次性alarm已经耗尽，没有重新设定，因此源码层面的590秒关闭期限不是不可越过的硬截止。平台600秒仍存在，但不能拿平台总限额替代自己声明的590秒合同。

新版本仅在进入finally时切换到`hard_close_alarm`。工作阶段依然抛异常，允许走正常保全；关闭阶段先尝试kill尚存的自身子进程组，再在finally中`os._exit(124)`，不进入Python异常传播。任何`except Exception`、`except BaseException`或普通finally都不能吞掉此退出。handler不做等待、封包或新增工作。

两子进程仍受共同绝对`start+560`工作deadline，关闭alarm仍设置为`min(30, start+590-now)`，不存在额外延长。数学285秒/reader265秒相对上限、CPU270/280、AS512 MiB、正式public600合同全部不变。另用新的v1r1 namespace及operation key，保留旧请求身份。

hard-close发生时，完整bundle或state可能尚未写完；此时只保证此前已经fsync的前缀以及平台保存的实际日志。后续collect必须如实报告缺失或不完整产物，不能制造一份完整失败档或将退出124记为成功。最终runtime释放仍由任务所有者使用正式collect闭合。

本修订仅进行逐字差分、AST与封包，未运行handler、science、reader或任何Colab任务。该说明是条件性的源码控制流证明，不是新实际终态。
