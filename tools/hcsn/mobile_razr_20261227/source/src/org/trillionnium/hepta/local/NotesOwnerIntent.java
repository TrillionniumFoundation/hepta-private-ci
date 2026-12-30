package org.trillionnium.hepta.local;

import java.nio.charset.StandardCharsets;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.trillionnium.hepta.background.FixedIntentTools;
import org.trillionnium.hepta.hcsn.policy.NotallyOwnerGrammar;

/** A small, completely consumed natural note request, not a semantic planner.
 *
 * The body is one exact UTF-16 span of immutable OWNER. This class neither
 * dispatches nor grants tools. A standard supported note request asks for
 * persistence; save/list/reopen is the verification policy, not an invented
 * reminder or a claim that the user literally said "reopen".
 *
 * The older explicit save/list/reopen contract remains owned by its existing
 * parser. Unknown or ambiguous forms must keep their original authorization
 * text, rather than having a model-proposed payload masked out of it.
 */
public final class NotesOwnerIntent {
    public static final String SCHEMA = "hepta.notes-owner-intent.v1";
    /** The current complete list evidence requires body.length() < 95. */
    public static final int MAX_BODY_UTF16 = 94;
    /** A title must also fit the complete bounded native text evidence. */
    public static final int MAX_TITLE_UTF16 = 94;
    private static final String SPACE = "[ \\t]*";
    private static final String POLITE = "(?:(?:请帮我|帮我|请)" + SPACE + ")?";
    private static final String END = SPACE + "[。.!！]?" + SPACE;
    private static final String PREFIX = "(?:记一下|记录一下|记个笔记|记一条笔记|新建(?:一条|一个)?(?:笔记|备忘录))[：:]";
    // One explicit Notes app qualifier. It is matched in immutable OWNER;
    // it is never stripped and then reparsed with shifted source offsets.
    private static final String APP_QUALIFIER = "在" + SPACE
            + "(?:备忘录|笔记|(?i:Moto)" + SPACE + "笔记)(?:里|中)" + SPACE;
    private static final String QUOTED_NEW = "(?:新建|创建|写)(?:一条|一个|一则)?(?:笔记|备忘录)"
            + "[，,]?" + SPACE + "(?:正文|内容)(?:为|是)[：:]?" + SPACE;
    private static final String APP_SAVE_PREFIX = SPACE + POLITE
            + "(?:在" + SPACE + "(?i:Moto)" + SPACE + "笔记(?:里|中)" + SPACE + ")?"
            + "(?:新建|创建)并保存(?:一条|一个|一则)?(?:笔记|备忘录)[，,]" + SPACE
            + "(?:正文|内容)(?:为|是)[：:]?" + SPACE;
    private static final String REOPEN_FROM_LIST = SPACE + "[，,]" + SPACE
            + "(?:然后|随后)?从(?:笔记)?列表(?:中)?重新打开(?:并)?核对正文" + END;
    // A complete request may select the visibly saved work-profile copy.
    // The qualifier is part of immutable OWNER and supplies no tool authority.
    private static final String MANAGED_APP_QUALIFIER = "在" + SPACE + "工作资料" + SPACE
            + "(?:10" + SPACE + "的|里的|中的)" + SPACE + "(?i:Moto)" + SPACE + "笔记(?:里|中)?" + SPACE;
    // Broader classification only: an unsupported work profile must not fall
    // through to a generic editor request in the personal copy.
    private static final String MANAGED_CREATE_QUALIFIER = "在" + SPACE + "工作资料" + SPACE
            + "(?:[0-9]{1,6}" + SPACE + "的|里的|中的)" + SPACE + "(?i:Moto)" + SPACE + "笔记(?:里|中)?" + SPACE;
    private static final Pattern MANAGED_SAVE_REOPEN = full(SPACE + POLITE + MANAGED_APP_QUALIFIER
            + "(?:新建|创建)并保存(?:一条|一个|一则)?(?:笔记|备忘录)[，,]" + SPACE
            + "(?:正文|内容)(?:为|是)[：:]?" + SPACE + "“([^“”\\r\\n]+)”" + REOPEN_FROM_LIST);
    private static final String DESTINATION = "(?:记到|记在|写入|保存到)(?:备忘录|笔记)(?:里|中)?";
    // A colon is required here so the entire remaining source span is one body.
    private static final Pattern UNQUOTED_NEW_BODY = full(SPACE + POLITE
            + "(?:新建|创建|写)(?:一条|一个|一则)?(?:笔记|备忘录)[，,]?" + SPACE
            + "(?:正文|内容)(?:为|是)[：:]" + "(.+)");
    private static final Pattern UNQUOTED_PREFIX = full(SPACE + POLITE + PREFIX + "(.+)");
    private static final Pattern UNQUOTED_APP_PREFIX =
            full(SPACE + POLITE + APP_QUALIFIER + PREFIX + "(.+)");
    // Do not consume an apparent polite word from the body: 请假申请记一下
    // must retain 请假申请, rather than silently changing it to 假申请.
    private static final Pattern UNQUOTED_SUFFIX = full(SPACE + "(.+?)[，,]?记一下" + END);
    // Natural direct forms own one complete, nonempty body span. A leading
    // separator belongs to the older explicit forms, never to this fallback.
    private static final String DIRECT_BODY = "([^ \\t：:，,；;。.!！?？“”‘’\"'\\r\\n].*)";
    private static final Pattern UNQUOTED_DIRECT_PREFIX = full(SPACE + POLITE
            + "(?:记一下|记录一下)" + SPACE + DIRECT_BODY);
    private static final Pattern UNQUOTED_DIRECT_NEW = full(SPACE + POLITE
            + "(?:写|新建|创建)(?:一条|一个|一则)?(?:笔记|备忘录)" + SPACE
            + "(?!(?:正文|内容)(?:为|是|[：:]))" + DIRECT_BODY);
    private static final Pattern UNQUOTED_DESTINATION = full(SPACE + POLITE + "把(.+?)" + DESTINATION + END);
    private static final Pattern AMBIGUOUS_UNQUOTED = Pattern.compile(
            "[，,；;！!？?]|然后|随后|并且|同时|顺便|另外|接着|还要|再帮我|并帮我"
            + "|提醒|闹钟|报警|定时|日历"
            + "|记一下|记录一下|记到(?:备忘录|笔记)|记在(?:备忘录|笔记)"
            + "|(?:^|。)(?:只允许|仅允许|禁止|不得|不允许)");
    // A complete comma-led note request owns the exact remainder as one body.
    // Commas inside that body are data; additional actions or authority clauses
    // still require explicit quotation instead of being silently masked.
    private static final Pattern UNQUOTED_COMMA_PREFIX =
            full(SPACE + POLITE + "(?:记一下|记录一下)[，,](.+)");
    private static final Pattern AMBIGUOUS_COMMA_BODY = Pattern.compile(
            "[；;！!？?]|然后|随后|并且|同时|顺便|另外|接着|还要|再帮我|并帮我"
            + "|提醒|闹钟|报警|定时|日历"
            + "|记一下|记录一下|记到(?:备忘录|笔记)|记在(?:备忘录|笔记)"
            + "|只允许|仅允许|禁止|不得|不允许"
            + "|删除|清空|擦除|下单|付款|支付|转账|发送|发微信|发邮件|拨打|打电话"
            + "|打开|启动|关闭|退出|点击|返回|回到|滑动|滚动|输入|搜索|查询|查机票"
            + "|创建|新建|添加|截图|截屏"
            + "|\\b(?:then|also|remind|alarm|delete|erase|remove|open|launch|close|click|tap|scroll|swipe|send|call|pay|purchase|order|transfer|checkout)\\b"
            + "|\\bonly[ \\t]+allow\\b|\\bdo[ \\t]+not[ \\t]+save\\b",
            Pattern.CASE_INSENSITIVE);
    private static final Pattern DRAFT_ONLY = Pattern.compile(
            "(?:只|仅|先)(?:新建|打开|写|留|保留)?(?:一个|一条)?(?:笔记)?草稿"
            + "|(?:新建|打开|写)(?:一个|一条)?(?:笔记)?草稿"
            + "|不要保存|不保存|不必保存|无需保存|只打开(?:笔记)?编辑器");
    // This prefix only classifies an explicit new-note request for fail-closed
    // admission. It is not a body recognizer, a tool grant or a completion rule.
    private static final Pattern EXPLICIT_CREATE = Pattern.compile("\\A" + SPACE + POLITE
            + "(?:" + APP_QUALIFIER + "|" + MANAGED_CREATE_QUALIFIER + ")?(?:(?:新建|创建)(?:并保存)?|写)(?:一条|一个|一则)?(?:笔记|备忘录)"
            + "(?=[ \\t，,：:。.!！]|正文|内容|然后|随后|接着|再|并|$)");
    // Recognize an explicit named creation even when its unsupported title
    // occurs before the noun. This only closes admission; it grants no action.
    private static final Pattern EXPLICIT_NAMED_CREATE = Pattern.compile("\\A" + SPACE + POLITE
            + "(?:" + APP_QUALIFIER + "|" + MANAGED_CREATE_QUALIFIER + ")?(?:新建|创建)(?:并保存)?(?:一条|一个|一则)?"
            + "(?:标题(?:为|是|[：:])|名为|题为|叫(?:作|做))");
    private static final String NAMED_HEAD = SPACE + POLITE + "(?:" + APP_QUALIFIER + ")?"
            + "(?:新建|创建)(?:并保存)?(?:一条|一个|一则)?";
    // The equivalent leave-editor/list/reopen workflow is already supported
    // by the named General Notes grammar. It grants no target or tool authority.
    private static final String NAMED_REOPEN = "(?:(?:保存后|保存[，,]" + SPACE + "(?:然后|随后)?)"
            + "(?:返回|回到)(?:笔记|备忘录)?列表[，,]" + SPACE
            + "(?:再|然后|随后)(?:重新)?打开(?:这条(?:笔记|备忘录)|它)"
            + "(?:并)?(?:核对|检查)标题(?:和|与)(?:正文|内容)"
            + "|保存后离开编辑页[，,]" + SPACE + "再从笔记列表重新打开[，,]" + SPACE
            + "逐字核对标题和正文)";
    private static final String OTHER_NOTES_LIMIT = "(?:不要|不)(?:修改|更改)或删除(?:其他|其它|已有)(?:备忘录|笔记)";
    private static final String NAMED_TAIL = SPACE + "(?:[。.!！，,]" + SPACE + ")?"
            + "(?:" + NAMED_REOPEN + SPACE + "[。.!！]?" + SPACE + ")?"
            + "(?:" + OTHER_NOTES_LIMIT + END + ")?";
    private static final String EMPTY_DRAFT = "(?:一条|一个)?(?:空白|空)?(?:笔记|备忘录)?草稿";
    private static final String NO_SAVE_TAIL = "(?:[，,]" + SPACE + "(?:不要|不)保存)?";
    // Only a completely consumed, explicitly draft-only request is exempt.
    // A draft phrase in a body or before a second action is not such a request.
    private static final Pattern EXPLICIT_EMPTY_DRAFT = full(SPACE + POLITE
            + "(?:" + APP_QUALIFIER + ")?(?:(?:只|仅)(?:打开|新建|创建)" + EMPTY_DRAFT + NO_SAVE_TAIL
            + "|(?:新建|创建)(?:一条|一个)?(?:笔记|备忘录)[，,]" + SPACE
            + "(?:但)?(?:只|仅)打开" + EMPTY_DRAFT + NO_SAVE_TAIL + ")" + END);
    private static final char[][] QUOTES = {{'“','”'}, {'‘','’'}, {'"','"'}, {'\'','\''}, {'「','」'}, {'『','』'}};
    // Four explicit lines own two literal fields. Line delimiters and the complete
    // save/list/reopen/verify suffix are syntax; field values are never trimmed.
    private static final String LINE_BREAK = "\\r?\\n";
    private static final Pattern LABELLED_TITLE_BODY = full(SPACE + POLITE
            + "(?:" + APP_QUALIFIER + ")?(?:新建|创建)(?:一条|一个|一则)?(?:笔记|备忘录)"
            + SPACE + "[。.!！]?" + SPACE + LINE_BREAK
            + SPACE + "标题[：:]([^\\r\\n]+)" + LINE_BREAK
            + SPACE + "(?:正文|内容)[：:]([^\\r\\n]+)" + LINE_BREAK
            + SPACE + POLITE + "保存[，,]" + SPACE
            + "(?:返回|回到)(?:笔记|备忘录)?列表[，,]" + SPACE
            + "(?:再|然后|随后)(?:重新)?打开(?:这条(?:笔记|备忘录)|它)[，,]?" + SPACE
            + "(?:并)?(?:核对|检查)标题(?:和|与)(?:正文|内容)" + SPACE + "[。.!！]" + SPACE
            + "(?:(?:保留(?:其他|其它|已有)(?:笔记|备忘录)|" + OTHER_NOTES_LIMIT + ")"
            + "[，,]" + SPACE + "不发送[，,]" + SPACE + "不分享" + END + ")?"
            + "(?:" + LINE_BREAK + ")?");
    // One bounded literal body followed by the complete requested workflow and
    // limits. The body is not a fixed test message, and no later clause is cut
    // off or treated as an authorized second task.
    private static final Pattern SAVE_REOPEN = full(POLITE
            + "(?:新建|创建)(?:一条|一个)?(?:笔记|备忘录)[，,]正文为(.+?)"
            + " 保存后回到(?:笔记)?列表[，,]再重新打开核对正文[。.]"
            + "只创建本次这条记录[，,]不修改或删除已有记录[，,]不分享[。.]?");


