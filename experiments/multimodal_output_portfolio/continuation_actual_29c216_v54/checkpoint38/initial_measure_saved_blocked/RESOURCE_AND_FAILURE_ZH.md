# 有限资源、前缀和真实未闭合项

此轮无实际运行；所有 usage、输入 pins、root 决策和 future receipt 均待真实原件填入。

## 算术上界

固定 current 加两个候选。最多三完整 endpoint、六行、两份比较。最多两次 6,144 坐标差，即 12,288 差/24,576 次 F32 原词整数解码；再加最多六次初始坐标连接的 F32 解码，总调用帽为 24,582。每单元固定 768 坐标，每候选八单元。初态只有六个不同 F64 字，各在 ticket 与 law 连接处解码一次，共最多十二次符号/指数/尾数整数解码；原 72-bit interval 端点和 boxed rows 严格验证。所有 rational 输入 ≤16,384 bit/5000 decimal characters，输出 ≤12,288 bit，避免改变 Python 全局十进制限制。

有限 F64 的饱和函数有理式与四个端点形成的 Δp，使实际新乘除分母远小于上述输出帽；若异常原件触帽仍 FAIL。新计算只有精确整数/Fraction 和比较，没有 sqrt/isqrt/pow 搜索、梯度、风险点、模型、codec、native 或旧 checker 调用。

原 saved 值区间有效性不是新算术的结论，而是必须先完成的 actual 原完整 consumer 准入。新报告独立区间核验一次；它是同进程第二份公式实现，不是又一次外部 actual reader。

## 字节及内存

原 producer 最大 35 GiB/600,256 成员，saved 档最大 3 GiB+16 MiB/8,192 成员，均来自原完整 reader 的有限合同。每档先流式全 SHA/EOF，再逐成员完整 CRC/EOF/SHA。保存全部成员核验 JSONL，每批 ≤64 KiB/64 行；若每批装满 64 行，分别需要 9,379 与 128 批，合计 9,507。实际还受整行字节帽约束，不能把 9,507 当任意名字布局的绝对文件上界；新输出硬帽为 12,288 文件，超帽明确失败，不省略成员。不能沿用较小的 8,192 文件帽。

大档不复制到新输出，不执行解包到路径；原固定 descriptor 和所有成员核验记录保留。原小件、完整 source ZIP、两边 RESULT/normal/receipt/PROCESS/source before/after、选中 ACK entry 和新诊断完整保留。新输出总帽 1 GiB，独立完整 ZIP_STORED 再需至多 1 GiB+16 MiB，free 门 3 GiB。单输出成员 128 MiB，source 16 MiB。

内存 AS3 GiB/normal4 GiB：没有完整 typed graph/NumPy/model/CAS 物化，主要驻留 ZIP member directory、原 report 的 hash map、INDEX entry identity 和几个 standalone JSON。完整上界没有被声明为能成功适配所有恶意大 JSON 或极端布局；任何触发 cap/OOM 会失败，不能裁切字段。2个整档的流式读取次数和 close 原件复核都计入 work/close，不把哈希成本挪出预算。

## 时限与关闭

reader work1800/close300/absolute2100，CPU1800/2100，normal2400。单 CPU/nice15，不承诺 CPU 独占。以上是可执行有限 cap，不是从旧科学耗时比例推算的成功保证。

每份新输出 O_EXCL→完整写→文件 fsync→直接父目录 fsync→全字回读后才记入文件表。新目录及新根的父目录也有屏障。原件 read 前/后 fstat/path token 与 SHA/EOF；整个任务结束时输入小件再全读一次、token 不变；两大档保持 descriptor 并在关闭时核 token。

任何工作异常先锁同一个 absolute closing，再写失败前缀；各 source/input/archive close 错误独立保留，不能使 receipt PASS。硬期限到达仅承诺已有 durable 前缀，可能没有完整最终 ZIP/receipt；不会删除旧输出或自动重试。INSTALL 和 metadata 使用独立更短时限；不调用 reader。

## 本次尚待真实闭合

冻结前已收到并逐字保存原 f4 的失败 status/logs：job 1a2c4691552-49c7-1b862，exit1，complete/durable，source_after 缺失 legacy 源，receipt.passed=false。本包不消费这个失败作为成功前提。原完整独立 saved reader 的成功与根 actual admission 均不存在于本包已取得的证据中；新 metadata、root review、normal、运行资源和本 reader 的实际结果也全部未执行。见 KNOWN_BLOCKERS.json；新 corrected profile 以后若改变 source/root，需要独立身份修订，不能借本包原 f4 身份运行。V2 actual 不被冒用。所有原 gate、action/Stop/reset/time/cash、hard codec 和 accepted owner 始终只报告原结果。
