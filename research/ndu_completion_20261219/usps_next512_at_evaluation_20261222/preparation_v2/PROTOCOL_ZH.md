# 固定 USPS 次512行：8案例＋data-only 准备入口

状态：只封源码和不可变 blobs；本包未执行。Root 是唯一普通文件、H 和 ref 写入者。

## 一次请求具体做什么

固定新根 /home/qian-qi/.cache/ndu-usps-next512-at-evaluation-282018167c22-v1。
source 为 preparation_source_v2，output 为 preparation_run_v2，AUTH 为 AUTH_prepare_next512_v2.json。15 个完整 payload 加 SOURCE_FREEZE/SOURCE_MANIFEST，合计17个物化文件。源码与请求的 output/pycache 都是固定字符串。

顺序固定：完整源及8原输入准入 → 当前运行库预检 → NumPy-only before → 旧暴露索引/原首512实际结果接合 → 原首512 NPZ解码 → 8个纯数据案例 → 原 converter 全7291行一次解码 → 固定原始行[512,1024)选择/去重 → 新四成员NPZ独立解码比对 → 输出/after/全部源与输入末读。任何指定块重复都拒整个块，不补行、不筛结果、不调参。

本请求不会导入 model/train/Torch，不调用模型、AD、exp、log或随机抽样。原27+1080已经实际完成，不重跑。本包不依赖未来512评分通过。

## 原有实现复用与必要差分

入口父 run_at_profile.py = 89867efd7cc573514e842bdb286004378fd5a4fb，24113 B。
checked/put/pin/stamp/json_bytes 原IO实现保留，读192次/32MiB、输出readback16次、写16尝试等原硬门不放宽；只换固定路径、科学阶段与本包明确输出上限。入口7hunks +105/-173。
8案例父 e0820accb76897d1f2b20dc48e6b2cd66b9c3cbc，原8名、断言和synthetic数据不变；3hunks +13/-4 只加每例实际开始观察、partial work引用、verified标志及checkpoint传播。构造fixture中途失败仍标未验证，不能倒填完整成本。
selector 4f5fe728b6c1e93ef0ff7d53af230b892140e60e 与原converter f305c5178284e7c8b2c58bc8acefa727549b5638 全文原字不改。
next512_data.archive 函数逐字取原 run_cohort.py 8fbd8ba2bd571f1ec37483f0a66ba1d0cb8009f0；只提供既有close-preserving形态及原结果准入/原NPZ decoder薄调用，无通用归档框架。

当前 rescore_runtime 的 _modules 要求 torch.classes/torch.ops 两个实际单例。纯数据任务没有加载Torch，不能直接使用该加载集条件。新 NumPyEpoch 仅覆盖 _modules：要求numpy存在、全部Torch名不存在，再逐模块调用原 _module。原18个preflight文件、14历史内容门、当前libc/libm、两定义源内容、全部 maps/实际文件哈希、全局及各Reader预算、before/after完全对应均保留。这是显式数据profile，不称跑过Torch数学或模型资格。不能把旧14 pin当成完整当前环境；当前完整快照仍由这次H取得。

## 精确输入与历史证据

EXECUTION_PLAN列8个固定绝对路径/bytes/SHA，合9165427 B：
原raw bz2、KNOWN_EXPOSURE_INDEX、其RESULT/MF、原COHORT/receipt/RESULT/MF。
源中携带原 EVALUATION_INPUTS.actual.json 9032eb695694175749580daf03296c07dbc776aa（2670 B），逐字段将8路和三个已实际闭合H接合；不是新填未来H。
原index完整8139条来自1797/3823/2007/512四固定域。admit_history检验原index源freeze、完整/无错、原清单和输出SHA，再核首512原结果、原bytes、raw和index同源、runtime_before==after、0model/AD/noise以及完整NPZ/receipt/RESULT清单。
当前宿主可读性/当前完整Epoch尚未观测；Root执行前后按原硬门核。不重新GET、安装、复制噪声或扫描个人缓存。

## 固定8例与新数据

