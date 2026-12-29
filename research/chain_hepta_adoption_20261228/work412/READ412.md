# HRS1 按帧交付与两种粒度

**[已实现]** stripe412.py、requests412.py 使用 Python 3.9+ 标准库，前者单文件兼容 P408 的分段只读接口，后者从真实接收缺口取得本轮请求。沿用应用层 41 B 请求和 41 B 响应头，内容格式升级为 HSD2/HSP2/HSQ2/HSR2，P409 原文件不变。**[已验证]** 本地五项功能测试直接重放 P410 归档的九对原始帧，并以同一 HRS1、同一独立读者和前缀做两种新布局的本地对照。此目录中的结果不代表 P412 已有新跨机试验。

## 首帧与整件如何取舍

四次交付读取 HRS1 的逻辑区间依次为 [0,1383)、[1383,1772)、[1772,2090) 和 [2090,2899)。首区间包含 10 B 头、896 B 配置、16 B HRS1 索引和 461 B 首条记录。后面三条记录长度为 389、318 和 809 B。首区间已经包括原 HRS1 索引，计费时不能重复收取。校验原归档摘要后，打包器再核原偏移表。

每条带切成等长 A/B，C 为两半异或，末尾奇数时仅在该条带末尾补 1 B。重组先核原始份的 SHA-256，再核复原三份的 SHA-256，去掉对应条带的对齐，整件最终独立核验。对跨越多个奇偶边界的范围读接口，无需先取全件。认证、密钥、发布和模型授权在调用方。

| 布局 | 条带数 | 一端每带正文 B | 对齐 B | 每端包 B | 三端包 B | 目录 B | 目录内端点表 B |
|---|---:|---|---:|---:|---:|---:|---:|
| 原 P409 | 25 | 每份 58 | 1 | 1,487 | 4,461 | 2,440 | 0 |
| compact | 4 | 692、195、159、405 | 3 | 1,498 | 4,494 | 432 | 8 |
| parallel | 6 | 231、231、230、195、159、405 | 3 | 1,502 | 4,506 | 628 | 12 |

目录为 40 B 头（4 B 标签、2 B 逻辑长度、1 B 条带数、1 B 组尾位图和 32 B 原件摘要），外加 n 个大端 16 位累计右端点、3n 个独立 SHA-256，合计 40+98n B。每个包持有 39 B 头及 2n B 端点表和本角色 1,451 B 正文，独立响应不需要原件、目录或别的包。供方 CLI 读入自己的整包以便输出包摘要；传输只计所选份。请求掩码第 i 位表示从零编号的第 i 条带。三包、目录和 32 B 目录 pin 的一次静态存量分别为原 6,933 B、compact 4,958 B、parallel 5,166 B，未含代码和外部验收描述。

### 逐轮真实构帧字节

每个角色每批固定控制费 82 B。下表给双向应用层字节，另两列冷读量含目录及其独立二进制 pin 32 B。实际脚本以 64 字符十六进制文本固化该 pin。表中的二进制值是边界计量，未声称以此长度实传。

| 路径 | 首帧双向 B | 四帧请求 B | 四帧响应 B | 四帧双向 B | 首帧冷读 B | 四帧冷读 B |
|---|---:|---:|---:|---:|---:|---:|
| P409 已存 ABC、AC、BC、AB | 1,638 | 369 | 3,269 | 3,638 | 4,110 | 6,110 |
| P409 本地 AB、AC、BC、AB | 1,556 | 328 | 3,228 | 3,556 | 4,028 | 6,028 |
| parallel 本地 ABC、AC、BC、AB | 1,630 | 369 | 3,271 | 3,640 | 2,290 | 4,300 |
| parallel 本地 AB、AC、BC、AB | 1,548 | 328 | 3,230 | 3,558 | 2,208 | 4,218 |
| compact 本地 AB、AC、BC、AB | 1,548 | 328 | 3,230 | 3,558 | 2,012 | 4,022 |

原记录与 parallel 角色顺序相同，冷首帧少 1,820 B，冷四帧少 1,810 B。若目录已经在本地，四帧传输反而多 2 B，正是新对齐开销。compact 对同样两端逐轮条件冷首帧少 2,016 B、冷四帧少 2,006 B。

附加验收计量按两种口径二选一。P408 独立起始值包括 2 B 大小和六份 32 B 身份（整件、配置、四帧），共 194 B。即使目录也含原件身份，这里仍保留独立预期值。按此计量，原记录、parallel 同序、compact 的冷首帧分别为 4,304、2,484、2,206 B，四帧分别为 6,304、4,494、4,216 B。如直接保留 P408 的完整测试描述文件，则改加实际 2,534 B，不再叠加 194 B。两种均不含命令、代码、运行收据、中继编码、文件系统和链路开销。

