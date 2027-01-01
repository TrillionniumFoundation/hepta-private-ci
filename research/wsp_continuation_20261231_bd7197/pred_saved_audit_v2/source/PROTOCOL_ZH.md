# PRED v4 保存数据独立审查与原字保全

## 边界与固定输入

这是一个新的保存数据审查，读取已完成的 v4 结果，不运行科学任务。原科学身份为 ROG job \`1a2d1dda2fa-5600-11c7\`；固定 case 为 \`/home/qian-qi/HeptaRuntimeTasks/wsp-pred-fresh-seed-bd719729-v4\`。原 source freeze、协议、环境和 RESULT 的 SHA256 已写死在 audit_common.py。v4 之前协议的 32 个 seed /64 个镜像流曾暴露，这一事实保留；本轮预注册新 seed base 为202701030900000，两族相差10000，各16个 seed，seed 整数不是市场日期。

源码在审查执行前独立封存。Root 必须提供原 provider 工具记录的确切原字 descriptor、原 request digest 和显式 JSON 字段路径，逐个绑定 job/status/exit/timeout/complete/durable/terminal-confirmed。字段可经明确的 @json 步进入保存的原工具 text 内容，但不支持模糊搜索、从文件存在推断终态或手填成功。Root 应复核路径指向的是 provider 的权威语义。新 Root admission 只授予一次保存数据审查，科学调用0；false 模板不能执行。

## 本次独立核验

1. 逐文件验证原35项包、18项科学输入、SOURCE_FREEZE.v4.json、PROTOCOL.v3.json、seed registration、原831413 B环境文档、2076个运行时文件和总126123507 B。运行时当前 hash 两次验证与原 owner 的前后身份检查是不同证据。原科学用 nominal venv Python；原环境只记录的 /usr/bin/python3.14 base executable 不会被执行。
2. 绑定原 RESULT/CLOSED、完整29类 entered/completed、原实际生成/统计计数、主结果及原 saved verifier 的全部数值门。检查原唯一 child 的 intent/startup/exit/reap/PGID清理与最终日志。这里只继承并核验原 reference verifier 已保存的证据，不再次计算概率或参考递推。
3. 用独立 struct 读取两个完整 trace：8320帧、20775168逻辑槽；检查 header/footer、每帧SHA、streamSHA、frame顺序/方法/model身份、全部dense/sparse字及负零原位保存，重建位级logicalSHA。检查8320个原baseline log slab与保存SHA。只验证格式、有限域和字节身份，不重做 normalization、posterior 或 forecast。
4. 逐原 INPUTS/RECORDS验证32 seed、64 mirrored flows、4096 observations和镜像关系。读取保存的20480 score行，以其确切 binary64值对应的有理数独立聚合，核14个stream指标、16pair/族、32pair总、所有5方法及六组预定比较。对14指标全部保留正负、不利分类和终值方向。重复seed的64镜像不能当64独立样本；不同PRNG seed的独立性是研究任务假设，不是本审证明。
5. 样本方差由16个pair差值精确有理计算，对原 sample_sd 检查其平方区间，容差沿用原1e-10。原bootstrap resampling matrix未保存；本审只检查其两端顺序及落在pair差范围，**不声称bootstrap端点已独立复现**，也不调用random。若未来需要该项，应另立明确的新工作，不能隐藏在此审查。
6. 两RAW.zip的所有14成员CRC/长度/SHA均对未压缩原件核验；原run manifest完整核验。原家族PROTOCOL.json是冻结协议对象的canonical JSON序列化，可能与缩进版PROTOCOL.v3.json字节不同；审查验证准确序列化和对象身份，并分别原字保全二者。
7. 审查全部原case文件前后不变；原包自始至终不写。新输出以create-only写入独立目录，异常保留部分原件和明确lower-bound计数，不自动重试。

## 原运行时资源观察限制

原 provider exit0与owner的请求限制、实际CPU/墙时/RSS记录会核验。运行中cgroup未捕获；迟到observer仅看到inactive/dead/unit清理后的infinity，不是“实际看到1CPU/1GiB”的证据。本审报告固定保留此限制。

## 禁止的工作

不导入NumPy、SciPy、Torch、任何原actor/contract/scorer/reference、SDK；不生成样本、不重演Random/PCG/MT、不评分预测、不训练、不运行VM/native、不创建子进程、不联网、不发布生产。audit hook约束上述Python入口及新输出写入，但不冒充OS级通用系统调用追踪。本次Fraction仅聚合已保存score标量、方差、pair均值，不重建score公式。

## 单独资源合同

科学预算保持原样。本次新的保存数据/归档预算为：

- provider wall125秒、CPUQuota100%、memory_max536870912 B、nice15；
- worker从Python入口开始绝对120秒；RLIMIT_CPU soft90/hard95秒；
- RLIMIT_AS与单文件RLIMIT_FSIZE均512MiB；
- 原case输入完整树至多384MiB、512文件；单个原文件至多128MiB；
- 原家族trace≤96MiB、sidecar≤16MiB、RAW.zip≤120MiB，原科学总artifact≤256MiB；
- 新私包≤512MiB、≤640成员，metadata输出≤8MiB；
- 只有一个审查process，没有child。provider对Python启动及外部调度仍是最终界。无预算内自动重试。

这不是已测得的审查耗时：原manifest约290MB（两RAW.zip与解包trace均在），逐字核验、压缩和再读取需要额外I/O。两次当前runtime hash另约252MB，原case重复核验和新归档CRC带来多轮只读I/O。120/90上限是审前明确的新资源合同；超限就保留失败，不回写原科学成功或扩大其预算。

## 原字私包及公开投影

新私包完整保留原case中 source、metadata、scientific outputs、未压缩trace、两个RAW.zip、owner所有记录与Root原工具记录。所有原内容直接以 \`original_case/\` 成员保存；新审查源、配置、admission、pair结果与报告分别归档。DEFLATE level1仅是新运输容器，不能称其字节是原科学ZIP。每个成员有SHA/长度并完成CRC+SHA读回；原RAW.zip作为成员仍原字。

2076运行时二进制/stdlib文件不复制进新私包，其原完整descriptor已经在原ENVIRONMENT，另存当前前后hash复核结果。原工具记录及配置中的能力值只进入0600私包。公开报告采用明确白名单，不直接公开原工具对象、capability URI或私有Git locator。私包末次AUDIT_TERMINAL和外部工具终态产生在归档之后，因此需单独保存并与私包hash绑定，不能假称自包含未来终态。

\`SAVED_REVIEW.public.json\` 先标CHECKS_COMPLETE_CUSTODY_PENDING；只有完整私包校验、末次fsync、真实外部exit0和AUDIT_TERMINAL共同成立才是完成。报告不替代旧12个质量门、两个high-hazard门或真实Pocket金融任务，也不构成生产采用。

## 结果消费与保存

Root收到完成原件后，唯一审查授权方将私包及最终终态上传Library并保存库身份/xattrs。公开curated结果与源可由Root挂到既有Git研究分支；本实现不更新ref。保存失败/UNKNOWN时不得重放原science、不得把缺少日志解释为0调用、不得以摘要重建原字。

## 控制修订 r2：CPU 分项的取样时点

原owner在构造terminal时先取 owner_cpu_seconds，再次调用cpu_self后加已收取child CPU形成aggregate_cpu_seconds。这是两个按源码顺序取得的快照，不存在已声明的10微秒间隔上限。未执行r1审查源额外加入的1e-5秒差值硬门因此移除：r2仍核所有分项非负、后aggregate不小于早期分项和、原aggregate≤300秒，实际差值单独报告。科学/统计/trace逻辑、原计数门和本审120/90预算未变。原r1源码与Git tree原字保留，只有Root的源码物化已经派发，auditor未执行；新审计root/key为v2，不重放或覆盖旧身份。
