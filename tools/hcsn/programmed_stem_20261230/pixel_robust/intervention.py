"""Post-freeze structural diagnostic. Inject row exchanges ONLY in a temporary test copy."""
import json,hashlib,sys,tempfile
from pathlib import Path
import run

METHOD='''
    long[] snapshotForTest() {
        long[] out=new long[10];
        for(int i=0;i<10;i++) {
            for(long x:board) if(matches(i,x)) {
                if(out[i]!=0) throw new IllegalStateException();
                out[i]=x;
            }
            if(out[i]==0) throw new IllegalStateException();
        }
        return out;
    }
    void interveneForTest(int x,int y) {
        if(edits!=10 || phase!=READY || count!=0) throw new IllegalStateException();
        for(long g:tested) if(g!=0L) throw new IllegalStateException();
        for(int t:observed) if(t!=0) throw new IllegalStateException();
        if(x==y) return;
        if(table!=null) {
            for(java.util.Map.Entry<Long,Integer> e:table.entrySet()) {
                int label=e.getValue();
                if(label==x) e.setValue(y);
                if(label==y) e.setValue(x);
            }
        } else {
            byte[] row=weights[x];
            weights[x]=weights[y];
            weights[y]=row;
        }
    }
'''

TEST='''
package lab.hepta.eye;

import javax.swing.SwingUtilities;

public final class Counterfactual {
    public static void main(String[] args) throws Exception {
        Lab.need("true".equals(System.getProperty("java.awt.headless")));
        final long base=Long.parseLong(args[0]);
        SwingUtilities.invokeAndWait(()->{
            Desktop c=Desktop.testCanvas();
            for(int i=0;i<8;i++) {
                String goal=Lens.TARGET[i];
                int required=goal.charAt(0)-'0';
                int a=0,b;
                while(goal.indexOf('0'+a)>=0) a++;
                b=a+1;
                while(goal.indexOf('0'+b)>=0) b++;
                for(int arm=0;arm<2;arm++) for(int mode=0;mode<4;mode++) {
                    PixelFault p=new PixelFault(c,PixelFault.CLEAN,-1,-1,-1);
                    int left=mode==1?a:required;
                    int right=mode==0?required:mode==1?b:a;
                    int[] v=Lab.trialSwap(p,base+31L*i,arm,1,0,goal,left,right,mode==3);
                    Lab.need(v[6]==10 && v[16]==10);
                    String first=p.truth[14].substring(1);
                    System.out.println(goal+" "+arm+" "+mode+" "+left+" "+right+" "+
                        p.actions.toString()+" "+first+" "+p.truth[17].substring(1)+" "+
                        v[0]+" "+v[1]+" "+v[2]+" "+v[8]+" "+v[9]);
                }
            }
        });
    }
}
'''


def main():
    lock=run.LOCK.read_bytes()
    assert run.manifest()==json.loads(lock)
    d=hashlib.sha256(lock).digest()
    seed=int.from_bytes(d[:7],'big')
    with tempfile.TemporaryDirectory(dir=run.ROOT) as tmp:
        root=Path(tmp)
        files=run.instrument(root)
        controller=run.ROOT/'Robust.java'
        files.remove(controller)
        content=controller.read_text()
        (root/'Robust.java').write_text(content[:content.rindex('}')]+METHOD+'}\n')
        lab=(root/'Lab.java').read_text()
        l,r=lab.index('    static int[] trialRobust('),lab.index('    static int[] trialSparse(')
        copied=run.replace(lab[l:r],'trialRobust(','trialSwap(')
        copied=run.replace(copied,'String goal) {','String goal,int x,int y,boolean restore) {')
        copied=run.replace(copied,'action=eye.step(frames);','''action=eye.step(frames);
            if(step==12) {
                long state=eye.state();
                long[] expected=eye.snapshotForTest();
                long prev=expected[x];expected[x]=expected[y];expected[y]=prev;
                eye.interveneForTest(x,y);
                need(Arrays.equals(eye.snapshotForTest(),expected));
                if(x!=y && state==eye.state())
                    System.out.println("summary-equal "+arm+" "+goal+" "+x+" "+y);
                if(restore) {
                    eye.interveneForTest(x,y);
                    need(state==eye.state());
                    prev=expected[x];expected[x]=expected[y];expected[y]=prev;
                    need(Arrays.equals(eye.snapshotForTest(),expected));
                }
            }''')
        (root/'Lab.java').write_text(lab[:r]+copied+lab[r:])
        (root/'Counterfactual.java').write_text(TEST)
        run.compile_java(root,files+[root/'Robust.java',root/'Counterfactual.java'])
        output=run.run_java(root,'Counterfactual',seed)
    evidence={}
    collisions=[]
    for line in output.splitlines():
        if line.startswith("summary-equal"):
            collisions.append(line)
            continue
        goal,arm,mode,x,y,actions,first,shown,*counts=line.split()
        key=(int(arm),int(mode))
        bykey=evidence.setdefault(goal,{})
        assert key not in bykey
        bykey[key]=(actions,first,shown,counts)
        if mode=='2':
            assert first==y and shown==goal.replace(x,y)
            assert counts==list('00000')
        else:assert first==goal[0] and shown==goal and counts==list('10111')
    assert len(evidence)==8
    for goal,bykey in evidence.items():
        assert len(bykey)==8
        for mode in range(4):assert bykey[0,mode]==bykey[1,mode]
        for arm in range(2):
            assert bykey[arm,0]==bykey[arm,1]==bykey[arm,3]
            clean,changed=bykey[arm,0][0],bykey[arm,2][0]
            assert clean[:13]==changed[:13] and clean[13]!=changed[13]
    assert run.manifest()==json.loads(lock)
    report=dict(lock_sha256=d.hex(),seed=seed,trials=64,unrelated_same=16,
        changed_first_action=16,stopped_with_draft=16,swapped_back_same=16,wrong_stores=0,
        fields='goal arm mode x y actions first draft good wrong stores empty done',
        coarse_state_equal=collisions,modes=['identity','unused','used','restore'],rows=[s for s in output.splitlines() if not s.startswith("summary-equal")])
    with Path(sys.argv[1]).open('x') as out:
        out.write(json.dumps(report,sort_keys=True,indent=1)+'\n')


if __name__=='__main__':
    assert __debug__
    main()
