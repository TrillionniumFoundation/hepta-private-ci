# 新 KL 产物：原始数组独立审计实际通过

## 完成的核验

固定审计源码在 ROG 完成唯一一次只读运行。权威服务记录 succeeded / exit 0、完整持久 stdout/stderr，GNU time 同时记录 Python 子进程 exit 0。最终报告唯一且 passed；不能仅凭中间文本中的 passed 判断成功。

本次打开两个固定输入各一次：31,448,929 B 的 RESULTS_ARCHIVE.zip 和 37,824 B 的 OPERATOR_RESULT.json。完整 SHA、前后文件身份、8 个 ZIP 容器的 47 个成员布局/CRC/身份、7 个新 NPZ 与 21 个 NPY 均通过。没有重开 ZIP、没有读旧 NPZ 或 checkpoint、没有新模型 forward 或求解。

## 重新从真实存储位得到的结论

| 检查 | 实际结果 |
|---|---|
| 六阶段调用身份、行 SHA 与完整词表扫描 | 152/152 |
| 完整 finite F32 logits 检查 | 7,646,208 个 word |
| 新前缀 parent→V3 / parent→KL 完整配对 | 64 对，3,219,456 个坐标 |
| 教师 margin | 12/12 ≥1 |
| 自由生成 | 4/4 含 EOS 序列，12 步均实际关联 |
| 新 V3 留出严格门 | 0/32；argmax 31/32 |
| 新 KL 留出严格门 | 0/32；argmax 31/32 |
| 未编辑新32输出坐标 | 两候选各32/32逐位不变 |
| 新 KL 存储权重变化 | 384 个坐标，384 个位模式发生变化 |

最小教师 margin 精确为 1048779/1048576。新补丁更新平方范数重新从父原行和新行的 F32 位值计算，得到
655086278669748542289 / 1180591620717411303424，
与原科学结果完全一致；外向范数区间用一次整数 isqrt 得到，完整分数保留在原 stdout 最终记录。

新32中最大完整 logit 变化均在 new11：V3 为 7084801/1048576，KL 为 3343607/524288。它们远高于严格门 1/5000。旧报告中的负结果没有被均值或 argmax 摘要覆盖。

teacher/free 的相同前缀具有相同实际 hidden/logits bytes；四条序列逐步前缀、目标、完整词表 argmax、margin 和 EOS 都被核对。近似 KL 没有重新计算，保持其原“非门、无真实 softmax 误差包围”范围；精确振幅平方/8 上界仅作用于这些已存有限 logits 的实数 softmax。

## 旧拟合保护的范围仍然明确

本次读取的是新 protect32/teacher12 数组。旧 parent 的对应数组不在新归档内，因此只核新 outside SHA/current argmax 及已固定历史差分摘要的内部算术，不声称再次重算旧 parent 差分或旧 hidden。

原拟合保护32/32与最大差1/262144仍有既有来源；本次增加的新独立数组结论覆盖新32的父/两候选完整配对、teacher/free 与新补丁实际行。这个区别在结果和脚本中均保留。

原科学 stderr 的85 B也已取得，内容是 Transformers 的 past_key_values/cache_params 弃用提示，建议使用 cache；它没有被执行，也没有被藏掉或误写为零 stderr。

## 完整进程成本

GNU time 对原封 Python -I -B -c 审计器观察到：

- user CPU：2.00 秒；
- system CPU：0.04 秒；
- elapsed：2.09 秒；
- peak RSS：86,180 KiB；
- Python exit status：0。

时间格式精度为0.01秒，不冒充纳秒值。内部统计截止最后序列化前，已包含于这份完整子进程观察，不重复相加。time观察器、H服务、日志读回和Git发布成本未计量，保持未知。

审计安装的限额为CPU soft/hard 29/30秒、AS512MiB、单核、wall alarm60秒、stdout96KiB。外层75秒仅提供终态/成本观察余量，未改变子进程限额。实际stdout75,459 B、stderr256 B全部取回并核字节游标；没有超预算重跑。

## 后续实际求解输入

同一批解码视图导出6段42,008 B，SHA256：
77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8。

其中包含teacher/protect hidden、父原/新3行、row IDs，以及新32的parent hidden。后者已经曝光，后续仅作开发/校准，不再当新留出。

actual/AFFINE_INPUT_V1.json 把该capsule与原12×3 wanted_delta_f64、protect→teacher的44列顺序、父身份和数据来源绑定。下一次精确仿射实验使用 K=该44列特征、P=原行、Y=新行，精确构造 B=PK+[0,D_targetᵀ]；检查既定有限差分的精确最优、修复与现有存储残差。这里尚未执行该全尺寸求解，也未构造或安装新模型。

原冻结源码、静态peer、实际stdout与完整子进程成本全部保留。前一版 cd22ed74 的“数组独立审计待完成”是当时状态；本目录给出新增的实际通过证据，不改写旧记录。原31MB完整归档仍由标准 collect 保留，当前没有虚构新的 Library 上传。
