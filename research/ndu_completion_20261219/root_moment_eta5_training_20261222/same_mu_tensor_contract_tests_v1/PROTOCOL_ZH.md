# Same-mu 16项资格：源码与执行边界

本包 source-only，actual_H、实际资格和新训练均 null。仅由 Root 物化冻结源并唯一派发 H；无自动重试。拟目录为 /home/qian-qi/.cache/ndu-same-mu-training-contract-tests-282018167c22-v1/source_v1，输出独立 run_v1。原任何已完成 raw/CV/full-root/mean训练、外部点、结果与门都不修改。

## 来源与运行库

运行成员严格为11文件加SOURCE_FREEZE。沿已通过 CV10 的 run_tests.py 作精确差分；原 bootstrap/recovered_runtime/RUNTIME/EPOCH_BINDINGS 四件原字节，原 model 与公共 shape 版 selected_leaf 两件原字节。新三核、16方法和入口分开命名。源码与14关键CPU文件各前后完整读取核身份，原 Reader 2GiB/8192read/1024open门不放宽。没有703项或installed-tree重新资格，也不下载/安装库。

固定物理venv Python、-I -S -B、CPU Torch/NumPy、FE_TONEAREST、2/1线程及deterministic保持。只从固定源码字节按依赖顺序载入，不以任意sys.path发现候选。完整module路径记录。每个source≤65536B；迟到source/runtime/RESULT读回/stdout后截止失败仍是整体失败。

## 有限资格

16个精确方法名见CASES_AND_BUDGET；没有 skip/expectedFailure 替代通过。指定拒绝由例内断言捕获，H截止用KeyboardInterrupt子类，不被ValueError/ArithmeticError负例吞掉。固定60个工作对象（含2个投影单位）；所有登记对象先入WORK再调用，失败部分保留。scalar单位刻意有7 attempted/0 returned；它不是一次完成的生产API。

每个方法开始记录。早期失败不会把后续未启动方法补成通过；not_started_tests保留。14库、源码首末检查、工作向量与输出完整性一并决定passed。4MiB RESULT与≤512B MANIFEST，输出仅两件。

H/work/final=180/150/170秒，2GiB、CPU200。SIGALRM与协作截止保持原父入口；不能返回的native操作由H硬帽处理。实际wall/CPU单独记录，不用静态MAC比声称速度。

## 后续真实训练输入合同，当前不读取

训练数据仍为原 train.npz，211074B / 912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5；cohort为101091B / 1acfc1baaf0c969c411521ea559f0c4526ea7c4b30f273c40efb4dbaec986c47。未来caller须复用原完整NPZ成员、dtype、全部x/target/label/id相等门，再将cohort的完整512个id显式交给Contract并输出其列表和hash。Contract按ID映射，不猜位置；其生产尺寸是1078/512，测试12仅合成同尺寸，不冒称读了真实ID。

初值仍原1103的18参数，原batch seed1201103、600×64固定表及独立leaf seed1401103；本资格不读取任何真实checkpoint、训练/外部数组。未来训练必须先另封唯一caller，绑定该实际资格与baseline初末pin，并从新arm实际已计费initial scoring取得完整四列表。原历史M/Q/MAC表缺pixel，不能凭quality补它。

每步旧λ/固定proposal先于该批样本，所有原p/reward/cost路径可微，仅proposal/λ/baseline停止梯度。当前新指标版仍用raw selected moment，未根据刚观察到的CV n1/n2结果改变既定设计。没有把当前样本max用于loss或自称取得完整support。

## 范围保留

本包不含新fit、参数选择或外域评估入口。λcap、weak训练约束、finite qualification成功均不保证实际硬门；physical q+九门、未来δ/B和泛化仍未评。最终需要独立完整门，不用软图训练数值追认旧实验。所有不利结果保留。
