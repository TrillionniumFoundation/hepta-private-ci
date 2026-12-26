# Joint resource-only v2：先四组保全门，再单独授权新训练

源码根：/home/qian-qi/work/ndu-natural400-joint-one-update-29c21622-20261226-v2/frozen_source。
与原 v1 独立；原 source53bc、job1a2b17e8166-d253-2de63、FAILED 和完整 6,523,148,808 B 原 ZIP 均不变。
此文件是固定计划，不授权自行运行。完整 science/executor 发表与实际 publication receipt 必须先由 root 提供。

## 固定四组纯容量资格

normal operator 使用 /usr/bin/python3.14 -I -B <source>/qualify_capacity.py
 --source-manifest <本包实际SOURCE_MANIFEST SHA256>
 --executor-manifest <本包实际EXECUTOR_MANIFEST SHA256>
 --commit <实际完整发表commit>
 --publication <实际完整发表回执>
 --output <work根>/first_capacity_v2

cwd=<work根>；四线程变量 OMP_NUM_THREADS/OPENBLAS_NUM_THREADS/MKL_NUM_THREADS/NUMEXPR_NUM_THREADS 均1，
PYTHONDONTWRITEBYTECODE=1。唯一key ndu-natural400-joint-capacity-first-29c21622-20261226-v2；
timeout60s、CPU100%、memory536870912、nice15。固定4组/0模型/0bank，不运行旧六组科学门。
root 直接核 actual terminal、完整 streams、四 CASE、RESULT/PROCESS、96MiB完整原档门及 receipt。
任何失败不自动重试；已有 output 不换名重投。通过后才另行授权训练。

## 原科学矩阵的独立新运行

normal operator executable=/usr/bin/python3.14
args=["-I","-S","-B",<source>/execution/supervise.py,
 "--commit",<实际完整发表commit>,"--executor-manifest",<实际executor SHA>,
 "--publication",<实际完整发表回执>,"--output",<work根>/first_training_v2,
 "--bank-root",<原47实际Bank目录>]
cwd=<work根>；key ndu-natural400-joint-one-update-first-29c21622-20261226-v2；
timeout1920s、CPU100%、memory4294967296、nice15。unknown只观察原job/key。

outer 完整原字快照后 child 用 -I -B；原环境锁、四线程变量、原C绑定、源/owner/B/目标顺序不改。
work1200s、CPU1470/1500、AS3GiB；实际 FSIZE6GiB。child wait1560s、outer1800s。
raw5GiB、64MiB单帧、64MiB独立行政尾、reader5.125GiB；
science ZIP6GiB、outer ZIP12GiB、进入前free32GiB。正常单线程与完整ZIP/CRC/SHA保全保持。
规则详见 CAPACITY_BUDGET.json 和 CAPACITY_PROOF_ZH.md；经验估计不充当完整成功保证。

原42树、6400batched ticks、4真实VJP、3试步、30初值兼容比较、全部完整计数不变。
顺序仍为原6纯组→原C恢复→train8的全生成/目标/评分/提案/三试步→原九报告子菜单→
CHOICE_BEFORE_EVAL落盘→已暴露eval8→counts/完整返回读回→finish/close→双层原档。
all-nine新方法、delta-ledger及任何阈值/参数改动不在本包。

训练 checkpoint 与可行部署 checkpoint 仍分开。完整checkpoint含17组825327词与冻结kernel32。
B只从绑定5516586b…原返回恢复，不由命令行填数；不借用pilot或新初始化。
eval不得重选；原已暴露开发样本不改称独立泛化。历史源的 capture-only 审计仍保留原范围。
新的训练、模型、codec调用只能由root在四组实际资格通过后单独启动；修订作者当前只作源和静态准备。
