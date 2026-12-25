# v13 固定64项源准备器

本包继承 v12 已实际成功的 fixed63 准备器。完整父源 cfd36e79606efad0d1eaeb763300678c01e7d39e，15967 B / de4f9d19c4e9344a8a63f993cd3fc2b0a312d033803868079700e616461eddb2；正常发表 fca03e767b0811ccdb45298b0b2abd2150cda34f。本次全文读父代码和bundle，并核正常ref代码相同。
父准备H 1a2ae40e3e0-d253-284c8、digest 32342660f5507d5ce9473a59b2906c169066ec9ec190132c6231bb626f529f44 的固定ROOT_REVIEW记录整数0/完整持久终态/双EOF。作者全文读取该852 B审阅原件，不冒称另读父291779 B完整RESULT。
v12后续worker仍真实失败：六项profile通过、compile101，其余34未运行。源准备成功不等于worker40通过；全部旧源和失败保留。

## 两个输入与固定目标

Root在 /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v13/source_prepare_v1 写入两个完整准备文件。
materialize_sources.py：16006 B / 0204aa592c2c16a4a9f9c6e720b42b16051aead5f9e2515714436cb618fad58d，blob 76158e740898bdbda1e951c02b5fc324b906f1a3，288行。
SOURCE_BUNDLE.json：302527 B / 12219c608c25f7ab559de447ee76166d50420dcbfb1514e240996e4fa605dd34，blob 8eea37a91d964e5460e4ee49578376aea8c05009，77行。
原 /usr/bin/python3.14 的7477160 B / 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41、-I -S -B和首末完整身份保持。
bundle保存43672字节完整v13 map（f697d40dc4cd941fa89a0fad27243dab8e15e152ff2ab201d806255e05fd6cd1），输出64项/1981884 B。
51项从 /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v12/source_v1 准确固定路径读取，共1759346 B；其pin已与正常ref全文及v12实际source_before/after核同。13项新版本内联，共222538 B。
最大成员DEPENDENCY_PLAN.json仍845871 B。HOST_RUNTIME_EPOCH属于新v13内联；split fixture独立内联，原audio fixture/AUDIO_OVERLAY仍原字复用。
目标仅 /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v13/source_v1；报告仅 /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v13/source_prepare_result_v1。两目录必须不存在；ROOT/PREP可由Root先建。
64项精确等于已冻 ad8ddfe3b25aa3652209f085067310855205c5eb / d71732369bb342fe826b62080fb29335fe546241a28926d2480d06eb6a63f242。不改变worker源、AUTH模板、原40例/10命令，不复制依赖/cache/checkout/target，不写transport AUTH。

## 差量和原有上限

仅8 hunks +24/−24：ROOT/OLD_SOURCE、版本/map/bundle身份、51/13计数、新增唯一fixture名字及63→64精确库存。8个IO/路径helper逐字不变。
创建/收尾段除精确库存计数外原字保留；O_EXCL/O_NOFOLLOW、nlink=1、逐文件fsync、完整回读、输入输出首末SHA/metadata均保持。源0644、报告0600、目录0700。
54输入首末108读，加64目标即时/最终128读，共236报告前打开；正常两报告后238，含失败报告的保守上界239，原帽240。
每次完整返回后EOF时正常476次read、含失败报告保守478，原512调用帽逐次预约；真实短读仍可耗尽原帽。
报告前返回23073846 B/预约23074082 B；含最大1MiB RESULT和256 B manifest正常预约24122916 B；再含最大失败报告的保守包络25171493 B，低于32MiB。
正常写3030716 B；三报告保守字节包络4079292 B，低于4MiB。正常目录fsync4次，原帽8。
写入尝试仍66：64目标+RESULT+MANIFEST恰好用完。若两个报告写完后发生晚错，第三份FINALIZATION_FAILED.json会在打开前受原帽拒绝；未改except把failure_output_error连同原first_error/final_errors/IO写stdout，由H保留，不能声称第三文件必定存在。
更早失败若有剩余额度可写失败文件。原128次write、单文件1MiB、总写4MiB保持；已创建前缀不删除/覆盖/重试。
H60s/工作45s/收尾55s、128MiB、CPU100全部保持。库存64是固定目标数量，不增加IO数值帽。
首末观察不是全局原子快照或无writer证明；固定stdlib解释器检查不扩称703运行库或科学执行资格。

## 独立验收

Root正常发表并全文核两输入后，才派唯一新准备H；原v12 prepare不可重跑。
只有新H整数0/完整持久终态/双EOF、RESULT.passed、64项完整库存、54输入与64目标首末相同、总1981884 B与freeze相同，才完成本次源准备。
晚期错误仍失败，即使某报告已写或目录已齐；Root同时核真实H和stdout，不单凭passed字段。
本脚本不parse/import/compile/execute候选，不运行模型、AD、Cargo、测试或后续worker；新准备和新40项actual均null。
作者仅Git只读、文本/字节核对及不可变blob全文回读；0H/宿主写/ref/候选执行。
