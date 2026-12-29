# 执行顺序、有限资源与输出

## 原 source/actual 前提

使用完整58b6 same-point source和完整2b7a sampler source，而非GC裁切依赖。历史真实安装路径为：

- same-point `/home/qian-qi/HeptaRuntimeTasks/ndu-encoder-gc-same-point-29c21622-v1r1/source_package`；模板不预填，root仍按当前完整MF核真实路径。
- sampler `/home/qian-qi/HeptaRuntimeTasks/ndu-input-only-categorical-29c21622-v1/source_package`。
- actualF可以是原08d V5，或独立544f fresh F；两者必须使用各自实际source root/成功normal/完整原件。

新root为 `/home/qian-qi/HeptaRuntimeTasks/ndu-lazy-full400-max2-29c21622-v1`，source在`source_package`。只源码安装使用交付`NORMAL_INSTALL_REQUEST.json`，不执行模型/codec/资格。

root填写本包两个actual模板之一：实际F所有原件、完整current_environment、checkpoint和三个已存在source root；显式execution_authorized、unit、唯一新key/output。模板没有未来PASS，不要求旧失败N1变成成功，也不从其失败前缀偷取新的状态作为已commit predecessor。此新资格自行完成其唯一root/common前缀和两步内部状态延续。

主首例模板固定action两词均全ff、event两词均0、text词0。因为每个CDF support严格正，此为预声明Vminus→Vminus→ASCII33路径；不是根据未来质量选动作，也不证明随机性。运行入口本身仍支持真实Stop/paid→Stop及OS词。root本轮可以只发这个两paid例；本包不自动跑三case矩阵，也不要求重跑原N1。

metadata入口保留原 `BUILD_BINDING.py --source-root <new/source_package> --source-sha <newMF> --actual-inputs <root真实JSON> --python <原V4共享venv/bin/python> --metadata-output <newdir> --run-output <newdir>`。它只序列化metadata；之后root审阅其完整NORMAL_REQUEST并独占一次实际派发。科学runner独立重验全来源，旧template/key/normal不能冒作新执行。

## 有限资源保持原 envelope

work900s、close180s、absolute1080s、外层normal1140s，CPU soft/hard840/900s，AS3GiB，单CPU。work超时先锁存并武装原绝对closing，再抛错；closing hard `_exit124`不会再给宽限。源安装单独120work/30close/150abs/180normal，CPU90/120、内部AS256MiB/外H512MiB，不含数值。

typed captures≤1024，证据文件<12000，unique raw≤1GiB，evidence≤1GiB且正常保留64MiB收尾，sidefiles≤192MiB/2048件，单件≤96MiB，sampler≤16MiB/600records，ZIP≤2GiB，运行前盘余≥4GiB。增加的第二步实际工作纳入同硬上限；这些是拒绝/失败条件，不是已经测得的成功或峰值。一次旧N1已出现真实失败，不能据静态计数保证本新profile运行成功。

新增状态快照是每paid一次，至多3个current snapshot，不合成全部8 child或任意深树。每次完整原typed保全和最终全档读回仍真实执行，没有绕过readback成本。跨capture重复内容由原Store的原CAS规则处理，本包未引入新的缓存/放宽alias验证。为保持当前任务范围，cached-FULL94优化不自动合入这里。

`PROCESS.json.observed_stages_including_IO_and_retention`记录源码/环境、F全读回和packet、checkpoint、真实max2/codec阶段，包含阶段内I/O；不能将其标为纯算子CPU。source、sampler、copy、hash/ZIP和旧/新F费用分栏。不会用静态2-step操作数宣称性能收益。

## 完整输出与下一owner边界

首批小件为output的`RECEIPT.json`、`ARCHIVE_REPORT.json`；`run/RESULT.json`仅工作成功时存在，`run/PROCESS.json`说明完整异常与资源。`run/evidence/INDEX.json`及全部图含：初始snapshot0、至多snapshot1/2、每次decision前驱ACK、实际critic/action/event、物理trace、carrier、完整flow、最终state/raw/output/cache、codec与账。`run/SAMPLER_INDEX.json`指向全部原词/严格CDF返回。全`ORIGINALS.zip`按原CRC/SHA/EOF逐成员核验。

本地续步没有外部journal写入、Agentd prepared token或generation/fence。未来Rust owner适配仍必须在prepare中只计算、在canonical currentness/deadline后一次commit，并将真实committed predecessor作为下一调用入口；不能把本地snapshot ACK直接当产品commit。本包已经实现这次调用内部的真实两步state链，不伪装完成该外部生命周期。
