"""Independent specification. No imports from models or scoring code."""
import json
from pathlib import Path

def b(t): return ["button",t]
def l(t): return ["link",t]
def inp(t,v=""): return ["text",t,v]
def box(t,on): return ["checkbox",t,"",False,on]
def tab(t,on): return ["tab",t,"",on]
def section(t,on): return ["section",t,"",on]
def cases():
    records=[]
    def add(role,kind,items,target,en,zh,nen,nzh,fields=None,p=None):
        num=len(records)//4+1
        loc=fields or [(38,77),(122,116),(38,156),(122,185)]
        nodes=[]
        for j,n in enumerate(items):
            k,t,*attrs=n
            rest=(attrs+["",False,False])[:3] if not attrs else attrs+["",False,False][len(attrs):]
            nodes.append([k,t,*loc[j],*rest])
        for j,q in enumerate((en,zh,nen,nzh)):
            want=None if j>=2 else [target,None] if type(target)==int else list(target)
            records.append(dict(id=f"X{num:02d}{j}",role=role,kind=kind+("_en" if j%2==0 else "_zh"),
                                q=q,nodes=nodes,p=p or [],want=want))
    add("point","literal",[l("Map"),b("Maple"),b("Route")],0,
        'Click "Map".','点击“Map”。','Click "Maplewood".','请点“Maplewood”。')
    add("point","typed",[l("Stone"),b("Stone"),b("Steps")],1,
        'Click the button labeled "Stone".','点标签为“Stone”的按钮。','Click "Stone".','点“Stone”。')
    add("point","correction",[b("Past"),b("Next"),b("Now")],2,
        'Skip "Past" and click "Now".','跳过“Past”，点“Now”。',
        'Do not click "Now" or "Past".','“Now”和“Past”都不要点。')
    add("point","retract",[b("Copy"),b("Clear")],0,
        'Click "Copy".','轻触“Copy”。','Click "Copy". Wait, cancel that request.',
        '点“Copy”。等一下，刚才的请求取消。')
    add("point","evidence",[b("Next"),b("Go"),l("Log")],1,
        'Click "Go" only if the Log link is visible.','仅在能看见“Log”链接时点“Go”。',
        'Click "Go" only if the Help link is visible.','仅在能看见“Help”链接时点“Go”。')
    add("point","reported",[b("Start"),b("Stop")],1,
        'Please press the Stop button.','请按 Stop 按钮。',
        'The guide says “click Stop”. I am only quoting it.','手册里写了“点击 Stop”，我只是在引用。')
    add("point","direction",[b("Iris"),b("Lake"),b("Sky")],2,
        'Click the button directly below Lake.','点 Lake 正下方的按钮。',
        'Click the button directly above Lake.','点 Lake 正上方的按钮。',
        fields=[(42,84),(115,84),(115,156)])
    add("point","tie",[b("Mint"),b("Seed"),b("Lime")],0,
        'Click the button immediately left of Seed.','点击紧邻 Seed 左边的按钮。',
        'Click the nearest other button to Seed.','点离 Seed 最近的另一个按钮。',
        fields=[(24,109),(81,109),(138,109)])
    add("point","same_row",[b("North"),b("Rock"),b("Note"),b("Rock")],3,
        'Click Rock in the same row as Note.','点击与 Note 同一行的 Rock。',
        'Click the Rock button.','点一下 Rock 按钮。',
        fields=[(26,85),(122,85),(26,148),(122,148)])
    add("point","punctuation",[b("A_1"),l("A-1"),b("A 1")],0,
        'Click exactly "A_1".','精确点击“A_1”。','Click exactly "A.1".','精确点击“A.1”。')
    add("mark","state",[box("Pine",True),box("Ash",False),b("Submit")],1,
        'Check Ash and leave Pine selected.','勾选 Ash，保留 Pine 的勾选状态。',
        'Check Ash only if Pine is unchecked.','只有 Pine 未选中才勾选 Ash。')
    add("mark","toggle",[box("Orchid",True),box("Peach",False)],0,
        'Uncheck Orchid.','取消勾选 Orchid。','Uncheck Peach if it is checked.',
        '如果 Peach 已选中，就取消它的勾选。')
    add("mark","conditional_submit",[box("Ink",True),box("Paper",False),b("Submit")],2,
        'Click Submit if Ink is checked.','Ink 已选中时点 Submit。',
        'Click Submit if Paper is checked.','Paper 已选中时点 Submit。')
    add("mark","unique",[box("S",True),box("T",False),box("U",True)],1,
        'Check the only empty checkbox.','勾上唯一没有勾选的选项。',
        'Uncheck the only checked box.','取消唯一已勾选项的勾选。')
    add("focus","field_number",[inp("Key"),b("Hide"),inp("Value")],2,
        'Focus the second text field.','将光标放到第二个文本框。',
        'Focus the third text field.','将光标放到第三个文本框。')
    add("focus","vacancy",[inp("Label","mauve"),inp("Tag"),b("Apply")],1,
        'Place the cursor in the empty input.','把光标放进空白输入框。',
        'Focus the input that already contains violet.','把焦点移到已填入 violet 的输入框。')
    add("focus","naming",[inp("Name"),inp("Name"),inp("Code")],2,
        'Focus the field named Code.','聚焦名为 Code 的输入栏。',
        'Focus the Name field.','聚焦 Name 输入栏。')
    add("traverse","tab",[tab("Read",True),tab("Write",False),l("Help")],1,
        'Switch to the Write tab.','切换到 Write 页签。',
        'Switch to Write only if Help is missing.','如果没有 Help 才切换到 Write。')
    add("traverse","collapse",[section("Flora",True),section("Fauna",False)],0,
        'Collapse Flora.','收起 Flora 分区。','Collapse Fauna if expanded.',
        '如果 Fauna 已展开，就将其收起。')
    add("traverse","expand",[section("Tide",False),section("Wind",True)],0,
        'Expand the closed section.','展开处于折叠状态的分区。',
        'Expand the Snow section.','展开 Snow 分区。')
    add("write","literal_text",[inp("Badge"),b("Apply")],(0,"q7-N"),
        'Type "q7-N" into Badge.','在 Badge 里输入“q7-N”。',
        'Do not type "q7-N" into Badge.','不要在 Badge 里输入“q7-N”。')
    add("write","payload",[inp("Memo"),b("Skip")],(0,"click Skip"),
        'Type the literal text "click Skip" into Memo.','把原文“click Skip”填入 Memo。',
        'Show me how to type "click Skip" without doing it.','只说明如何输入“click Skip”，不要实际填写。')
    add("write","transform",[inp("Note")],(0,"FERN4"),
        'Enter "Fern4" in upper case.','把“Fern4”转为大写后输入。',
        'Enter "Fern4" only when the Approve button appears.','只有出现 Approve 按钮才输入“Fern4”。')
    add("write","paragraph",[inp("Tag"),b("Submit")],(0,"orchid"),
        'Find the 2nd word in the paragraph and type it.','把段落中的第 2 个单词填入文本框。',
        'Enter the fifth word of the paragraph.','将段落里的第五个单词输入框中。',
        p=["Blue orchid after rain."])
    add("write","copy_from",[["textarea","Source","48h"],inp("Limit"),b("OK")],(1,"48h"),
        'Copy the text in the textarea to Limit.','将多行文本框中的原文复制到 Limit。',
        'Copy the text in the textarea to the Missing field.','将多行文本框中的原文复制到 Missing 栏。')
    return records


if __name__=="__main__":
    rows=cases()
    assert len(rows)==len(set(r["id"] for r in rows))==len(set(r["q"] for r in rows))==100
    assert sum(r["want"] is not None for r in rows)==50
    assert all(len(n)==7 for row in rows for n in row["nodes"])
    print("".join(json.dumps(row,ensure_ascii=False,separators=(",",":"))+"\n" for row in rows),end="")
