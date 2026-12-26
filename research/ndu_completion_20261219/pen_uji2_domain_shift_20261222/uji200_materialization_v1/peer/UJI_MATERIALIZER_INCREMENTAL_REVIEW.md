# UJI200 create-only materializer：独立增量审阅

## 结论与范围

对 DELIVERY_INDEX ccfca745780f015525306f35733927dc4f9712d5 的限定审阅，未发现新增正常路径确定阻断。原18件科学源249435 B及原702 B AUTH模板均逐字保持；本结论不把 source-only 包当成已材料化、已取得先决H0或已运行200次比较。

全文审读 materialize_uji200.py（d8538d82fdfc38dd769ab78f51569d7692bac0f2，17770 B，373行）与全部12-hunk差分；完整读取配置、map、plan、request、manifest、作者STATIC。独立读取原18件全文用于SHA/嵌入同字接合，仅对原 run_uji200.py 和 pen_uji200_inputs.py 的AUTH/先决输入门补语义核查；没有重新宣布18件科学算法全审通过。父73715cb94b17af0f07d998dfd78f150f7020c660沿用已完成的MiniLM材料化审阅，另核本次精确差量。

总30个对象644598 B首末完整读取、长度/SHA和原字均同。0 Python/AST/compile、0候选/materializer、0模型/Owner/H/host、0普通ref修改。V8只用于文本差分、摘要/身份比较和整数预算复算。

## 精确差分与原件接合

PARENT_DELTA.patch 790e3eef28977e10954fe4e8876ee5a2253579cd：12 hunks，+83/-65。对父16318 B和新17770 B分别正反重构，含换行，完整字节相等。

CONFIG的18行与原adapter INDEX 1219ee4c83a723a8d9beee1bcef0d0c0e92cd0e9、SOURCE_MAP及逐件原blob全同；SOURCE_FREEZE 9308ca81385eee9fce290a5efd49ea956ce22ef0固定17个其他文件，2049 B/SHA7659a94995a21d2ae02af4e5a383fda542af02db38c0b831ede4e448d273024f。原Owner 6b52886a069e834bb7a76ec6302da90ab971b423 未改。AUTH模板68f11ffff5be905c1fb17cd48d966260c1559f0f原字；不是在模板中预填成功。REQUEST.args[4]与新脚本全文相同；args[5]/[6]/stdin仍由Root以同一批准CONFIG的字节数/SHA/原字绑定，模板false/null不能直接派发。

## 各门的实际位置及含义

1. 新源L185–270：全部内容/冻源/批准字段和typed先决项在任何mkdir/open-for-write之前验证。JSON重复key和非finite常量拒绝。18文件路径固定、文件集合与freeze逐项相等，总字节249435。AUTH只允许修改五个明确字段；source/output/freeze/limits及其余原字段保留。
2. L245–268：data/parity各有publication、H、RESULT、MANIFEST四项。H要求整数exit0，complete/durable/terminal_confirmed/双EOF均真，timed_out/cancelled均假；job_id、请求digest和各完整pin有界。RESULT上限2/6 MiB、MANIFEST64 KiB，与原pen_uji200_inputs.py L27–43一致。新门对零摘要、空pin及过长job_id更严格，但不拒绝正常实际记录。这里验证Root绑定的原字结构，不自行查询H，也不证明其科学收益；原runner另读原RESULT/MF并执行准入。
3. L273–296：只沿固定祖先O_DIRECTORY|O_NOFOLLOW打开既有owned root；不创建、chmod或替换旧root。初始ordinary顶层清单至多61项。fixed48_source_v1、AUTH_fixed48_v1.json、receipt和fixed48_run_v1必须全不存在，之后才创建一个0700源目录。
4. L111–171、L297–317：源18+AUTH1共19件以O_EXCL|O_NOFOLLOW、0600创建；每次尝试保留opened/written_bytes/synced/complete。每件立即fsync、close、完整EOF/SHA/普通nlink1/owner/mode及fd/name stamp核验；第二遍要求与第一遍完全相同的九字段metadata。38次payload读回之外还有receipt独立完整读回。只写新目录和指定新AUTH，不执行payload。
5. L173–183、L303–317、L352–355：旧顶层名字和九字段metadata首末相等，只允许source+AUTH、最后再加receipt；输出目录始终不得新增。该门不递归读取旧目录内容，不证明全局writer排除或POSIX名称CAS；新源目录的完整成员清单是在第二遍之前核定，不能扩成并发无干扰证明。
6. L319–373：首次主错误保留；main清理后再写独立receipt。receipt读取、fsync、最后inventory及所有close均能使最终ok为假。先写出的receipt.complete不能覆盖迟来的失败。Root必须同时核最终summary、原H终态/exit0/双EOF和receipt。stdout或序列化门失败同样不能算已完整成功。部分新文件保留，不删除、覆盖、回滚或自动重试。

## 独立预算复算

C=配置最大524288，S=249435，A=批准AUTH最大65536，R=receipt最大65536。

- 正常完整返回、无short-read时的显式read请求上界：C+1+2(S+A)+38+R+1 = 1219806 B；返回字节上界1219766 B。硬帽2097152 B。short-read会增加请求预约，继续受同一硬帽，不能把此正常上界当全部失败路径实测。
- 新payload+AUTH+receipt写上界：S+A+R = 380507 B，小于524288 B。
- 正常显式open65、tracked FD峰值7、fsync24、read79、full-return write20；61个旧顶层项时metadata348、目录项206。均在128 opens/16 liveFD/128 fsync/4096 read/write/1024 metadata/512 directory entries内。
- H60秒、工作30秒、收尾50秒、256 MiB、CPU100；仅是拟议上限，未证明真实时延足够。单个文件系统调用非抢占的事实保留。scandir内部FD、解释器/stdio隐式I/O不冒作上述显式计数。
- 原UJI200科学H600/work540/final580/8 GiB/CPU200及所有数值/质量门原字不改。

一项非阻断精确计量勘误：EXECUTION_PLAN预算名stdout_summary_bytes_max=65536，源码L370–372检查的是summary JSON本身的UTF8长度，print另加1个LF，因此完整stdout线的源级上界为65537 B。请求没有声明一个65536 B外部stdout硬帽；固定正常摘要远小于此界，本项不是正常路径拒绝。后续记录应把JSON体与带LF的传输字节区分，不能称65536已包含LF。

## Root后续接受边界

本审未填source_publication/approval、AUTH、CONFIG或任一H实际字段。Root仍须绑定真实data和修正parity原件，并核其完整终态。材料化通过只准许随后原runner独立准入；它不改变旧负质量、不证明200行收益、不增加actor或任何模型调用权限。

建议保持冻结执行源；除上述stdout一字节口径外，没有本限定范围必须先修的新增源码问题。