正常两例：fixed_second_block、labels_do_not_select_rows。
六指定拒绝：old_prefix_mismatch、raw_order_mismatch、public_duplicate_old_prefix、target_duplicate_inside_block、known_raw_duplicate、wrong_endianness。
每例结果、expected error、实际work/first_error、verified均保存；若未走完案例，CASES/RESULT保留已开始前缀，不补未运行案例。

实际 converter 保持官方7291行顺序，共1866496 exact-decimal像素与466624个F64目标值。只选择原始512..1023，IDs4000512..4001023。核原首512四数组逐字等于新解码前缀，加入原已知集合后，完成新512×3字段×2membership检查；固定3072次。成功selector为2056次hash/3162112 B，复制794624 B。新块有已知或内部exact duplicate则H1且无替代。

全7291 previously decoded 保留；“目前审过的模型使用只有原首512”是有限来源记录，不是完整私人预训练史或writer独立证书。receipt永久保留 real_holdout_qualified=false、private/writer/semantic认证false。准备成功只为前瞻固定块提供可审核输入。

## 有限资源与正常路径计数

拟议单次Root请求：H300s/work240s/final280s、512MiB、CPU100。此为执行上限，不是测得耗时/峰值，也不外推两输入8.49s到新512评分。
普通源/输入正常52次read opens；即使AUTH用满65536，完整含哨兵上限18825278 B < 32MiB。
Numeric Epoch独立继承2GiB/16384 calls/4100 opens/8×512 file shards，原Reader局部1024/8192/2GiB门不变；before预算先投影完整after。
原bz2一次输入6579383 B，最大展开请求32MiB+1并拒越界；该1字节哨兵单列，没有称最大返回32MiB。
四NPY payload794624 B；明确64对齐header后NPY总795136 B、ZIP总795526 B。旧+新两个NPZ共8成员、1590272 B解码；原decoder 16MiB/256成员门保留。
8synthetic fixtures各7291行，不解码raw；raw-pixel synthetic hash预留8×7291=58328次，selector各局部帽保留，最坏8×2056/8×3162112/8×3072；实际部分费用按每例work记录，fixture中途失败不推定完成。

输出：CASES≤65536、COHORT恰795526、receipt≤65536、RESULT≤6291456、MANIFEST≤65536。正常总上限7283590 B，5次写/readback；再加1MiB紧急失败最多8332166 B <8MiB，6尝试仍低于16门。正常readback预约最多7283595 B。manifest不自我包含，含之前全部成功原件。
输入/写入/模型资格失败不得称准备成功；文件写失败不重试该同名输出。迟到/IO耗尽可能不能保存完整failure，此时H原stdout/exit必须由Root保存。所有真实错误与partial保持。

## 输出消费边界

后续512评分需要 Root验收本次完整H、RESULT/MF及新COHORT/receipt pin，再固定同样本和policy。此处 actual槽保持null，未填新input pins。
本包不创建32×16评分调度器，不自动恢复模型；那个独立源任务使用逐context持久完成链。本请求本身也无automatic retry。

## v2 明确失败收尾修订

v1 DELIVERY_INDEX 5467bb9deb0693e30b8130f3831a0485f861d796 保留。独审指出 selector complete 后的 checkpoint 可在 archive() 设置 archive_work 之前抛错；原收尾读取空字典的 NPZ_complete 会再次 KeyError，且在RESULT写出try之外。v2仅改为 .get("NPZ_complete") is True。若archive未开始，它为false，后续cleanup字段不求值，原first_error正常进入RESULT/最终H1。若archive确实完整，原cleanup[]门仍严格应用。

补丁相对 v1 entry 2e5d4b31e557aaf691737aa84dc4b57a60fc33c4 为4hunks +5/-5：上述一处语义及source/output/AUTH三路径与source_revision。converter/selector/8案/data helper/全部caps原字不改；新目录均v2，旧文件不覆盖。EXACT_PARENT.patch是原owner→v1的历史第一段；FINALIZATION_FIX.patch为v1→当前v2第二段，均有精确父pin。未执行反例，只作该短路路径的源码核对；任何实际H状态继续null。
