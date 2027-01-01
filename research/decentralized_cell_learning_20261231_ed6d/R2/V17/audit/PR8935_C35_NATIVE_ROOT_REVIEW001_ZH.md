# PR8935 → c35 Native capture 分片：根独立静审

对象：120d0e4b8b5246b36029c279bfb73628471bf8c7，159553 B。12包内文件均按声明长度、SHA256和Git blob复核。完整阅读8候选源码/测试及设计/manifest；另完整读取原HIA程序6d56ea77b6ed65f68261fe03d025870ff7ab9839（1006行）与原dedicated ABI wrapper fc1cdef7cd6f7980c8f61aeb53e3388d17e4465e。未执行Rust编译、测试、HIA或科学。

## 静审判断

本分片可以并入完整候选继续验收，没有发现须先阻止源码整合的缺陷。它仍不是完整可构建checkout，也没有取得执行资格。

- 原HIA frame_valid确实把三段payload视为不透明字节；每段≤2MiB，两组三段各自总和≤2MiB，frame精确长度为256+两组总量。因此第一段改为request/source/objective/handoff拼接仍在既有extent合同内。
- 预算检查、insert保存、take释放均读取同一三段长度和。Rust新保留量与此相同；有效值通过私有publish的有界准入，不能把内部usize求和任意推广到不受限外部值。
- 旧digest不覆盖附加来源，但重复路径在原真实槽选择后先比较request及两个typed Option，涵盖段边界、存在性和metadata；HIA再比较完整新旧字节及旧digest。不能仅删掉typed比较而保留拼接比较。
- 保留主线预算先于replay的行为；满容量时重复提交也拒绝记录，不改变模型结果。新增测试显式区分source漏计量。
- Statistics words[5]/[6]分别为记录数/保留字节；新的is_empty使用真实records并核对DTO槽，而不是固定256数组的长度。
- source.take()在移动整个pending之前，避免旧合并部分移动；Objective owner读取先于capture mutex，未新增相反锁顺序。
- 真实Released journal fixture替代直接任意output。1MiB raw大输出仍产生>1MiB serialized payload，保留大buffer控制且符合主线原raw上限。
- 当前静态18个方法是capture7/source8/history3，不得记成18通过。history3主要校验私有header matcher，不能冒称自然轨迹或完整canonical history正向闭环。

## 必要执行边界

完整Candidate须保留Agentd双Memory与单permit/deadline接线、导出、依赖、原current PublishedObjective/V2路线。普通Rust/Mac通过不能替代x86_64 Linux hia-native门。原48源566及运行中的N2b59均与此新字节像不同。

须保存完整项目测试和后续fix/fmt差异，不以格式后字节继承先前测试身份。HIA程序/source receipt未变，只说明这次没有改它；新的Rust marshalling仍需实际HIA路径验证。

## 性能与范围

原HIA state_valid每次操作扫描全部256槽，并对活动槽检查先前键唯一性；源中可以看见这一工作量，但本审阅没有计时，不给吞吐结论。保留字节预算不等于完整对象图/RSS，也不包含调用者仍持有的Arc。

本审阅只读，0新科学、0ref更新；没有把测试夹具的private构造当成外部可伪造授权。
