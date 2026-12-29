# FP64 division：首次有限原生资格合同

状态：SOURCE_ONLY；只有 Root 可在完整审阅后派发固定新请求。本包没有执行 H、compiler、oracle 或 native。研究源父为 a2ccc57f41a53bab74a9f4563e4787dc967ffad0；原三叶 owner 父为 ea794dd234b96a14f9db7d1bd914de3ef8167559。原三叶任何输入、入口或 job 不重放。

## 原件与执行身份

Root 已提供并已全文取回父 RESULT：82aa7ae34af2c329589ace46f9eeb1c58fa37048，328270 B，SHA256 03502baee7d0c67de51658a836c9f695dcea3c8f7e17583358caeb815908b169。它记录96个原生调用、63个原整数参考、三叶完整结果及65源码/129预检/额外31 runtime 文件。父原始 H 为 rog/1a2c1a8b023-49c7-15679；H原始封套由Root保留，不在本包猜测缺失fingerprint。

新root是 `/home/qian-qi/ndu-hia-fp64-division-282018-r340-v1`；新key是 `ndu-hia-fp64-division-282018-r340-v1-qualify`。原已资格的venv launcher、`-I -B -S`、GCC15、GNU ld.bfd均绑定原实际预检身份，不重新探测/下载/安装。旧root/target不写；新root存在即拒绝，不以新key绕过旧unknown。

stdin只部署68件：52件compiler、2件Hepta候选、4件参考文件、7件owner、2件authority、CONFIG。328270 B父RESULT完整正文仅随审阅包保存，不重复塞入stdin；其31个额外runtime条目严格提取到PARENT_RUNTIME并钉原RESULT hash。原53505 B预检stdout完整部署。新运行在开始和结束分别完整读129+31个既知身份，并另保留当前实际加载的module/maps快照。maps因新ELF加载变化不冒作文件内容变化；这仍不是完整OS读闭包。

## 唯一次序

1. create-only验证并部署全部源码；先保存原stdin、bootstrap自身、source freeze和创建metadata，再导入私有owner。总时钟从bootstrap第一行开始，不在导入后重置。
2. 核源码、实际Python/LP64、34个HIA selector与原tool selector为空、129预检和31父runtime文件。之后只导入当前新root的52件compiler。
3. 原raw程序分别换成official v9与research.v1，两次实际assembly均必须以E_HIA_OPCODE拒绝。保存完整负源、原错误、started/returned事件及P01/P02 JSON；不调用官方服务。再各装配一次两个research.v2程序，并复用返回对象，禁止后面重复装配。
4. 执行一次完整60-byte `Code.fp_word_rne(div,rbp,-32)` 编码fixture，保存原字节。以原API创建raw和checked两个新ELF：emit→compile（compile内部再emit），不复用旧ELF。原MXCSR观察helper另作一次同原flags的GCC编译；它不承担数值除法。
5. 只执行一次固定整数参考：48 raw calls＋28准入checked calls＝76次`division_word`。20个checked输入在finite/分母门拒绝；这些wrapper行不是额外oracle call。48对输入、预期word和status逐字继承a2ccc。参考失败保存全部started/returned/整数审计及首错，停止native。
6. 保存从已完成参考绑定的完整118项native菜单；分别以两u64 scalar ABI和原borrowed-byte ABI调用。所有候选调用前durable记录intent，返回后保存完整word/status和原caller bytes，不把raw scalar的低32位当Core状态。
7. 从实际RAW_D13返回及已存D11/D13参考值，做一个直线整数身份审计：RN(1/3)=t·2^-54，t=(2^54−1)/3；5t/4的余数为1，故倒数再乘的RNE word为3ffaaaaaaaaaaaaa，直接除法的word为3ffaaaaaaaaaaaab。这个审计单列1次，0额外native、0额外通用oracle；不冒称旧mul叶被重新执行。
8. 保存所有原返回、counts、前后源码/runtime与首错/late errors。RESULT保持原self-excluding输出快照规则；其自己的pin从原stdout取得。

## 固定菜单和调用计量

| 类别 | native调用 |
|---|---:|
| 48 raw pairs | 48 |
| 同48 pairs的checked入口 | 48 |
| empty/short/long length | 6 |
| null/wrap/extent/完全重叠/部分重叠 | 5 |
| adjacent-canary成功 | 1 |
| 原五MXCSR模式各重复raw D11与checked D15 | 10 |
| 合计 | 118 |

raw共53、checked共65。checked常规失败须整caller page保持原字节，成功仅允许目标8B变化，输入及canary必须相同。全部返回为u64，高32 ABI与低32 Core逐项检查。非空输入先设只读页，结束恢复；adjacent在同一页但两个range严格分离。ordinary拒绝、异常截断、硬件fault三者不混淆。

成功计数固定为4 assemble、8 verify、4 emit、2 compile、1编码fixture、1 helper build、2 linked leaves、5 logged tool commands；3 retained-image loads（helper+2叶）；118 intents/returns；MXCSR get474/set237/mask1；mprotect128。reference module的通用8192-step guard原字保留，而本固定76-call菜单最多456个显式tick，owner仍额外要求原2048-step/8192-bit帽。直线identity审计的整数不超过64位，单列，不冒充Python微指令总量。

## 资源和失败范围

H600s、CPU100%、2GiB、nice15；work500s，绝对finalization≤550s且窗口≤45s；原读512MiB、写16MiB、stdin1MiB、source1.5MiB、单image1MiB、journal8MiB/4096 events均不提高。每个HIA链接≤80s，helper≤60s，都受同一work起点的剩余额度约束。资源统计是owner显式计量，不覆盖supervisor自身存储。

继承原Evidence与runtime_bindings全文、原MXCSR C源；继承sealed memfd加载、全MXCSR恢复与清理首错路径。新增raw路径同样先intent，返回后保full word、恢复caller MXCSR；任何调用/cleanup/输出错误停止后继，不fallback，不重试。未完成进程只保已取得的durable前缀，不能保证外层kill后仍有完整RESULT。原compiler可能清理未发布临时文件，其日志和已经发布的object/ELF均保留，不编造不存在的临时原字节。

36个成功输出与唯一额外BOOTSTRAP_FAILURE路径在COLLECTION_PLAN列全。收取只观察原job，完整原H终态+双EOF后按version固定binary read；缺件/短读/超限均保原错，不重复构建。SOURCE_ONLY保存不自动授权该H或任何后继数值入口。

## 数值与科学边界

研究schema为`fp64_words_research.v2`，不修改official/issued profile。raw允许IEEE Inf/NaN，所有NaN统一qNaN；checked只允许finite numerator、正finite denominator和finite结果。RN是nearest-even、gradual underflow，临时屏蔽异常并恢复完整caller MXCSR。实际操作为DIVSD，没有C/Python/libm数值fallback。

保持原residual先返回门；只有未接受时才求slope及直接r/H′。这份有限资格不融合三个旧叶，不证明ell/t witness、implicit root收敛、七个numerator来源、费用/时钟/协方差或同θ总梯度。same-forward只是上游仍须绑定的条件，不凭本fixture生成真实模型tape或完整forward/backward资格。

原48+30的源码库存错误和修正前六件文件仍在history中；当前为48+28，输入/断言/数值算法从未为通过门而删改。
