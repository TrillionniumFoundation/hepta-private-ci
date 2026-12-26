# 唯一首次 objective / terminal / bank 资格 v2

这是 source-only 执行说明。固定矩阵47科学组和共享格式的8个新纯存储组都尚未在此包执行。root 逐字审查、发表完整 source/executor 并给真实 PUBLICATION 收据后，才可启动一次正常已授权 ROG process。不得在旧39任务身份上替换源码，也不把旧25/28/10视为本包实际完成。

## 固定入口

目录采用全新 owned 根：
`/home/qian-qi/work/ndu-natural400-objective-bank-qualification-29c21622-20261226-v2/`。
其中 `frozen_source/` 含 SOURCE_MANIFEST 的全部成员及 `execution/`；所有源原字，既有原始 bank 只读。

实际 normal h process：
- executable: `/usr/bin/python3.14`
- args: `-I -S -B frozen_source/execution/supervise.py --commit PUBLISHED_COMMIT --executor-manifest EXECUTOR_MANIFEST_SHA --publication ROOT_ACTUAL_PUBLICATION.json --bank-root ORIGINAL_OWNED_BANK_ROOT --output first_qualification_v2`
- cwd: 上述 owned 根；command 中路径必须替换成核实的绝对路径，不把本文符号当值。
- stable key: `ndu-natural400-objective-bank-47-first-29c21622-20261226-v2`。
- timeout_seconds1920、CPUquota100%、memory4GiB、nice15。
- 不使用 shell，不修改全局环境，不申请或冒称 Colab/Kaggle。
- output 必须不存在；若存在或原进程 unknown，只观察该原 job，绝不换名重试。

outer 只用标准库，实际 child 为 `-I -B`，必须保留正常 site 以加载已锁 NumPy，不能带 `-S`。四线程变量 OMP_NUM_THREADS、OPENBLAS_NUM_THREADS、MKL_NUM_THREADS、NUMEXPR_NUM_THREADS 均1，PYTHONDONTWRITEBYTECODE=1；一个实际 affinity，nice15。Python、NumPy、映射库及前后源完整 hash 均保存。

## 完整边界

work1200秒包括 admission/import、8新存储组、fixture、全部47组实际调用和完整原件 readback，不是强制等待。CPU1470/1500秒，AS3GiB；child wait1560，outer1800，normal operator1920。原件 Store3GiB、单帧有界，science ZIP4GiB、outer ZIP8GiB，预检可用磁盘20GiB。所有ZIP用ZIP_STORED；不靠压缩假设，也不截断原件。新格式不会升高这些资源上限。

顺序：source/publication/环境准入 → 新格式纯存储资格 → A连续目标 → B实际输出与有限pair → C两完整观察split、两个完整生成、再targets → typed原件 readback → source/environment复核 →独立 Meter.finish 和 Store.close →完整manifest/ZIP。完整返回在任何断言前保全，不能以一条摘要替代大数组/bytes/Fraction。

A/B来自冻结合成输入，没有自然数据。C会读取原16自然bank及目标；只有在实际 source gate 通过、normal资源可用、root授权此完整任务后才执行。保全产物含私有观察/目标/encoder来源，完整包留原owned目录和私有Library，公开Git只发表经审核的匿名结果、必要源与原档 locator/hash；不得直接公开这些 raw 文件。

## 终态与失败

一个已返回失败也计实际调用/CPU。首拒绝、超时、序列化/部分帧、close或归档失败均保留原前缀与异常，停止本版本科学；没有自动重试、补齐矩阵、调h/tol或删失败项。fullchain v1的独立首失败仍单独保存。

outer exit0、实际 normal h terminal succeeded、stdout/stderr complete/durable/no-truncation、完整 ZIP/成员 SHA 与 source/environment 连续性都要核对。源码中的 expected 数量不能代替 ACTUAL_COUNTS；null/未返回不能猜为0。任何成功只表示该47组有限接口资格，不表示训练收益、自然泛化、纯HIA或Rust full400执行。

## 封口修订边界

旧47候选未执行；新v2仅修共享Meter.finish的整数键出口并更新来源/执行身份，数值Python、五个存储模块、47矩阵、8纯存储组与全部限额逐字或逐值不变。fullchain v2实际数值返回完整但最终封口失败，整体FAILED永久保留。root须先核新四组finalizer实际资格和旧完整结果的独立只读审计，再授权本v2唯一首次47；本源包不捏造上游成功回执。原矩阵返回schema仍v1，新的执行source manifest及此execution_revision=2明确区分修订。
