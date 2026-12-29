# 独立保存原件读回契约

这是新独立reader的有限设计，不冒充已经写完或执行该reader。已有父reader不能仅凭label相似就准入本包。根在normal成功后独立保存normal和全档，另派reader；未有独审前仅生产者内部闭合。

## 1. 输入和关闭门

绑定本包完整MF、实际request/start/status/logs四件原封套、完整RECEIPT、ARCHIVE_REPORT和ORIGINALS.zip。核同key/cwd/argv/source/binding、exit0/full/durable、全stdout EOF、非截断、无timedout/cancelled、所有保全错误为空。大档逐块SHA及每成员CRC/EOF/SHA，成员集合与archive report完全一致。

不得只从RESULT passed推normal成功。失败读回是另一语义：保留producer_passed=false，核实际prefix，不能补owner接受。源前后闭合、输入binding、root review及其actual records须全字。

## 2. 五个Store与页

origin在run/origin/evidence，其close侧文件在run/scopes/origin/RETENTION_CLOSE.json；各current/trial在run/scopes/{00,01}_{current,trial}/evidence。所有scope以实际分支为准，最大5。每个INDEX/entries/CAS/dense/stencil/原ACK完整读；原alias与mapping顺序按typed语义保留，不把JSON list/tuple边界直接当原对象相等。

pre-target readback pages须检查完整起止、固定64、无重复缺口、原report顺序/类型、节点流hash与每页完整compare。重组的原头与report流必须对应同一capture cutoff。最终 `iw.pre_target_full_readback` ACK和随后generation seal先于target cache request/return。

## 3. 起点、缓存及owner归属

原起点实际TRIAL/PROJECT/独立reader pins、原request和两个cached tickets精确对应选中W4418。核两原F完整journal、固定H/mask词、packet、共同旧W；新ticket另有本包source/run/scope/iteration/endpoint/newW。不能把它称原F成功。

逐次核共享W原词、八Linear请求/完整返回、八pool mask/count/pooled/norm/unit、F32→F64 promotion和两新ticket。只做保存字/引用关系，不重跑Torch。current与上一接受raw/unit/五标量词一致；iteration1与上一new trial全部payload/output pins一致。

## 4. 同点反向

current必须有完整新N2、原18native命令/8handles/8VJP/71callbacks和五列完整reverse。每行J common_return的row_identity/input_tape/phase=center_reverse/原六字段ACK连接实际新projection。两行embedding seed已含context权重，无额外除二。

八F32 seed、实际八unit outputs、同一个W Parameter的完整J VJP返回、F64精确提升及未修改W分别核来源。它们是条件伴随；reader不将其验证扩展为hard codec导数或统一误差界。

## 5. proposal与选择

完整proxy、原J bar、F32 old/trial W、96个block/每次393216乘积的exact word-slope记录均保留。reader可做独立整数恒等式校核，但须另计该保存值运算，不运行模型。确认固定1/16/20bit、无第二方向/backtrack/H门。

每个trial的18bundles72payload、hard18 Fraction、三oldexports/target cache、完整J/4H、8LIN/0VJP/39callbacks/QUIT及全scope关闭均先于选择。独立按保存F64词的Fraction比较J、四H，不用ROUND显示小数。selected_W只取当前或该唯一候选；决定未执行trial时不能存在被用作接受的future值。

## 6. 资源与范围

核实际条件分支精确计数、0foundation/0FD、最多2W VJP/4N2、5scope、aggregate reservation、文件/字节/CPU/wall上限。既有资源cap并非用量证据，必须消费PROCESS和normal事实。

输出同时给normal、wholearchive、typed causal joins、owner-selection、有限词J单调性各层结论。明确外部adoption=false、泛化未验、四H非约束、strict-real utility未认证。该reader计划与源码本身仍是source-only；根须另冻结reader再实际执行。
