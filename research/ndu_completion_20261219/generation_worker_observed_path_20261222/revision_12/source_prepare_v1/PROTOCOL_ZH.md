# v12 固定63项准备器：以已实际成功 v11 为父的最小后继

本包只把已冻结 v12 的63份源字节写入独立新目录。父代码为65a176ccc0cd32fa82eb861518194f2fc9dfe59d（15967 B / bc9997ec7205d3b71a3d9b2c9fe6b05f4132c25ea398b894577efaeff14a2dfd），正常发布 ac248bd5c0d3793c13059e3763b7a2d12c347aba。
父物化实际成功由4bcefd38c86571bf6b1514aa0ebd329d9a1746c8的完整 ROOT_REVIEW.json 记录：H 1a2ae10d057-d253-27f75，63源/1931525 B；本次作者读取该固定审阅原件，不冒称另读了父完整 RESULT。
v11 的后续 worker 实际仍是0用例失败；新准备器不更改该事实，也不把旧准备成功当 v12 或原40项通过。所有 v12实际字段仍null。

## 两个准备文件与固定来源

Root只需在 /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v12/source_prepare_v1 新建两个完整准备文件。
materialize_sources.py：15967 B / de4f9d19c4e9344a8a63f993cd3fc2b0a312d033803868079700e616461eddb2，blob cfd36e79606efad0d1eaeb763300678c01e7d39e，288行。
SOURCE_BUNDLE.json：252404 B / a71fc565f041d9bf2bec8c383a5e4c8f07e8204bf39a2668a6954a829a3db727，blob d3d4dc403b333b9a03cae435cf34fd93e88ccbf2，76行。
解释器仍为 /usr/bin/python3.14，7477160 B / 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41，使用原 -I -S -B 与首末完整字节/metadata核对。
bundle保存原 v12 MATERIALIZATION_MAP.json 完整43117字节，并验证其 ef9c5bc6aa970b8745ed576401a2e05703bc1c14fcf149b72b813a709eee6ca4；全部63成员身份和次序逐项相接。
11个新版本原文内联，共176046 B；52个不变原件仅读取 v11/source_v1 的准确原路径，共1769710 B。完整52路径、bytes/SHA/blob及正常ref均在REQUEST中。
最大成员仍为 DEPENDENCY_PLAN.json 845871 B；不复制任何依赖/cache/checkout/target，也不写真实transport AUTH。
HOST_RUNTIME_EPOCH.json属于11个新版本，new_root精确为v12，不能再次把旧v10计划当可复用文本。
目标完整63项/1945756 B，与冻结 cf8bae82b8a42b4fbe4f3c9e02a07a936359dfe4 / 5bc5c5fb7afa0d7bf7fe854b9a5a03d73e651626978d84b424e944cf3ecbebb7 完全相同；本包不改变v12运行源、freeze、40例或10命令。

## 精确差量与有限费用

相对实际父源码仅6 hunks +17/−17：current ROOT、readonly OLD_SOURCE、map/bundle身份、52/11计数及版本标记。8个原IO/路径helper、完整创建/库存/收尾段和全部数值帽逐字不变。
新TARGET=/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v12/source_v1，报告OUTPUT=/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v12/source_prepare_result_v1；两目录必须不存在。ROOT/PREP可由Root先建。
原O_EXCL/O_NOFOLLOW、nlink=1、全SHA、首末metadata、完整63库存、逐写fsync和回读保持；源码0644，报告0600，目录0700。已有目标或读写错误不会覆盖/删除/重试。
55个固定输入（52旧源+准备2+解释器1）首末110读；63目标即时/最终126读；两报告回读后正常238次打开。晚期失败报告再读最多239次，原帽240。
单次返回完整请求再EOF时分别476/478次os.read；原512调用帽逐次预约，真实短读不能保证成功。正常四次目录fsync，原帽8。
报告前返回22921994 B、预约22922230 B；含最大RESULT和小manifest的正常预约23971064 B；再加最大晚错报告为25019641 B，均低于原32MiB。
目标写1945756 B；加最大RESULT、256 B manifest和1MiB晚错报告，写预约4043164 B，低于原4MiB。原创建尝试66、os.write128、单源码/报告1MiB保持。
H60s/工作45s/收尾55s、128MiB、CPU100全部保持。时间/短IO/权限/存储不足仍可能真实失败，首错与已创建前缀原样保留；晚错输出仍受同一剩余额度。
固定源与目标首末观察不是全局原子快照或无writer证明；stdlib导入不扩称完整科学运行库资格。

## 独立验收边界

Root先正常发表并全文核两准备文件，之后唯一新物化H。旧v11 prepare H不可重跑。
只有新H真实0且完整/持久/终态/双EOF、RESULT.passed、63目标和55输入首末同、全部1945756字节与冻结同，才完成本次准备。
worker原40/10请求独立；本脚本不parse/import/compile/exec任何候选，不运行模型、AD、Cargo或测试，不派发后续H。
本次作者仅做固定Git原文读取、纯JS文本/字节差分和不可变blob完整回读。0H/宿主写/ref/候选执行。
