// Local, intentionally limited, independent reader. No calendar service APIs.
import java.nio.*;
import java.nio.charset.*;
import java.nio.file.*;
import java.time.*;
import java.time.format.*;
import java.util.*;
import java.util.stream.*;

public class calendar_reader {
    static final DateTimeFormatter utc=DateTimeFormatter.ofPattern("uuuuMMdd'T'HHmmss'Z'",Locale.ROOT)
                                      .withResolverStyle(ResolverStyle.STRICT);
    static final DateTimeFormatter wall=DateTimeFormatter.ofPattern("uuuu-MM-dd HH:mm",Locale.ROOT)
                                       .withResolverStyle(ResolverStyle.STRICT);
    static void need(boolean ok){if(!ok)throw new IllegalArgumentException("profile");}
    static String b64(String s){return Base64.getEncoder().encodeToString(s.getBytes(StandardCharsets.UTF_8));}
    static String literal(String raw) {
        StringBuilder b=new StringBuilder();
        for(int i=0;i<raw.length();i++){
            char c=raw.charAt(i);
            if(c=='\\'){
                char x=raw.charAt(++i);
                need(",;\\nN".indexOf(x)>=0);
                b.append(x=='n'||x=='N'?'\n':x);
            }else{
                need(c>=32 && c!=',' && c!=';');
                b.append(c);
            }
        }
        return b.toString();
    }
    static List<String> unfold(byte[] data) throws Exception {
        need(data.length>0 && data.length<=65536);
        ArrayList<String> lines=new ArrayList<>();
        int start=0;
        for(int i=0;i<data.length;i++){
            need(data[i]!=10);
            if(data[i]!=13)continue;
            need(i+1<data.length && data[i+1]==10 && i>start && i-start<=75);
            String s=StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(data,start,i-start)).toString();
            if(s.startsWith(" ")){
                need(!lines.isEmpty() && s.length()>1);
                int j=lines.size()-1;
                lines.set(j,lines.get(j)+s.substring(1));
            }else lines.add(s);
            start=i+2;
            ++i;
        }
        need(start==data.length);
        return lines;
    }
    static Instant instant(String s){return LocalDateTime.parse(s,utc).toInstant(ZoneOffset.UTC);}
    static int endpoint(Map<String,String> m,ZoneId zone,String end,Instant expected) {
        LocalDateTime local=LocalDateTime.parse(m.get("X-LOCAL-"+end),wall);
        int minutes=Integer.parseInt(m.get("X-OFFSET-"+end));
        ZoneOffset offset=ZoneOffset.ofTotalSeconds(Math.multiplyExact(minutes,60));
        need(zone.getRules().getValidOffsets(local).contains(offset));
        need(local.toInstant(offset).equals(expected));
        return minutes;
    }
    static List<String> read(Path p) throws Exception {
        List<String> lines=unfold(Files.readAllBytes(p));
        need(lines.size()>=6 && lines.get(0).equals("BEGIN:VCALENDAR") && lines.get(1).equals("VERSION:2.0")
            && lines.get(2).startsWith("PRODID:-//Hepta Local Lab//") && lines.get(3).equals("CALSCALE:GREGORIAN")
            && lines.get(lines.size()-1).equals("END:VCALENDAR"));
        Set<String> ids=new HashSet<>();
        List<String> records=new ArrayList<>();
        int i=4;
        while(i<lines.size()-1){
            String start=lines.get(i++);
            need(start.equals("BEGIN:VJOURNAL")||start.equals("BEGIN:VEVENT"));
            boolean note=start.equals("BEGIN:VJOURNAL");
            String finish=note?"END:VJOURNAL":"END:VEVENT";
            Map<String,String> m=new TreeMap<>();
            while(!lines.get(i).equals(finish)){
                String s=lines.get(i++);
                int split=s.indexOf(':');
                need(split>0 && split<s.length()-1);
                String name=s.substring(0,split);
                need(name.matches("[A-Z-]+") && m.put(name,s.substring(split+1))==null);
            }
            i++;
            Set<String> expected=new HashSet<>(List.of("UID","DTSTAMP","SEQUENCE","STATUS","SUMMARY"));
            if(note)expected.add("DESCRIPTION");
            else expected.addAll(List.of("TRANSP","LOCATION","DTSTART","DTEND","X-SITE-ID","X-SOURCE-ZONE",
                                         "X-LOCAL-START","X-LOCAL-END","X-OFFSET-START","X-OFFSET-END"));
            need(m.keySet().equals(expected));
            String uid=m.get("UID");
            need(ids.add(uid) && uid.matches("[a-z0-9-]{1,64}"));
            instant(m.get("DTSTAMP"));
            int seq=Integer.parseInt(m.get("SEQUENCE"));
            need(seq>=0);
            String status=m.get("STATUS");
            String summary=literal(m.get("SUMMARY"));
            if(note){
                need(status.equals("DRAFT") && seq==0);
                records.add(String.join("\t","J",uid,b64(summary),b64(literal(m.get("DESCRIPTION")))));
            }else{
                need((status.equals("TENTATIVE") || status.equals("CANCELLED")) &&
                     m.get("TRANSP").equals("TRANSPARENT") && m.get("X-SITE-ID").matches("LAB-[0-9]{3}"));
                Instant begin=instant(m.get("DTSTART")),end=instant(m.get("DTEND"));
                need(begin.isBefore(end));
                ZoneId z=ZoneId.of(m.get("X-SOURCE-ZONE"));
                int first=endpoint(m,z,"START",begin),last=endpoint(m,z,"END",end);
                records.add(String.join("\t","E",uid,Integer.toString(seq),status,m.get("DTSTART"),m.get("DTEND"),
                                  Long.toString(Duration.between(begin,end).toMinutes()),z.getId(),
                                  Integer.toString(first),Integer.toString(last),b64(literal(m.get("LOCATION"))),
                                  m.get("X-SITE-ID"),b64(summary)));
            }
        }
        need(!records.isEmpty() && i==lines.size()-1);
        return records;
    }
    public static void main(String[] args)throws Exception{
        Path root=Path.of("").toAbsolutePath();
        need(root.getFileName().toString().startsWith("calendar_private_"));
        try(var paths=Files.list(root)){
            for(Path p:paths.filter(v->v.getFileName().toString().matches("calendar_[a-z0-9_]+\\.ics"))
                            .sorted().toList()){
                need(Files.isRegularFile(p,LinkOption.NOFOLLOW_LINKS));
                String file=p.getFileName().toString();
                try{
                    for(String result:read(p))System.out.println(file+"\t"+result);
                }catch(Exception bad){System.out.println(file+"\tREJECT");}
            }
        }
        for(String s:Files.readAllLines(root.resolve("calendar_ticks.tsv"))){
            Instant u=Instant.parse(s);
            System.out.println("clock\t"+s+"\t"+ZoneId.of("America/New_York").getRules().getOffset(u).getTotalSeconds());
        }
    }
}