    static final String GENERAL_NOTALLY_FORM = "general_named_notally_title_body.v1";
    private static final String GENERAL_NOTALLY_NAME = "(?i:Notally[ ]?X|Notally|com\\.philkes\\.notallyx)";
    private static final Pattern GENERAL_NOTALLY_PREFIX = Pattern.compile("\\A" + SPACE + POLITE
            + "在" + SPACE + GENERAL_NOTALLY_NAME
            + "(?=$|[ \\t，,。:：、/&+|]|里|中|新建|创建|写|和|与|及|以及|或)");
    private static final String GENERAL_NOTALLY_HEAD = SPACE + POLITE + "在" + SPACE
            + GENERAL_NOTALLY_NAME + SPACE + "(?:里|中)?" + SPACE
            + "(?:新建并保存|新建|创建|写)(?:一条|一个|一则)?(?:测试)?(?:笔记|备忘录)[，,]" + SPACE
            + "标题(?:(?:为|是)[：:]?|[：:])" + SPACE;
    private static final String GENERAL_NOTALLY_BODY = "[，,]" + SPACE
            + "(?:正文|内容)(?:(?:为|是)[：:]?|[：:])" + SPACE;
    private static final String GENERAL_NOTALLY_REOPEN =
            "(?:(?:保存后|保存[，,]" + SPACE + "(?:然后|随后)?)(?:返回|回到)(?:笔记|备忘录)?列表[，,]"
            + SPACE + "(?:再|然后|随后)?(?:重新)?打开(?:这条(?:笔记|备忘录)|该备忘录|它)?"
            + "(?:并)?(?:核对|检查|确认)标题(?:和|与)(?:正文|内容)"
            + "|保存后重新打开[，,]" + SPACE + "(?:核对|检查|确认)标题(?:和|与)(?:正文|内容)"
            + "|保存后重新打开并核对标题和正文"
            // Complete save/list/reopen/readback only; no suffix stripping or added action.
            + "|保存后从列表重新打开[，,]" + SPACE + "核对标题和正文"
            + "|保存后离开编辑页，[ \\t]*再从笔记列表重新打开，[ \\t]*逐字核对标题和正文)";
    // A final, fully consumed restriction on existing records does not forbid
    // this explicit new-note task. It stays in immutable OWNER and its source
    // spans; it is never generalized to mixed, conditional or later effects.
    private static final String GENERAL_NOTALLY_EXISTING_ONLY =
            "(?:[。.!！]" + SPACE
            + "(?:只创建(?:本次)?这条(?:测试)?(?:笔记|备忘录)[，,]" + SPACE + ")?"
            + "不修改已有(?:笔记|备忘录))?";
    private static final String GENERAL_PLAIN_TITLE = "([^\\r\\n，,；;“”‘’\\\"'「」『』]{1,94})";
    private static final String GENERAL_PLAIN_BODY = "([^\\r\\n“”‘’\\\"'「」『』]{1,94})";
    private static final String GENERAL_PLAIN_BODY_BEFORE_REOPEN = "([^\\r\\n“”‘’\\\"'「」『』]{1,93}?[。.!！])";
    private static final Pattern GENERAL_DUPLICATE_FIELD = Pattern.compile("(?:标题|正文|内容)(?:为|是|[：:])");

