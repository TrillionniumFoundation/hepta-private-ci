"""Offline MiniWoB++ trials. The policy receives only query and visible checkboxes."""
import re
from hashlib import sha256
from . import action_extract, alias_editor
from .scale_replay import require
import hia_action
import lab

PIN = "2cf9530da48c9f87dd84318db17a1a617856e20312237f4964d78eef37a81b60"
TASK = "click-checkboxes-soft.html"


def parse(obs):
    title = re.fullmatch(r"Select words similar to (.+) and click Submit\.",obs["q"])
    require(title is not None,"grammar")
    items = obs["nodes"]
    require(items[-1]["kind"]=="button" and items[-1]["text"].casefold()=="submit"
            and all(n["kind"]=="checkbox" and not n["checked"] for n in items[:-1]),"control schema")
    q = tuple(s.strip().casefold() for s in title[1].split(","))
    labels = tuple(n["text"].strip().casefold() for n in items[:-1])
    alias_editor.query_valid(q,labels)
    return q,labels


class Trial:
    def __init__(self, browser):
        lab.validate_files()
        path = lab.PAGES/"miniwob"/TASK
        require(sha256(path.read_bytes()).hexdigest() == PIN,"wrong task")
        self.page = lab.new_page(browser,False)
        self.url = path.as_uri()
        self.page.goto(self.url)
        self.motor = action_extract.open_model("0.1B")
        self.runs = self.calls = 0
        self.last = None

    def reset(self,seed):
        require(self.last is None and self.page.url==self.url,"lost trial")
        self.page.evaluate('s=>{Math.seedrandom(String(s));core.setDataMode("test");core.startEpisodeReal()}', seed)
        self.last = self.page.evaluate(lab.OBSERVE)
        return parse(self.last)

    def evaluate(self,mask):
        require(self.last is not None,"no observation")
        items = self.last["nodes"]
        n = len(items)-1
        require(type(mask)==int and 0<=mask<1<<n,"mask range")
        pending = mask
        while True:
            vectors = []
            for j in range(n+1):
                f = [0]*18
                f[4],f[7] = int(j<n), (pending>>j)&1
                f[11],f[15] = int(not pending and j==n),j
                vectors.append(f)
            scores,_ = self.motor.predict("mark",vectors)
            i,_ = hia_action.choose([[int(s)] for s in scores],[1],100,1)
            self.calls += 1
            require(0<=i<=n and (i==n if not pending else bool((pending>>i)&1)),"unexpected control")
            self.page.mouse.click(*items[i]["xy"])
            if i==n:
                break
            pending ^= 1<<i
        done, reward, reason = self.page.evaluate('[WOB_DONE_GLOBAL,WOB_RAW_REWARD_GLOBAL,WOB_REWARD_REASON]')
        require(done and reason!="timed out","missing episode outcome")
        self.runs += 1
        self.last = None
        return reward

    def repeat(self,seed,expected):
        require(self.reset(seed)==expected, "changed observation")

    def close(self):
        self.page.context.close()
