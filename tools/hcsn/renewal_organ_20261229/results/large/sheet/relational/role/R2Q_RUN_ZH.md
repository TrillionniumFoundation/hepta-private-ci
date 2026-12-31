# 复现与封存顺序

在 [第一版复算](../RQ_RUN_ZH.md) 的隔离环境中运行。保留同一份 WikiSQL 归档、WTQ 内容指纹文件、第一版脚本与锁、上级 sheet、上游 tools、Hepta 和 direct24 的副本。当前目录是第一版 relational 的下一级 role。按第一版定义 DATA、OUT、TOOLS、HEPTA 和 DIRECT，OUT 指向新的私有目录。以下命令都在当前目录执行。

~~~bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=''
common=(--legacy .. --sheet ../.. --clock ../../../../clock --tools "$TOOLS" --direct "$DIRECT" --deps "$HEPTA" --data "$DATA")
python3 -I -B r2q_main.py probe "${common[@]}" --out "$OUT/probe"
python3 -I -B r2q_main.py predict "${common[@]}" --out "$OUT/dev" --split dev
~~~

[r2q_edit.json](r2q_edit.json)、[r2q_child.json](r2q_child.json) 和 [r2q_lock.json](r2q_lock.json) 已随代码保存。如需重放开发行撤销，在仅含本版 Python 与 HIA 源码的独立副本中先执行以下命令，再逐个比较这三份文件。init 只读取 dev，仍需能访问第一版锁和依赖。

~~~bash
python3 -I -B r2q_main.py init "${common[@]}" --out "$OUT/init"
~~~

封存后核对 r2q_seal.json 文件的 SHA256。不同环境的构建产物若不同，需逐项核对输入、依赖、推理摘要与 HIA 执行轨迹。以下命令的 PIN 为实际核对过的清单摘要，必须与要核分的分区和输出一致。

~~~bash
python3 -I -B r2q_main.py score "${common[@]}" --out "$OUT/dev" --split dev --pin "$PIN"
python3 -I -B r2q_main.py alt "${common[@]}" --out "$OUT/dev" --split dev --pin "$PIN"
~~~

工程复测单独将预测、主核和副核中的 dev 改成 train，并使用新的输出目录。必须在固定预测清单后才能核分。副核会自动核对 210 项与身份绑定。公开汇总在文件名中加 dev 或 train 区分。未经汇总的私有输入和 private_predictions.jsonl.gz 保留在本机。

## 开发路径

在已知 dev 参考的前提下，先诊断第一版在严格集上的主要误差。单独聚合错误 703 题，单独目标列错误 434 题，单独条件错误 272 题。早期另查过开发表在旧条件过滤后的基数分布，正式模型不读取查询结果。第一轮手填 33×6 加列角色和旧保护回放，开发逻辑 5,292/6,882。仅早期开发时采用的词表与系数不进入正式推断。之后补充上下文和缩减条件列脉冲，采用 41×6，再执行自动行撤销。手填父场 5,302 题，撤销 literal_count 后 5,321 题，修复 19、损失 0。开发三份分别净增 6、12、1。开发过程中这行已被观察到会造成过度计数，修复的外部价值仍由冻结后工程复测决定。

第一次扩展旧放行边界时，新增 591 题中 559 题正确。包含实数条件的新增集合在开发集上误差较多，故冻结前增加文本投影的条件列类型约束，显式极值与均值语法仍单独保留。最终严格 dev 的旧保护集为 1,336 题，报错 17 题。新 gate 接受 1869 题，其中 1829 题联合正确。新增端接受 533 题，其中 510 题联合正确。开发主臂的 427 次同结果异逻辑里，315 次在有限反事实得到明确矛盾。

开发结果已经参与方法选择。严格 dev 上相对第一版修复 245、损失 57。新增角色脉冲相对 nohead 修复 25、损失 21。相对 EWMA 有 3 道输出不同，修复 2、损失 0。相对窗口修复 5、损失 8。没有据此判定 HCSN 具有独有优势。开发核分和预测对照见 [主核](r2q_dev_result.json)、[副核](r2q_dev_secondary.json) 与 [清单](r2q_dev_seal.json)。清单 SHA256 为 aa77b37e7a06c3642fe3197c28c6afc564a8a84fd6b5ed2281ef11dc9d21717a。两路对照 210 格一致。

[合成验算](r2q_probe.json) 检查完整权重拒绝损坏、两版头的零个、一个及两个特征组合、精确符号概率、五个自造语法例、单字母常量和行逆序。单一例子不能保证任意表的行列置换都不改变语义。