### 正文峰值与第三端的条件

首组 1,383 B 需要 1,384 B 的双份正文。compact 只有一条带，每端取 692 B，共需两端。parallel 将首组切成 462、462、459 B，按 AB、AC、BC 发送，A、B、C 分别取 462、461、461 B，达到三端平均负载下界 ceil(1,384/3)=462 B。若仅切两条带，任取三端中两对都会共享至少一个角色，该角色必须承担两份，仍至少为 692 B。后面三组逐次按 AC、BC、AB 发送。

假设三端同速同启动、端间无竞争且目录已知，首帧 parallel 的最长角色收发量为 544 B，compact 为 774 B。每端速率 1 MB/s 时单轮理想差额为 230 微秒，若调用/排队的额外成本更大，该估计没有端到端收益保证。换取这 230 B 的峰值差，parallel 初次多 196 B 目录和 82 B 控制。末帧每端需 405 B，旧布局仅需 348 B，因为旧布局在前面已多取跨界字节。单字节随机访问也可能触发整条带，最大正文双份从原 116 B 变为 parallel 的 810 B 和 compact 的 1,384 B。等宽求解器不可直接按份数优化此变宽方案。

若规定后续每轮只可用 AC、BC、AB，首轮虽只需两端，全程仍会用到三端。另一个明确假设是同一对持续在线且每轮均获准提供数据，固定 AB 的四次接收同样通过，费用与两端逐轮一致。若事先允许一次取完整件，三种固定对 AB/AC/BC 都已分别验证，两个新布局每对仅 3,066 B 双向。加目录和 32 B 后 compact 3,530 B、parallel 3,726 B，代价是放弃按需等待和提前停止。

## 运行与隔离

原程序与原收据保持只读。每次创建新输出路径。接收端只需 stripe412.py、requests412.py、reader408.py、pins408.json、独立受信的目录 pin 和对应 index.bin，不需任何角色包。提供端仅需 stripe412.py、自己的 pkg 和收到的 req。禁止将三包或整件当作供方前提。

```sh
# 在 work412 内重建两套包，可选；已有 compact/ 和 parallel/。
python3 -ISBO stripe412.py pack ../work404/archive404.hrs fresh_parallel parallel
python3 -ISBO stripe412.py pack ../work404/archive404.hrs fresh_compact compact

# 接收端，parallel 首轮
pin=bddb70ffdff44a9ffc5355f1b41b71552a98a7f7e1520072c1b4dc8fdd32b785
python3 -ISBO stripe412.py request index.bin "$pin" A 3 1A.req
python3 -ISBO stripe412.py request index.bin "$pin" B 5 1B.req
python3 -ISBO stripe412.py request index.bin "$pin" C 6 1C.req

# 每个独立供方只执行自己的一行
python3 -ISBO stripe412.py serve A.pkg 1A.req 1A.reply
python3 -ISBO stripe412.py serve B.pkg 1B.req 1B.reply
python3 -ISBO stripe412.py serve C.pkg 1C.req 1C.reply

# 接收端，收齐后取首组原始前缀
python3 -ISBO stripe412.py receive index.bin "$pin" 0 1383 prefix.bin 1A.req 1A.reply 1B.req 1B.reply 1C.req 1C.reply
```

保持常驻接收状态时，在一个进程中使用 requests412.py 的 receiver(index_bytes, KEY)，然后按 i=0..3 依次调用 ask(r,i)，得到角色至请求字节的映射。每对请求和响应调 r.accept(reply,query)。首轮 A3、B5、C6，后续 A8/C8、B16/C16、A32/B32。对应调用 Reader.from_receiver 绑定原 P408 输入，reader.switch(i+1) 获取完整帧；最后 reader.verify_all() 做整件核对。r.read(offset,size)、r.total_sha256 和 r.size 接口沿用 P409。未齐时 read 抛 Need(offset,size)。接收器缓存只在进程内，重开需重新加载受信目录及保存的帧。compact 改用 COMPACT pin，首轮 AB 各 1，后续 AC 各 2、BC 各 4、AB 各 8。

## 独立测试

需同级 work404/archive404.hrs、work408 的 reader408.py 与 pins408.json、work409 的 stripe409.py 与 bundle、work410/responses 下 index 对应的九对 req/reply 和 run410.json。只读已有记录，所有新计算在内存进行。测试覆盖两套新布局的 30 份逐片摘要与独立异或重算、六种整包配对、九次独立接收初始化、36 个逐轮收据和 18 次缓存内回滚/回切。54 次视图切换只对应四个固定测试检查点。compact_switched 与 compact_two 是不同路径的同一组角色序列，单独计程序复验，不额外声称独立数据。

```sh
sha256sum -c SHA256SUMS
python3 -ISBO test412.py | cmp - results412.json
```
