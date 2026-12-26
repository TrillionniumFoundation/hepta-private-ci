# 固定特征直接头编辑：已实现接口及明确未闭合处

## 一般约束与有限实际求解

| 接口 | 输入 | 返回与限制 |
|---|---|---|
| FeatureRow / packed_head_row | 原16 F64词；原16权重+1bias | 原字SHA与精确有理值；字符串ID本身不是full400 provenance |
| numeric_cell / enclose_atanh | RGB/PCM整数目标、固定guard | ties-even开闭和96bit实数逆界；不证明IEEE全图 |
| numeric_qp | 同一输出坐标的有限选定missing行 | 17维inner充分问题或outer必要放宽 |
| text_qp | 同一字符位置有限选定行及94组原词 | 1598维共享QP；正margin仅充分，零margin仅必要 |
| numeric_single | 上述单行QP、原feature、Budget | 任意原box内anchor/正D的有限断点最小编辑；或精确Farkas |
| text_zero_anchor | 单行、94组全零anchor、共同17维D | 盒内闭式；超出该子类返回unsupported，不判不可行 |
| verify_solution / verify_farkas | 完整同SHA问题及精确证书 | 全原/对偶/box/KKT或Farkas检查；公开对象不是安全owner |
| apply_single_feature_edits | 原完整head owner、观测packet、一个feature、最多8块已选请求 | 重建规范QP并重验，再F64物化新owner；原未选词逐字保持 |

数值输出按坐标分解，文本按字符位置分解，不按94个字符分别优化。没有多行通用QP求解器；没有825327全参数优化、full400 forward、foundation调用或真实bank读入。本片测试的所有候选是合成原零头的有限编辑。

## 资格的四个真实后端调用类别

固定37组分为16数学、1合成完整hard输出、20拒绝。实际完整head forward2次（每次2合成行）、原compose4次、原exact_reward4次。得到16个完整canonical payload。不是64k码×8000PCM全枚举。资格只生成预先写定的A_/RGB128/PCM0观测容器和固定目标。

两行中一行用于选定输出编辑，另一行仅验证同一新head的static接口。没有生成一个真实full400 query/static状态对；结果明确这一缺口。真实数据集成必须从已通过且完整保留的同一个最终generator提取root与各历史readout，不能把这两个合成行换名成真实样本。

## 完整真实执行仍需的最小输入层

1. 固定root独立确认的fullchain成功来源、完整实际source/env、owner参数及生成后的所有返回；原失败不重标成功。
2. 仅读已保存full400→readout16词与state/tape seal、input-only packet/Memory.missing、全部C0/p及目标law。只换head时body/kernel/actor保持字节。
3. 离线target先核corruption/extent/visible/missing，文本用text_alignment。不从target制作mask或部署route。
4. 按预先选定的有限坐标/历史/目标构造一般QP；若不属于现有有限solver，仍须另冻真实算法与工作预算。不能用当前单行solver替代多历史问题。
5. 新owner的完整所有实际hard头、compose、decode、可见词、joint quality、全部终止路径指数矩与C0必须验收。原已保存特征仅省物理重算，不免费省head/codec/评分工作。
6. 历史固定B不变；同代static必须用同一候选最终generator及同一新head；匹配训练static另列。接受按已发布generator_static_floor_contract，取消floor要另profile，不继承旧概率/费用。
7. train8/eval8已暴露，仅development；没有新held-out或517访问。

## 字节、算术与失败

精确KKT核实的是closed QP，不替代原开单元或IEEE。实数参数转F64保存每词误差；值未改则保留原8字节。全812736词比较确认未选词保持。若舍入后的实数inner slack稍负，照实记录，实际hard字节门仍须通过；不更改原margin或容差补救。

每个显式返回保存后才断言；144正常返回/20预设拒绝各留原件，额外直接capture不计为科学调用。Fraction/NPY/bytes采用无pickle的可恢复格式。原图别名按值展开，不声称对象身份回放。所有请求与异常、预算counter、完整源码/环境、stdout/stderr/PROCESS/manifest/原ZIP都保留；外层failure不能被留存的passed RESULT覆盖。

## 运行入口

仅支持qualification；没有自然训练或deployment角色。执行器在execution/execute_once.py，固定PLAN_FIXED.json。先由根完成Git发布并确认真实commit，再启动一个新output；不得换名重试。完整qualifier通过只说明本有限接口可用，不说明自然CE收益或完整训练闭环。