    /** Explicit immutable owner data only. This does not select or authorize an app.
     * GeneralAppSession must check the actual manual or freshly resolved target
     * with the existing pinned Notally installation contract before its resource starts.
     * The global Moto/Notes parser below deliberately remains unchanged. */
    static boolean requiresGeneralNotallyTarget(String owner) {
        if (NotallyOwnerGrammar.parse(owner) != null) return true;
        return owner != null && GENERAL_NOTALLY_PREFIX.matcher(owner).find()
                && Pattern.compile("(?:(?:新建|创建)(?:并保存)?|写)(?:一条|一个|一则)?(?:测试)?(?:笔记|备忘录)").matcher(owner).find()
                && Pattern.compile("标题(?:(?:为|是)[：:]?|[：:])").matcher(owner).find()
                && Pattern.compile("(?:正文|内容)(?:(?:为|是)[：:]?|[：:])").matcher(owner).find();
    }

    static Result parseForGeneralApp(String owner) {
        NotallyOwnerGrammar.Literal literal = NotallyOwnerGrammar.parse(owner);
        if (literal != null) {
            try {
                FixedIntentTools.forAction("notes.create").validatePayload(literal.title);
                FixedIntentTools.forAction("notes.create").validatePayload(literal.body);
            } catch (IllegalArgumentException invalid) {
                return refused(owner, false, "unsupported_named_notally_literal_fields");
            }
            return new Result(owner, true, literal.body, literal.bodyStartUtf16, literal.bodyEndUtf16,
                    GENERAL_NOTALLY_FORM, false, true,
                    "exact_named_app_title_body_pending_actual_selected_target_validation",
                    literal.title, literal.titleStartUtf16, literal.titleEndUtf16);
        }
        Result completeSave = parseGeneralSaveTitleBody(owner);
        // Keep the complete save/reopen form first. Only its exact no-match result
        // for an explicit named target may reach the existing named full-match grammar.
        if (completeSave != null && (completeSave.supported
                || !requiresGeneralNotallyTarget(owner)
                || !"no_complete_explicit_save_title_body_reopen_request".equals(completeSave.reason)))
            return completeSave;
        if (!requiresGeneralNotallyTarget(owner)) return parse(owner);
        if (!validGeneralOwner(owner)) return refused(owner, false, "unsupported_named_notally_owner");
        // Try the complete verification suffix before a terminal unquoted body;
        // never consume that suffix as note data or truncate an extra action.
        for (boolean workflow : new boolean[]{true, false}) {
            for (int ti = -1; ti < QUOTES.length; ti++) {
                for (int bi = -1; bi < QUOTES.length; bi++) {
                    String title = ti < 0 ? GENERAL_PLAIN_TITLE : quotedSpan(QUOTES[ti]);
                    String body = bi < 0 ? (workflow ? GENERAL_PLAIN_BODY_BEFORE_REOPEN : GENERAL_PLAIN_BODY)
                            : quotedGeneralBodySpan(QUOTES[bi]);
                    String suffix = workflow ? (bi < 0 ? SPACE : SPACE + "[。.!！，,]?" + SPACE)
                            + GENERAL_NOTALLY_REOPEN + GENERAL_NOTALLY_EXISTING_ONLY + END : (bi < 0 ? SPACE : END);
                    Matcher match = full(GENERAL_NOTALLY_HEAD + title + GENERAL_NOTALLY_BODY + body + suffix).matcher(owner);
                    if (!match.matches()) continue;
                    String exactTitle = owner.substring(match.start(1), match.end(1));
                    String exactBody = owner.substring(match.start(2), match.end(2));
                    if (exactTitle.length() > MAX_TITLE_UTF16 || exactBody.length() > MAX_BODY_UTF16)
                        return refused(owner, false, "named_notally_native_text_bound");
                    if (ti < 0 && (GENERAL_DUPLICATE_FIELD.matcher(exactTitle).find() || hasQuote(exactTitle)))
                        return refused(owner, false, "ambiguous_unquoted_notally_title");
                    if (bi < 0 && (AMBIGUOUS_COMMA_BODY.matcher(exactBody).find()
                            || GENERAL_DUPLICATE_FIELD.matcher(exactBody).find() || hasQuote(exactBody)
                            || exactBody.indexOf('。') >= 0 && exactBody.indexOf('。') != exactBody.length() - 1))
                        return refused(owner, false, "ambiguous_unquoted_notally_body_or_extra_goal");
                    try {
                        FixedIntentTools.forAction("notes.create").validatePayload(exactTitle);
                        FixedIntentTools.forAction("notes.create").validatePayload(exactBody);
                    } catch (IllegalArgumentException invalid) {
                        return refused(owner, false, "unsupported_named_notally_literal_fields");
                    }
                    return new Result(owner, true, exactBody, match.start(2), match.end(2),
                            GENERAL_NOTALLY_FORM, false, bi >= 0,
                            "exact_named_app_title_body_pending_actual_selected_target_validation",
                            exactTitle, match.start(1), match.end(1));
                }
            }
        }
        return refused(owner, false, "no_complete_named_notally_title_body_request");
    }

