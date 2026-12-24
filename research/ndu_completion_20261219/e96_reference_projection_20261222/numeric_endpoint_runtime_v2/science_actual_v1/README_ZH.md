# 96维方向的真实模型端点：原五门结果

用户日期：2026-12-22，America/New_York。

## 实际结果

H `1a2a94d607c-d253-1f273` 实际退出0，完整、持久、终态确认及双EOF833/0，无超时、取消或重放。固定来源提交 `19d2aa765540ce92cd06c66f525884e97acc7973` 的110件冻结源共1,001,771 B。

三个seed分别首次在k=2、2、3通过原五门：根净CE严格增加、平均quality不降、平均pixel不增、实际p/4 Armijo、期望路径MAC不增。固定512输入、96坐标、r=1/16、eta=5、epsilon=1/512和八步k-major顺序均保持。

| seed | k | 根增益下端近似 | 条件CE负行 | quality下降 | pixel上升 | MAC上升 |
|---|---:|---:|---:|---:|---:|---:|
| 7103 | 2 | 1.73146567e-9 | 351 | 331 | 266 | 131 |
| 8207 | 2 | 1.35090058e-9 | 287 | 260 | 276 | 236 |
| 9301 | 3 | 8.47665414e-10 | 290 | 277 | 273 | 222 |

小数仅供阅读；ROOT_REVIEW和原DECISION保留精确整数端点及2^160分母。全部逐输入负行保留。固定epsilon顶点诊断尚未执行；均值五门不替代该结论。

## 完整搜索与费用

实际10个候选：3接受、7 cheap拒绝，首过后14槽未运行。7个拒绝候选未计算CE，根值/Armijo和相关负行计数保持null/not_evaluated。24槽的上游字值资格通过不等于24槽模型通过。

Root已关联outer/inner/driver、SEARCH、十份独立DECISION与所有inner trial的SUMMARY/关闭状态；来源首末、输入/数组身份、实际总账及子进程收尾一致。原父端另核完整保存trace/arrays。独审完整读28原JSON共1,592,107 B，280项保存标量核均通过。

实际6656次端点评价加100次见证，共6756次，Dense 2,556,724，forward MAC 4,303,770,112，节点938,836。三基线origin共1536行，七hit试验复用3584行；父端另核5120配对/160卷，不新增模型或exp/log。

本轮新reverse为0，上游9216次仍计入研究成本。collector wall为651.271734286秒，自身CPU为73.613492443秒；child driver另列。collector CPU不代表父子总CPU，这些数字也不是GPU吞吐或单条生成路径延迟。

## 原件范围

19份完整原始元数据共2,524,773 B，STORE ZIP为2,527,187 B，SHA256 `4aeebe3d082fba13ba98505bf4fcca963d6501c975a0c868e9970495ff295271`。含outer RESULT/MANIFEST、inner RESULT、DRIVER_RESULT、SEARCH、全部10 DECISION、WORK_COMPARISON、INPUT_ORDER、CHILD_REQUEST和PARENT_BASELINE_RESULT；逐成员原路径/pin见ZIP_INDEX。

完整484件1,142,392,552 B的inventory保留在归档内；大NPZ/gzip仍在原运行目录。本归档明确只含所列19件。Root逐成员核了完整payload字节/SHA，本步骤没有另运行独立ZIP解压器。

公开H八键投影、原stdout、Root复核和独审分别保存；未发表私有H envelope。原结果、五门、首过选择、失败和负行均未改变。

## 后继

保存值诊断核心和逐行接线已发表；薄入口及15个有限案例待真实资格后，单独计算全部512污染顶点和可识别误差项。本结果尚不提供真实holdout、完整四模态闭环、整体训练优势或production adoption证据。
