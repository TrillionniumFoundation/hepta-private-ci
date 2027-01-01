package org.trillionnium.hepta.hcsn.policy;

import java.nio.charset.StandardCharsets;
import java.time.DateTimeException;
import java.time.LocalDate;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Finite, fully anchored owner grammar. This is not a language model. */
public final class HcsnIntent {
    public enum Kind { UNKNOWN, NOTE, FLIGHT, PRODUCT }
    public final Kind kind;
    public final String rawOwnerText, packageName, rejection;
    public final Map<String,String> fields;
    private static final Pattern FLIGHT = Pattern.compile("\\A在携程查询([0-9]{4})年([0-9]{1,2})月([0-9]{1,2})日([^，。\\r\\n]{1,24})到([^，。\\r\\n]{1,24})的单程机票，([1-9])位成人，经济舱，读取真实航班和价格。只查询，不预订、不提交订单、不支付。\\z");
    private static final Pattern PRODUCT = Pattern.compile("\\A在京东搜索“([^“”]{1,160})”，读取前(?:三|3)件商品名称和显示价格。只查询，不购买、不下单、不支付。\\z", Pattern.DOTALL);
    /** Exact subset accepted by the current installation's independent JD parser.
     * A query-only intent never silently acquires a three-price or order goal. */
    private static final Pattern JD_QUERY = Pattern.compile("\\A在京东搜索“([^“”\\r\\n]{1,32})”，只查看(?:搜索)?结果。\\z");
    /** One complete literal joins the existing independently checked Xiaomi
     * search contract. Parsing never substitutes an App or grants an input. */
    private static final Pattern XIAOMI_QUERY = Pattern.compile("\\A在小米商城搜索“([^“”\\r\\n]{1,32})”，列出当前搜索结果中的商品名称和显示价格。只查询，不购买、不提交订单、不支付。\\z");

    private HcsnIntent(Kind kind, String raw, String pkg, String why, Map<String,String> fields) {
        this.kind=kind; this.rawOwnerText=raw; this.packageName=pkg; this.rejection=why;
        this.fields=Collections.unmodifiableMap(new LinkedHashMap<String,String>(fields));
    }
    private static HcsnIntent unknown(String raw, String why) {
        return new HcsnIntent(Kind.UNKNOWN,raw,"",why,Collections.<String,String>emptyMap());
    }
    public static HcsnIntent parse(String raw) {
        if (raw==null || !textValid(raw) || raw.getBytes(StandardCharsets.UTF_8).length>1600)
            return unknown(raw,"invalid_or_oversize_owner_text");
        NotallyOwnerGrammar.Literal note = NotallyOwnerGrammar.parse(raw);
        if (note != null) {
            Map<String,String> f=new LinkedHashMap<String,String>();
            f.put("title",note.title);f.put("body",note.body);
            return new HcsnIntent(Kind.NOTE,raw,NotallyOwnerGrammar.PACKAGE,"",f);
        }
        Matcher m=FLIGHT.matcher(raw);
        if (m.matches()) {
            String origin=m.group(4), dest=m.group(5);
            if (!city(origin) || !city(dest) || origin.equals(dest)) return unknown(raw,"ambiguous_route");
            LocalDate day;
            try { int y=Integer.parseInt(m.group(1)); if(y<1) return unknown(raw,"invalid_year");
                day=LocalDate.of(y,Integer.parseInt(m.group(2)),Integer.parseInt(m.group(3)));
            } catch(DateTimeException e) { return unknown(raw,"invalid_date"); }
            Map<String,String> f=new LinkedHashMap<String,String>();
            f.put("origin",origin);f.put("destination",dest);f.put("date",day.toString());
            f.put("adults",m.group(6));f.put("cabin","经济舱");
            return new HcsnIntent(Kind.FLIGHT,raw,"ctrip.android.view","",f);
        }
        m=JD_QUERY.matcher(raw);
        if (m.matches()) {
            String query=m.group(1);
            if (query.length()>32 || query.indexOf('\t')>=0 || query.trim().isEmpty() || !query.equals(query.trim()))
                return unknown(raw,"invalid_jd_query_literal");
            Map<String,String> f=new LinkedHashMap<String,String>();f.put("query",query);f.put("scope","query_results_only");
            return new HcsnIntent(Kind.PRODUCT,raw,"com.jingdong.app.mall","",f);
        }
        m=XIAOMI_QUERY.matcher(raw);
        if (m.matches()) {
            String query=m.group(1);
            if (query.length()>32 || query.trim().isEmpty() || !query.equals(query.trim()))
                return unknown(raw,"invalid_xiaomi_query_literal");
            for (int i=0;i<query.length();) {
                int cp=query.codePointAt(i);i+=Character.charCount(cp);
                if (Character.isISOControl(cp) || Character.getType(cp)==Character.FORMAT
                        || Character.isWhitespace(cp)&&cp!=' ')
                    return unknown(raw,"invalid_xiaomi_query_literal");
            }
            Map<String,String> f=new LinkedHashMap<String,String>();
            f.put("query",query);f.put("scope","query_displayed_products_only");
            return new HcsnIntent(Kind.PRODUCT,raw,"com.xiaomi.shop","",f);
        }
        m=PRODUCT.matcher(raw);
        if (m.matches()) {
            if (m.group(1).trim().isEmpty()) return unknown(raw,"empty_product");
            Map<String,String> f=new LinkedHashMap<String,String>();f.put("query",m.group(1));f.put("count","3");
            return new HcsnIntent(Kind.PRODUCT,raw,"com.jingdong.app.mall","",f);
        }
        return unknown(raw,"outside_finite_grammar");
    }
    private static boolean city(String s) {
        return !s.trim().isEmpty() && s.equals(s.trim()) &&
            !Pattern.compile("[到至从买付订搜查\\s“”]").matcher(s).find();
    }
    static boolean textValid(String s) {
        for (int i=0;i<s.length();i++) {
            char c=s.charAt(i);
            if ((c<32 && c!='\n' && c!='\t') || c==127) return false;
            if (Character.isHighSurrogate(c)) {
                if(++i>=s.length() || !Character.isLowSurrogate(s.charAt(i))) return false;
            } else if(Character.isLowSurrogate(c)) return false;
        }
        return true;
    }
}
