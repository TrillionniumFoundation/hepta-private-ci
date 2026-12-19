# 有限公共历史质量下界 LP：独立 runner 与 desktop 四处适配终审

结论：PASS_STATIC_RUNNER_AND_ENVIRONMENT_DELTA_SCOPE_ONLY。本范围未发现需改源的静态阻断；不等于解析验收已执行或真实训练树已准入。
本审阅只读 Git 原字、手工推导并运行作者自己的纯字节／JSON检查；0 H、0 候选执行、0 AST／import、0 模型、0 Git ref。

## 固定范围与阅读事实
- 原 runner：37b026201ae143ab4ef6f651daa9f5f8d2a43b90，231 行／145766 B／SHA256 cebee547f0e28e9e68609787b5e95a2cdd422a5918b0666f40022640617b2d70。
- 独立 checks：15f1b4f50ca009011a61a92df6a048d1ac3bfd59，371 行／18914 B，全部正文逐行读；runner 全部控制流逐行读，六个长嵌入字串另用 JSON 字符串解码逐字核。
- 合同649648af13deae16ceedbf67b89264ceed8b9bd6、manifest050c14921c4ac84cb1ae4a8ae91261eed88d2ab1、templateccdc7ebefb943521e878920b4092084f43088ef1及四正常请求全部已读。
- 六嵌入逐 bytes／SHA256／Git／行数核到独立原件：interval e51a06c、core35475f、LP ac3f666、flow54473a、driver d964785、checks15f1b4；不是仅相信嵌入声明。
- 原三算法模块全文数学与符号审阅已封 peer598523e62be443ab74ab424c1222c6bd3d4c88fb／DELIVERY1ed85b72f227272568a59c1ceaf7e5738e78d10d，本次不修改其源码。
- 原九例7f1a6cbba6fbff7af42633de11736c3156da924e／期望cbf2fc69dec02e4e041419304c9225a3e5072931及新e0d3d0a2e376f53fa4d3fc4f6b1ea6be559fc575完整原字嵌入相等；九例期望与新增手算例已核，不声称本次重跑枚举。

## 关键数学与独立验收
1. checks 从公开 rational pair 回读原矩阵的 primal、dual、Farkas；原 sparse 矩阵校验器已在三模块 peer 独立审，验收没有把 tableau 内部状态当充分证明。
2. 同公开历史的 latent aliases 共用政策；quality 四分量、partition 与 failure mass 从同一完整 law 重算。population floor、fixed initial 与每初态 floor 的区别保留，不能把旧 input 上界迁到新 floor。
3. 原九例预期为6可行、3不可行，共2101张 count 表；只在0／3／7三个声明唯一解的旧例比较具体 counts；非唯一例不强绑偶然最优表。
4. 新51/100例手算：连续 text=49/100，Hamilton=(8,8)使 STOP=1/2<51/100；预先固定整数 witness=(7,9)的质量9/16合规。连续与整数 partition 差为(21/400)(exp(-1)-exp(-2))>0。
5. 新例的手写 dual 采用四个 equality multiplier=c_text、第三个 floor multiplier=c_stop-c_text，原矩阵重算得到49/100*c_text+51/100*c_stop；不借 simplex basis 自证。
6. 有理 Taylor 在u=0／1／2取33阶下界、32阶上界，Lagrange余项符号正确；检查器把该宽包络与更窄 LP／count 包络交叉核，同时要求宽度≤2^-80。没有以F64近似替代这些边界。
7. Generic 手算含 min x, x≥2；−x=−1；x+y=1及冗余2x+2y=2；x=0且x≥1。末例 v=-1、lambda=1 满足 Farkas 列系数0、右端1>0。
8. Hamilton独立期望：K1为16；K2 (15/32,17/32)→(8,8)，TV=1/32；K5 (3/20,17/80×4)→(3,4,3,3,3)，TV=3/40。固定tie次序与正count门一致。
9. 错维数／bool／float／负原变量／非法dual／伪Farkas等10种结果拒绝，与12种输入拒绝分开；不把验收 malformed result 混称原domain例。
10. pivot cap=1 的小例在 Phase-I 后保(1,0)可行点并报unknown；0-work、97变量、2049-bit系数及tableau cells超限没有伪造infeasible／dual／上界。新zero-work Budget的deadline继承主窗，不开新45秒。
11. 完整预期路径的check调用手工计211<256；该数只是源码调度计数，不是已运行通过数。新增15表使总数2116，不新增训练或eval例。

## 时间、资源与产物
- 同一START：算术Budget deadline=min(existing, START+45)，原2M work；alarm约55秒、CPU55/56、58秒出版门、普通外层60秒。共享窗不由case重置。
- AS256MiB、FSIZE1MiB、NOFILE32、CORE0及nice增加5；desktop外层另MemoryMax256MiB／CPU100／nice5。nice累加可能为10，不能把源码内增加5当外层唯一nice。
- setrlimit是固定赋值，不是对任意未知继承soft limit的min操作；没有证据支持泛称会在所有平台只收紧。实际平台准入及有效限额须由ROOT正常启动／原receipt确认，本peer不授权增限。
- 成功预期16文件：10 case、generic、unknown_cases、rejections、report、failure、manifest。14×65536+2×16384=950272 B<1048576；运行同时按尝试写入字节计总量并留32768 B最终出版额度。
- fresh OUT、xb创建、flush／fsync与partial名保留成立；write hash不是独立回读或目录无extra证明。manifest明确不列自身，receiver仍须完整收它。
- 最终出版可被58秒门、OS限制或外层硬停打断。已存report与后续publication error／exit必须合读；不能只见早期passed字段就宣称完整成功。
- retained LP Fraction≤2048 bits不限制所有中间乘积；源码调度和文件cap不是RAM／墙钟必成功证明。实际结果、CPU、RSS与产物身份全部待正常运行收件。

## desktop 最小增量与请求
- 最终 desktop2b96a1b017297b3f1119a6ed86efb2d304b24a86，231行／145852 B／SHA256 5bd40b0bc75e5e825d092a95fa1bf2f399220d77557e619c19de8977486a4935。
- delta5ce39089d6c01d75956c3df091cf730b2cf1cffa恰四替换：docstring环境、fresh绝对OUT、experiment标签、CPython3.13.18→3.12.3门。正反逐字恢复，六嵌入及预算控制流不变。
- PROCESS19fdb2568f9faf5c198a2e094ac43fc55566c75e固定 desktop／usr/bin/python3 -I -B -u／独立源路径／60秒／256MiB／CPU100／nice5；没有借Colab的失败plan执行同request，也没有占用他人runtime。
- 原Colab PLAN339275、EXEC79101、INSPECTfecdd9、COLLECTfee152同request-id与16 artifacts；90／600／90／300是管理调用预算，科学窗仍60。collect1114112另容日志，不改科学1MiB。
- 原CREATE5854f四支持字段、absent与完整source base64逐字同；本次desktop实际CREATE／H source readback不在这份peer的独立收件范围。
- 固定router7b440647992d6a19747b72552a3be602a9542584的CLI未暴露runtime/bind/attach入口；601–608的所有权门只认本request原provision_key、owned_runtime=true、一次提交及非空endpoint。错误文字本身不是合法接管参数；ROOT报告正常plan --help也无该参数，未据此绕锁或改request-id。

114项作者自有纯字节／JSON核全部通过；源码及delta没有因本审阅改动。最终实际通过需要ROOT正常终态与16原件验收，不认证自然总体、共享神经网络最优或生产权限。
