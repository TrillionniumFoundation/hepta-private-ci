# V2 decoder / container / body：唯一新资格准备协议

状态：SOURCE_ONLY，当前所有资格、decoder、body编码、legacy wrap、RNE、gate query、VM/native/model均为0。本协议与源码仅供Root/独立peer全文审阅；不是执行授权。原24-call append几何资格由Root既有任务完成，本包不重复它。

## 1. 准入对象和一进程边界

未来仅运行一个owned Python标准库child：run_qualification.py，引导同目录qualify_codec_v2.py及四个固定核心模块。入口显式插入经外层逐SHA固定的源码目录，以兼容python -I -B；不得依赖不受控PYTHONPATH或site包。所有源/固定原件在执行前后核完整大小/SHA，stdout/stderr及权威终态完整保留。

本包不提供自动调度、不自行执行、不安装、不联网、不读取checkpoint/NPZ、不调用旧V1/旧suite/append core。没有shell循环、自动重试或模型fallback。

拟冻结资源：1 CPU，AS512MiB，CPU20s soft/25s hard，whole-child wall40s，owned cleanup最多5s；stdout≤1048576B，stderr≤65536B。stdin恰为固定LEGACY_INPUT_ORIGINAL.json的11398B；child一次read(cap+1)，过长或SHA不符即拒绝。外层使用正常可用资源路线，不修改已有profile。若所选主机不满足，应在派发前按新明确host绑定处理，不把源本身当资源控制。

外层要记录attempt/handle/terminal/reaped实际身份与完整成本。Popen attempted但未获得handle不能推定0执行；unknown时CPU/RSS=null。kill后须有界reap，晚观察到超wall的终态不能判成功。source/json写入和最后flush的外层成本不能省略；parent开销与whole-child成本分开。未知任务只观察原durable身份，不重复派发。

## 2. 独立预言与原件范围

所有数值fixture是新构造的F32/F64原始整数bit pattern，不使用Python浮点求expected。N1原型e0、parent全0、δ=(1,-2,0)，应只在三行第0坐标得到1、-2、0；其余全+0。N64只是64个同型记录的layout/容量控制，不是64个可部署分离Cell，不能从它推出geometry合格。

独立wire oracle使用struct.pack构造固定header和record，生产encoder使用to_bytes/slice。所有expected patch逐字来自手算字词，不调用生产RNE来生成答案。body oracle直接pack biased integer center与radius。它不是新gate query。

原V1来源仅作纯字节迁移：
- 原input blob89205297eee2d2ab104c423dfb5b7df7fbf8a601，11398B，SHA111cb64df028daebe66f806dd6ada6d8663d065dbbc216c14fee77aa716427d8。
- payload6528B，SHA031175e7f2cb9608df42d478b2ae83315d795667e815989b42f0f9117be0f48d。
- parent1536B，SHAc0fcabdea987c63fa53b1dff8e15dce557ce64e607e2990ab5b46c26324f30ab。

这两段只base64解包、hash、拼装和比较；不对其实际h/δ/parent作数值解码，不重算原4608词，不读取旧归档/模型。本次为它们配套的context/Cell ID明确TEST_ONLY，不能冒充实际owner来源准入。实际旧payload的V2数值兼容仍未覆盖。

## 3. 固定46入口：12返回，34拒绝

以下均是待执行的预期，不是通过报告。API cap48，实际必须恰为46；第44项为入口trace拒绝，不形成普通内部trace。

### 正向与手算

1. encode N1/R0：完整容器和roster与独立wire oracle相等。
2. decode N1/R0：完整384字词、center=(65536,0,...0)、R0、norm=2^298。
3. body N1/R0：完整552B等于独立struct原件。
4. decode N64/R0：24576字词/98304B和全部center逐字/逐值一致。
5. body N64/R0：完整33312B等于oracle。
6. 原V1纯字节wrap：6528B payload完整不变，新容器6720B；无实际数值解码。
7. 在该wire后追加一条TEST_ONLY R0记录：N13/gen7→8、新容器7264B、旧6528B完整前缀及roster顺序不变；不调用几何/CAS。
8. ties-even和signed zero：parent1加2^-24→1；parent(1+2^-23)加2^-24→1+2^-22；负2^-150→-0；原parent-0在精确零式下→+0。完整384词手写oracle。
9. h第一词为最小正F32 subnormal，其余0，δ全0：norm1>0但Q16中心全0、patch全+0，区分R0和零h。
10. 新合成12记录/R1的legacy export：payload相等，新decoder输出hash对应独立12份patch；旧V1仍0调用。
11. codec R恰2^57：允许，patch不受R影响。
12. body R恰2^55：允许，完整body等于oracle。