    static final String GENERAL_SAVE_TITLE_BODY_FORM = "general_new_title_body_save_reopen.v1";
    private static final String GENERAL_SAVE_CREATE =
            "(?:新建|创建)并保存(?:一条|一个|一则)?(?:测试)?(?:笔记|备忘录)" + SPACE + "[，,]" + SPACE
            + "标题(?:(?:为|是)[：:]?|[：:])" + SPACE;
    private static final String GENERAL_SAVE_REOPEN =
            "(?:保存后|保存[，,]" + SPACE + "(?:然后|随后)?)"
            + "(?:返回|回到)(?:笔记|备忘录)?列表[，,]" + SPACE
            + "(?:再|然后|随后)(?:重新)?打开(?:这条(?:笔记|备忘录)|该(?:条)?(?:笔记|备忘录)|它)?"
            + "[，,]?" + SPACE + "(?:并)?(?:核对|检查|确认)标题(?:和|与)(?:正文|内容)";
    private static final Pattern GENERAL_SAVE_CLASSIFIER = Pattern.compile(
            "(?:新建|创建)并保存(?:一条|一个|一则)?(?:测试)?(?:笔记|备忘录)");

    /** One completely consumed original-user creation, two explicit literal
     * fields and the requested save/list/reopen verification. Classification
     * only prevents malformed/conditional forms falling back to looser fields.
     * It neither selects an App nor grants any tool or live resource. */
    static Result parseGeneralSaveTitleBody(String owner) {
        if (owner == null) return null;
        String outside = outsideQuotedText(owner);
        if (!GENERAL_SAVE_CLASSIFIER.matcher(outside).find()
                || !Pattern.compile("标题(?:(?:为|是)[：:]?|[：:])").matcher(outside).find()
                || !Pattern.compile("(?:正文|内容)(?:(?:为|是)[：:]?|[：:])").matcher(outside).find())
            return null;
        if (!validGeneralOwner(owner)) return refused(owner, false, "unsupported_explicit_save_title_body_owner");
        boolean named = GENERAL_NOTALLY_PREFIX.matcher(owner).find();
        String head = SPACE + POLITE + (named ? "在" + SPACE + GENERAL_NOTALLY_NAME
                + SPACE + "(?:里|中)?" + SPACE : "") + GENERAL_SAVE_CREATE;
        for (int ti = -1; ti < QUOTES.length; ti++) {
            for (int bi = -1; bi < QUOTES.length; bi++) {
                String title = ti < 0 ? GENERAL_PLAIN_TITLE : quotedSpan(QUOTES[ti]);
                String body = bi < 0 ? GENERAL_PLAIN_BODY_BEFORE_REOPEN
                        : quotedGeneralBodySpan(QUOTES[bi]);
                String suffix = (bi < 0 ? SPACE : SPACE + "[。.!！，,]?" + SPACE)
                        + GENERAL_SAVE_REOPEN + GENERAL_NOTALLY_EXISTING_ONLY + END;
                Matcher match = full(head + title + GENERAL_NOTALLY_BODY + body + suffix).matcher(owner);
                if (!match.matches()) continue;
                String exactTitle = owner.substring(match.start(1), match.end(1));
                String exactBody = owner.substring(match.start(2), match.end(2));
                if (exactTitle.length() > MAX_TITLE_UTF16 || exactBody.length() > MAX_BODY_UTF16)
                    return refused(owner, false, "explicit_save_title_body_native_text_bound");
                if (ti < 0 && (GENERAL_DUPLICATE_FIELD.matcher(exactTitle).find()
                        || AMBIGUOUS_COMMA_BODY.matcher(exactTitle).find() || hasQuote(exactTitle)))
                    return refused(owner, false, "ambiguous_unquoted_explicit_title");
                if (bi < 0 && (AMBIGUOUS_COMMA_BODY.matcher(exactBody).find()
                        || DRAFT_ONLY.matcher(exactBody).find() || GENERAL_DUPLICATE_FIELD.matcher(exactBody).find()
                        || hasQuote(exactBody) || exactBody.indexOf('。') >= 0
                        && exactBody.indexOf('。') != exactBody.length() - 1))
                    return refused(owner, false, "ambiguous_unquoted_explicit_body_or_extra_goal");
                try {
                    FixedIntentTools.forAction("notes.create").validatePayload(exactTitle);
                    FixedIntentTools.forAction("notes.create").validatePayload(exactBody);
                } catch (IllegalArgumentException invalid) {
                    return refused(owner, false, "unsupported_explicit_save_literal_fields");
                }
                return new Result(owner, true, exactBody, match.start(2), match.end(2),
                        named ? GENERAL_NOTALLY_FORM : GENERAL_SAVE_TITLE_BODY_FORM, false, bi >= 0,
                        "exact_original_title_body_spans_pending_actual_selected_target_validation",
                        exactTitle, match.start(1), match.end(1));
            }
        }
        return refused(owner, false, "no_complete_explicit_save_title_body_reopen_request");
    }

