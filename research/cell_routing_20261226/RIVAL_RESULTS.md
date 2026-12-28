# 新留出上直接编辑追平或超过 BP，联合判定仍然失败

[打分前固定的设计和代码](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5e13186b97e0851013763b3c60f7e651efbf53ba) · [开发选择](rival_frozen.json) · [新题来源和投影](paired_extension.py) · [坐标清单](reserve_panels.json) · [全部结果](rival_study.json) · [计时](rival_bench.json)

固定开发选择后，两套公开语料上的 5,240 条请求没有用于改参数。这里的直接编辑只作用于 63 维读出头。A 的 224 道源题各有十种翻译。B 是此前没用于训练、校准、开发或打分的 3,000 条保留训练输入。A 采用 [MASSIVE 1.0](MASSIVE_DATA.md)，B 为 Larson 等的 [CLINC150](https://github.com/clinc/oos-eval/tree/828f8093932c8fe6ca7936c3d2e52903b1c523de) [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) 派生选项和量化坐标。两套均先复算原训练输入、动作名及其各自的投影，训练和动作名坐标完全相符才接收新数据。

|面板|请求|先验|岭解|上次编辑|残差 BP|本次分差编辑|对 BP 净增|
|---|---:|---:|---:|---:|---:|---:|---:|
|A 原四语|896|442|463|469|471|471|0|
|A 新六语|1,344|606|627|650|634|649|15|
|B 保留集|3,000|1,859|1,873|1,901|1,908|1,944|36|

A 新六语少于上次编辑一条，因此预设的正确数条件失败。去掉相对历史规范化重复的 10 条原四语和 26 条新六语后，相对 BP 净增仍为 0 和 15，相对上次编辑仍为 +2 和 −1。B 未发现与已列历史集合规范化重复的输入。

|面板|纠正 BP 错误|损失 BP 正确|成组胜 / 负 / 平|单侧符号检验|
|---|---:|---:|---|---:|
|A 原四语|29|29|19 / 20 / 185|0.62537|
|A 新六语|52|37|34 / 23 / 167|0.09243|
|B 保留集|77|41|29 / 15 / 106|0.02438|

没有一组达到 1/60。A 按同题聚合，B 按意图聚合，不能用 5,240 条请求当作 5,240 个独立检验单位。同一主任务上我们已做多轮设计，这一轮也没有建立人口层面的稳定收益。

|单线程耗时中位数，毫秒|分差编辑拟合|BP 拟合|分差编辑拟合及开发打分|BP 拟合及开发打分|单次开发搜索|
|---|---:|---:|---:|---:|---:|
|A|0.488|2.629|0.973|3.102|15.707|
|B|1.738|7.327|10.052|17.912|165.998|

已选参数拟合约快 5.38 倍和 4.21 倍。计时为当前 CPU 上 31 轮交替顺序的中位数，不含获取示范、编码和搜索。搜索本身比一次 BP 花费大。质量门未过，不能合并成同等效果的训练提速结论。结果 JSON 中 direct 是本次分差编辑，previous 是上次编辑。

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B -m unittest test_rival_edit test_rival_trial test_menu_trial
python3 -B rival_trial.py freeze | cmp - rival_frozen.json
python3 -B rival_trial.py evaluate $(sha256sum reserve_panels.json rival_frozen.json | cut -d' ' -f1) | cmp - rival_study.json
python3 -B rival_trial.py bench $(sha256sum rival_frozen.json | cut -d' ' -f1)
~~~