### 负向目标门

13. body R=2^55+1 → GATE_RADIUS_CAP。
14. N12含R0的legacy导出 → LEGACY_REQUIRES_POSITIVE_RADIUS。
15. 空payload/N0 → PAYLOAD_RECORD_COUNT。
16. N65 payload → PAYLOAD_CAP。
17. 191B短header → CONTAINER_HEADER_LENGTH。
18. payload少1B → CONTAINER_EXACT_LENGTH。
19. 多余尾1B → CONTAINER_EXACT_LENGTH。
20. header N65 → N_CELLS。
21. header payload长度=2^64−1 → PAYLOAD_BYTES，不按声称长度分配。
22. flags非0 → HEADER_FLAGS。
23. context重复schema键 → JSON_DUPLICATE_KEY。
24. context维度为true → CONTEXT_DIMENSION。
25. context额外字段 → CONTEXT_FIELDS。
26. JSON第7层 → JSON_DEPTH_CAP（解析前）。
27. context中的parent hash错配 → CONTEXT_PARENT。
28. roster两个ID相同 → CELL_ID_DUPLICATE。
29. roster index=false → ROSTER_INDEX。
30. roster额外字段 → ROSTER_FIELDS。
31. roster generation="07" → ROSTER_GENERATION_TEXT。
32. expected generation=整数7而非字符串 → EXPECTED_GENERATION_TEXT。
33. 固定container pin错误 → INPUT_IDENTITY_container_sha256。
34. parent NaN → F32_NONFINITE。
35. hidden +Inf → HIDDEN_NONFINITE。
36. δ NaN → F64_NONFINITE。
37. 精确全零h → ZERO_PROTOTYPE。
38. hidden为256的下一F32词 → HIDDEN_DOMAIN。
39. codec R=2^57+1 → CODEC_RADIUS_RANGE。
40. 有限最大F64 δ产生绝对权重overflow → F32_OVERFLOW。
41. append复用旧ID → APPEND_OLD_ID。
42. generation=2^64−1再append → GENERATION_OVERFLOW。
43. N64再append → APPEND_CELL_CAP。
44. 非空trace → TRACE_NOT_EMPTY_DICT，原trace逐字不变。
45. encode generation="18446744073709551616" → GENERATION_TEXT。
46. context原字节65537B → CONTEXT_CAP。

有些拒绝fixture会用独立普通SHA更新相应raw pin，以确保真正到达目标语义门；这不是把错误数据冒充真实模型来源。未更新的header摘要仅在预计更早的目标门之后才会检查；完整源码明确其顺序。不能只凭“有异常”判该项通过，错误码必须精确相符。

## 4. 实际账本与失败保留

每个API调用留：
- 明确case名、预期错误或独立oracle布尔项；
- 参数规范编码的完整字节数、前后SHA和逐字未变结论；
- 完整返回对象（含实际patch/body base64），或者精确CodecError；
- 完整caller-owned trace及attempted/admitted/returned/validated计数。

输入来源本身由四核心、资格源码、固定legacy原件和所有literal fixture冻结；报告的参数hash不是唯一原件。普通失败立即停止后续case，保留已完成和当前失败记录；不因少于46项就声称通过。期望拒绝计34项，其中非空trace预拒绝单列。

每API major cap2000000，整次资格累计attempted cap3000000；不把major当全部机器指令。每API hash字节cap2097152。输出必须≤1048576B；超出则明确failed_report_cap、full_result_retained=false并exit1，不能将截断或摘要冒充完整成功回执。

46项完整经过oracle后才status=passed/exit0。Root外层还须检验source前后、输出完整、资源与终态；单一child内部passed不替代外层成功。计时从外层实际观察取得；本源码不预写CPU/RSS或给速度结论。

## 5. 本轮未覆盖的实际准入

没有新的N64 Core、HIA opcode/profile/borrowed ABI资格；高位状态码尚未由实际gate返回。没有真实第13目标、几何有效性、native margin/保持或全field发布。没有证明任意payload都成功：finite/domain/RNE/cap错误均可拒绝。

本次不把3.3万B body、完整Python源码字节、base64运输字符或执行器inline 65K字符门混用。Root在实际派发前须将完整源与固定输入用当前正常工具允许的格式逐字运输并记录身份，不能以拆分方式越过既有执行门。
