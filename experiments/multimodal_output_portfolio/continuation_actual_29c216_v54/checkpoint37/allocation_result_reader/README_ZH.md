# gap23e9 结果的独立保存算术验收器

本包只有一个可执行标准库入口 READ_TIGHTEN.py。它不导入或调用原消费者、allocation solver、历史 checker、模型、梯度或平方根求值器；也不启动子进程、H或网络。它消费根已下载的完整新归档，在已资格化原点上独立重算规定的有理上界。

**当前只是源码冻结。未运行本入口或任何新上界，实际输入各pin及job保持null。** 根唯一决定实际调用；本包不改变23e9源码、原5达标/3HOLD、新消费者的接受规则或root flags。

## 输入和最小命令

根复制 INPUT.template.json 为一个实际输入文件，填入唯一实际job及以下7个完整本地文件的绝对path/bytes/sha256：正式normal、原start/status/logs工具封套、单独完整RECEIPT、ARCHIVE_REPORT、完整ORIGINALS.zip。使用最初实际start；不能以复用观察替换原启动，或只给tail。normal使用完整原request JSON；start/status/logs使用单一text内容的原MCP封套。所有原u64直接由Python解析，不经JavaScript重序列化。

两个历史原ZIP已经由23e9完整写入新归档的originals/，验收器读取它们的全部成员并对照冻结HISTORY全pins，无需再复制两份同内容大档。新归档中的完整source/必须逐字等于本包provenance的已审原source ZIP。

从完整解包的本源目录运行：

```bash
python3 -I -B -u /absolute/source/READ_TIGHTEN.py \
  --source-sha SOURCE_MANIFEST_SHA256 \
  --input /absolute/ACTUAL_INPUT.json \
  --output /absolute/existing_parent/verification_once_v1
```

交付目录COMMAND.txt给本次冻结manifest的准确literal。输入和输出必须是绝对路径、祖先无symlink；输出目录必须尚不存在、父目录已存在，并在本源目录之外。没有自动重试或覆盖；失败另保留前缀，由根决定后续动作。

## 验收内容

1. 本验收器自身完整manifest与前后源字节、全部输入的本地inode/token/SHA/EOF。
2. 新consumer source身份23e9、正式normal的全部固定literal和唯一三flags变更；完整stdout必须逐字等于独立receipt，status必须成功/完整/耐久/无重试/无截断，job和key明确。
3. 新完整ZIP逐成员CRC/EOF、归档report、FILE_INDEX、source-before/after、实际资源和截止门；只接受冻结成功namespace的全部54成员，不接受失败前缀冒充成功。
4. 两历史ZIP的整SHA、全部100成员pins、原source closing、历史实际checker对12个数学输出的完整绑定。历史PSD、root区间和梯度资格是明确组合前提，本程序不重跑旧40147项checker。
5. 全部8case/333原点/全部原费用平面。强凹候选独立从原u/ĝ/e/μ计算，额外核三种投影范数：Σ(ĝi−Σĝ/4)²、Σĝi²−(Σĝ)²/4、¼Σi<j(ĝi−ĝj)²。
6. 每条UPPER_SOURCES原行的全部字段、原trace/行pin、μ=0 skipped、完整顺序、无遗漏额外行。费用界计算所有原平面，没有挑有利子集。
7. min按完整候选序列的首个最小值选来源，原upper参加；newgap必须非负且≤旧gap，不裁成零。原best整行含换行逐字相同，lower/alpha/target/旧status字符串和原summary全保留。
8. 完整case结果、global RESULT、process完成归属、8例新标签和总数逐项核同。新rational bound重算次数明确报告，不冒称“零算术”；新优化点/模型/梯度/sqrt/原checker调用均为零。

数学依据与23e9相同：全域μ-强凹及合法同点超梯度误差给u+‖Pĝ‖²/(2μ)+2e；μ=0不除。原B≤0、C/Q≥0、c>0、β≥0给每个费用平面的k−bj+max_i(ri−di−aji)。这里重新实现运算及选择，没有调用消费者函数。它只能验证同8个已检查条件模型的保存算术，不能证明共享W、hard codec或真实生成质量提升。

## 输出、资源和失败边界

输出是小型平目录，不再造宿主/安装器或嵌套ZIP：INPUT.original、SOURCE_BEFORE/AFTER、RESOURCES、ARITHMETIC_CHECKS.jsonl、READSET、RESULT、RECEIPT。每个成功核对的candidate行写一条有完整原行pin/计算值的记录并fsync；这些记录只证明已核前缀。最终依据是exit0及passed=true的完整验收RECEIPT，不能只看内部RESULT。

Linux进程进入限额函数开始计45秒工作，唯一关闭15秒，绝对60秒；CPU30/45、AS256MiB、FSIZE16MiB、NOFILE64、CORE0，单允许CPU、nice≥15。外层调用方可另给90秒/512MiB硬限制，不应加预算或并行重试。关闭deadline硬os._exit124，不被异常吞掉。标准库导入/参数解析在内部计时前，外层90秒涵盖这些开销。

完整读总帽160MiB，单新ZIP48MiB/展开40MiB、单成员8MiB、最多256成员；每例最多130旧点/8平面/140新行，最多1120核对记录，记录≤32KiB；原分式≤512bit、中间≤32768bit；本验收输出总帽8MiB、单文件4MiB。所有整数和Fraction精确，未用float判数学上界。时间/RSS充分性尚未实测；硬帽不足须FAIL，不能删记录或降低门槛。

硬杀或文件系统失败只能保全已经fsync的前缀，可能没有最终receipt。source/原输入前后不同、任一公式/归属/状态不一致、未填actual/null、负gap或旧HOLD被覆盖，均不能通过。
