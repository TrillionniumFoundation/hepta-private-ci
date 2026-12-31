# Schur local 单次入口 V1（仅准备，执行归 Root）

## 固定来源与范围

科学目录源于 commit 7dd45d79122ae19cdd0793598ee369973e0c912a；主源 run_schur_extension.py 为 41922 B / a6ee5d65428334f64036465bc46e5c5d44762a581bfe81193545609c11668826。原 SOURCE_FREEZE_V1.json 为 4696 B / 017ea2d51e1833d03d798545ecbaec3f750f837a98fedad1e784ec74970bff45。入口验证冻结表全部七件，四个 Python 源形成子进程来源核对表，前后字节一致。

输入是已有 AFFINE_RESULTS_ARCHIVE.zip，2765970 B / efad138bcaa85e86a703eaec5d858499de1b45a1a421741af83ee2e5f248f6aa。Root 已观察到本地副本位于研究目录的 exact_to_f32_actual_v1；路径与 Git 历史归档目录名不同不改变固定内容身份。不得重新求解旧 affine、重取模型或读取其它 NPZ。

本文件仅准备；科学、源码 import、资格与 Actions dispatch 均未在本交付执行。此次完整科学对象是六批 GA=E 与一次 Schur 三 RHS，最多七次新 solve。数学与原 caps 不变。

## 精确入口

将 local_once.py 与逐字保留的 run_once.py 放在独立源码目录。以 /usr/bin/python3 -I -B -S 调用 local_once.py，随后五参数依次为：

1. 已冻结的 joint_schur_actual_v1 科学目录绝对路径；
2. 上述已存在归档的绝对路径；
3. 新的 actual_local_v1 输出绝对路径（其父目录须存在，输出目录必须不存在）；
4. 本包 run_once.py 的绝对路径；
5. local_once.py 的 SHA256：21f8cee96f589df841a694fb9c498abcf0ddb6327c1aaba25968a54b1c98cce9。

run_once.py 为原已审 helper blob a5fd01b627d09663131d336c1a3cef1070dc48d5，21436 B / 17550ee59a0423347df4a20178f2e736dd38430b13600f90f19eaaa262ff9295。新入口逐字 pin 后以非 __main__ 模块加载，复用 supervise、wait4、读写身份门、verify_result 和 finalize；不调用其 GitHub main，不设置或伪造 GITHUB_*。原 helper 中 EXPECTED_BEFORE 不在该 local 路径使用。新 receipt/schema/route 记录 local_executor 和真实 Python 环境。

## 资源、终态与留存

原子进程 CPU450/460 秒、AS512 MiB、FSIZE24 MiB、NOFILE32、CORE0、单核与 nice≥15保持；science 自身 wall480 秒，supervisor 观察至500秒，失败后自有进程组 kill 与最多10秒 wait4。新父 AS768 MiB、FSIZE32 MiB、CORE0、550秒 alarm覆盖本地入口。仅一次 Popen，无自动重试。无柄启动异常保持 outcome unknown，不声称零执行。wait4 记录完整直接 scientific child，包括启动、序列化和退出；父 cutoff 明确不含最后 inventory、stdout 和外部留存，不能冒充全端到端总成本。

输出目录与文件 create-only。最多九项原始数据/日志加 ARTIFACT_MANIFEST 和 OUTER_RUN_RECEIPT，合计≤32 MiB。完整 witness 留在文件；stdout 输出完整 final/summary/receipt，不输出 witness 的大整数全文。科学允许 compatible 或 incompatible 的有证终态；同次元数据、输出字节与来源核验不新增数学 solve。

为不改已审 helper，ARTIFACT_MANIFEST 仍沿用 pft.schur.actions-artifacts.v1 格式，final_process_exit_and_artifact_upload_required 沿用字段。新 local receipt 明确该上传字段指 Root 后续 Library/Git 原始字节留存，绝不表示 Actions 已运行。Root 必须另观察父进程实际退出并保全全部原件；本入口不会自动上传或改 Git。

失败、partial trace、unknown 与实际成本永久保留。源码前后核验、最终文件写入或 stdout 失败仍可使整个入口失败；进程被不可捕获杀死或运行介质消失时不保证最终 receipt。不得重试未知或失败科学。旧 UNKNOWN 身份不被本任务修改。
