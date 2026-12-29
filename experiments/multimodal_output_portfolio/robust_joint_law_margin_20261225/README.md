# 完整输出联合律的稳健 CE 余量

THEORY_ZH.md 给出完整联合律 TV、评分误差和递归 NDU 的敏感度。此程序只实施外部 CE 的五组保存法则诊断，递归 NDU 证明不冒充本次数值结果。

输入bare、query_initial、query_trained、static_initial、static_trained共420原子。F64概率/净效用按精确dyadic实数解释，每个context按自身保存质量归一，再各取1/2。保存原质量、归一因子、原未归一实数log-transform和新实数CE。没有读取旧IEEE CE标量，也没有重放NumPy图。净效用已经包含19/37单位乘0.0005费用，不重复扣费；B=0.5069809708285984、eta=4不变。所有保存奖励必须落在[-cost,1-cost]。

## 算术和资格

192bit整数网格逐步向外舍入；exp为范围缩减、32项Taylor和显式尾界，log为96项atanh和尾界。网格分辨率不是有效精度或一ulp承诺。固定47资格：15 exp、10 log、10算术/显示、12拒绝。独立参考用全参数128项精确Fraction exp和256项Fraction log，两个参考端点都必须在待测区间内。资格不读旧模型和五组法则。

诊断必须核完整资格目录：ADMISSION、PROCESS、LAST_JOURNAL_EVENT、RESULT、JOURNAL_CLOSE、journal和FILE_MANIFEST。逐成员SHA、准确目录、47例全部成功和无最终写入错误都要满足；outer复制完整资格原件，inner再次准入。根还须直接核真实h exit0、完整持久日志和整个原包后再启动诊断。单独passed RESULT不构成通过。

## 固定诊断与解释

epsilon为0、1/100000、1/10000、1/1000、1/100，d为0、1/10000、1/1000、1/100，合计100行。保留CE上下界、固定B门、候选下界对相同误差下bare上界的比较。

sufficient_for_fixed_B是声明假设下的充分保证。conservative_margin_not_satisfied仅表示此保守界不够，不能称为真实鲁棒不可行。未证明名义余量时epsilon_sufficient=null且certified=false；0不代替不存在的证明。所有半径只是本界的充分半径，不声称最大半径。epsilon/d尚未经验校准。

## 执行

先发布全部源码与清单，并从真实immutable Git commit逐文件回读。CLI的commit只校验格式，根的真实回读收据承担发布事实。execution/execute_once.py分别运行qualify与diagnose；后者另传--qualification-root、--qualification-manifest-sha256。每阶段一次启动、create-only输出、固定预算；失败不自动重试或修改阈值。源、完整资格快照、调用意图/返回/拒绝、失败前缀、资源和日志进入逐成员SHA/CRC核验原包。

新模型、decoder、reverse、优化步和旧517读取均为0；没有泛化、完整多模态模型或HIA性能结论。源码属于授权Git项目，完整原件在ROG，不声称Library已上传。
