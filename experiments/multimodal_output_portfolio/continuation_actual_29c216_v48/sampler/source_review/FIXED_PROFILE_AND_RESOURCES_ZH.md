# 固定八组资格与有限资源

## 1. 本轮实际数学范围

只有root可决定/执行资格；本包作者0函数调用。纯资格不导入GC adapter、NumPy、模型、codec、native、目标或系统随机源。

| 组 | 固定输入与输出检查 |
|---|---|
| Q01 | 94个零logit；exp(0)精确1；counts差最多1 |
| Q02 | 94个交替-256/+256原word；47个极小真实tail各仍有至少1个计数 |
| Q03 | 5行动零log权重；normalized与raw质量偏移严格区分 |
| Q04 | 输入mask只准Stop/I；各计数恰好M/2 |
| Q05 | 原wire q=.75,p=.25；计数(3M/4-1,M/4+1)，TV=1/M |
| Q06 | 五law全部197区间的394边界映射；另10个完整draw，只用固定0/M-1字 |
| Q07 | 6个拒绝：NaN、wire不配对、15字节、law身份改动、Stop禁用、零reference权重 |
| Q08 | 有理CE/C0误差传播及严格余量，不执行C0或新NDU图 |

全部为明确合成数据，不冒充开发输入或真实owner。没有Monte Carlo或随机性通过主张。

成功固定账：4个log-law准备（94+94+5+2）+1个event准备；195 exp-interval、390 exp-point、4 log-interval、8 log-point、4 ln2；总计数运算≤400000。每law≤100000，word/fraction整数≤4096bit，区间端点≤384bit。内部基本运算不伪称每步独立fsync；完整exp trace在该weight返回时保全。

448个完整JSON journal：195×2 exp请求/返回，4×2 normalizer，4×2成功log-law及1个NaN失败准备请求，1×2成功event及1个失败event请求，10×2完整draw及2个失败draw请求，8×2组请求/返回。Q07其它拒绝在固定组请求/完整返回内，不补造未进入的callee返回。394个partition helper返回完整列于Q06。

实际whole result须匹配这些账。失败保存prefix，不增精度/项数、不重试。

## 2. 保全体积与绝对资源

每weight的2个exp-point+1 interval+1 wide，原单项上界合7040B，加输入/计数/包装保守<10KiB。完整law/组返回另有512KiB硬门。journal总16MiB、最多600文件，最终RESULT≤3MiB；INDEX/SOURCE/PROCESS/ERROR/RECEIPT各≤256KiB。

不用压缩率：STORED ZIP封600 journal加至多6个≤256KiB元数据和3MiB RESULT，小于21MiB；有限短文件名/ZIP头仍在32MiB门内。完整SOURCE另钉，不重复放科学档。原目录加ZIP小于64MiB，执行前要求128MiB可用空间。

work120s；D=min(entry+150s,开始close+30s)。工作alarm先武装同一不可捕获D再抛异常；close不延长。receipt、stdout flush、os._exit全在D内。CPU软100/硬120s，AS256MiB，单文件32MiB；normal建议180s/1CPU/256MiB。源预算不是当前I/O或调度能完成的预测。

SIGXCPU默认终止、绝对D或存储失败只能保证已durable prefix，不能承诺完整ZIP/receipt。新文件均fsync文件和目录，输出必须不存在。SOURCE前后全MF/完整bytes/单链接/无symlink核对；数学不写源树。

## 3. 真实GC库调用另列

sample_and_emit最多99个exp、2个log normalizer、1个exact event（Stop无event），32或48随机字节、原13个codec调用。已存在GC全枚举和owner/tape内存不在纯八组256MiB内。真实caller需另核来源/预算/保全，不能借纯资格normal准入GC。

原F64 policy、strict compiler、machine draw均须计入真实执行账。缓存law需同node/source/owner/allowed/words全字绑定。已算八child或预处理不变成免费；没有新硬件现金价格假设。
