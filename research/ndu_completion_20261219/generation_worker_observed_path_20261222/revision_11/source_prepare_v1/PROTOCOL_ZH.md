# v11 固定63项源的批量物化增量

本包复用已审 fixed32 materialize_sources.py（d47400df0a6cfb9407bf97558e26f600a4b9aaa3）的单进程 stdlib 读写/收尾流程，仅改变固定来源、数量、相应 IO 帽与新源模式。
父32项实际成功来自 d334e716d85957cbaf4927d708cd606496bf0842；它不是新63项实际通过。
新脚本288行；9 hunks +53/−26 可双向逐字重构。候选未运行。

## 输入与目标

Root仅需正常发表、create-only 写入并完整核对两个准备文件：
/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v11/source_prepare_v1/materialize_sources.py，15967 B，bc9997ec7205d3b71a3d9b2c9fe6b05f4132c25ea398b894577efaeff14a2dfd。
/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v11/source_prepare_v1/SOURCE_BUNDLE.json，275037 B，94fb4e4fb077f8fb1b4b4afeff237995a10ed49add7c0d141560116581023f35。
固定解释器 /usr/bin/python3.14 原 7477160 B /52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41，首末全原字节与metadata核对。
bundle 保存原 MATERIALIZATION_MAP.json 完整42776字节和SHA，列全部63名字、目标、bytes/SHA/blob。
其中12新项含完整UTF8文本，共197870 B；其余51项只给原 v10/source_v1/<relative> 的固定绝对路径，共1733655 B。
REQUEST逐项列这51个具体路径与原normal-ref来源；全部在创建目标前全读，收尾再全读SHA和metadata。
最大是 DEPENDENCY_PLAN.json 845871 B；不复制或写任何 Cargo checkout、依赖 cache、target 或历史证据。

目标是 /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v11/source_v1，完整63文件/1931525 B，与已经冻结v11 map/freeze逐字相同。
脚本和报告留在 source_prepare_v1 与 source_prepare_result_v1，不加入这63项，不修改v11 freeze。
ROOT/PREP由Root预建；source_v1和source_prepare_result_v1必须不存在，exist_ok=false，已有者拒绝且不删除。
新源码 O_EXCL|O_NOFOLLOW 创建，并仅对新fd设0644以符合原map的mode420；报告0600、目录0700。
每次写入保留原write/fsync/完整readback，再全目标末读与完整63名字库存。额外文件/链接/特殊文件/目录均拒绝。
创建途中失败保留所有已创建内容、读写前缀、首错和末检错误，没有rename覆盖、rollback或自动重试。

## 有限费用

沿父 H60s/工作45s/收尾55s、128MiB、CPU100；这些只是在Root将来实际执行时的上限。
显式读32MiB/单文件8MiB保持；实际open80→240、os.read256→512，逐调用预约后执行。
写累计2→4MiB、创建尝试35→66、单源码64KiB→1MiB；原os.write128/报告1MiB/目录fsync8保持。
正常输入54个（准备2＋解释器1＋旧原件51），首末108读；63目标即时与最终126读；两报告回读后236 opens。
完整请求返回数据再EOF时需472次os.read；真实短读仍由512帽限制，不能以正常数量承诺成功。
报告前返回22866688 B，预约22866922 B；加RESULT最多1MiB及固定小manifest后仍低于32MiB。
全部目标加最大RESULT、manifest及一个最大晚期失败报告的写预约上界4028933 B，小于4MiB。
目录库存、全部原件SHA及首末metadata只提供本次明确观察；不声称外部并发写者不存在或全局原子快照。
stdlib的隐式导入不冒充完整科学运行库资格，目标候选源码不parse/import/compile/exec。

## 与真实验证的边界

v11源码包31件、原40项/10命令及1800/1680/1760s等预算均不变；本准备H不启动验证H。
observed_path_tests.rs的6810字节只作为v11候选source复制。原warm checkout仍需原worker阶段核6776并应用唯一+34字节；物化器不触碰它。
r3实际成功不会使v11测试自动通过；原v10失败、历史group_absent=false、未知cwd与完整cache末门继续保留。
Root只有在真实准备H零、完整双EOF与63源首末完全相同时，才可继续独立已冻结worker请求。
作者只做固定Git读取、纯JS文本/字节差分和不可变blob全文回读；0H、0宿主写、0ref、0模型/AD。
