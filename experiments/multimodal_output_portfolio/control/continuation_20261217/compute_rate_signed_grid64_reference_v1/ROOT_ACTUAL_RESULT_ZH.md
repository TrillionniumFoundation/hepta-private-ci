# ROOT：Signed-d 分配算法首次实际运行

## 已完成的工作

源码e2b7b1c22c6a9ff9680b70d408345c8eb3779d2f已全文审阅、独立peer检查、正常创建并完整逐字读回。
首次正常H作业1a28c386215-774e-7101，request digest f57c8306ef633171228968af2f5b7870f2348bc5ee6bd465fecab70c2d75f173；
原状态为succeeded、exit0，55B stdout、0B stderr，output complete/durable且terminal publication confirmed。
原START中的完整u64 fingerprint按H原字保存，没有经JS Number重序列化。
任务使用已冻结60s/256MiB/CPU100/nice5配置。此前普通desktop、x230、rog健康检查超时；随后同一正常desktop接口写入/完整读回和启动实际成功。没有另开第二份科学作业或改资源上限。

实际完整report c200c4c70e9380e460d8fd8d9e39acf9eb98f048，
SHA256 a465d1fa084ba7af6cbc70e7de89fcef76e6ced74991bf8971b70ffba3d1c454；
manifest cbfa080f659b055df1c1743ef86859d20b3a775e，
SHA256 5987dc6e09e8e8ac8246a79a936f01e65bcb9aab282e698b5f8a7cd1c9317e4e。
二者均由完整固定版本binary_read接收，并保留H原文。
16组输入全部通过、12项指定拒绝、766,480个完整格点、7,380项内部检查；error=null。

## 方法的实际区别

普通direct-greedy在固定负系数反例得到[0,64,0,0]、值−2；新算法得到[64,0,0,0]、值−1。
源码实际执行并保存该错误算法的64步轨迹；负系数不再只是拒绝输入。
单一正通道例得到[1,63,0,0]，整体格点损失上界32/2^30；混合符号例得到[0,2,62,0]，上界56/2^30。
signed_boundary得到[0,3,61,0]，上界12288/2^30。对称全正例仍为[16,16,16,16]，上界576/2^30。
zero_dominant例给正系数通道零整数份额，印证代码没有把连续严格正支持错误套到有限格点。
这些误差字段包含目标区间宽度与正前缀Gamma，不能直接冒用旧非负HIA packed-gap接口。

## 真实成本与接收状态

报告记录CPU user2.515588秒、system0.025025秒、总2.540613秒；worker wall2.9653081679716706秒、RSS19,988,480B。
口径为最终report写出前快照；不声称是完整工具链/云费用，也不与不同输入的非负版作速度胜出比较。
原报告UTC时间2026-12-19T02:53:59.650255+00:00按原件保留。
21业务文件252,292B：manifest列19叶245,804B，加manifest3589B、report2899B。
没有增加RNG次数、删除失败输入、挑选seed或调整算法后重跑同一试验。

完整report/manifest及19叶现已全部接收。三个正常read_multiple_files批次逐项匹配原manifest的bytes/SHA256/version，245,804B叶正文全部原字保存；完整接收索引为3ea2b6fd79cc3205870acd0dfa85b968f0a46410。
首次叶读取与前两次stdout读取的SSH/deadline失败仍保留。随后原job正常process_read已取得完整55B stdout和0B stderr，两流eof=true；stdout为252292 bytes、21 files、passed=true、error=null，与完整业务文件及终态一致。
接收只读同一作业/原版本，没有再次科学执行。独立原件审阅1e5f997cda4c2462af582839861a6eccbc311d17已完成，7848项自有数据谓词全部通过；原worker的7380项检查另列，未混算。完整保存的区间、选项、前缀、目标夹逼均一致；没有在接收中重跑oracle或RNG。
prepared合同、PROCESS和peer仍保留运行前状态文字，实际状态以本节和actual原件为准。
本次实际通过适用于固定signed-d可分离整数子问题；连续有向根求解、一般NDU、自然收益与HIA native分别验收。
