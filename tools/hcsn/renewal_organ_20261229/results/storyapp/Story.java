package org.hepta.story;
import java.io.*;
import java.util.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
/** Integer event ledger and a five-clock hand-filled PERC projection. No task IDs. */
public final class Story {
    static final int N=20000;
    static final int[] GRID=new int[100];
    static {
        for(int i=0;i<100;i++) GRID[i]=i<28?26+i:i<73?150+i-28:203+i-73;
    }
    static void need(boolean ok){if(!ok)throw new IllegalArgumentException("contract");}
    static MessageDigest hash(){
        try{return MessageDigest.getInstance("SHA-256");}catch(Exception e){throw new IllegalStateException(e);}
    }
    static String hex(byte[] b){
        StringBuilder s=new StringBuilder();
        for(byte v:b)s.append(Integer.toHexString(256+(v&255)).substring(1));
        return s.toString();
    }
    static String[] list(DataInputStream b)throws IOException{
        String[] a=new String[b.readUnsignedShort()];
        for(int i=0;i<a.length;i++)a[i]=b.readUTF();
        return a;
    }
    static Map<String,String> map(DataInputStream in)throws IOException{
        String[] keys=list(in), values=list(in);
        need(keys.length==values.length);
        Map<String,String> a=new LinkedHashMap<>();
        for(int i=0;i<keys.length;i++)a.put(keys[i],values[i]);
        return a;
    }
    static byte[][] matrix(DataInputStream in)throws IOException{
        byte[][] w=new byte[in.readUnsignedShort()][in.readUnsignedShort()];
        for(byte[] r:w)in.readFully(r);
        return w;
    }
    final String[] names,acts,ops,lex,axes,counts;
    final Map<String,String> clock,plural,dirs;
    final byte[][] weights,affine,motive,vector;
    final byte[] opposite=new byte[7];
    final int[] codes=new int[4096], edits=new int[4];
    final Map<String,Integer> vocab=new TreeMap<>(), index=new HashMap<>();
    final Map<Integer,byte[]> features=new HashMap<>();
    final Map<String,Fact> seen=new HashMap<>();
    final int[] energy=new int[16], lost=new int[16];
    final MessageDigest diagnostic=hash();
    final Query[] examples=new Query[N];
    final float[] taps=new float[41];
    final double A,U,W;
    int winner=-1,greedy=-1;
    double peak;
    long events;
    // Saturated +/-32 pulse cases with the same fixed dynamics and a single float cast per clock.
    double pulse(int j,boolean erase){
        double b=.5,r=.5,dt=.525f;
        for(int k=0;k<5;k++){
            if(erase){b=r=.5;}
            double x=.825f-(j==k?32:-32),y=Math.max(0,x),z=Math.exp(-y),zz=z*z,w=-Math.expm1(-y);
            double call=Math.min(1,Math.max(0,w*w*(A*(2+z)+U*(3+2*z+zz))+W*(y*zz*zz-w)));
            double put=(1+3*y)*Math.exp(-3*y);
            double hit=x>=0?(.625+.5*y)*zz:1-.375*Math.exp(2*x);
            double rate=.5+hit,eq=.5/rate,steady=(3*call+9*put+4*eq*hit)/16;
            double db=Math.exp(-.75*dt),da=Math.exp(-rate*dt);
            double integral=(db-da)/(rate-.75),g=.1875*hit*integral;
            b=(float)(db*b+g*r-Math.expm1(-.75*dt)*steady-g*eq);
            r=(float)(da*r-Math.expm1(-rate*dt)*eq);
        }
        return 6*(b-.375);
    }
    void buildCodes(){
        for(int e=0;e<2;e++){
            double[] r={pulse(0,e==1),pulse(1,e==1),pulse(-1,e==1)};
            for(int n=0;n<4096;n++){
                double y=r[2]*taps[40];
                for(int j=0;j<2;j++)for(int k=0;k<6;k++)
                    y+=r[((n>>(6*j+k))&1)>0?j:2]*taps[10*j+k];
                y/=Math.sqrt(24);
                int q=(int)Math.rint(y);
                need(Double.isFinite(y) && q==(e==0?n:0));
                if(e==0){codes[n]=q;peak=Math.max(peak,Math.abs(n-y));}
                diagnostic.update((byte)q);diagnostic.update((byte)(q>>8));
            }
        }
        need(peak<.25);
    }
    Story(InputStream src)throws IOException{
        DataInputStream in=new DataInputStream(new BufferedInputStream(src));
        need(in.readUTF().equals("HCSN-SCENE-1"));
        names=list(in);acts=list(in);ops=list(in);lex=list(in);axes=list(in);counts=list(in);
        clock=map(in);plural=map(in);dirs=map(in);
        weights=matrix(in);affine=matrix(in);motive=matrix(in);vector=matrix(in);
        in.readFully(opposite);
        A=in.readDouble();U=in.readDouble();W=in.readDouble();
        for(int i=0;i<taps.length;i++)taps[i]=in.readFloat();
        buildCodes();
        for(int i=1;i<names.length;i++)index.put(names[i].toLowerCase(Locale.ROOT),i);
        for(String s:lex)for(String k:s.split(" "))vocab.put(k,0);
        int j=0;
        for(String s:vocab.keySet())vocab.put(s,++j);
        need(j<=62 && weights.length==32 && names.length==51);
        for(int i=0;i<lex.length;i++){
            String[] t=lex[i].split(" ");
            int address=vocab.get(t[0])+(t.length==1?0:64*vocab.get(t[1]));
            need(features.put(address,affine[i])==null);
        }
        String[] allowed={"past","follow","relation","inherit"};
        for(int i=0;i<4;i++){
            edits[i]=Arrays.asList(ops).indexOf(allowed[i]);
            need(weights[edits[i]][0]==0);
        }
        select(in);
        String[] lines=list(in);
        need(in.readUnsignedShort()==N);
        for(int i=0;i<N;i++){
            String[] story=new String[in.readUnsignedShort()];
            for(int k=0;k<story.length;k++) story[k]=lines[in.readUnsignedShort()];
            examples[i]=new Query(story,lines[in.readUnsignedShort()]);
        }
        need(in.read()==-1);
    }
    static String clean(String s){return s.toLowerCase(Locale.ROOT).replaceAll("^[ .?]+|[ .?]+$","").replaceAll("\\s+"," ");}
    static String strip(String s){return s.startsWith("the ")?s.substring(4):s;}
    int[] refs(String[] t){
        int[] p=new int[t.length];int n=0;
        for(String v:t)if(index.containsKey(v))p[n++]=index.get(v);
        return Arrays.copyOf(p,n);
    }
    int word(String s){Integer v=vocab.get(s);return v==null?63:v;}
    String action(String[] t){
        Set<Integer> f=new HashSet<>();
        for(int i=0;i<t.length;i++){
            int x=word(t[i]);
            f.add(codes[x]);
            if(i>0)f.add(codes[word(t[i-1])+64*x]);
        }
        int[] a=new int[acts.length];
        for(Integer k:f){
            byte[] w=features.get(k);
            if(w!=null)for(int j=0;j<a.length;j++)a[j]+=w[j];
        }
        int max=0;String out="";
        for(int j=0;j<a.length;j++)if(a[j]>max){max=a[j];out=acts[j];}
        return out;
    }
    static class Direction{String a,b;int d;}
    int axis(String token){return Arrays.asList(axes).indexOf(dirs.get(token));}
    Direction direction(String s){
        for(String token:dirs.keySet()){
            int i=s.indexOf(" "+token+" ");
            if(i>=0){
                Direction d=new Direction();
                d.a=strip(s.substring(0,i));d.b=strip(s.substring(i+token.length()+2));d.d=axis(token);
                return d;
            }
        }
        return null;
    }
    final class Fact implements Comparable<Fact>{
        int time,room,other;
        String act="";
        Direction rel;
        boolean pronoun;
        int[] p;
        Fact(String raw){
            String s=clean(raw);String[] t=s.split(" ");
            for(String v:t)if(clock.containsKey(v)){time=Integer.parseInt(clock.get(v));break;}
            String f=action(t);
            if(f.equals("relative")){
                rel=direction(s.substring(4).replaceFirst(" is "," "));
                if(rel!=null)act=f;
                return;
            }
            if(f.equals("type_fear")){
                if(!plural.containsKey(t[0]) || !plural.containsKey(t[t.length-1]))return;
                p=new int[]{index.get(plural.get(t[0])),index.get(plural.get(t[t.length-1]))};act=f;return;
            }
            p=refs(t);
            if(p.length==0)return;
            if(f.equals("move")||f.equals("unknown")||f.equals("negative")){
                for(String x:t)if(x.equals("he")||x.equals("she")||x.equals("they"))pronoun=true;
                int n=0;
                for(int v:p){
                    if(v<22)p[n++]=v;
                    if(v>=26 && v<=34){if(room==0)room=v;else other=v;}
                }
                p=Arrays.copyOf(p,n);
                if(room!=0)act=f;
                return;
            }
            if(p.length!=(f.equals("give")?3:2) || p[0]>=22)return;
            if((f.equals("give")||f.equals("take")||f.equals("leave"))&&(p[1]<22||p[1]>25))return;
            if(f.equals("give")&&p[2]>=22)return;
            if(f.equals("kind")&&(p[1]<35||p[1]>42))return;
            if(f.equals("color")&&(p[1]<43||p[1]>46))return;
            if(f.equals("mood")&&p[1]<47)return;
            act=f;
        }
        public int compareTo(Fact o){return time-o.time;}
    }
    final class Query {
        String q;
        Fact[] facts;
        int[] p;
        int who,last,boundary,owner;
        Query(String[] lines,String question){
            q=clean(question);p=refs(q.split(" "));
            if(p.length>0){who=p[0];last=p[p.length-1];}
            if(q.startsWith("where was ")&&p.length==2&&last>=26&&last<=34)boundary=last;
            if(q.endsWith(" carrying"))owner=who;
            facts=new Fact[lines.length];
            for(int k=0;k<lines.length;k++){
                Fact f=seen.get(lines[k]);
                if(f==null){f=new Fact(lines[k]);seen.put(lines[k],f);}
                facts[k]=f;
            }
            Arrays.sort(facts);
        }
    }
    // New per-query namespaces. An enabled write tracks current, previous different value, and tick.
    final class State{
        final int[] cell=new int[512],prev=new int[512],when=new int[512];
        final int[] people=new int[22];int npeople,tick;
        final List<String> grid=new ArrayList<>();
        final boolean[] owned=new boolean[26];
        int[] lastActors=new int[0];
        int n;
        int actor(int a){
            if(people[a]==0){need(npeople<8);people[a]=++npeople;}
            return people[a]-1;
        }
        int node(String p){
            int i=grid.indexOf(p);
            if(i>=0)return i;
            need(grid.size()<10);grid.add(p);return grid.size()-1;
        }
        void put(int op,int slot,int x){put(op,slot,x,0,0);}
        void put(int op,int slot,int x,int guard,int v){
            need(++n<=4096 && slot>0 && slot<512);
            if(weights[op][0]==0 || cell[guard]!=v)return;
            if(weights[op][1]!=0)x=cell[x];
            if(cell[slot]!=x){prev[slot]=cell[slot];cell[slot]=x;when[slot]=tick;}
        }
        void apply(Query q){
            for(Fact f:q.facts){
                tick++;
                if(f.act.isEmpty())continue;
                int[] p=f.p;
                int a=p==null||p.length==0?0:p[0], x=p==null||p.length<2?0:p[1];
                int u,v;
                switch(f.act){
                    case "move":case "unknown":case "negative":
                        int[] which=f.pronoun?lastActors:p;
                        if(which.length>0)lastActors=which;
                        boolean neg=f.act.equals("negative");
                        for(int who:which){
                            put(neg?8:3,who,neg?0:f.room);put(7,64+who,f.other);
                            for(int o=22;o<=25;o++)if(owned[o])put(18,o,who,32+o,who);
                        }
                        break;
                    case "take":
                        put(1,32+x,a);put(4,x,a);
                        if(q.owner>0)put(19,488+x-22,1,32+x,q.owner);
                        owned[x]=true;break;
                    case "leave":
                        put(2,x,a);put(5,32+x,0);owned[x]=false;break;
                    case "give":
                        int b=p[2],j=x-22;u=actor(a);v=actor(b);
                        put(6,32+x,b);put(2,x,b);
                        if(q.owner>0)put(19,488+j,1,32+x,q.owner);
                        put(6,320+j,a);put(6,340+j,b);
                        put(9,424+4*v+j,a);put(9,456+4*u+j,b);put(9,360+8*u+v,x);
                        owned[x]=true;break;
                    case "kind":put(10,96+a,x);put(20,288+a,160+x);break;
                    case "color":
                        put(11,128+a,x);
                        for(int c=35;c<=42;c++)put(15,160+c,128+a,96+a,c);
                        break;
                    case "type_fear":put(12,208+a,x);break;
                    case "mood":put(13,264+a,x);break;
                    case "relative":
                        u=node(f.rel.a);v=node(f.rel.b);
                        put(14,GRID[10*v+u],f.rel.d);put(14,GRID[10*u+v],opposite[f.rel.d]);break;
                    default:throw new IllegalArgumentException();
                }
                if(q.boundary!=0){
                    put(17,493,492,q.who,q.boundary);
                    for(int c=26;c<=34;c++)if(c!=q.boundary)put(16,492,c,q.who,c);
                }
            }
            events+=n;
        }
        int edge(int a,int b){return a<0||b<0?0:cell[GRID[10*a+b]];}
        int[] follow(String from,String to){
            int u=grid.indexOf(from),v=grid.indexOf(to);
            if(u<0||v<0)return new int[0];
            int[][] paths=new int[10][];
            int[] queue=new int[10];int j=0,k=0;
            paths[u]=new int[0];queue[k++]=u;
            while(j<k){
                int a=queue[j++];int[] path=paths[a];
                if(a==v)return path;
                for(int b=0;b<grid.size();b++){
                    int d=edge(a,b);
                    if(d==0||paths[b]!=null)continue;
                    if(path.length>0&&(d>=5||path[0]>=5)&&d!=path[0])continue;
                    paths[b]=Arrays.copyOf(path,path.length+1);
                    paths[b][path.length]=d;queue[k++]=b;
                }
            }
            return new int[0];
        }
        String spatial(String q){
            if(q.startsWith("how do you go")){
                String[] parts=q.substring(q.lastIndexOf("from the ")+9).split(" to the ");
                StringBuilder s=new StringBuilder();
                for(int j:follow(parts[0],parts[1])){if(s.length()>0)s.append(',');s.append(axes[j]);}
                return s.toString();
            }
            if(q.startsWith("what is ")){
                String part=q.substring(8);
                for(String token:dirs.keySet()){
                    int d=axis(token),i;
                    if(part.startsWith(token+" "))i=grid.indexOf(strip(part.substring(token.length()+1)));
                    else if(part.endsWith(" "+token)){
                        i=grid.indexOf(strip(part.substring(0,part.length()-token.length()-1)));d=opposite[d];
                    }else continue;
                    for(int v=0;v<grid.size();v++)if(edge(i,v)==d)return grid.get(v);
                    return "";
                }
            }
            if(q.startsWith("is ")||q.startsWith("does ")){
                Direction r=direction(q.substring(q.indexOf(' ')+1));
                if(r==null)return "";
                int[] path=follow(r.b,r.a);
                if(path.length==0)return "";
                if(r.d>=5){
                    for(int d:path)if(d!=r.d)return "no";
                    return "yes";
                }
                int score=0;
                for(int d:path)for(int i=0;i<2;i++)score+=vector[r.d][i]*vector[d][i];
                return score>0?"yes":"no";
            }
            return "";
        }
        String value(int k){return names[cell[k]];}
        String answer(Query query){
            if(n==0)return "";
            String q=query.q;int[] p=query.p;
            int a=query.who,b=query.last;
            if(q.startsWith("where was ")){
                if(cell[493]!=0)return value(493);
                return p.length>=2&&cell[a]==b?names[prev[a]]:"";
            }
            if(q.startsWith("where is "))return value(a);
            if(q.startsWith("is ")&&q.contains(" in ")){
                if(p.length<2)return "";
                int alt=cell[64+a];
                if(alt!=0&&(cell[a]==b||alt==b))return "maybe";
                return cell[a]==b?"yes":"no";
            }
            if(q.endsWith(" carrying")){
                int k=0,mask=0;
                for(int o=22;o<=25;o++)if(cell[32+o]==a){mask|=1<<(o-22);k++;}
                if(q.startsWith("how many"))return counts[k];
                if(k==0)return "nothing";
                StringBuilder s=new StringBuilder();
                while(mask!=0){
                    int first=Integer.MAX_VALUE,m=-1;
                    for(int j=0;j<4;j++)if(((mask>>j)&1)!=0){
                        int t=when[488+j];if(t==0)t=when[54+j];
                        if(t<first){first=t;m=j;}
                    }
                    if(s.length()>0)s.append(',');
                    s.append(names[22+m]);mask^=1<<m;
                }
                return s.toString();
            }
            if(q.startsWith("what did ")){
                if(p.length!=2||a>=22||b>=22||people[a]==0||people[b]==0)return "";
                return value(360+8*(people[a]-1)+people[b]-1);
            }
            if(q.startsWith("who ")){
                int j=-1;
                for(int v:p)if(v>=22&&v<=25){j=v-22;break;}
                if(j<0)return "";
                if(q.startsWith("who received"))return value(340+j);
                if(q.startsWith("who did "))return a<22&&people[a]>0?value(456+4*(people[a]-1)+j):"";
                if(p.length==1)return value(320+j);
                return b<22&&people[b]>0?value(424+4*(people[b]-1)+j):"";
            }
            if(q.startsWith("what color ")){
                if(cell[128+a]!=0)return value(128+a);
                if(cell[288+a]!=0)return value(288+a);
                return cell[96+a]>0?value(160+cell[96+a]):"";
            }
            if(q.endsWith(" afraid of"))return cell[96+a]>0?value(208+cell[96+a]):"";
            if(q.startsWith("where will ")){
                int k=cell[264+a]-47;
                if(k>=0)for(int j=0;j<9;j++)if(motive[k][j]==1)return names[26+j];
                return "";
            }
            if(q.startsWith("why did "))return value(264+a);
            return spatial(q);
        }
        // Walk each emitted direction on the task's own graph. Reject ambiguity and wrong destinations.
        int walk(Query query,String route){
            String[] parts=query.q.substring(query.q.lastIndexOf("from the ")+9).split(" to the ");
            int u=grid.indexOf(parts[0]),goal=grid.indexOf(parts[1]),steps=0;
            for(String token:route.split(",")){
                int d=Arrays.asList(axes).indexOf(token),v=-1;
                need(d>0 && d<5);
                for(int j=0;j<grid.size();j++)if(edge(u,j)==d){need(v==-1);v=j;}
                need(v>=0);u=v;steps++;
            }
            need(u==goal);
            return steps;
        }
    }
    void edit(int mask){
        for(int i=0;i<4;i++)weights[edits[i]][0]=(byte)((mask>>i)&1);
    }
    String answer(Query q){
        State s=new State();s.apply(q);return s.answer(q);
    }
    void select(DataInputStream in)throws IOException{
        int n=in.readUnsignedShort();need(n==552);
        Query[] x=new Query[n],y=new Query[n];String[] anchor=new String[n];
        for(int i=0;i<n;i++){
            String[] head=list(in),tail=list(in),both=Arrays.copyOf(head,head.length+tail.length);
            System.arraycopy(tail,0,both,head.length,tail.length);String q=in.readUTF();
            x[i]=new Query(head,q);y[i]=new Query(both,q);anchor[i]=answer(x[i]);need(!anchor[i].isEmpty());
        }
        int best=Integer.MAX_VALUE,count=0;
        for(int m=0;m<16;m++){
            edit(m);
            energy[m]=Integer.bitCount(m);
            for(int j=0;j<n;j++){
                if(!answer(x[j]).equals(anchor[j]))lost[m]++;
                if(!answer(y[j]).equals(anchor[j]))energy[m]++;
            }
            if(lost[m]==0){
                if(energy[m]<best){best=energy[m];winner=m;count=0;}
                if(energy[m]==best)count++;
            }
            for(int v:new int[]{m,energy[m],lost[m]}){
                diagnostic.update((byte)v);diagnostic.update((byte)(v>>8));
            }
        }
        need(count==1);
        greedy=0;
        while(true){
            int next=greedy;
            for(int j=0;j<4;j++){
                int m=greedy|(1<<j);
                if(lost[m]==0 && energy[m]<energy[next])next=m;
            }
            if(greedy==next)break;
            greedy=next;
        }
        edit(0);
    }
    int routes,steps,changes;
    static final int K=6;
    static byte[] json(String y){return ("\""+y+"\"\n").getBytes(StandardCharsets.UTF_8);}
    static String[] ids(String[][] page){
        String[] h=new String[K];
        for(int j=0;j<K;j++){
            MessageDigest d=hash();
            for(String[] row:page)d.update(json(row[j]));
            h[j]=hex(d.digest());
        }
        return h;
    }
    String[][] run(){
        int[] masks={0,3,winner,greedy,15,0};
        String[][] out=new String[N][K];
        for(int j=0;j<K;j++){
            edit(masks[j]);
            for(int i=0;i<N;i++){
                Query q=examples[i];
                State s=new State();s.apply(q);
                out[i][j]=s.answer(q);
                if(j==2){
                    if(!out[i][0].equals(out[i][2]))changes++;
                    if(q.q.startsWith("how do you go")){steps+=s.walk(q,out[i][j]);routes++;}
                }
                if(j==5)need(out[i][0].equals(out[i][5]));
            }
        }
        return out;
    }
    String report(){
        return winner+","+greedy+","+energy[0]+","+energy[greedy]+","+energy[winner]+","+lost[15]+","+routes+","+steps+","+changes+","+events;
    }
    public static void main(String[] args)throws Exception{
        Story net;
        try(InputStream in=new FileInputStream(args[0])){net=new Story(in);}
        String[][] page=net.run();
        File dest=new File(args[1]);need(dest.createNewFile());
        try(BufferedWriter w=new BufferedWriter(new OutputStreamWriter(new FileOutputStream(dest),StandardCharsets.UTF_8))){
            for(String[] row:page){
                for(int i=0;i<row.length;i++){if(i>0)w.write('\t');w.write(row[i]);}
                w.write('\n');
            }
        }
        System.out.println(String.join("-",ids(page)));
        System.out.println(hex(net.diagnostic.digest()));
        System.out.println(net.report());
        System.out.println(net.peak);
    }
}
