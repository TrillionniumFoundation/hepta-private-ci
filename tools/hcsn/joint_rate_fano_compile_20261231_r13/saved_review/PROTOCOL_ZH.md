# R13：实际保存字节的独立 Fraction 复核协议

本单位只复核已归档结果，不再次运行R13编译器、金融oracle、ODE、Newton、求根或时钟提案，也不写入参数字段。

固定原件为：
- R11 eec777cfa6d679a6033ea17908434021160e4180 的179016B RESULTS，SHA256 3adad43f9fd0fddd808657c9c45320b4ec0b6b6ef095cc9a9d2b4cdf06f8f3fa。
- 81bafa2625b6c22b1c9b244208f6ec66a258ef9e 的597456B保存提案结果，SHA256 38028d60ff7bf162b5291ac9eeff89909b67d6df3bcf313ef1b6edaa4c27e30d。
- R13 01fb79caddaa509586652b002046642ca4e55218 的37780B RESULTS，SHA256 5576011c9f705d2ffc8853da3b61955b5c0ec81b7eaebd849f62ac660786a13b。
- 同commit四个PROPOSED/QUALIFIED F64/F32二进制，必须读取实际文件；两F64每份16B SHA852d902b8605b7815e102d39e2f988ba906aea358bce8d2369a49d069d69083b，两F32每份8B SHAfe67cce0e4d6433e7f2a183c46861b55c4e38fd933081d39a75cfcbec70b34c0。825e2439ce9e4901766c77bf04e82797180c2c9c已有独立Git原始字节下载回读，不以该历史回执替代本次本地输入读取。

review_saved.py不导入原compile_saved、ODE core或其Q192运算。它使用完整未舍入Fraction端点，按实际c的正负步长选取m_c*d端点，再加入[0,11d²]；C使用父原件各实际格式自己的残差。实际s从二进制解码，率端点取正分母的倒数；F端点取正C与正活动比例平方的乘积。中间计算不作Q192量化，最后展示值才向外取到十进制10^-30格。所有准入比较保持原始Fraction，不以展示值代替。

它核对独立均值/C/率/F区间被原保存区间包含，独立真实字段误差被原保存上界包含，并在原1e-9/1e-7门内。完整18项包含原12+16+15门、同场/原域、实际字节、四写入与精确费用、前后输入和本源码身份。只复核原数学前提下的存储算术，不重新证明原ODE、全域FIELD或上游导数界。

执行合同：新唯一execution_id；一次实际两格式保存算术；外部预先施加一CPU、单进程AS256MiB、25秒硬墙钟，源码内部记录20秒预算并在关键阶段检查。外部硬终止须提供独立终态/回收回执。没有重试候选、数据种子或heldout。若Fraction运算不能在预算内完成，保留原失败，不换成浮点近似复核。结果上限128KiB，持久路径且原件只读。该脚本只写自己的审阅JSON；读取7个固定文件，前后各一轮。

所有完成门立即写检查点，格式阶段先挂载。R13原来的离线金融、ODE及保存证明成本仅继承列示，不记为本次新科学，也不声称这些成本为零。当前源冻结不等于已执行；实际单次执行须有后续原件。

命令结构：

python3 -B review_saved.py --r11 R11_RESULTS.json --parent PARENT_RESULTS.json --r13 R13_RESULTS.json --fields fields --output REVIEW_RESULTS.json --source-sha256 FROZEN_REVIEW_SHA

上面CPU/内存/外部25秒须由实际独立派发器在进程启动前施加；脚本会读取验证实际affinity和AS，不接受口头资源标签。
