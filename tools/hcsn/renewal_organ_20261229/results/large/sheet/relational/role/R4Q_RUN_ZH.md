# R4Q 复算

在 [R3Q 环境](R3Q_RUN_ZH.md) 下执行。所有源码放在同一 role 目录。使用 CPU 环境，需 Python 3.14、NumPy、Babel、带反序列化和 MATERIALIZED 支持的 SQLite、父版 HIA 解释器与原生编译依赖。配套资源位置如下。

| 变量 | 内容 |
|---|---|
| DATA | 保留原有 WikiSQL 归档的私有目录 |
| R3 | R3Q 已复算的私有目录，含 r3q_packet.json、r3q_facets.json、private_r3q_facets.json |
| CORPUS | 已由 R3Q 检查和生成的 Dr.Spider 私有成员目录 |
| ARCHIVE | 一条未被占用的私有本地 ZIP 路径，父目录需已存在 |
| RUN | 新的私有输出目录，init 时创建 |
| TOOLS、DIRECT、HEPTA | 上游模块、直接赋权基线与 HIA 依赖，沿用 R3Q |

工作区放在个人私有目录。原始文件、数据库、预测、中间证据和激活坐标都留在本机。下载只取固定 URL，支持续传，最终必须核对全部字节和 SHA256。已有与计划相符的归档可以跳过下载。先核对 [R4Q 方案](R4Q_PLAN_ZH.md) 及上一版发布清单。

~~~bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=''
common=(--legacy .. --sheet ../.. --clock ../../../../clock --tools "$TOOLS" --direct "$DIRECT"
  --deps "$HEPTA" --data "$DATA" --dest "$R3" --corpus "$CORPUS" --archive "$ARCHIVE" --run "$RUN")
python3 -I -B r3q_check.py
python3 -I -B r4q_main.py fetch "${common[@]}"
python3 -I -B r4q_main.py init "${common[@]}"
~~~

把输出的 r4q_lock.json 与本次提交的文件逐字节核对。LOCK 为核验后的文件 SHA256。calibrate 仅针对已经反复使用的 Spider-dev，冷启动时直接写入稀疏否决坐标。VETO 同样取本机 r4q_veto.json 与发布清单核对后的 SHA256。

~~~bash
python3 -I -B r4q_main.py check "${common[@]}" --expected "$LOCK"
python3 -I -B r4q_main.py calibrate "${common[@]}" --expected "$LOCK"
run=( "${common[@]}" --expected "$LOCK" --policy "$VETO" )
python3 -I -B r4q_main.py predict "${run[@]}" --split dev
python3 -I -B r4q_main.py score "${run[@]}" --split dev --seal "$DEV"
~~~

DEV 是本机 dev/r4q_seal.json 的 SHA256。RELEASE 为冻结代码和设计的 Git 提交号，须人工核验其内容，程序仅检查 40 位格式和运行绑定。先完成两个新分区的预测封存，检查软件和归档版本、数据库、投影、推理摘要，再单独核分。HELD 与 TRANSFER 分别为对应目录下本地 r4q_seal.json 的 SHA256。

~~~bash
python3 -I -B r4q_main.py predict "${run[@]}" --release "$RELEASE" --split held
python3 -I -B r4q_main.py predict "${run[@]}" --release "$RELEASE" --split transfer
python3 -I -B r4q_main.py score "${run[@]}" --release "$RELEASE" --split held --seal "$HELD"
python3 -I -B r4q_main.py score "${run[@]}" --release "$RELEASE" --split transfer --seal "$TRANSFER"
~~~

公开汇总的文件名在 r4q_ 后加入分区名区分。计时、设备负载和本机构建结果可能不同，复核时应比较对应字段和输入输出摘要。