    private NotesOwnerIntent() { }

    public static final class Result {
        public final boolean supported;
        public final String body;
        /** Null for the unchanged body-only forms; never prepended to the body. */
        public final String title;
        public final int titleStartUtf16, titleEndUtf16;
        public final int bodyStartUtf16;
        public final int bodyEndUtf16;
        public final String recognition;
        public final boolean saveAndReopenRequested;
        public final boolean draftOnly;
        public final boolean quotedBody;
        public final boolean requiredManagedProfile10;
        public final String reason;
        public final boolean grantsToolAuthority = false;
        private final String immutableOwner;

        private Result(String owner, boolean ok, String text, int start, int end,
                       String form, boolean draft, boolean quoted, String why) {
            this(owner, ok, text, start, end, form, draft, quoted, why, null, -1, -1);
        }

        private Result(String owner, boolean ok, String text, int start, int end,
                       String form, boolean draft, boolean quoted, String why,
                       String exactTitle, int titleStart, int titleEnd) {
            immutableOwner = owner;
            title = exactTitle;
            titleStartUtf16 = titleStart;
            titleEndUtf16 = titleEnd;
            supported = ok;
            body = text;
            bodyStartUtf16 = start;
            bodyEndUtf16 = end;
            recognition = form;
            saveAndReopenRequested = ok;
            draftOnly = draft;
            quotedBody = quoted;
            requiredManagedProfile10 = ok && "quoted_managed_profile10_save_reopen_note.v1".equals(form);
            reason = why;
        }

