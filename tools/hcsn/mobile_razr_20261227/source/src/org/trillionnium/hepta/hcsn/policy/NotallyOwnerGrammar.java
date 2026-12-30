package org.trillionnium.hepta.hcsn.policy;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** A completely consumed note creation request with exact immutable-owner spans.
 * This class grants no app, display, input, or other tool authority. */
public final class NotallyOwnerGrammar {
    public static final String PACKAGE = "com.philkes.notallyx";
    private static final String SPACE = "[ \\t]{0,8}";
    private static final String APP = "(?i:Notally[ ]?X|Notally|com\\.philkes\\.notallyx)";
    private static final String HEAD = "\\A" + SPACE
            + "(?:(?:请帮我|帮我|请)" + SPACE + ")?在" + SPACE + APP + SPACE
            + "(?:里|中)?" + SPACE
            + "(?:新建并保存|新建|创建|写)(?:一条|一个|一则)?(?:笔记|备忘录)[，,]" + SPACE;
    private static final String LABEL = "(?:(?:为|是)[：:]?|[：:])?" + SPACE;
    private static final String REOPEN = "(?:保存后重新打开(?:[，,]" + SPACE + "|并)?核对标题和正文"
            + "|保存后重开核对"
            + "|保存后从列表重新打开[，,]" + SPACE + "核对标题和正文"
            + "|保存后离开编辑页[，,]" + SPACE + "再从笔记列表重新打开[，,]" + SPACE + "逐字核对标题和正文"
            + "|完成后从列表重开确认)";
    private static final String TAIL = SPACE + "[。.!！，,]?" + SPACE
            + REOPEN + SPACE + "[。.!！]?" + SPACE + "\\z";
    private static final Pattern[] PATTERNS = patterns();

    private NotallyOwnerGrammar() { }

    public static final class Literal {
        public final String owner, title, body;
        public final int titleStartUtf16, titleEndUtf16, bodyStartUtf16, bodyEndUtf16;
        private Literal(String raw, Matcher m) {
            owner = raw;
            titleStartUtf16 = m.start(1); titleEndUtf16 = m.end(1);
            bodyStartUtf16 = m.start(2); bodyEndUtf16 = m.end(2);
            title = raw.substring(titleStartUtf16, titleEndUtf16);
            body = raw.substring(bodyStartUtf16, bodyEndUtf16);
        }
    }

    /** Null means this complete grammar did not authorize a note interpretation. */
    public static Literal parse(String raw) {
        if (raw == null || raw.getBytes(StandardCharsets.UTF_8).length > 1600
                || !validText(raw)) return null;
        for (Pattern pattern : PATTERNS) {
            Matcher m = pattern.matcher(raw);
            if (!m.matches()) continue;
            Literal value = new Literal(raw, m);
            // Retain the production native list/readback bound, in UTF-16 units.
            if (value.title.length() > 94 || value.body.length() > 94
                    || blank(value.title) || blank(value.body)) return null;
            return value;
        }
        return null;
    }

    private static Pattern[] patterns() {
        char[][] quotes = {{'“', '”'}, {'"', '"'}};
        List<Pattern> out = new ArrayList<Pattern>();
        for (char[] title : quotes) for (char[] body : quotes) {
            String titleSpan = span(title, false), bodySpan = span(body, true);
            out.add(Pattern.compile(HEAD + "标题" + LABEL + titleSpan
                    + "[，,]" + SPACE + "正文" + LABEL + bodySpan + TAIL));
            // Preserve the previous HCSN names-and-verbatim-body wording.
            out.add(Pattern.compile(HEAD + "名称用" + SPACE + titleSpan
                    + "[，,]" + SPACE + "正文逐字填写" + SPACE + bodySpan + TAIL));
        }
        return out.toArray(new Pattern[out.size()]);
    }

    private static String span(char[] quote, boolean body) {
        return Pattern.quote(String.valueOf(quote[0])) + "([^" + quote[0] + quote[1]
                + (body ? "\\r" : "\\r\\n") + "]{1,94})"
                + Pattern.quote(String.valueOf(quote[1]));
    }

    private static boolean validText(String raw) {
        if (raw.contains("<|") || raw.contains("<__image__>")) return false;
        for (int i = 0; i < raw.length(); i++) {
            char c = raw.charAt(i);
            if (Character.isHighSurrogate(c)) {
                if (++i >= raw.length() || !Character.isLowSurrogate(raw.charAt(i))) return false;
            } else if (Character.isLowSurrogate(c)
                    || Character.isISOControl(c) && c != '\n' && c != '\t'
                    || c == 0x2028 || c == 0x2029) return false;
        }
        return true;
    }

    private static boolean blank(String value) {
        for (int i = 0; i < value.length();) {
            int cp = value.codePointAt(i);
            if (!Character.isWhitespace(cp) && !Character.isSpaceChar(cp)) return false;
            i += Character.charCount(cp);
        }
        return true;
    }
}
