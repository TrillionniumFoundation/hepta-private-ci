# 精确 K2 F32 renderer：独立源码审阅 V2

**结论：PASS_SOURCE_WITH_DECLARED_SCOPE。** 已全文读 ROOT preview 的3生产/1普通/1合同，以及修订后的 render.py。旧版存在R1首错保留缺口；新render cc47caefc564247fa2572757be9e3eaf7e47f8d5仅净增7行闭合它。旧preview和旧render必须完整保留。

本轮0 AST/import/fixture/数值调用/测试/模型/owner/provider/ref。本文审的是ROOT生产代码；后续源包和说明由本agent按ROOT指令组装，不能将自己的包装元数据冒称额外独立审查。

## 原件和修订

preview 2e3e964816983b0da2bbdfa50a5429992c479400 为24,317 B，SHA55c3fb8644dd6affac0ea3f84ff9c4f5bc785ae4cc4ceb29f2ae5b5a162de3a4。其5件原文与18件所需父模块均已直接Git读回、UTF8/SHA核对。新render为6,896 B/157L，SHAdbb4be8feb45d81b44f58f2719f820f5169f8d3e8463c3ff3d1dde2c0574a50b。words/init/tests字节未改。

R1：旧_step在已有primary时直接secondary.append，若诊断本身再失败，会覆盖首错。V2把append及secondary_diagnostic_lost标记分别置于不抛出的保护内；无primary时的计时清理失败仍失败。初始flag=False。逐字符两处替换重建完全等于新blob。没有变更数值算法、四阶段单位、六方法或原父源。

## 数学和字节：S01–S10

S01. strict int拒bool；u32原字、kind、k∈[0,2^127]及固定784/4096轴均有门。两输入是精确bytes，完整长度相等。
S02. scaled_word在混合前拒绝非有限和域外。e<128且e=127须f=0，等价[-1,1]有限F32；image另拒负非零，负零准入。
S03. 非正规U=f、正常U=(2^23+f)2^(e−1)及符号正确。|U|≤2^149。
S04. 精确N=kU0+(Q−k)U1，|N|≤2^276；有号320位足够容纳乘积、粗和、舍入与误差。此处是整数算法范围，不是已实现HIA或物理CPU成本。
S05. 次正规使用shift127，最小正常边界A=2^150。m=2^23时sign|mantissa恰编码最小正常；m=0清符号。
S06. 正常leading−23在[127,253]，E=leading−276在[-126,0]；mantissa溢出一次进位，±1仍合法。
S07. 余数两倍与divisor比较、商奇偶处理tie；负数符号反射及±0规范化正确，没有host浮点中转。
S08. 输出重解码后的error=abs((Uout<<127)−N)精确，2^251对应绝对2^-25。原误差未设0。
S09. 每词little-endian编码后立即按同字节序读回；通过才写入有效前缀。部分失败不会把未完成buffer标成完整raw。
S10. 不读target、不作loss或tick评分；scope明确SAVED_WORD_RENDERING_ONLY。raw/tick后续误差须沿数学V2，不从字节容器推断owner或模型来源。

## Work、失败及费用：S11–S20

S11. 使用原确切Work类和原begin/entry/fail；不new Work、不重置或退款。entry重核原有限字段、sum(by_kind)=units、65536字节入口快照与300秒时域。
S12. 只有entry/binding/mixture/return四个收费名，新增map键受256门，stage最多4。合法caller Work仍以原API维护；该对象不是防恶意内存修改的能力系统。
S13. 四项为98304、32768+8n、65536+1024n、98304+4n，总294912+1036n。image1,107,136，speech4,538,368，共5,645,504/8take。单位是声明reservation，不声称实际CPU指令。
S14. 每阶段先检查/预扣，再做工作；预算失败保留attempt行及原Work尝试计数。kind或字错误仍保留已扣费用。
S15. mixture每64词前后检查原持久deadline；输入原引用、pending_buffer、valid_bytes、completed_words及已知最大error始终可读。
S16. output_raw、metadata_provisional、provisional先保存，再做最后Work.check；局部return之后超期时trace.returned仍False。
S17. R1修复后，已有primary的计时secondary及其记录失败不能替换首错；正常路径计时失败仍成为主失败。所有清理只能最佳努力留下诊断，不能宣称内存错误时记录必定完整。
S18. work_before发生在entry预留后，entry_units_before才是收费前值。work_after在return callback内部、最后check之前保存，是阶段快照，不是晚失败后的终态；失败时应同时读同一个live Work。
S19. _before两个原library字典前后相等；没有原NDU数值调用。单线程继承计数合同保留，不能并发改变库计数。
S20. 银行93,248,532加两renderer=98,894,036仅是已有声明逻辑单位之和，不包含NDU搜索、后续owner和交付；剩余1,105,964不等于可用物理资源或完成保证。

## 普通、容量与依赖：S21–S30

S21. 普通6个方法完整读取；正负正常tie、carry至1、次正规halfway和正常交界、±0、非法字/域/bool均用独立literal预期。
S22. 混合正例覆盖相消、精确1/2、最大舍入误差2^251、Q−1微小误差2^125及负零规范化。
S23. 两个正常完整向量共用同一Work；image/speech输出独立常数预期，字节SHA与metadata SHA一致性检查不调用数值参考。
S24. 零预算拒绝在第一take；晚失败注入发生在provisional存在后的原check，局部完整字节保留且public拒绝。没有native/model失败覆盖宣称。
S25. 4个render入口：2返回、2拒绝；3个完整synthetic局部向量；3个Work；13take尝试；成功收费6,752,640，尝试收费6,850,944。原6方法与断言未增加。
S26. 另外37个直接scalar helper调用属于普通数学边界：scaled_word10、rounded_word19、mixed_word8；25返回、12拒绝。它们不使用Work，不得把4个render数误称全部helper调用数；也不新增instrumentation。
S27. 输入两份+pending+完整raw的逻辑字节至多16n；metadata≤8192。两者合计image20,736、speech73,728。此数不含Python对象、过量分配、临时切片、调用者、异常栈或Work快照，不是完整heap/trace序列化门。
S28. 全父source129逐字保留。实际import解析闭包为18旧模块+3新模块，4明确roots；包初始化的producer等只导入声明/数值源码。owner/quality/Torch路径在未调用的函数内，普通不构造模型或owner。
S29. 原ordinary入口是FILE_MAIN tests/test_exact_dyadic_renderer.py::ExactDyadicRendererTests，需Runtime绑定真实解释器、资源和完整收取；未另造runner，也未承诺安装环境已核。
S30. 新容器与metadata只声明原字混合；真实bank/权重来源、owner许可、物理费用、输出落盘和交付未闭合。保留NO_TARGET_OR_TICK_SCORE_COMPUTED、DENY_ALL与physical_monetary_fee=None。

## 结论范围

V1 R1保留为历史阻断；V2源级接受只覆盖本独立renderer层。完整package的后续组装不改变ROOT生产代码/普通输入/原129。没有执行或取得任何实际renderer结果，也没有向既有运行发送请求。
