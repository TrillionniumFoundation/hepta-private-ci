# InformationOracle 全局 NDU 后继合同

SOURCE_ONLY，原包a11a8f10d8f2fbaa0b691ad21979cfcedb6913a8与原七项实际完整保留。
本包新增global_ndu，不运行任何候选，不更新普通refs。

## 入口

构造使用原InformationProblem和所有原限额，增加max_root_calls（整数0..1024，默认0）。
调用同一对象的global_ndu()。moment/center仍共享原Pi、Arithmetic、call与policy工作门。
全局NDU需要显式可覆盖P个策略的root quota；默认0不影响旧moment/center，拒绝新目标。

正常返回包含：
- 所选完整assignment、逐节点choices、原law/moments；
- 每个策略的J_band、root_band；
- global_lower、global_upper、selected_global_gap_upper；
- objective_family=global_terminal_ndu、beta/delta/support、root_fractional_bits=64；
- value_kind=selected_J_lower，物理信息/law/paid_cost/statistical_error均未认证。
所有候选政策和原根见证保存在caller-owned journal，返回值不替代journal原件。

接口只支持串行、不可重入的调用；journal和Arithmetic由调用者保留但不得并发改写。
不允许通过换journal/重置计数/外部直接数值调用规避同一instance的资源账。

## 计数和留存

查询先预检原call cap、完整策略数及完整root slot需求；任一不够立即FAILED，不做partial solve。
objective_band每开始一次扣1root slot；原root记录实际进入/returned_isqrt与整个目标返回分别计数。
所有成功返回先附于call row，再变COMPLETE；所有错误由原first_error/secondary_errors保留并reraises。
位宽或算术拒绝可以发生在一轮中间；只有完整P返回才生成global_upper。
enumerated_prefix_max_upper仅为已遍历前缀，绝不是未遍历Pi的上界。

## 依赖不变

finite_terminal_control.py e794f2888901e088dd6d03d7b705d2129dd5a4b9的整本完全不改。
information_partition.py、finite_terminal_reference.py完全不改。
qualify_information_partition.py只作为既有build(raw_tree)静态构造器来源；其原qualify从未在新菜单调用。
不复制或替换objective_band、square_root_band、induced_law；无旧solve或Bellman调用。

## 新固定资格入口

qualify_information_global_ndu.qualify(parsed INFORMATION_GLOBAL_NDU_INPUTS.json, fresh_report)。
正常返回同一report对象且status=COMPLETE；所有输入、返回、错误、原journals及独立reference先保存后断言。
新固定4例分别为hidden、visible、已有均值/NDU前缀后的root拒绝和已有NDU前缀后的policy work拒绝。
精确7请求/5返回/2拒绝、12策略law、10原root；不运行原七例。
reference有单独10根调用，不能混作候选root_count=20。

## 发布与验证状态

拟分A单一oracle差分81 changed lines、B新qualifier256行+新输入1行；
proof/合同/冻结表作为独立文档单位。每个源码单元少于500改行，完整文件随包。
只进行了文本构造、diff生成/重建及字节哈希；0 AST/import/solver/H/Rust/CI/model。
物理owner/request本包未准备或启动；根需在完整源码审后按新身份绑定完整原件留存。
本包不把父包actual成绩升级为新增global_ndu成绩，也不认证任何实际净费用law。
