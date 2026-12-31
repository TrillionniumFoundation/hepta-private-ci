# Word 证据格式

所有f64保存to_bits的完整u64 little endian，不做十进制中转。每record为tag:u64、word_count:u64及全部word。截断record只认失败prefix，不能补零。

State400=boundary8 + active(8×40) + age(8×8) + escape8。
Step448=State400 + observations16 + drive8 + target8 + velocity8 + events8。
Output=428 core + trace_len整数 + 全Step序列。core顺序为State400/features8/logits10/event8/max_mass_error/min_probability。

Inspection=591+5N+448t words：
10整数依次为schema1,cursor,ticks,attempts,finalN,remaining,all_steps_complete,first_error存在位,mode,cache_len；
model166；cache按帧5N；State400；accumulated4；event8；两个diagnostics；trace_len；全部Step。
t为Retain的已完成步数，Omit为0。具体失败Error类型另保group错误字符串；健康snapshot错误位恒0。

正常tag：
1 reference Output；10 whole初态；11 whole末态；12 whole完成guards后；13 whole Output；
100+2j和101+2j为第j个cut checkpoint前/resume后；
200 split完成guards后；201 split Output。
异常typed-step前缀另用900或901+j，不替代原科学首错。

成功菜单268records，16,577,568B；最大group3,495,176B。逐项公式见STATIC_MENU_BUDGET。所有完整原word必须保留，不只交PASS。
