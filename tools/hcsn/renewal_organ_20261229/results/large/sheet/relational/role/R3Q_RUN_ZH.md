# 复现与数据边界

依 [R2Q 复现说明](R2Q_RUN_ZH.md) 准备父程序和私有工作区。所有本轮脚本与 r2q_main.py 放同一目录。DATA 是私有数据目录，OLD 指向父版完整重放输出，含 train 和 dev 两个子目录及已核验的 r2q_seal.json 和 private_predictions.jsonl.gz。NEW 指向尚不存在的私有目录。变量 TP 与 DP 是审过来源的两份父预测清单 SHA256。复现需逐项检查自己的数据清单与公开汇总，尤其注意模型初始化材料、原始数据和外部引用均不随本包提交。

~~~bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=''
common=(--legacy .. --sheet ../.. --clock ../../../../clock --tools "$TOOLS" --direct "$DIRECT" --deps "$HEPTA"
  --data "$DATA" --source "$OLD" --dest "$NEW" --train-pin "$TP" --dev-pin "$DP")
python3 -I -B r3q_main.py bounds "${common[@]}"
python3 -I -B r3q_main.py derive "${common[@]}"
python3 -I -B r3q_main.py replay "${common[@]}" --split dev
python3 -I -B r3q_main.py replay "${common[@]}" --split train
~~~

检查本机两份 r3q_seal.json 的来源和摘要，分别写入 DT 和 TT。分支间的构建产物摘要可能受软件版本影响。公开清单在文件名中加 train 或 dev 区分。两个分区已用于开发、事后上界和本次直接权重写入。复算只检验已知结果的一致性。

~~~bash
python3 -I -B r3q_main.py score "${common[@]}" --split dev --seal "$DT"
python3 -I -B r3q_main.py score "${common[@]}" --split train --seal "$TT"
python3 -I -B r3q_main.py stability "${common[@]}" --dev-seal "$DT" --train-seal "$TT"
python3 -I -B r3q_main.py enroll "${common[@]}" --split dev --seal "$DT"
python3 -I -B r3q_main.py enroll "${common[@]}" --split train --seal "$TT"
~~~

LibreOffice 核验复用父版的 rq_xcalc.py、calc_local.py、openpyxl 与私有只读组件副本。CALC 指向两份脚本的所在目录，PACK 指向已有 lo 子目录的私有运行根。命令只生成数字、当地顺序编码和白名单公式，临时工作簿及配置由私有目录管理，不改现有配置。

~~~bash
python3 -I -B r3q_main.py office "${common[@]}" --calc "$CALC" --pack "$PACK" --split dev --seal "$DT"
python3 -I -B r3q_main.py office "${common[@]}" --calc "$CALC" --pack "$PACK" --split train --seal "$TT"
~~~

跨来源复算按 [预测前计划](R3Q_SPIDER_PLAN_ZH.md) 执行。CORPUS 指向新的私有目录。下载只取固定来源，保留固定归档中限定的 JSON 和 SQLite 成员的压缩本地副本，验证总长度与完整归档摘要。文件名来自内容摘要。下载后核验 SP 对应 r3q_spider_protocol.json，预测后核验 SS 对应 r3q_spider_seal.json，再评分。程序对同文件的 JSON 解码，预测阶段只投影问题和库名。scope 是看到首次汇总后另做的事后实验。SC 是核验过的 r3q_spider_scope.json 摘要。校验只防止无意混用版本，无法证明隔离。

~~~bash
python3 -I -B r3q_main.py fetch "${common[@]}" --corpus "$CORPUS"
python3 -I -B r3q_main.py plan "${common[@]}" --corpus "$CORPUS"
python3 -I -B r3q_main.py predict "${common[@]}" --corpus "$CORPUS" --seal "$SP"
python3 -I -B r3q_main.py judge "${common[@]}" --corpus "$CORPUS" --seal "$SS"
python3 -I -B r3q_main.py scope "${common[@]}" --corpus "$CORPUS" --seal "$SS"
python3 -I -B r3q_main.py scope-office "${common[@]}" --corpus "$CORPUS" --seal "$SC" --calc "$CALC" --pack "$PACK"
~~~

最后独立检查新数量语义头对两个旧分区的影响。VT 为 r3q_veto.json 核验后的摘要。已发布汇总可直接用最后一行检查，无需私人数据或 HIA 运行环境。

~~~bash
python3 -I -B r3q_main.py return "${common[@]}" --split dev --seal "$DT"
python3 -I -B r3q_main.py return "${common[@]}" --split train --seal "$TT"
python3 -I -B r3q_main.py veto "${common[@]}" --corpus "$CORPUS" --dev-seal "$DT" --train-seal "$TT" --seal "$SC"
python3 -I -B r3q_main.py bridge-office "${common[@]}" --dev-seal "$DT" --train-seal "$TT" --seal "$VT" --calc "$CALC" --pack "$PACK"
python3 -I -B r3q_check.py
~~~

原始 [Spider](https://yale-lily.github.io/spider) 来自 Yu 等，EMNLP 2018。诊断集来自 Chang 等的 [Dr.Spider](https://arxiv.org/abs/2301.08881)，ICLR 2023。数据分发条件参见 [Dr.Spider 发布库](https://github.com/awslabs/diagnostic-robustness-text-to-sql/tree/c64694a4a278ab0faff08ce7a3501d46f458b431) 及原始数据作者说明。私人结果含工作簿、预测序列、启用的细粒度地址和逐题标志，应留在本机。