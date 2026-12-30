# 关系变化的结构检查和实际回答

**原先的单事实纠正改变了两个结构路径和 130 个标准英文问题的回答。** 其中只有 2 个英文问题使用了提问时写明的完整关系序列。其余 128 个均被原读头解释成其他程序，92 个有重复关系，36 个没有重复。仅仅禁止“雇主的雇主”仍会漏掉 36 个，还可能误伤实际上有多级雇主的图。这一版保留现有读头，检测问题并决定是否允许改权，不替换其原有问答逻辑。

## 原因和反例

使用上一版 [F32 事实头](../fact_port/guard.weights.json) 与 [浏览器细胞](../web_organ/organ.js)。观测单位为前后版本回答有无变化，不计答案是否符合现实。全部记录是合成任务，使用独立内存分支，没有实际设备或业务动作。

- 对 Lumen Works 的 CEO 从 Mira Lake 改为 Rowan Sky，正常问法 What is the CEO of the employer of Arin Field? 使用 [108,169]。逆序的 What is the employer of the CEO of Arin Field? 请求 [169,108]，也被解释成 [108,169]。问 What is the CEO of the employer of the employer of Arin Field? 请求 [108,108,169]，仍被压成 [108,169]。核对集合或终点都不够，必须核对有序序列和出现次数。严格影响策略实际撤销该候选。
- 另一个微型模型有两个互不相连的起点 North Hamlet 和 What。令前者的国家为 Blue Land、后者为 Yonder。两个独立组分别把 Blue Land 的货币设为 Silver、Yonder 的首都设为 Amber。只把后一关系从首都改成货币，North Hamlet 的路径在每个世界里保持原状。然而“「North Hamlet」的所在国的货币是什么？”由 Silver 变成 conflict。原因是模板编译后的 What 也绑定了一个实体。这个候选被拒绝。
- 改雇主时，两家单位的 CEO 相同，末端保留 June，但内部路径转向另一单位。另一例把与先验相同的雇主边改成国籍，原有雇主路径的节点没变，却失去了推理所需的更新见证。完整路径、事务归属和用户可见结果是三种不同观测。[证明与边界](PROOF_ZH.md) 分别给出范围与必要条件。

## 定量结果

两项主要实验都在原 22 个名称与新增的 1 个名称的并集上检查。11 种关系允许二至四跳，覆盖每个名称 16,093 种序列，每条生成六种中文句尾和一种英文标准问法。因此每个版本对有 2,220,834 个中文和 370,139 个英文输入。表中“直读”给出剪枝版在前后两版均实际调用查询的输入数。其余命中不可能性按证明排除。完整的直接英语复核另列。

| 改动 | 变化结构键 | 中文直读 | 中文变化 | 英文直读 | 英文变化 | 实际关系与请求不符的变化 |
|---|---:|---:|---:|---:|---:|---:|
| Lumen Works 的 CEO 改名 | 2 | 150 | 12 | 4,104 | 130 | 128 |
| Cedar Union 的首都关系改作官方语言 | 6 | 168 | 36 | 4,551 | 176 | 170 |

第一项另做独立的无剪枝英语全走查。23 个名称上的 370,139 个输入各读取两次，共 740,278 次调用。1,172 个输入至少有一版作答。Arin Field 对应 64 项差异，Opal Handbook 对应 66 项，其余名称为零。逐项与剪枝版对比没有遗漏或多报。North Hamlet 在上述影子实体案例也另跑 16,093 个英语输入，其中 44 项变化，零差异。第二项没有再做全域无剪枝对照。中文版没有穷举运行所有空路径。

第二项在 allowResolved 为 true 时执行，实际更换关系类型。用 Silver Port 经 P17 作为见证，原 P36 首都答 Cedar Centre，应用后不再作答。原 P37 官方语言不作答，应用后答 Cedar Common。旧题要求保留时同一候选会被拒绝。测试最后做了整笔回撤，验证原首都和旧模型身份恢复、版本号递增。这并不意味着 170 个非精确英语请求获得正确理解。

## 可用接口和复验

[模块](impact.js) 是纯 ES 模块，输入为事先加载并解析的 guard.weights.json。review 做私有核验后撤销，correct 需要同一申请的授权标志，revert 只回撤当前实例的活动修改。subject 与 via 表示应用前后共同有效的起点和前缀。edge 的五项依次为直接主体、旧关系、旧值、新关系、新值。allowResolved 必须显式给出。设为 false 可检测影响范围中任何实际关系与原请求不一致的英文变化。

~~~js
import {makeImpact} from "./impact.js";
const h = makeImpact(data);
const initial = h.dispatch({op:"state"}).state;
const preview = h.dispatch({
  op:"review", expected:initial, authorized:false,
  subject:"Silver Port", via:[17],
  edge:["Cedar Union","P36","Cedar Centre","P37","Cedar Common"],
  retain:["Who is the CEO of the employer of Arin Field?"],
  allowResolved:false
});
~~~

只接受 11 个规定关系、至多 40 个原实体、200 条先验及 32 个非空候选组。名称限带单空格的英数或常用汉字，最多四词、56 个字符，排除既有别名库列出的词。每版最多检查 30,000 个遍历步、1,024 个不同可达程序和合并后 40,000 个英文输入。预算溢出时拒绝，不会只检查部分就允许应用。调用方负责依据自己的权限决定是否授权。

~~~js
import {localTests,fullTests} from "./impact.test.js";
const reports = localTests(data);
const direct = fullTests(data);
~~~

[主结果](RESULTS.json) 对应 localTests，typed.mismatches 提供 128 项后续严格查询的反例，每项是主体、请求的关系列表和原版实际读出列表。typed.matches 提供两个正对照。它们都是已知问题，不能充当未见验证。[逐实体复核](FULL.json) 对应 [full.js](full.js) 的无剪枝调用及 North Hamlet 附加检查。V8 测试用独立作用域绑定代替 ES 模块文件加载。没有浏览器或手机上的界面交互测试，也没有开放语料估计。