# V13：原生 Q147 范数门接到同一成本 owner 的首笔参数写入前

**状态：源码及12项 host 资格请求已冻结；尚未执行该资格，也未执行新的 HIA、VM、native、Actor、PMF 或参数事务。** V11完整502件原件及V12全部166件原件已收齐；V94发布保持原字。本目录为新的隔离版本。

## 改动及实际先后顺序

四件新模块分别固定新成本合同、读取真实捕获证书、加入成本记录和接入全对象owner。旧V11源文件不覆盖。新的forward过程保持原完整checkpoint binder和原E6半径的host入场门，随后在参数首写前执行一次已通过V12的原生核。

全事务先持久保留费用及阶段intent；原生范数调用有自己的intent和1秒硬CPU收费上限。取得同一backend/service、同一已保留active lease下的完整输入、640字节证书和8192字节work原字后，host核对native实际状态与证书中的66-limb整数。host不为此调用Python norm oracle，也不接受调用者的quality/pass布尔。

只有实际原生门通过并持久保存结果，参数页函数才允许执行forward。之后仍由原FixedFreshProducer对原生输出组装的完整checkpoint执行fresh Actor/PMF质量检查，最后原全量native inverse。质量成功的研究清理和质量失败的自动inverse沿用原不同原因。Actor/PMF、参数owner、中心与源码身份绑定仍是Python；本轮新增的是首写前真实HIA整数数值门。

## 成本合同变化

| 项目 | V11原合同 | V13新合同 |
|---|---:|---:|
| 原生范数调用 | 0 | 1 |
| 参数forward / inverse | 1 / 1 | 1 / 1 |
| 原生调用总上限 | 2 | 3 |
| 参数页总上限 | 2 | 2 |
| 每次native保守CPU收费上限 | 1秒 | 1秒 |
| 唯一fresh child硬CPU上限 | 91秒 | 91秒 |
| 同一事务host CPU上限 | 15秒 | 15秒 |
| 整笔CPU预留 | 108秒 | 109秒 |
| 整笔wall上限 | 160秒 | 160秒 |

109=3+91+15秒。三次native、完整fresh child以及同一full inverse在首个native效果之前统一预留。两个独立固定端点若后续均获准实际执行，将是218秒事务CPU预留、320秒事务wall上限；不会以两次phase或换key重新给预算。

正常代码admission所需的reference/native对照与上述参数事务分开列账。新的两个kernel若都由正常同authority流程取得lease，其normal admission实际调用和费用也必须完整报告；不能把已有V12资格作为本次免费lease，亦不能把109秒称为包含所有历史研发费用。旧实验、失败、编译与运输的完整历史总费用仍未全量计量；本目录不追认其完整性。

## 未知和拒绝状态

已知范数拒绝保留一笔已收费的preflight原件，完整parent保持，参数页和fresh child均为0。内部carry/borrow异常、错lease、错capture、缺终态等不能伪装已知质量拒绝；这些状态保留原intent、原收费和unknown，不自动重派，也不以新key释放预留。

正常参数页入口还独立要求同一cost body有已完成且通过的preflight，因此遗漏首写hook时不能直接写入。所有旧full-checkpoint、whole147字、原parent恢复、非编辑区域和generation检查保留。

## 来源和信任边界

NativeQ147Preflight只接受固定的BudgetBackend、PinnedRN32Endpoint和原生lease。实际源模块pin、normal service类型、完整installation、selected/active owner None及selector环境不存在均在调用前后核对。它从service保留的lease与native artifact读取原始代码和Core身份，不仅比较caller提交的字符串。

input的完整模型和原中心来源由host绑定，native只证明“对这份实际输入”的有限性、保护区和精确平方和。三份实际buffer依原固定reference-wrapper ABI分配与非重叠检查；后继live carrier须保留这次实际选中路径证据。该Python进程不是抵抗同UID恶意修改的安全边界。

## 12项有限host资格及具体请求

QUALIFICATION_REQUEST.json固定唯一入口qualify_entry_v13.py、36件执行源/输入、原已核解释器和timeout。原15/16秒CPU、40秒内完成/45秒outer、512MiB、单核、nice15不变。

12项只检查新增差异：109秒/3-call原合同；完整整数证书与相等边界；明确早期拒绝；畸形或冲突证书；实际形状的captured-buffer读取；错input/lease与一次调用限制；每个效果前的同owner完整预留；范数拒绝禁止参数/质量；unknown保留收费并禁止重放；已知质量失败后的同owner完整inverse；缺preflight禁止页写；完成后重放不能重置成本。

测试中的backend、producer和lease都是显式内存fixture。为测试parser和cost路径，fixture构造未调用生产origin构造器，且不导入或启动hepta runtime；它不证明真实来源、ABI或native运行。测试使用原V12 Python整数oracle产生fixture响应，不能将此写成native证据。后继实际carrier仍需单独审查、正常同authority代码admission及实际完整捕获结果。原Q147100观察不再重复。

## B49独立规格

b49_specialization_v1是新196/49固定profile，已经根节点完成源码审阅，仍未运行。它不能通过更改本Q147 owner的索引或半径隐式启用；未来B49须有独立profile、中心及全对象owner接线。13-case差异资格还需完整normal carrier和具体请求审阅。当前Q147事务不获得B49写权限。

