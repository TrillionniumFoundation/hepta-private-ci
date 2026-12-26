# UJI data-only v1：独立限定审阅

结论：在已固定的正常输入与所声明范围内，未发现新的确定性源码阻断；无需因本审修改冻结包。此结论只是源码、已保存前件与预算接合审阅，不代表 UJI 原始文件已由本审解析、12 例已运行或 data H 已成功。

## 固定身份与覆盖

- 正常 source ref：1e2d1b3287f2af4ddb6b60ebe370a838e8590912。
- 入口 INDEX：ceb9837df7633b3c349735106bbb7de9d25450bf，15721 B，SHA256 ed044968d7d81aacb6cdff9e6fff9c10aac7b562bdfd3f7dfc2ecb123df44248。
- 完整读取两新 Py 共650行：uji_data_audit.py 269行（a0c7070a8a5b8da712f4dc13094a649fb8c78249）与 run_uji_data.py 381行（042aed9457434acb5a3f78d6863b89165181ad33）。原 converter、12-case 源、PEN parser 与 byte reader 也全文核对了本次实际调用的接口。
- 共21个独立对象、375254 B 首末全文相同；其中包含全部15 payload、MF/index、4份实际 UJI/PEN 前件。另从上述正常 ref 完整交叉读取两新 Py 与 freeze。两段 /dev/null patch 独立重构为269+381行原字，不改变任何原文件。
- 74项独立字段、字节、补丁与算术核对写入 STATIC.json。没有调用候选、Python、AST、测试、解压、H、宿主、下载或 ref mutation。

## 正常链路

run_uji_data.py 141–237：先验证固定 argv、-I/-S/-B、fresh output、完整 source/Auth/freeze；读取全部6份固定输入后才调用原件准入并创建输出。实际 UJI RESULT 与 PEN RESULT/MF/208980 B receipt 已完整读回，所取字段及成员 pins 与 audit.admit_previous 相符。PEN receipt 的原字恰为原 canonical 规则输出；未经浮点数转换重写原 ns metadata。

run_uji_data.py 253–282：一次原12例、两固定ZIP的4成员、一次原 prepare、一次原PEN解析与一次碰撞审计接合。12原名仍为8返回/4指定拒绝；手核正向几何9返回、2几何拒绝，14 edge/12 sqrt/72 positions/144 coordinates，与计划相符。没有把这些几何 fixture 当成 UJI 实际转换已成功。

原 prepare 的全 roster 门保持：11640 records、60个全局 writer ID、每人两次97字符且完整共同lexicon；site/partition数量仍11/29/5/15。全部 tst 的400数字按原确定排序组成200对。文字 O 与数字0分开。选择、D80/nearest-even、Y翻转、drawn-arc 与原固定配对均未改。

## 重复与来源审计

uji_data_audit.py 174–180、183–266 使用完整带边界的原始 stroke/坐标字节作为 raw key；raw SHA 只是输出标签。normalized 字典键是完整16 bytes；PEN比较也用完整16 bytes，不以哈希或 label 决定相等。

选中400行按 ordinal/session/source-line/原payload pin接合并复用 prepare 返回的字节；另11240行各最多调用一次原 pen8。只有非选中行的 positive_bbox_extent/positive_drawn_arc 被保留为 not_convertible；其他异常继续失败。原选中退化仍导致整份准备失败，不换样。raw/normalized/PEN重复组不会反向改 inference、labels 或pair顺序。

PEN全部10992行保留，1792条既有selection来源身份唯一、三role长度与原receipt吻合。critic_fit 前/后512的 A/B 标注使用receipt内的原顺序。重复输出用group引用，不扩展笛卡尔积。独立来源不等于统计独立；历史全PEN曝光标志继承指定前史，本审没有重跑或重新证明全部历史模型曝光。

## 运行时与错误路径

run_uji_data.py 62–120、225–234、293–310：所有数值工作前导入原 stdlib/Decimal、zip相关源及 cp437；同进程对模块文件、存在的pyc及实际映射做完整文件SHA/metadata观察，之后要求整个观测完全相等。mapped device/inode、deleted映射、文件大小/数量均有拒绝门。此处是新的 data runtime 观察，不继承模型数值 epoch。未来实际是否遇到新的懒加载或运行时变化，只能由H结果判定，源码审不预填成功。

主异常保留 first_error；尾部 source/input/runtime 失败追加 cleanup。碰撞中断保留已完成 record 前缀、work与first_error，complete保持false。部分文件在output inventory中明确complete=false，不得变成成功成员。

原 byte_inputs.close_one 在没有既有异常时会重新抛出 close 错误；已有异常时追加 CLEANUP并保留原异常。save 的 write/fsync/readback 或最后 RESULT/MF 失败会走错误退出，不存在把该已知 close-only 异常吞成 H0 的路径。更早的 RESULT 可能已落盘，因此仍必须同时要求完整 H0、summary、MF与全原件，不能仅凭RESULT.passed。硬kill/deadline可阻止最终落盘，合同未保证自动恢复。

## 预算独立重算

- 六输入两遍：8374838 B；4成员展开返回7874231 B，8次预约请求7874239 B。
- 普通reader保守读量193564048 B <268435456 B；runtime读调用2176、source/Auth40、固定输入30、输出71，合计2317 <4096。
- 两runtime各最多512文件/64MiB，proc最多4读/524292请求字节。
- 所有单件输出帽合计26419200 B；完整readback加尾部inventory50675712 B；总writer帽29360128 B。
- raw key 最坏字节上界8×2000000+29×11640=16337560，小于17825792。
- 原400转换＋新增11240至多11640次；两grammar parse的point账分开，combined转换edge/sqrt上界2000000，positions93120，coordinates186240；资格额外工作单列。
- H300/work240/final280、1GiB/CPU100仍是执行帽，不是足够运行或峰值已测的证明；应用逻辑读写账不等于全部物理I/O/系统调用/资源价格。

## 交接边界

AUTH、request、map、freeze和实际输入pins静态相互吻合；AUTH仍待Root批准与publication。新data H、实际roster转换、collision数量、runtime稳定性和完整原始输出均未由本审执行或验收。没有修改任何候选；没有要求重跑旧12以外的科学任务，也没有启动模型、HEADS、RISK、训练或网络。