        /** Older literal forms mask only their exact body span. The new unquoted
         * comma form must preserve the entire OWNER for every authority rule.
         * This choice is data flow, not a second copy of the authority grammar.
         */
        public boolean masksOwnerBodyForAuthority() {
            return supported && !"natural_new_note_body.v1".equals(recognition)
                    && !"natural_note_comma_prefix.v1".equals(recognition)
                    && !"natural_note_direct_prefix.v1".equals(recognition)
                    && !"natural_new_note_direct_body.v1".equals(recognition)
                    && !"natural_note_save_list_reopen.v2".equals(recognition)
                    && !"natural_app_note_prefix.v1".equals(recognition)
                    && !"quoted_app_note_prefix.v1".equals(recognition)
                    && !"quoted_managed_profile10_save_reopen_note.v1".equals(recognition)
                    && !"quoted_title_body_note.v1".equals(recognition)
                    && !"labelled_title_body_note.v1".equals(recognition);
        }

        /** Return authority text only for this parser's exact immutable OWNER.
         * A comma-form body remains fully visible to the original compiler.
         */
        public String maskedOwnerForAuthority(String owner) {
            if (!supported || immutableOwner == null || !immutableOwner.equals(owner)
                    || !body.equals(owner.substring(bodyStartUtf16, bodyEndUtf16))
                    || title != null && !title.equals(owner.substring(titleStartUtf16, titleEndUtf16))) {
                throw new IllegalArgumentException("EXACT_SUPPORTED_NOTES_OWNER_REQUIRED");
            }
            if (!masksOwnerBodyForAuthority()) return owner;
            char[] chars = owner.toCharArray();
            if (GENERAL_NOTALLY_FORM.equals(recognition) || GENERAL_SAVE_TITLE_BODY_FORM.equals(recognition))
                for (int i = titleStartUtf16; i < titleEndUtf16; i++) chars[i] = ' ';
            for (int i = bodyStartUtf16; i < bodyEndUtf16; i++) chars[i] = ' ';
            return new String(chars);
        }
    }

