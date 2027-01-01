# Indexed13 独立静态审阅 V1


**结论：限定静态审阅通过，无 must-fix；未执行 HIA、VM、native 或待审 JavaScript。**

固定 public 仓库 TrillionniumFoundation/hepta-private-ci，源树 e892fb8b377894a8563b3becb3307ee56e44bb0a，prefix hia_q16_indexed13_prepared_v1/。RUN blob389d6d9bf507e2ff0a0ee92c7da4e17a96cf2df4，CHECK blobed218ccec14ccde5d4b89587b399ec0e0dbcd85c。完整身份见同包清单。

## 覆盖


逐段全文读 RUN、CHECK、协议、request、literal、Core、inline2差分、buffer/ABI两来源、workload schema与freeze，共11件。另对完整62331B workload做JSON描述符及26份原始buffer字节SHA核对；没有解码F32、运行预言或Core。12份取得原文的Git身份全匹配，11项freeze成员匹配。26文件inventory已读，其余未全文审，不冒称全闭包审阅。

## Core与13预言


4函数/21blocks/137ops=30+12+11+84。Q16先按abs raw≤0x43800000门，再安全移位、ties-even、恢复符号；±0同0。raw32最后读取offset504+8≤512。query长度门先于body门；1536中心和12半径全验证后才alloc1024。中心≤2^25、半径≤2^55；差平方和≤2^57，无u64溢出。全部query量化后才搜球，末词NaN不会提前命中；距离部分和单调。所有分配后正常出口均drop owner，borrow/end块内闭合。

预言[12,1,0,0,0,13,13,13,13,13,14,14,14]成立：2hit、3miss、4非法query词、1query长度、3body拒绝。first-hit与R=0是本Core语义，不冒称科学球不交或旧factor合同。未覆盖alloc失败15、所有中间索引、全部边界或全输入native证明。

alloc=[1,1,1,1,1,1,1,1,1,0,0,0,0]；loans=[267,256,140,140,140,0,0,0,127,0,0,0,0]。每workload共9alloc/1070loan，767缓存写+303距离读，771quantizer调用。两外部根独立（含空根），总142368B，单例12896B；Core heap1024B另计。

## ABI、协调与留存


实际borrowed-byte ABI为两readbuf→四pointer/length words，bytes_hex/fill描述符、零长度与extent门匹配；不宣称unsigned-scalar checker已覆盖shift。当前selected实现/部署仍须正式proof身份核准。

8mutations=2artifact+context+candidate+verifyCore+emit+verifyEncoding+evaluate；旧context不重放。UNKNOWN仅原工具/参数/key/operation，至多4RPC/逻辑操作；8+最多12分页逻辑读取给80RPCcap。3critical JSON整件SHA后解析，每件≤4×65536B。新操作前客户端300s门不是inflight强制终止，有限原身份reconcile另有范围。300s context/10s native/256MiB/1candidate/0modeltokens保持。

同一ELF两角色、13case、0warmup/1rep，即26VM+26native。emit与encoding再emit/link共两build。RUN仅完成链，success仍false；完整retained验收另行。CPU/RSS null，Date.now非CPU。

CHECK计划194次：前段25+两角色各71+跨角色26+完整计数1。全行readbuf长度/SHA、values、combined与VM资源表接对；这不是194已执行断言。VM计量不冒充native计量。global ledger私留、公开仅本context；ELF二进制custody另需收取。16MiB/512page/64artifact是后续收取合同，非全环境故障保存保证。

## 历史与执行边界


审阅元数据脚本首次误把expected对象当数值，停止于route0；按真实status/values/buffers结构修正后完成字节核对，0目标调用、源未改，失败保留。Root既有94检查不计为本审阅执行。无H/HIA、编译、VM/native、模型、资格、commit/ref变更；仅新未引用审阅对象。
