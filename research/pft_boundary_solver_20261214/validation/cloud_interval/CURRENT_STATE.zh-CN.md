# 严格区间参考：原控制面恢复与独立fallback

冻结科学inner为66,243B、SHA256 `3952d7d751587d9a103fc77b37a98a2f21705f95ef6d0bf35f564cfbfb487a10`，运输outer为93,188B、SHA256 `9486ad064b846558c7fa5a28675218697dd888de689ec2382d672a6f9d3e588b`。科学协议、7个固定算例、40个Fraction四则核对、6个有理exp包含检查没有因控制故障改变。

## 原request没有provider执行

原scientific request为`pft-interval-oracle-cpu-20261214-27970-v1`，account identity SHA256为`1fd6411625081413fdab90518e3636ba9e9a830c41208aa895d13a3167f42ca9`。原controller `1a274fcf5ff-10ced-199dc`返回launch_unknown；完全相同key/argv/timeout的重试返回reused=true、retried_launch=false，并未重启。

恢复前保存了三组原始证据：原远端job目录不存在；原systemd unit为not-found/inactive/dead且MainPID=0；官方科学request仍PLANNED、effects={}、adapter_job_id=null。新控制面恢复操作继续同一科学request/source/account，且执行前再次官方inspect确认无执行意图，未绕过dispatcher和租约检查。该操作的execute随后在等待账户文件锁120.127秒后返回ACCOUNT_OR_REQUEST_BUSY，未创建provider effect。

只读/proc/locks、comm和cgroup核查定位到另一个用户流程持锁。没有读取其cmdline/environment，没有取消、发信号或修改锁。其durable status随后自行变为succeeded。重读原账户锁为空后，官方inspect仍显示PLANNED/effects={}；正规execute随即把长时间未执行的原plan标记为EXPIRED，事件为unexecuted_plan_expired，仍无adapter job或provider effects。这是原科学request的明确未执行终态，不是云科学失败，也不是云验证成功。

官方`process_retire_unobserved`以原完整request digest锁定原launch identity，返回retired_unobserved、future_original_launch_fenced=true。它明确保留historical_execution_outcome=unknown，不回写过去、不回滚business effects；本轮科学无provider执行的判断来自上述独立request/进程证据，不来自retirement工具假定。相关原始回执全部保留于本目录。

## 独立fallback

获得授权后，使用已完成peer且资源已释放的另一个Colab identity `ad812df8ce0e1564a43d5ce91cb722553bf080b4934e844cecbb7d5a0adfef01`。先再次官方inspect验证原request为EXPIRED/effects={}/无adapter，再新鲜evaluate该身份，取得ready=true、blockers=[]。不改变原account绑定，不修改原科学source，不重置原lease。

独立fallback scientific request为`pft-interval-oracle-cpu-fallback-20261214-27970-v1`，controller `1a275198f76-10ced-19b4d`，key `pft-interval-expired-fallback-fresh-colab-20261214-v1`。同一冻结outer被重新校验后用于新计划。fresh evaluate30.273秒、plan19.039秒均成功，计划后在同一控制进程立即进入execute。原EXPIRED request及控制面历史不被替代或标为成功。

## fallback已实际完成并全量回收

fallback的adapter job为`c36623ea-3855-4804-aaba-9f925c62c1d7`。execute85.774354秒、inspect6.278263秒、collect19.584284秒，最终正式COLLECTED，provider succeeded；allocate/bind/submit_local/run/release均confirmed，官方事件complete_and_resources_reconciled已记录。controller亦为exit0、durable succeeded；没有保留本次fallback的在跑云任务。

实际ZIP为88,833B，SHA256 `730e87f519938c32e82373e706475dc8b8a5ea9632be218c89f8b9361278768b`；3个provider artifact、16个ZIP成员逐一bytes/SHA256核对通过。两段ZIP读取固定同一version，拼接后再次核完整hash；原empty validation stderr亦在ZIP内完整验证。原inner/outer源码hash与冻结协议完全一致，未替换本地源或本地结果。

原科学结果位于`fallback/extracted/interval/results.cloud.json`，61,710B，SHA256 `f0fcefab79a98a87cd371e71f5ac1b03a1e267dd16f5a0bd219cab6a0346e0fe`，passed=true，9个criteria均true。实际case_count为7，cases长度也为7；运输summary的counts=null只是未映射该字段，不能被读成0例。author独立读回25项检查全过，见`fallback/INDEPENDENT_CLOUD_REVIEW.json`；没有重跑oracle或调整门槛。两个HCSN kernel hex随NumPy版本存在末位差异，对应总界略有不同，原严格门仍通过，差异按原记录保留。

云环境为Python3.13.18、NumPy2.4.6、mpmath1.3.0；gradual-underflow guard通过。核心资格wall1.808317571秒，运输外层包含worker2.465032126秒，均与控制CLI时长分列。严格性依据冻结区间/Fraction证明及原算例记录，不把高精度诊断值或浮点余量冒称严格界。