    public static Result parse(String immutableOwner) {
        boolean multiline = immutableOwner != null
                && (immutableOwner.indexOf('\r') >= 0 || immutableOwner.indexOf('\n') >= 0);
        if (!validOwner(immutableOwner, multiline)) return refused(immutableOwner, false, "unsupported_owner_text");
        String owner = immutableOwner;
        if (multiline) {
            Result labelled = labelledCandidate(owner);
            return labelled != null ? labelled : refused(owner, false, "unsupported_owner_text");
        }
        Result named = namedCandidate(owner);
        if (named != null) return named;
        Matcher managed = MANAGED_SAVE_REOPEN.matcher(owner);
        if (managed.matches()) return candidate(owner, managed, "quoted_managed_profile10_save_reopen_note.v1", true);
        for (char[] quote : QUOTES) {
            String body = Pattern.quote(String.valueOf(quote[0])) + "([^"
                    + classEscape(quote[0]) + classEscape(quote[1]) + "\\r\\n]+)"
                    + Pattern.quote(String.valueOf(quote[1]));
            String[] expressions = {
                SPACE + POLITE + PREFIX + SPACE + body + END,
                SPACE + POLITE + QUOTED_NEW + body + END,
                SPACE + POLITE + "把" + body + DESTINATION + END,
                SPACE + body + "[，,]?记一下" + END,
                APP_SAVE_PREFIX + body + REOPEN_FROM_LIST,
                SPACE + POLITE + APP_QUALIFIER + PREFIX + SPACE + body + END
            };
            String[] forms = {"quoted_note_prefix.v1", "quoted_new_note.v1",
                    "quoted_note_destination.v1", "quoted_note_suffix.v1", "quoted_save_reopen_note.v1",
                    "quoted_app_note_prefix.v1"};
            for (int i = 0; i < expressions.length; i++) {
                Matcher match = full(expressions[i]).matcher(owner);
                if (match.matches()) return candidate(owner, match, forms[i], true);
            }
        }
        Matcher appPrefix = UNQUOTED_APP_PREFIX.matcher(owner);
        if (appPrefix.matches()) {
            Result result = candidate(owner, appPrefix, "natural_app_note_prefix.v1", false);
            // Keep all old unquoted-prefix limits. Additional action/authority
            // language is also refused; the entire OWNER remains unmasked.
            if (result.supported && AMBIGUOUS_COMMA_BODY.matcher(result.body).find())
                return refused(owner, false, "ambiguous_unquoted_body_or_additional_goal");
            return result;
        }
        Matcher commaPrefix = UNQUOTED_COMMA_PREFIX.matcher(owner);
        if (commaPrefix.matches()) {
            return candidate(owner, commaPrefix, "natural_note_comma_prefix.v1", false, true);
        }
        Pattern[] patterns = {UNQUOTED_PREFIX, UNQUOTED_DESTINATION, UNQUOTED_SUFFIX};
        String[] forms = {"natural_note_prefix.v1", "natural_note_destination.v1", "natural_note_suffix.v1"};
        for (int i = 0; i < patterns.length; i++) {
            Matcher match = patterns[i].matcher(owner);
            if (match.matches()) return candidate(owner, match, forms[i], false);
        }
        Matcher workflow = SAVE_REOPEN.matcher(owner);
        if (workflow.matches()) {
            Result result = candidate(owner, workflow, "natural_note_save_list_reopen.v2", false);
            // Keep the older short-body validator, and refuse unquoted action
            // language instead of hiding it from the authority compiler. The
            // entire new OWNER remains visible to that unchanged compiler.
            if (result.supported && AMBIGUOUS_COMMA_BODY.matcher(result.body).find())
                return refused(owner, false, "ambiguous_unquoted_body_or_additional_goal");
            return result;
        }
        Matcher newBody = UNQUOTED_NEW_BODY.matcher(owner);
        if (newBody.matches()) {
            // The complete OWNER remains visible to the existing authority compiler.
            return candidate(owner, newBody, "natural_new_note_body.v1", false, true);
        }
        Pattern[] directPatterns = {UNQUOTED_DIRECT_PREFIX, UNQUOTED_DIRECT_NEW};
        String[] directForms = {"natural_note_direct_prefix.v1", "natural_new_note_direct_body.v1"};
        for (int i = 0; i < directPatterns.length; i++) {
            Matcher direct = directPatterns[i].matcher(owner);
            if (!direct.matches()) continue;
            // This finite fallback does not turn an explicit draft, additional
            // action, or authority clause into text hidden from the compiler.
            if (DRAFT_ONLY.matcher(outsideQuotedText(owner)).find())
                return refused(owner, true, "explicit_draft_or_no_save_request");
            return candidate(owner, direct, directForms[i], false, true);
        }
        return refused(owner, DRAFT_ONLY.matcher(outsideQuotedText(owner)).find(),
                "no_complete_supported_natural_note_request");
    }

    static boolean explicitCreateRequest(String immutableOwner) {
        return immutableOwner != null && (EXPLICIT_CREATE.matcher(immutableOwner).find()
                || EXPLICIT_NAMED_CREATE.matcher(immutableOwner).find());
    }

    static boolean explicitEmptyDraftRequest(String immutableOwner) {
        return validOwner(immutableOwner) && EXPLICIT_EMPTY_DRAFT.matcher(immutableOwner).matches();
    }

    /** A labelled field is literal data, while the entire OWNER stays visible to
     * the unchanged authority compiler. No line is dropped or reinterpreted. */
    private static Result labelledCandidate(String owner) {
        Matcher match = LABELLED_TITLE_BODY.matcher(owner);
        if (!match.matches()) return null;
        String exactTitle = owner.substring(match.start(1), match.end(1));
        String exactBody = owner.substring(match.start(2), match.end(2));
        if (exactTitle.length() > MAX_TITLE_UTF16)
            return refused(owner, false, "title_exceeds_complete_native_text_limit");
        if (exactBody.length() > MAX_BODY_UTF16)
            return refused(owner, false, "body_exceeds_complete_list_limit");
        try {
            FixedIntentTools.forAction("notes.create").validatePayload(exactTitle);
            FixedIntentTools.forAction("notes.create").validatePayload(exactBody);
        } catch (IllegalArgumentException invalid) {
            return refused(owner, false, "unsupported_literal_title_or_body");
        }
        return new Result(owner, true, exactBody, match.start(2), match.end(2),
                "labelled_title_body_note.v1", false, false,
                "separate_exact_labelled_fields_with_save_list_reopen_verification",
                exactTitle, match.start(1), match.end(1));
    }

    /** Both quoted values are separate exact spans of the complete immutable OWNER.
     * The optional workflow/other-note limit is consumed, never stripped away.
     * This recognizer does not dispatch, normalize text or grant title editing.
     */
    private static Result namedCandidate(String owner) {
        for (char[] titleQuote : QUOTES) {
            for (char[] bodyQuote : QUOTES) {
                String title = quotedSpan(titleQuote), body = quotedSpan(bodyQuote);
                String content = "[，,]" + SPACE + "(?:正文|内容)(?:为|是)[：:]?" + SPACE + body;
                String[] forms = {
                    NAMED_HEAD + "标题(?:为|是)[：:]?" + SPACE + title + SPACE + "的(?:笔记|备忘录)" + content,
                    NAMED_HEAD + "(?:笔记|备忘录)[，,]" + SPACE + "标题(?:为|是)[：:]?" + SPACE + title + content
                };
                for (String expression : forms) {
                    Matcher match = full(expression + NAMED_TAIL).matcher(owner);
                    if (!match.matches()) continue;
                    String exactTitle = owner.substring(match.start(1), match.end(1));
                    String exactBody = owner.substring(match.start(2), match.end(2));
                    if (exactTitle.length() > MAX_TITLE_UTF16)
                        return refused(owner, false, "title_exceeds_complete_native_text_limit");
                    if (exactBody.length() > MAX_BODY_UTF16)
                        return refused(owner, false, "body_exceeds_complete_list_limit");
                    try {
                        FixedIntentTools.forAction("notes.create").validatePayload(exactTitle);
                        FixedIntentTools.forAction("notes.create").validatePayload(exactBody);
                    } catch (IllegalArgumentException invalid) {
                        return refused(owner, false, "unsupported_literal_title_or_body");
                    }
                    return new Result(owner, true, exactBody, match.start(2), match.end(2),
                            "quoted_title_body_note.v1", false, true,
                            "separate_exact_title_and_body_spans_with_persistence_verification_policy",
                            exactTitle, match.start(1), match.end(1));
                }
            }
        }
        return null;
    }

