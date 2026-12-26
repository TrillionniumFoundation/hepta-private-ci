# 保存数据 constrained backoff 接口

## 原入口

新函数：
    run_saved_backoff(read_saved, freeze_family, freeze_selection,
                     input_pins=..., accepted_reconciliation=...,
                     checkpoint=..., work={})

它不创建 Owner、进程、目录或文件，不安装依赖；不调用 fit/model/exp。
四新 Python 与五原 Python 的精确 pins 见 SOURCE_BINDINGS.json。原四科学核及 actor v4 不改。
新8例入口为 backoff_cases.run_cases(record)，仅测试新纯算术/顺序门；旧8/旧6均禁止重放。
Root 统一固定 source、当前 Python/NumPy profile、AUTH、时间/内存与调用者；本包没有生成 H 请求。

## 固定读取与证明身份

INPUTS.json 已绑定真实37输入：data5 + science30 + reconciliation2，合19,707,891B。
唯一读取回调 read_saved(name, expected_pin, cap) 返回
    (raw_bytes, {"path": absolute_fixed_path, "pin": expected_pin, "metadata": nine_int_stamp}).
沿原 byte_inputs.read_file 的 canonical/O_NOFOLLOW/single-link、首末fd/name身份、SHA、EOF门。
每个逻辑文件最多一次尝试；异常也消耗该尝试。不得代入重新序列化的 JSON 或不同来源叶表。
首次文件全读就在 read_saved 完成；调用者不要另在 FAMILY/SELECTION 屏障前预读 test shards。
最后输入复核只接本次实际已访问的原输入前缀：cal拒绝最多29项，完整分支37项；
不得为了收尾把未进入的 test 阶段提前执行。完整源/runtime 的首末与输出闭合仍由原 caller 实做。

accepted_reconciliation 的准确值在 RECONCILIATION_ACCEPTED.json。
源自09b8d148...的实际支持 H0，不是新科学通过。Root必须先认证原H双EOF/完整终态和Root接受记录，
不能靠给函数造一份字典获得授权。新 reader 会再次全读支持 RESULT/MF 并联结38原件、
40原tar成员、两个原stdout与唯一receipt差异。无需新解压归档或重跑支持例。
旧H1/QUALITYfalse保留。后续 archive 跨连接归档是否完成不由本消费者推断。

## 两个冻结屏障

freeze_family(raw) 与 freeze_selection(raw) 各最多调用一次，分别上限16KiB。
返回值必须恰为 {"bytes": len(raw), "sha256": complete_hash}。
由调用者原 create-only writer 实际写出、fsync、完整读回后返回；不能仅计算pin假称已保存。
第一屏障发生在 read_saved 的第一次调用之前。
第二屏障包括family pin、calibration结果pin、确定选择；在任何test shard读取前完成。
未知写结果不得自动重试或换名。partial prefix 及候选文件均留存。

元数据阶段会读取原QUALITY汇总和全LABELS字节以检查身份，这些数据早已暴露。
规则函数不取得任何label/ID；cal-only选择只取得128校准行。延迟test shards不是恢复统计独立性。

## 返回对象

schema: hepta.pen-pair.saved-constrained-backoff.v1
status 只取 started/failed/no_certified_calibration_improvement/
exposed_test_passed/exposed_test_rejected。
core_completed只表示这一个保存数据计算走完，不代表caller的最后Epoch/输入/输出/H均通过。
无cal通过时 baseline rule15 的strict gain明确false，test=null且0test shard读取。
有cal通过时只算那个已冻结rule；test失败不回头选别的rule。
原新报告通过与旧QUALITY结果是不同字段，旧对象不覆盖。

work包含实际attempt/return、首次错误phase、输入观察、原Teacher/Test校验账、
384次原F64 reference的上限、2304 vertices/6912 coefficients/4608 error terms、
3840 selected-menu operation差值项和两个冻结调用。
这些计数不是全部Python/gcd/加载操作的物理价格。
最终Root输出应保留QUALIFICATION、FAMILY、SELECTION、RESULT、MANIFEST及实际首末原件，
不得只保存摘要pass布尔。

## 下一条实际接口边界

本包没有写入新native actor。counterfactual固定菜单输出必须保留这个名称；
future actual controller还须匹配同一三个score words、exact dyadic比较/tie、
共享原state与不重置预算、真实paid outputs，以及critic/比较/加载成本。
原15维point/head成本投影不会把这些新增成本填零；full physical pass保持null。
未运行的新停止时刻readout训练只在证明第7节列为后继，不随本消费者执行。
