# 固定预算与计数作用域
## 1. 阶段上限
| 项 | qualification | actual |
|---|---:|---:|
| H 外层 wall | 120 s | 900 s |
| 科学/有限案例 cooperative wall | 80 s | 780 s |
| 收尾至 stdout 后 wall | 110 s | 850 s |
| RAM / CPU | 512 MiB / 100% | 2 GiB / 100% |
| 新输出总量 | 16 MiB | 512 MiB |
| 新文件总数（含最终两件） | <=64 | <=64 |
| 单文件 / JSONL 单行 | 32 MiB / 64 KiB | 32 MiB / 64 KiB |
共同 whole-file Reads 上限 4096 次 / 8 GiB，计入 startup、源/runtime 首末、新输出反读与最终库存；/proc/maps 两次各 1 MiB+1B 预约另记实际返回后并入总账。
startup 独立预界 256 次 / 64 MiB；后续 Reads 扣除已耗 startup 和两次 maps 的全部预约。它不是额外无限额度。
原完整输出 manifest 总量必须 <=4 GiB；实际单文件读取 <=128 MiB。NPZ/NPY 各计数帽全部为 0。
最多 768 个原 gzip 流，每流 128 MiB 解压数据、每行 16 MiB；全流返回数据总帽 96 GiB。每流独立预留最多 1B 的 EOF/超限 sentinel，失败也记实际返回。
768×128 MiB=96 GiB；这是拒绝上限，不是保证 900 s 内处理该最坏输入。任何超限/超时保留未完成，不能偷偷放宽。
96 GiB 是解压累计返回量，不是内存峰值；每次保留单个压缩卷与至多 32 条 CE 行，再顺序消费物理卷。H RAM 帽仍真实约束峰值。
开始磁盘可用 >=768 MiB，执行中保持 >=128 MiB；不删除旧运行或缓存。
## 2. 注册算术
实际全程单 Work：8,000,000 Fraction operations、32,000,000 integer operations、64,000,000 explicit integer checks；返回值位帽 16384。
固定运行库导入/JSON 解析、Python 比较、gcd 内部临时整数、hash、gzip codec 与结构遍历不冒称以上计数；它们仍在实际 wall/CPU/RAM/IO 中。
所有 non-dyadic MAC 前缀差及时外包到 160 位公共分母，禁止跨输入直接连加不同大分母，避免此前 exact LP 字典分母膨胀问题。
原 p 输入限 8192 位；原 cheap dyadic/word 位移限 1312 位、保存 moment 端点限 4096 位；所有已登记返回仍过 16384 位门。
| 每次调用完整成功路径 | Fraction | integer ops | integer checks |
|---|---:|---:|---:|
| consume saved 96-word slot | 5066 | 577 | 18141 |
| Fold.init，含 consume | 5077 | 577 | 18163 |
| Fold.add，有 CE | 217 | 1328 | 2778 |
| Fold.add，无 CE | 217 | 1326 | 2766 |
| Fold.finish，有 CE | 2662 | 11275 | 13445 |
| Fold.finish，无 CE | 1597 | 0 | 84 |
这些是已独立逐调用手核上界，不是本轮执行测量值。24 个完整试验、全部有 CE、每个仅一次 Fold 的界为 2,852,232 / 16,602,912 / 34,894,656。
薄 entry 不再做第二次数学重折叠；保存后 JSON 字节反读只核 hash，不能称为第二次数学验证。原完整 parent 才是此前独立数组/选择验证来源。
Work 先加 attempted 再计算/检查，只有通过返回位门才加 returned；最大检查位数可包含被拒绝结果。
## 3. 有限资格
15 个固定案例、11 正常返回、4 指定拒绝。总帽 100000 /200000 /400000；单案例帽 20000 /30000 /60000，以剩余总量进一步收紧。
全局 checkpoint 在每案例前后检查；专用 PlannedStop 才能作为预期回调拒绝，真实全局 deadline 不被吞掉。
位边界通过两次合法 ratio(2^8192) 后真实 mul 产生被拒绝 16385 位，要求 attempted=3、returned=2；没有把直接 checked 当运算返回。
资格不消费真实 endpoint JSON/gzip；它的同名 H/fixture 元素全部显式 synthetic，不可拿去覆盖原真实 H。
## 4. 输出与失败费用
正常资格精确 19 件；正常实际 2T+7 件（T>0，含每 trial 的 ROWS 和 DIAGNOSTIC）；零 trial 的 admitted 分类不造空进度流。
原 H 失败分类只有 runtime 两件、ORIGINAL_ADMISSION、RESULT、MANIFEST；无数学行。
实际新费用是本进程算术/解压/字节/CPU，与原科学 forward/AD/MAC 费用分开；不把重复读回或诊断成本记成原模型加速。
即使完整诊断结束，真实 robust gate 成败只在新报告内描述，不回写原 DECISION、不改变原选择。
