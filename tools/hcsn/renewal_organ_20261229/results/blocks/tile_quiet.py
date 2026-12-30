"""Optional cancellation of visible proposals on uncertain input. Synthetic UI tests only."""
import os,sys,json,tempfile
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from tile_bilingual import Interaction,Heads,Desktop,Processor,cases,agrees,sha
from tile_language import parse,features

class Quiet(Interaction):
    """A held antecedent is usable to name a fresh replacement. It cannot be confirmed."""
    def propose(self,text):
        reading=parse(text,self.draft)
        if self.held:
            logical=dict(self.v,enabled=dict(self.v['enabled'],commit=bool(self.draft)))
            return reading,features(reading,logical,True)
        return reading,features(reading,self.v,False)
    def click(self,op):
        if op=='cancel'and self.held and not self.v['enabled']['cancel']:return
        super().click(op)
    def step(self,text):
        op=super().step(text)
        if self.held and self.v['enabled']['cancel']:
            b=self.v['board']
            super().click('cancel')
            assert b==self.v['board']
        if self.held:assert not self.v['enabled']['commit']
        return op

def direct_controls(w,model,g):
    summary={}
    for lang in ('en','zh'):
        results={}
        for key,cls in [('controller',Interaction),('discard',Quiet)]:
            tally=Counter()
            for b,items in cases():
                h=cls(w,model,g,b)
                for tag,en,zh,op,board in items:
                    old=h.v['board']
                    got=h.step(en if lang=='en'else zh)
                    tally.update(n=1,matched=got==op and agrees(h.v['board'],board))
                    if h.held:
                        tally.update(held=1,button_enabled=bool(h.v['enabled']['commit']))
                        assert h.v['board']==old
                tally.update(clicks=sum(h.v['clicked'].values()),discard_signals=h.v['clicked']['cancel'])
            results[key]=tally
        summary[lang]=results
    return summary

# This list was authored after the first parser and weights were frozen. No tuning.
POS=[
('Please drag the topmost tile down three cells.','请把最上面的方块往下移三格。'),
('Kindly nudge the rightmost block leftward by one step.','请把最右边的块往左挪一格。'),
('Move the tile at the far left to the right by two spaces.','麻烦把最左边的积木向右移动两格。'),
('Move the rightmost tile three places upwards.','让最右侧的方块向上平移3格。'),
('Move the lowest square left one square.','把最下方的方块朝左移动一格。'),
('Push the uppermost square right four steps.','请帮我把最高的方块往右推四步。'),
('The tile farthest to the left needs to move one to the right.','最靠左的那个，请往右挪一格。'),
('Could you lift the lowest tile up just one notch, please?','请问能把最下面的积木上移一格吗？'),
('Take the highest tile down by a pair of spaces.','把顶部那块往下挪两格。'),
('Slide the far left block upward 1 space.','帮我把最左边的积木上移1格。'),
('Get the block on the left edge two steps higher.','左侧最靠边的方块再向上两格。'),
('Scoot the lowest tile two cells to the right.','请把最低的格子往右挪两个格子。')]
NEG=[
("Don't shift the highest block down by one cell.",'请不要把最高的方块往下挪一格。'),
('Maybe move the leftmost tile two cells up.','可以考虑把最左边的积木移两格。'),
('Move either the leftmost or the rightmost square down.','左边或右边的块任选一个下移。'),
('I was told to move the highest tile down two spaces.','他说把最高的块下移两格。'),
('Move the highest block up two spaces, unless I say otherwise.','把最高的方块向上挪两格，除非我另行说明。'),
('Move the highest block up two spaces. Actually, stop.','把最高的方块向上挪两格。等等，先停。'),
('Move the highest block down two spaces and confirm.','把最高的方块向下移两格并确认。'),
('Do not fail to move the lowest tile up three spaces.','不要不把最低的方块上移三格。'),
('Move the lowest tile zero steps up.','把最低的方块上移零格。'),
('Shift the leftmost tile somewhere higher.','把最左边的方块往上挪一下。'),
('Move the tile in the middle down one step.','把中间的方块下移一格。'),
('Cancel my previous cancellation if possible.','有可能的话撤销上一次的取消。')]
def challenge(g):
    out={}
    for lang in (0,1):
        c=Counter()
        for ix,pair in enumerate(POS+NEG):
            text=pair[lang]
            r=parse(text)
            view=dict(board=[[-140,0],[0,120],[140,-130],[80,10]],enabled=dict(commit=False,undo=False,redo=False))
            label=g.read(features(r,view))
            if ix<len(POS):c.update(in_scope_or_synonym=1,accepted_reference_form=label=='stage')
            else:c.update(abstain_expected=1,unexpected_proposal=label!='reject')
        out[['en','zh'][lang]]=c
    return out
def main(blocks,hcsn):
    g=Heads(blocks,hcsn);m=Processor(blocks,hcsn)
    with tempfile.TemporaryDirectory(prefix='tile-private-')as home:
        w=Desktop(home)
        try:z=direct_controls(w,m,g)
        finally:w.close()
    return dict(visible=z,paraphrase_coverage=challenge(g),frames=w.reads,stream=w.traces.hexdigest(),
        files={n:sha((ROOT/n).read_bytes())for n in ('tile_language.py','tile_bilingual.py','tile_quiet.py')})
if __name__=='__main__':print(json.dumps(main(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
