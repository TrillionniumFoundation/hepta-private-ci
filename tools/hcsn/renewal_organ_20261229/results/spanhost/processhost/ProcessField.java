package org.hepta.gate;
import java.io.*;
import java.util.*;
import java.util.regex.*;
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;

/** Portable, exact-integer specialization of the causal process readout.
 * Raw English goes through the role grammar and the event ledger on this host.
 * The F32 model is compiled and verified offline. No native ELF in the APK.
 */
public final class ProcessField {
    static final String ID="82ba67c68c56dc0272f6cd3618d8e059e7dbb6b41a2bad57d41ce4b2d9c85c7c";
    final int[][] heads=new int[3][], bank=new int[2][];
    final Map<String,Integer> lex=new HashMap<>();
    final int[] pair=new int[4096];
    final Set<String> stop,exclude,transfer;
    final String[] role;
    public final String decision;
    static void need(boolean ok){if(!ok)throw new IllegalArgumentException("rejected");}
    static byte[] read(InputStream s)throws Exception{
        ByteArrayOutputStream b=new ByteArrayOutputStream();
        byte[] buf=new byte[4096];int n;
        while((n=s.read(buf))!=-1){need(b.size()+n<=65536);b.write(buf,0,n);}
        return b.toByteArray();
    }
    static final java.nio.charset.Charset UTF=StandardCharsets.UTF_8;
    static String hash(byte[] b)throws Exception{
        byte[] h=MessageDigest.getInstance("SHA-256").digest(b);
        StringBuilder s=new StringBuilder();
        for(byte x:h)s.append(Integer.toHexString(256+(x&255)).substring(1));
        return s.toString();
    }
    static String hash(String s)throws Exception{return hash(s.getBytes(UTF));}
    static int[] ints(String s,int n){
        String[] a=s.split(" ");need(a.length==n);
        int[] x=new int[n];for(int i=0;i<n;i++)x[i]=Integer.parseInt(a[i]);return x;
    }
    static HashSet<String> bag(String s){return new HashSet<>(Arrays.asList(s.split(" ")));}
    public ProcessField(byte[] data)throws Exception{
        need(hash(data).equals(ID));
        BufferedReader r=new BufferedReader(new StringReader(new String(data,UTF)));
        need("PHG1".equals(r.readLine()));
        for(int j=0;j<3;j++)heads[j]=ints(r.readLine(),13);
        stop=bag(r.readLine()+" . , ; :");exclude=bag(r.readLine());transfer=bag(r.readLine());
        role=("_ "+r.readLine()).split(" ");
        for(int i=Integer.parseInt(r.readLine());i>0;i--){
            String[] k=r.readLine().split(" ");lex.put(k[0],Integer.parseInt(k[1]));
        }
        for(int i=Integer.parseInt(r.readLine());i>0;i--){
            int[] x=ints(r.readLine(),2);pair[x[0]]=x[1];
        }
        for(int j=0;j<2;j++)bank[j]=ints(r.readLine(),32);
        need(r.readLine()==null);
        byte[] mask=new byte[512];int changes=0,raw=0,eligible=0;
        for(int k=0;k<4096;k++){
            boolean original=score(0,k)>0, proposal=score(1,k)>0, enabled=score(2,k)>0;
            boolean active=enabled?proposal:original;
            if(active)mask[k>>3]|=1<<(k&7);
            if(enabled)eligible++;if(original!=proposal)raw++;
            if(active!=original){changes++;need(k==2093||k==2156||k==2158);}
        }
        decision=hash(mask);
        need(decision.equals("847426e06b26282eba6296ae8e9a2bb1084590cd3dd9cd58624193aee568c634"));
        need(changes==3&&raw==283&&eligible==48);
    }
    int score(int which,int k){
        need(k>=0&&k<4096);int[] v=heads[which];int s=v[0];
        for(int j=0;j<12;j++)s+=v[1+j]*((k>>j)&1);return s;
    }
    static boolean is(String s,String options){return (" "+options+" ").contains(" "+s+" ");}
    static String singular(String s){
        if(s.length()<=3||s.matches(".*(us|ss|is|ous|gas|ness)$"))return s;
        if(s.endsWith("ies"))return s.substring(0,s.length()-3)+"y";
        if(s.matches(".*(ches|shes|sses|xes|zes)$"))return s.substring(0,s.length()-2);
        return s.endsWith("s")?s.substring(0,s.length()-1):s;
    }
    static final Pattern TOK=Pattern.compile("[a-z]+(?:'[a-z]+)?|[0-9]+|[.,;:]");
    static String[] tokens(String s){
        need(s.length()>0&&s.length()<=2048&&s.matches("[ -~]+"));
        ArrayList<String> a=new ArrayList<>();
        Matcher m=TOK.matcher(s.toLowerCase(Locale.ROOT));while(m.find())a.add(m.group());
        need(!a.isEmpty()&&a.size()<=240);return a.toArray(new String[0]);
    }
    static String[] stems(String[] t){
        String[] u=t.clone();for(int i=0;i<u.length;i++)u[i]=singular(t[i]);return u;
    }
    static boolean any(String[] t,int start,int end,String options){
        for(int i=Math.max(start,0);i<Math.min(end,t.length);i++)if(is(t[i],options))return true;return false;
    }
    static boolean hit(int[] a,int start,int end,int bit){
        for(int i=Math.max(start,0);i<Math.min(a.length,end);i++)if((a[i]&(1<<bit))!=0)return true;return false;
    }
    static class Event{
        boolean proxy,recent,origin,removed,converted,moving,alternate;String place,source;
    }
    Event parse(String s,List<String[]> names,Set<String> flat,boolean recent){
        String[] w=tokens(s),sg=stems(w);int n=w.length;
        int[] f=new int[n];String[] tags=new String[n];int prev=1,l=-1,r=0;
        for(int i=0;i<n;i++){
            int x=lex.containsKey(w[i])?lex.get(w[i]):1;tags[i]=role[x];f[i]=pair[prev+64*x];prev=x;
            if(l!=-1)continue;
            for(String[] name:names){
                if(i+name.length>n||i+name.length<=r)continue;
                boolean ok=true;for(int k=0;k<name.length;k++)if(!sg[i+k].equals(name[k]))ok=false;
                if(ok){l=i;r=i+name.length;}
            }
        }
        Event e=new Event();
        if(l<0&&recent&&hit(f,0,3,6)){
            l=0;while((f[l]&64)==0)l++;r=l+1;e.proxy=true;
        }
        if(l<0)return null;
        e.recent=l<=3;e.origin=hit(f,l-4,l,5)||hit(f,r,r+3,5);
        boolean change=false;
        for(int j=r;j<Math.min(n,r+6);j++)change|=transfer.contains(w[j]);
        e.removed=hit(f,r,r+3,3)||any(w,l-2,l,"destroy destroyed destroys consumed consumes removes");
        e.converted=hit(f,r,r+4,4)&&(change||any(w,r,r+4,"evaporates burns melts freezes dissolves condenses decays"));
        if(change&&!any(w,r,r+7,"into")&&!any(w,r,r+5,"becomes became become becoming"))e.converted=false;
        e.moving=any(tags,r,r+6,"go");
        int best=Integer.MIN_VALUE;
        for(int j=0;j<n;j++){
            if((f[j]&135)==0)continue;
            String x=w[j];
            if(is(x,"to by")&&j+1<n&&(is(tags[j+1],"birth convert go verb stay gone")||w[j+1].endsWith("ing")))continue;
            if(j>0&&is(x,"into to")&&transfer.contains(w[j-1]))continue;
            int k=j+1;
            while(k<n&&(is(tags[k],"article adj")||is(w[k],"each very our")))k++;
            if(k>=n||is(tags[k],"stay go source pro birth and gone verb")||stop.contains(w[k])||
               w[k].endsWith("ly")||w[k].endsWith("ing")||w[k].matches("[0-9]+"))continue;
            int b=k+1;
            while(b<Math.min(n,k+3)&&tags[b].equals("plain")&&!stop.contains(w[b])&&!w[b].matches(".*(ly|ing|ed)$"))b++;
            StringBuilder phrase=new StringBuilder();
            for(int q=k;q<b-1;q++)phrase.append(w[q]).append(' ');
            String y=phrase.append(sg[b-1]).toString();
            if(exclude.contains(y)||flat.contains(y)||(l<b&&k<r))continue;
            int mode=(f[j]&1)!=0?0:(f[j]&4)!=0?2:1;
            if(mode==2){if(e.source==null&&j>=r&&j-r<6)e.source=y;continue;}
            if(j<l&&(l-b>6||!e.origin&&l>4)||j>=r&&j-r>10)continue;
            int value=(j>=r?5:0)+(mode==0?3:0)+(is(x,"into onto to")?2:0)-Math.abs(j-r);
            if(j>=r&&any(w,r,j,"while then ; ,"))value-=6;
            if(j>=r&&any(tags,r,j,"go"))value+=3;
            if(value>best){best=value;e.place=y;e.alternate=mode!=0;}
        }
        if(e.place==null&&e.source!=null&&!e.moving&&!any(tags,l-4,l,"go")){
            e.place=e.source;e.alternate=true;
        }
        return e;
    }
    static int flag(boolean b,int bit){return b?1<<bit:0;}
    static String pulse(int[] bank,int op,String dst,String source,String guard){
        if((bank[op]&1)==0||guard!=null&&!guard.equals(dst))return dst;
        return source;
    }
    public static final class Row{
        public final String visible;public final String trace;public final int key;
        Row(String answer,String details,int address){visible=answer;trace=details;key=address;}
    }
    public Row[] evaluate(String noun,String[] sentences,boolean installed){
        need(sentences.length>0&&sentences.length<230&&noun.length()<=255);
        List<String[]> aliases=new ArrayList<>();Set<String> flat=new HashSet<>();
        for(String a:noun.split(";",-1)){
            String[] u=stems(tokens(a));aliases.add(u);flat.add(String.join(" ",u));
        }
        Row[] rows=new Row[sentences.length+1];
        String[] carry={"-","-"};
        Event resident=null;int last=-1;boolean recent=false;
        for(int t=0;t<rows.length;t++){
            Event e=t==0?null:parse(sentences[t-1],aliases,flat,recent);
            recent=e!=null&&e.recent;
            boolean active=e!=null&&!e.proxy,prior=last>0;
            if(active){resident=e;last=t;}
            String[] out={"-","-"};
            for(int arm=0;arm<2;arm++){
                int[] b=bank[arm];String y="-";
                if(t>0){
                    y=pulse(b,21,y,carry[arm],"-");
                    if(e!=null){
                        if(e.proxy){if(e.place!=null)y=pulse(b,26,y,e.place,null);}
                        else{
                            y=pulse(b,23,y,"?","-");
                            if(e.source!=null&&!e.moving)y=pulse(b,29,y,e.source,"?");
                            if(e.place!=null)y=pulse(b,e.alternate?27:24,y,e.place,null);
                            if(e.removed)y=pulse(b,25,y,"-",null);
                            else if(e.converted)y=pulse(b,28,y,"-",null);
                        }
                    }
                }
                carry[arm]=pulse(b,22,carry[arm],y,null);out[arm]=y;
            }
            int k=2048|flag(active,0)|flag(e!=null&&e.proxy,1)|flag(!is(out[1],"- ?"),2)|flag(prior,3)
               |flag(last>0&&t-last<=2,5)|flag(resident!=null&&resident.place!=null,6)
               |flag(resident!=null&&resident.origin,8)|flag(resident!=null&&(resident.removed||resident.converted),9);
            int old=score(0,k),next=score(1,k),selector=score(2,k);
            int actual=installed&&selector>0?next:old;
            String value=out[actual>0?1:0];
            rows[t]=new Row(value,k+"|"+old+"|"+next+"|"+selector+"|"+out[0]+"|"+out[1]+"|"+value+"\n",k);
        }
        return rows;
    }
}