    // Recovered actual008 implementation verified against the production class.
    private static boolean validGeneralOwner(String owner) {
        boolean multiline = owner != null && (owner.indexOf('\r') >= 0 || owner.indexOf('\n') >= 0);
        return validOwner(owner, multiline);
    }

    private static String quotedGeneralBodySpan(char[] quote) {
        return Pattern.quote(String.valueOf(quote[0])) + "((?:[^"
                + classEscape(quote[0]) + classEscape(quote[1]) + "\\r\\n]|\\r?\\n|\\r)+)"
                + Pattern.quote(String.valueOf(quote[1]));
    }

    private static String quotedSpan(char[] quote) {
        return Pattern.quote(String.valueOf(quote[0])) + "([^"
                + classEscape(quote[0]) + classEscape(quote[1]) + "\\r\\n]+)"
                + Pattern.quote(String.valueOf(quote[1]));
    }

    private static Result candidate(String owner, Matcher match, String form, boolean quoted) {
        return candidate(owner, match, form, quoted, false);
    }

    private static Result candidate(String owner, Matcher match, String form, boolean quoted,
                                    boolean commaPrefix) {
        int start = match.start(1), end = match.end(1);
        String body = owner.substring(start, end); // Never trim/normalize/rewrite the source span.
        if (body.length() > MAX_BODY_UTF16) return refused(owner, false, "body_exceeds_complete_list_limit");
        try {
            FixedIntentTools.forAction("notes.create").validatePayload(body);
        } catch (IllegalArgumentException invalid) {
            return refused(owner, false, "unsupported_literal_body");
        }
        if (!quoted) {
            // Multiple unquoted clauses can also be authority or extra goals.
            // Require explicit quotation for such literal content instead of
            // swallowing it into an allegedly authorized body.
            Pattern ambiguity = commaPrefix ? AMBIGUOUS_COMMA_BODY : AMBIGUOUS_UNQUOTED;
            if (hasQuote(body) || ambiguity.matcher(body).find()
                    || body.indexOf('。') >= 0 && body.indexOf('。') != body.length() - 1
                    || body.endsWith("帮我")) {
                return refused(owner, DRAFT_ONLY.matcher(body).find(), "ambiguous_unquoted_body_or_additional_goal");
            }
            if (DRAFT_ONLY.matcher(body).find()) return refused(owner, true, "explicit_draft_or_no_save_request");
        }
        return new Result(owner, true, body, start, end, form, false, quoted,
                "exact_source_span_with_note_persistence_verification_policy");
    }

    private static Pattern full(String expression) {
        return Pattern.compile("\\A" + expression + "\\z");
    }

    private static String classEscape(char value) {
        return value == '\\' || value == ']' || value == '^' || value == '-'
                ? "\\" + value : String.valueOf(value);
    }

    private static boolean hasQuote(String text) {
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            if (c == '“' || c == '”' || c == '‘' || c == '’' || c == '"' || c == '\''
                    || c == '「' || c == '」' || c == '『' || c == '』') return true;
        }
        return false;
    }

    private static String outsideQuotedText(String text) {
        StringBuilder out = new StringBuilder(text);
        char close = 0;
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            if (close == 0) {
                if (c == '“' || c == '‘' || c == '"' || c == '\'' || c == '「' || c == '『') {
                    close = c == '“' ? '”' : c == '‘' ? '’' : c == '「' ? '」' : c == '『' ? '』' : c;
                    out.setCharAt(i, ' ');
                }
            } else {
                out.setCharAt(i, ' ');
                if (c == close) close = 0;
            }
        }
        return out.toString();
    }

    private static boolean validOwner(String owner) { return validOwner(owner, false); }

    private static boolean validOwner(String owner, boolean labelled) {
        if (owner == null || owner.isEmpty() || owner.indexOf('\0') >= 0
                || !labelled && (owner.indexOf('\r') >= 0 || owner.indexOf('\n') >= 0)
                || owner.contains("<|") || owner.contains("<__image__>")
                || owner.getBytes(StandardCharsets.UTF_8).length > 1600) return false;
        for (int i = 0; i < owner.length(); i++) {
            char c = owner.charAt(i);
            if (Character.isHighSurrogate(c)) {
                if (i + 1 >= owner.length() || !Character.isLowSurrogate(owner.charAt(++i))) return false;
            } else if (Character.isLowSurrogate(c)
                    || Character.isISOControl(c) && c != '\t' && !(labelled && (c == '\r' || c == '\n'))
                    || labelled && (c == 0x2028 || c == 0x2029)) return false;
        }
        return true;
    }

    private static Result refused(String owner, boolean draft, String reason) {
        return new Result(owner, false, null, -1, -1, "unsupported_natural_note_request", draft, false, reason);
    }
}
