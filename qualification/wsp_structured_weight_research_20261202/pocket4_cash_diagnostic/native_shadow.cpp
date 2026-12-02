#include <algorithm>
#include <cerrno>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iostream>
#include <limits>
#include <locale>
#include <map>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
#include <utility>
// original header pragma elided
#include <cmath>
#include <cstdint>
#include <string>

// Optional additive Broker callback receipt. Version zero means ABSENT, never
// zero commission or an inferred individual fill. Legacy qty/price keep their
// existing cumulative semantics. Invalid SDK sentinels are explicitly unusable.
struct IbEconomicEvidence {
    int version=0, valid=0;
    std::string kind, contractIdentity;
    std::int64_t contractId=0, permanentOrderId=0;
    double shares=0, executionPrice=0, cumulativeQuantity=0, cumulativeAverage=0;
    int priceRevisionPending=0;
    double commission=0, realizedPnl=0;
    std::string commissionCurrency;
    int realizedPnlKnown=0;
    bool Absent() const {
        return version==0 && valid==0 && kind.empty() && contractIdentity.empty() &&
            contractId==0 && permanentOrderId==0 && shares==0 && executionPrice==0 &&
            cumulativeQuantity==0 && cumulativeAverage==0 && !priceRevisionPending &&
            commission==0 && realizedPnl==0 && commissionCurrency.empty() && !realizedPnlKnown;
    }
    bool ValidShape() const {
        if(version!=1 || (kind!="EXECUTION" && kind!="COMMISSION") ||
           (valid!=0 && valid!=1) || (priceRevisionPending!=0 && priceRevisionPending!=1) ||
           (realizedPnlKnown!=0 && realizedPnlKnown!=1) || contractId<0 || permanentOrderId<0 ||
           !std::isfinite(shares) || !std::isfinite(executionPrice) || !std::isfinite(cumulativeQuantity) ||
           !std::isfinite(cumulativeAverage) || !std::isfinite(commission) || !std::isfinite(realizedPnl))return false;
        if(kind=="EXECUTION") {
            if(valid && (contractIdentity.empty() || contractId<=0 || shares<=0 || executionPrice<=0 ||
                cumulativeQuantity<shares || cumulativeAverage<=0 || shares>=1e100 || executionPrice>=1e100 ||
                cumulativeQuantity>=1e100 || cumulativeAverage>=1e100))return false;
            return commission==0 && commissionCurrency.empty() && realizedPnl==0 && !realizedPnlKnown;
        }
        if(valid && (std::fabs(commission)>1000000 || commissionCurrency.size()!=3 ||
            commissionCurrency.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZ")!=std::string::npos))return false;
        return contractIdentity.empty() && !contractId && !permanentOrderId && shares==0 && executionPrice==0 &&
            cumulativeQuantity==0 && cumulativeAverage==0 && !priceRevisionPending && (realizedPnlKnown || realizedPnl==0);
    }
};

struct OmsJournalEvent {
    // v4 schema. Keep old keys/fields for backward compatibility.
    int schemaVersion = 4;
    std::string eventType;      // order_intent/place_send_attempt/cancel_send_attempt/place_sent/cancel/...
    long long tsMs = 0;
    long orderId = -1;
    std::string clientReqId;    // legacy alias of req_id
    std::string instrument;
    std::string side;
    double qty = 0.0;
    double price = 0.0;
    std::string status;
    std::string reason;
    std::string source;

    std::string traceId;
    std::string reqId;
    std::string riskCode;
    std::string venue;
    std::string strategy;
    std::string account;
    std::string eventId;        // optional idempotency key
    std::string executionDomain;
    std::string requestHash;    // canonical execution request hash, when applicable
    std::string venueCorrelationId; // stable service-owned venue correlation

    // Optional broker callback evidence. These are additive v4 fields so old
    // journal readers continue to replay existing command records while the
    // PAPER runtime can durably retain the broker's complete diagnostic path.
    std::string brokerCallbackType;
    std::string brokerServiceEpoch;
    std::uint64_t brokerConnectionEpoch = 0;
    int brokerClientId = -1; // optional v4 evidence; -1 means legacy/unknown
    long long brokerRequestId = 0;
    int brokerErrorCode = 0;
    std::string brokerMessage;
    std::string brokerAdvancedOrderRejectJson;
    std::string brokerWhyHeld;
    std::string brokerExecutionId;
    double brokerRemainingQuantity = 0.0;
    double brokerMarketCapPrice = 0.0;
    IbEconomicEvidence brokerEconomics;

    std::string rawLine;
};
struct IbPaperFxCashBaseline
{
    std::string account;
    std::string instrument;
    std::string currency;
    double baselineCashBalance = 0.0;
    double observedCashBalance = 0.0;
    double campaignExecutionDelta = 0.0;
    std::uint64_t observedAtMs = 0;
    std::string proof;
};
struct IbPaperFxCashRestartCatchUpContext
{
    std::string toolSource;
    std::string brokerSource;
    std::string account;
    std::string executionDomain;
    double maxGrossPosition = 0.0;
    int brokerClientId = -1; // required for zero-fill terminal evidence
};
class OmsJournal { public: static const int kSchemaVersion=4; static bool ParseJsonLine(const std::string&, OmsJournalEvent&); };

namespace {
struct JsonField
{
    enum Kind { String, Number, Other };
    Kind kind = Other;
    std::string value;
};

typedef std::map<std::string, JsonField> JsonFields;

class JsonObjectParser
{
public:
    explicit JsonObjectParser(const std::string& input)
        : m_input(input)
    {
    }

    bool Parse(JsonFields& fields)
    {
        SkipWhitespace();
        if (!ParseObject(0, &fields)) return false;
        SkipWhitespace();
        return m_pos == m_input.size();
    }

private:
    void SkipWhitespace()
    {
        while (m_pos < m_input.size())
        {
            const char value = m_input[m_pos];
            if (value != ' ' && value != '\t' && value != '\r' && value != '\n') break;
            ++m_pos;
        }
    }

    bool Consume(char value)
    {
        if (m_pos >= m_input.size() || m_input[m_pos] != value) return false;
        ++m_pos;
        return true;
    }

    bool ConsumeLiteral(const char* literal)
    {
        for (const char* cursor = literal; *cursor != '\0'; ++cursor)
        {
            if (!Consume(*cursor)) return false;
        }
        return true;
    }

    bool ParseHexQuad(unsigned int& value)
    {
        if (m_pos + 4 > m_input.size()) return false;
        value = 0;
        for (unsigned int i = 0; i < 4; ++i)
        {
            const unsigned char c = static_cast<unsigned char>(m_input[m_pos++]);
            value <<= 4;
            if (c >= '0' && c <= '9') value += c - '0';
            else if (c >= 'a' && c <= 'f') value += c - 'a' + 10;
            else if (c >= 'A' && c <= 'F') value += c - 'A' + 10;
            else return false;
        }
        return true;
    }

    static void AppendCodePoint(unsigned int codePoint, std::string& value)
    {
        if (codePoint <= 0x7f)
        {
            value.push_back(static_cast<char>(codePoint));
        }
        else if (codePoint <= 0x7ff)
        {
            value.push_back(static_cast<char>(0xc0 | (codePoint >> 6)));
            value.push_back(static_cast<char>(0x80 | (codePoint & 0x3f)));
        }
        else if (codePoint <= 0xffff)
        {
            value.push_back(static_cast<char>(0xe0 | (codePoint >> 12)));
            value.push_back(static_cast<char>(0x80 | ((codePoint >> 6) & 0x3f)));
            value.push_back(static_cast<char>(0x80 | (codePoint & 0x3f)));
        }
        else
        {
            value.push_back(static_cast<char>(0xf0 | (codePoint >> 18)));
            value.push_back(static_cast<char>(0x80 | ((codePoint >> 12) & 0x3f)));
            value.push_back(static_cast<char>(0x80 | ((codePoint >> 6) & 0x3f)));
            value.push_back(static_cast<char>(0x80 | (codePoint & 0x3f)));
        }
    }

    bool ParseRawUtf8(std::string& value)
    {
        const std::size_t start = m_pos;
        const unsigned char lead = static_cast<unsigned char>(m_input[m_pos]);
        unsigned int length = 0;
        unsigned int codePoint = 0;
        if (lead >= 0xc2 && lead <= 0xdf)
        {
            length = 2;
            codePoint = lead & 0x1f;
        }
        else if (lead >= 0xe0 && lead <= 0xef)
        {
            length = 3;
            codePoint = lead & 0x0f;
        }
        else if (lead >= 0xf0 && lead <= 0xf4)
        {
            length = 4;
            codePoint = lead & 0x07;
        }
        else
        {
            return false;
        }
        if (m_pos + length > m_input.size()) return false;
        for (unsigned int i = 1; i < length; ++i)
        {
            const unsigned char next =
                static_cast<unsigned char>(m_input[m_pos + i]);
            if ((next & 0xc0) != 0x80) return false;
            codePoint = (codePoint << 6) | (next & 0x3f);
        }
        if ((length == 2 && codePoint < 0x80) ||
            (length == 3 && codePoint < 0x800) ||
            (length == 4 && codePoint < 0x10000) ||
            (codePoint >= 0xd800 && codePoint <= 0xdfff) ||
            codePoint > 0x10ffff)
            return false;
        m_pos += length;
        value.append(m_input, start, length);
        return true;
    }

    bool ParseString(std::string& value)
    {
        value.clear();
        if (!Consume('"')) return false;
        while (m_pos < m_input.size())
        {
            const unsigned char c = static_cast<unsigned char>(m_input[m_pos++]);
            if (c == '"') return true;
            if (c < 0x20) return false;
            if (c >= 0x80)
            {
                --m_pos;
                if (!ParseRawUtf8(value)) return false;
                continue;
            }
            if (c != '\\')
            {
                value.push_back(static_cast<char>(c));
                continue;
            }
            if (m_pos >= m_input.size()) return false;
            const char escaped = m_input[m_pos++];
            if (escaped == '"' || escaped == '\\' || escaped == '/')
                value.push_back(escaped);
            else if (escaped == 'b') value.push_back('\b');
            else if (escaped == 'f') value.push_back('\f');
            else if (escaped == 'n') value.push_back('\n');
            else if (escaped == 'r') value.push_back('\r');
            else if (escaped == 't') value.push_back('\t');
            else if (escaped == 'u')
            {
                unsigned int codePoint = 0;
                if (!ParseHexQuad(codePoint)) return false;
                if (codePoint >= 0xd800 && codePoint <= 0xdbff)
                {
                    if (m_pos + 2 > m_input.size() ||
                        m_input[m_pos] != '\\' || m_input[m_pos + 1] != 'u')
                        return false;
                    m_pos += 2;
                    unsigned int low = 0;
                    if (!ParseHexQuad(low) || low < 0xdc00 || low > 0xdfff)
                        return false;
                    codePoint = 0x10000 +
                        ((codePoint - 0xd800) << 10) + (low - 0xdc00);
                }
                else if (codePoint >= 0xdc00 && codePoint <= 0xdfff)
                {
                    return false;
                }
                AppendCodePoint(codePoint, value);
            }
            else
            {
                return false;
            }
        }
        return false;
    }

    bool ParseNumber()
    {
        if (m_pos < m_input.size() && m_input[m_pos] == '-') ++m_pos;
        if (m_pos >= m_input.size()) return false;
        if (m_input[m_pos] == '0')
        {
            ++m_pos;
            if (m_pos < m_input.size() && m_input[m_pos] >= '0' &&
                m_input[m_pos] <= '9') return false;
        }
        else
        {
            if (m_input[m_pos] < '1' || m_input[m_pos] > '9') return false;
            do
            {
                ++m_pos;
            } while (m_pos < m_input.size() && m_input[m_pos] >= '0' &&
                     m_input[m_pos] <= '9');
        }
        if (m_pos < m_input.size() && m_input[m_pos] == '.')
        {
            ++m_pos;
            const std::size_t digits = m_pos;
            while (m_pos < m_input.size() && m_input[m_pos] >= '0' &&
                   m_input[m_pos] <= '9') ++m_pos;
            if (m_pos == digits) return false;
        }
        if (m_pos < m_input.size() &&
            (m_input[m_pos] == 'e' || m_input[m_pos] == 'E'))
        {
            ++m_pos;
            if (m_pos < m_input.size() &&
                (m_input[m_pos] == '+' || m_input[m_pos] == '-')) ++m_pos;
            const std::size_t digits = m_pos;
            while (m_pos < m_input.size() && m_input[m_pos] >= '0' &&
                   m_input[m_pos] <= '9') ++m_pos;
            if (m_pos == digits) return false;
        }
        return true;
    }

    bool ParseArray(unsigned int depth)
    {
        if (depth >= 64 || !Consume('[')) return false;
        SkipWhitespace();
        if (Consume(']')) return true;
        for (;;)
        {
            JsonField ignored;
            if (!ParseValue(depth + 1, ignored)) return false;
            SkipWhitespace();
            if (Consume(']')) return true;
            if (!Consume(',')) return false;
            SkipWhitespace();
        }
    }

    bool ParseObject(unsigned int depth, JsonFields* fields = nullptr)
    {
        if (depth >= 64 || !Consume('{')) return false;
        SkipWhitespace();
        if (Consume('}')) return true;
        std::set<std::string> keys;
        for (;;)
        {
            std::string key;
            if (!ParseString(key) || !keys.insert(key).second) return false;
            SkipWhitespace();
            if (!Consume(':')) return false;
            SkipWhitespace();
            JsonField field;
            if (!ParseValue(depth + 1, field)) return false;
            if (fields != nullptr) fields->emplace(key, std::move(field));
            SkipWhitespace();
            if (Consume('}')) return true;
            if (!Consume(',')) return false;
            SkipWhitespace();
        }
    }

    bool ParseValue(unsigned int depth, JsonField& field)
    {
        if (depth >= 64 || m_pos >= m_input.size()) return false;
        switch (m_input[m_pos])
        {
        case '{': return ParseObject(depth);
        case '[': return ParseArray(depth);
        case '"':
            field.kind = JsonField::String;
            return ParseString(field.value);
        case 't': return ConsumeLiteral("true");
        case 'f': return ConsumeLiteral("false");
        case 'n': return ConsumeLiteral("null");
        default:
            const std::size_t start = m_pos;
            if (!ParseNumber()) return false;
            field.kind = JsonField::Number;
            field.value = m_input.substr(start, m_pos - start);
            return true;
        }
    }

private:
    const std::string& m_input;
    std::size_t m_pos = 0;
};

static bool ReadString(const JsonFields& fields, const char* key, std::string& out)
{
    const JsonFields::const_iterator found = fields.find(key);
    if (found == fields.end()) return true;
    if (found->second.kind != JsonField::String) return false;
    out = found->second.value;
    return true;
}

template <typename Integer>
bool ReadInteger(const JsonFields& fields, const char* key, Integer& out)
{
    const JsonFields::const_iterator found = fields.find(key);
    if (found == fields.end()) return true;
    const JsonField& field = found->second;
    if (field.kind != JsonField::Number ||
        field.value.find_first_of(".eE") != std::string::npos) return false;
    const bool negative = field.value[0] == '-';
    if (negative && !std::numeric_limits<Integer>::is_signed) return false;
    const std::uint64_t maximum =
        static_cast<std::uint64_t>(std::numeric_limits<Integer>::max());
    const std::uint64_t limit = negative ? maximum + 1 : maximum;
    std::uint64_t magnitude = 0;
    for (std::size_t index = negative ? 1 : 0; index < field.value.size(); ++index)
    {
        const unsigned int digit = field.value[index] - '0';
        if (digit > 9 || magnitude > (limit - digit) / 10) return false;
        magnitude = magnitude * 10 + digit;
    }
    if (negative && magnitude == maximum + 1)
        out = std::numeric_limits<Integer>::min();
    else if (negative)
        out = -static_cast<Integer>(magnitude);
    else
        out = static_cast<Integer>(magnitude);
    return true;
}

static bool ReadDouble(const JsonFields& fields, const char* key, double& out)
{
    const JsonFields::const_iterator found = fields.find(key);
    if (found == fields.end()) return true;
    const JsonField& field = found->second;
    if (field.kind != JsonField::Number) return false;
    std::istringstream input(field.value);
    input.imbue(std::locale::classic());
    double value = 0.0;
    input >> value;
    if (input.fail() || !input.eof() || !std::isfinite(value)) return false;
    // An unrepresentable nonzero value must not silently become an absent zero.
    const std::string significand = field.value.substr(0, field.value.find_first_of("eE"));
    if (value == 0.0 && significand.find_first_of("123456789") != std::string::npos)
        return false;
    out = value;
    return true;
}

}
bool OmsJournal::ParseJsonLine(const std::string& line, OmsJournalEvent& out)
{
    out = OmsJournalEvent{};
    out.rawLine = line;
    out.schemaVersion = 1;
    JsonFields fields;
    if (!JsonObjectParser(line).Parse(fields)) return false;
    if (!ReadInteger(fields, "schema_version", out.schemaVersion) ||
        out.schemaVersion < 1 || out.schemaVersion > kSchemaVersion) return false;
    if (!ReadString(fields, "event", out.eventType)) return false;
    if (!ReadString(fields, "req_id", out.reqId)) return false;
    if (!ReadString(fields, "client_req_id", out.clientReqId)) return false;
    if (!ReadString(fields, "trace_id", out.traceId)) return false;
    if (!ReadString(fields, "event_id", out.eventId)) return false;
    if (!ReadString(fields, "risk_code", out.riskCode)) return false;
    if (!ReadString(fields, "venue", out.venue)) return false;
    if (!ReadString(fields, "strategy", out.strategy)) return false;
    if (!ReadString(fields, "account", out.account)) return false;
    if (!ReadString(fields, "execution_domain", out.executionDomain)) return false;
    if (!ReadString(fields, "request_hash", out.requestHash)) return false;
    if (!ReadString(fields, "venue_correlation_id", out.venueCorrelationId)) return false;
    if (!ReadString(fields, "broker_callback_type", out.brokerCallbackType)) return false;
    if (!ReadString(fields, "broker_service_epoch", out.brokerServiceEpoch)) return false;
    if (!ReadString(fields, "broker_message", out.brokerMessage)) return false;
    if (!ReadString(fields, "broker_advanced_order_reject_json", out.brokerAdvancedOrderRejectJson)) return false;
    if (!ReadString(fields, "broker_why_held", out.brokerWhyHeld)) return false;
    if (!ReadString(fields, "broker_execution_id", out.brokerExecutionId)) return false;
    if (!ReadString(fields, "instrument", out.instrument)) return false;
    if (!ReadString(fields, "side", out.side)) return false;
    if (!ReadString(fields, "status", out.status)) return false;
    if (!ReadString(fields, "reason", out.reason)) return false;
    if (!ReadString(fields, "source", out.source)) return false;
    if (!ReadInteger(fields, "ts_ms", out.tsMs)) return false;
    if (!ReadInteger(fields, "order_id", out.orderId)) return false;
    if (!ReadInteger(fields, "broker_connection_epoch", out.brokerConnectionEpoch)) return false;
    if (!ReadInteger(fields, "broker_client_id", out.brokerClientId) || out.brokerClientId < -1) return false;
    if (!ReadInteger(fields, "broker_request_id", out.brokerRequestId)) return false;
    if (!ReadInteger(fields, "broker_error_code", out.brokerErrorCode)) return false;
    if (!ReadDouble(fields, "qty", out.qty)) return false;
    if (!ReadDouble(fields, "price", out.price)) return false;
    if (!ReadDouble(fields, "broker_remaining_quantity", out.brokerRemainingQuantity)) return false;
    if (!ReadDouble(fields, "broker_market_cap_price", out.brokerMarketCapPrice)) return false;
    const char* economicFields[]={"broker_econ_version","broker_econ_valid","broker_econ_kind","broker_econ_contract_identity","broker_econ_contract_id","broker_econ_permanent_order_id","broker_econ_shares","broker_econ_execution_price","broker_econ_cumulative_quantity","broker_econ_cumulative_average","broker_econ_price_revision_pending","broker_econ_commission","broker_econ_commission_currency","broker_econ_realized_pnl","broker_econ_realized_pnl_known"};
    bool hasEconomicFields=false;
    for(const auto& field:fields) if(field.first.compare(0,12,"broker_econ_")==0) {
        bool known=false;for(const char* name:economicFields)if(field.first==name)known=true;
        if (!known) return false;
        hasEconomicFields = true;
    }
    if(hasEconomicFields) {
        for(const char* name:economicFields)if(!fields.count(name))return false;
        auto& economic=out.brokerEconomics;
        if(!ReadInteger(fields,"broker_econ_version",economic.version))return false;
        if(!ReadInteger(fields,"broker_econ_valid",economic.valid))return false;
        if(!ReadString(fields,"broker_econ_kind",economic.kind))return false;
        if(!ReadString(fields,"broker_econ_contract_identity",economic.contractIdentity))return false;
        if(!ReadInteger(fields,"broker_econ_contract_id",economic.contractId))return false;
        if(!ReadInteger(fields,"broker_econ_permanent_order_id",economic.permanentOrderId))return false;
        if(!ReadDouble(fields,"broker_econ_shares",economic.shares))return false;
        if(!ReadDouble(fields,"broker_econ_execution_price",economic.executionPrice))return false;
        if(!ReadDouble(fields,"broker_econ_cumulative_quantity",economic.cumulativeQuantity))return false;
        if(!ReadDouble(fields,"broker_econ_cumulative_average",economic.cumulativeAverage))return false;
        if(!ReadInteger(fields,"broker_econ_price_revision_pending",economic.priceRevisionPending))return false;
        if(!ReadDouble(fields,"broker_econ_commission",economic.commission))return false;
        if(!ReadString(fields,"broker_econ_commission_currency",economic.commissionCurrency))return false;
        if(!ReadDouble(fields,"broker_econ_realized_pnl",economic.realizedPnl))return false;
        if(!ReadInteger(fields,"broker_econ_realized_pnl_known",economic.realizedPnlKnown))return false;
        if(!economic.ValidShape())return false;
        if((economic.kind=="EXECUTION" && out.eventType!="broker_execution") ||
           (economic.kind=="COMMISSION" && out.eventType!="broker_commission"))return false;
    }
    if(out.eventType=="broker_commission" && (!hasEconomicFields || out.orderId!=-1 ||
       !out.reqId.empty() || !out.clientReqId.empty() || !out.account.empty() || !out.traceId.empty() ||
       !out.instrument.empty() || !out.venueCorrelationId.empty() || out.brokerClientId!=-1 ||
       out.source!="ib-api-callback"))return false;
    if (out.eventType.empty()) return false;
    if (out.reqId.empty()) out.reqId = out.clientReqId;
    if (out.clientReqId.empty()) out.clientReqId = out.reqId;
    return true;
}

namespace original_native {
#line 1 "original_catchup.cpp"
// Original shared header types supplied above.

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <map>
#include <set>

namespace {
struct SubmittedIdentity
{
    std::string sessionId;
    std::string executionDomain;
    std::string instrument;
    std::string side;
    std::string correlationId;
    std::string commandId;
    std::string acceptanceCommandId;
    int brokerClientId = -1;
    double quantity = 0.0;
    std::uint64_t sentAtMs = 0;
    std::string serviceEpoch;
    std::uint64_t connectionEpoch = 0;
    bool accepted = false;
};

std::string NormalizeSide(const std::string& side)
{
    if (side == "BOT") return "BUY";
    if (side == "SLD") return "SELL";
    return side;
}

bool BasicBaselineValid(
    const std::map<std::string, IbPaperFxCashBaseline>& baselines,
    const IbPaperFxCashRestartCatchUpContext& context)
{
    if (baselines.empty() || context.toolSource.empty() ||
        context.brokerSource.empty() || context.account.empty() ||
        context.executionDomain.empty() ||
        !std::isfinite(context.maxGrossPosition) ||
        context.maxGrossPosition <= 0.0)
        return false;
    for (const auto& item : baselines)
    {
        const IbPaperFxCashBaseline& baseline = item.second;
        if (item.first.empty() || baseline.instrument != item.first ||
            baseline.account != context.account || baseline.currency.empty() ||
            !std::isfinite(baseline.baselineCashBalance) ||
            !std::isfinite(baseline.observedCashBalance) ||
            !std::isfinite(baseline.campaignExecutionDelta) ||
            baseline.observedAtMs == 0 ||
            !std::isfinite(baseline.baselineCashBalance +
                baseline.campaignExecutionDelta) ||
            std::fabs((baseline.baselineCashBalance +
                baseline.campaignExecutionDelta) -
                baseline.observedCashBalance) > 1e-6)
            return false;
    }
    return true;
}
} // namespace

bool ApplyIbPaperFxCashRestartCatchUp(
    const std::vector<OmsJournalEvent>& events,
    const IbPaperFxCashRestartCatchUpContext& context,
    std::map<std::string, IbPaperFxCashBaseline>& baselines,
    std::string& reason)
{
    reason.clear();
    if (!BasicBaselineValid(baselines, context))
    {
        reason = "IB_FX_CASH_RESTART_CATCHUP_BASELINE_INVALID";
        return false;
    }

    std::uint64_t checkpointAtMs = 0;
    for (const auto& item : baselines)
        checkpointAtMs = std::max(checkpointAtMs, item.second.observedAtMs);

    std::map<long, SubmittedIdentity> submitted;
    std::vector<const OmsJournalEvent*> acceptances;
    std::vector<const OmsJournalEvent*> executions;
    std::vector<const OmsJournalEvent*> statuses;
    for (const OmsJournalEvent& event : events)
    {
        if (event.tsMs <= 0 ||
            static_cast<std::uint64_t>(event.tsMs) <= checkpointAtMs)
            continue;
        if (event.eventType == "place_sent" || event.eventType == "flatten_sent")
        {
            if (event.source != context.toolSource || event.orderId < 0 ||
                event.traceId.empty() || event.account != context.account ||
                event.executionDomain != context.executionDomain ||
                event.strategy != "agent-native" || event.instrument.empty() ||
                event.venueCorrelationId.empty() || !std::isfinite(event.qty) ||
                event.qty <= 0.0)
            {
                reason = "IB_FX_CASH_RESTART_CATCHUP_SUBMISSION_INVALID";
                return false;
            }
            SubmittedIdentity identity;
            identity.sessionId = event.traceId;
            identity.executionDomain = event.executionDomain;
            identity.instrument = event.instrument;
            identity.side = event.side;
            identity.correlationId = event.venueCorrelationId;
            identity.commandId = event.reqId;
            identity.quantity = event.qty;
            identity.sentAtMs = static_cast<std::uint64_t>(event.tsMs);
            const auto existing = submitted.find(event.orderId);
            if (existing != submitted.end() &&
                (existing->second.correlationId != identity.correlationId ||
                 existing->second.sentAtMs != identity.sentAtMs ||
                 existing->second.commandId != identity.commandId))
            {
                reason = "IB_FX_CASH_RESTART_CATCHUP_SUBMISSION_INVALID";
                return false;
            }
            submitted[event.orderId] = identity;
        }
        else if (event.eventType == "broker_order_accepted" &&
                 event.source == context.brokerSource)
            acceptances.push_back(&event);
        else if (event.eventType == "broker_execution" &&
                 event.source == context.brokerSource)
            executions.push_back(&event);
        else if (event.eventType == "broker_order_status" &&
                 event.source == context.brokerSource)
            statuses.push_back(&event);
    }

    for (const OmsJournalEvent* pointer : acceptances)
    {
        const OmsJournalEvent& event = *pointer;
        const auto found = submitted.find(event.orderId);
        if (found == submitted.end()) continue;
        const std::uint64_t acceptedAtMs =
            static_cast<std::uint64_t>(event.tsMs);
        if ((!event.reqId.empty() && !found->second.commandId.empty() &&
             event.reqId != found->second.commandId) ||
            (!event.venueCorrelationId.empty() &&
             event.venueCorrelationId != found->second.correlationId) ||
            event.traceId != found->second.sessionId ||
            event.account != context.account ||
            event.strategy != "agent-native" ||
            event.executionDomain != found->second.executionDomain ||
            event.instrument != found->second.instrument ||
            event.side != found->second.side || !std::isfinite(event.qty) ||
            event.qty != found->second.quantity ||
            event.brokerServiceEpoch.empty() ||
            event.brokerConnectionEpoch == 0 ||
            acceptedAtMs > found->second.sentAtMs ||
            found->second.sentAtMs - acceptedAtMs > 5000)
        {
            reason = "IB_FX_CASH_RESTART_CATCHUP_ACCEPTANCE_INVALID";
            return false;
        }
        if (found->second.accepted &&
            (found->second.serviceEpoch != event.brokerServiceEpoch ||
             found->second.connectionEpoch != event.brokerConnectionEpoch))
        {
            reason = "IB_FX_CASH_RESTART_CATCHUP_ACCEPTANCE_INVALID";
            return false;
        }
        found->second.serviceEpoch = event.brokerServiceEpoch;
        found->second.connectionEpoch = event.brokerConnectionEpoch;
        found->second.acceptanceCommandId = event.reqId;
        found->second.brokerClientId = event.brokerClientId;
        found->second.accepted = true;
    }

    std::map<std::string, IbPaperFxCashBaseline> advanced = baselines;
    std::set<std::string> executionIds;
    std::set<long> completedOrders;
    std::set<long> economicEvidenceOrders;
    for (const OmsJournalEvent* pointer : executions)
    {
        const OmsJournalEvent& event = *pointer;
        const auto submit = submitted.find(event.orderId);
        if (submit == submitted.end() || !submit->second.accepted)
            continue;
        if (event.brokerServiceEpoch != submit->second.serviceEpoch ||
            event.brokerConnectionEpoch != submit->second.connectionEpoch ||
            event.traceId != submit->second.sessionId ||
            event.account != context.account ||
            event.strategy != "agent-native" ||
            event.executionDomain != submit->second.executionDomain ||
            event.instrument != submit->second.instrument ||
            event.brokerExecutionId.empty() || !std::isfinite(event.qty) ||
            event.qty <= 0.0 || event.qty > submit->second.quantity ||
            !std::isfinite(event.price) || event.price <= 0.0)
            continue;
        if (!event.venueCorrelationId.empty() &&
            event.venueCorrelationId != submit->second.correlationId)
        {
            reason = "IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID";
            return false;
        }
        // Retain partial/full evidence even if a later callback claims no fill.
        economicEvidenceOrders.insert(event.orderId);
        if (completedOrders.find(event.orderId) != completedOrders.end()) continue;
        if (!executionIds.insert(event.brokerExecutionId).second) continue;
        const std::string side = NormalizeSide(event.side);
        const std::string expectedSide = NormalizeSide(submit->second.side);
        if (side != expectedSide || (side != "BUY" && side != "SELL"))
        {
            reason = "IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID";
            return false;
        }
        if (event.qty < submit->second.quantity) continue;
        auto baseline = advanced.find(event.instrument);
        if (baseline == advanced.end())
        {
            reason = "IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID";
            return false;
        }
        const double signedQuantity = side == "BUY" ? event.qty : -event.qty;
        const double nextDelta =
            baseline->second.campaignExecutionDelta + signedQuantity;
        if (!std::isfinite(nextDelta) ||
            std::fabs(nextDelta) > context.maxGrossPosition + 1e-6 ||
            !std::isfinite(baseline->second.baselineCashBalance + nextDelta))
        {
            reason = "IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID";
            return false;
        }
        baseline->second.campaignExecutionDelta = nextDelta;
        baseline->second.observedCashBalance =
            baseline->second.baselineCashBalance + nextDelta;
        baseline->second.observedAtMs = std::max(
            baseline->second.observedAtMs,
            static_cast<std::uint64_t>(event.tsMs));
        completedOrders.insert(event.orderId);
    }

    // Accepted means dispatched, not necessarily filled. Only an exact,
    // durable zero-fill cancellation can close this gap without a cash delta.
    // Error messages and missing callbacks are never cancellation evidence.
    std::set<long> zeroFillCancellations;
    for (const OmsJournalEvent* pointer : statuses)
    {
        const OmsJournalEvent& event = *pointer;
        const auto submit = submitted.find(event.orderId);
        if (submit == submitted.end() || !submit->second.accepted) continue;
        const SubmittedIdentity& identity = submit->second;
        if (event.status != "Cancelled" && event.status != "ApiCancelled") continue;
        if (identity.commandId.empty() || identity.acceptanceCommandId != identity.commandId ||
            event.reqId != identity.commandId || event.venueCorrelationId != identity.correlationId ||
            event.traceId != identity.sessionId || event.account != context.account ||
            event.strategy != "agent-native" || event.executionDomain != identity.executionDomain ||
            event.instrument != identity.instrument || NormalizeSide(event.side) != NormalizeSide(identity.side) ||
            event.brokerCallbackType != "orderStatus" ||
            event.brokerServiceEpoch != identity.serviceEpoch ||
            event.brokerConnectionEpoch != identity.connectionEpoch ||
            context.brokerClientId < 0 || identity.brokerClientId != context.brokerClientId ||
            event.brokerClientId != context.brokerClientId ||
            static_cast<std::uint64_t>(event.tsMs) < identity.sentAtMs ||
            !std::isfinite(event.qty) || event.qty != 0.0 ||
            !std::isfinite(event.price) || event.price != 0.0 ||
            !std::isfinite(event.brokerRemainingQuantity) ||
            (event.brokerRemainingQuantity != 0.0 &&
             event.brokerRemainingQuantity != identity.quantity) ||
            !event.brokerExecutionId.empty())
        {
            reason = "IB_FX_CASH_RESTART_CATCHUP_NOFILL_IDENTITY_INVALID";
            return false;
        }
        // An economic callback claiming this original command/correlation is
        // contradictory even if observed during a later reconnect. Observation
        // epoch differences never turn a reported fill into zero movement.
        for (const OmsJournalEvent* execution : executions)
        {
            if ((!execution->venueCorrelationId.empty() &&
                 execution->venueCorrelationId == identity.correlationId) ||
                (!execution->reqId.empty() && execution->reqId == identity.commandId))
            {
                reason = "IB_FX_CASH_RESTART_CATCHUP_NOFILL_CONFLICT";
                return false;
            }
        }
        if (economicEvidenceOrders.count(event.orderId) != 0)
        {
            reason = "IB_FX_CASH_RESTART_CATCHUP_NOFILL_CONFLICT";
            return false;
        }
        // A lost execDetails does not make an observed partial orderStatus zero.
        for (const OmsJournalEvent* observed : statuses)
        {
            if (observed->reqId != identity.commandId ||
                observed->venueCorrelationId != identity.correlationId) continue;
            if (!std::isfinite(observed->qty) || observed->qty != 0.0 ||
                !std::isfinite(observed->price) || observed->price != 0.0 ||
                observed->status == "Filled")
            {
                reason = "IB_FX_CASH_RESTART_CATCHUP_NOFILL_CONFLICT";
                return false;
            }
        }
        zeroFillCancellations.insert(event.orderId);
    }

    for (const auto& item : submitted)
        if (item.second.accepted &&
            completedOrders.find(item.first) == completedOrders.end() &&
            zeroFillCancellations.find(item.first) == zeroFillCancellations.end())
        {
            reason = "IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID";
            return false;
        }

    baselines.swap(advanced);
    reason.clear();
    return true;
}

}

namespace diagnostic_native {
int failure_line=0;
#line 1 "original_catchup.cpp"
// Original shared header types supplied above.

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <map>
#include <set>

namespace {
struct SubmittedIdentity
{
    std::string sessionId;
    std::string executionDomain;
    std::string instrument;
    std::string side;
    std::string correlationId;
    std::string commandId;
    std::string acceptanceCommandId;
    int brokerClientId = -1;
    double quantity = 0.0;
    std::uint64_t sentAtMs = 0;
    std::string serviceEpoch;
    std::uint64_t connectionEpoch = 0;
    bool accepted = false;
};

std::string NormalizeSide(const std::string& side)
{
    if (side == "BOT") return "BUY";
    if (side == "SLD") return "SELL";
    return side;
}

bool BasicBaselineValid(
    const std::map<std::string, IbPaperFxCashBaseline>& baselines,
    const IbPaperFxCashRestartCatchUpContext& context)
{
    if (baselines.empty() || context.toolSource.empty() ||
        context.brokerSource.empty() || context.account.empty() ||
        context.executionDomain.empty() ||
        !std::isfinite(context.maxGrossPosition) ||
        context.maxGrossPosition <= 0.0)
        return false;
    for (const auto& item : baselines)
    {
        const IbPaperFxCashBaseline& baseline = item.second;
        if (item.first.empty() || baseline.instrument != item.first ||
            baseline.account != context.account || baseline.currency.empty() ||
            !std::isfinite(baseline.baselineCashBalance) ||
            !std::isfinite(baseline.observedCashBalance) ||
            !std::isfinite(baseline.campaignExecutionDelta) ||
            baseline.observedAtMs == 0 ||
            !std::isfinite(baseline.baselineCashBalance +
                baseline.campaignExecutionDelta) ||
            std::fabs((baseline.baselineCashBalance +
                baseline.campaignExecutionDelta) -
                baseline.observedCashBalance) > 1e-6)
            return false;
    }
    return true;
}
} // namespace

bool ApplyIbPaperFxCashRestartCatchUp(
    const std::vector<OmsJournalEvent>& events,
    const IbPaperFxCashRestartCatchUpContext& context,
    std::map<std::string, IbPaperFxCashBaseline>& baselines,
    std::string& reason)
{
    reason.clear();
    if (!BasicBaselineValid(baselines, context))
    {
        reason = "IB_FX_CASH_RESTART_CATCHUP_BASELINE_INVALID"; failure_line = __LINE__;
        return false;
    }

    std::uint64_t checkpointAtMs = 0;
    for (const auto& item : baselines)
        checkpointAtMs = std::max(checkpointAtMs, item.second.observedAtMs);

    std::map<long, SubmittedIdentity> submitted;
    std::vector<const OmsJournalEvent*> acceptances;
    std::vector<const OmsJournalEvent*> executions;
    std::vector<const OmsJournalEvent*> statuses;
    for (const OmsJournalEvent& event : events)
    {
        if (event.tsMs <= 0 ||
            static_cast<std::uint64_t>(event.tsMs) <= checkpointAtMs)
            continue;
        if (event.eventType == "place_sent" || event.eventType == "flatten_sent")
        {
            if (event.source != context.toolSource || event.orderId < 0 ||
                event.traceId.empty() || event.account != context.account ||
                event.executionDomain != context.executionDomain ||
                event.strategy != "agent-native" || event.instrument.empty() ||
                event.venueCorrelationId.empty() || !std::isfinite(event.qty) ||
                event.qty <= 0.0)
            {
                reason = "IB_FX_CASH_RESTART_CATCHUP_SUBMISSION_INVALID"; failure_line = __LINE__;
                return false;
            }
            SubmittedIdentity identity;
            identity.sessionId = event.traceId;
            identity.executionDomain = event.executionDomain;
            identity.instrument = event.instrument;
            identity.side = event.side;
            identity.correlationId = event.venueCorrelationId;
            identity.commandId = event.reqId;
            identity.quantity = event.qty;
            identity.sentAtMs = static_cast<std::uint64_t>(event.tsMs);
            const auto existing = submitted.find(event.orderId);
            if (existing != submitted.end() &&
                (existing->second.correlationId != identity.correlationId ||
                 existing->second.sentAtMs != identity.sentAtMs ||
                 existing->second.commandId != identity.commandId))
            {
                reason = "IB_FX_CASH_RESTART_CATCHUP_SUBMISSION_INVALID"; failure_line = __LINE__;
                return false;
            }
            submitted[event.orderId] = identity;
        }
        else if (event.eventType == "broker_order_accepted" &&
                 event.source == context.brokerSource)
            acceptances.push_back(&event);
        else if (event.eventType == "broker_execution" &&
                 event.source == context.brokerSource)
            executions.push_back(&event);
        else if (event.eventType == "broker_order_status" &&
                 event.source == context.brokerSource)
            statuses.push_back(&event);
    }

    for (const OmsJournalEvent* pointer : acceptances)
    {
        const OmsJournalEvent& event = *pointer;
        const auto found = submitted.find(event.orderId);
        if (found == submitted.end()) continue;
        const std::uint64_t acceptedAtMs =
            static_cast<std::uint64_t>(event.tsMs);
        if ((!event.reqId.empty() && !found->second.commandId.empty() &&
             event.reqId != found->second.commandId) ||
            (!event.venueCorrelationId.empty() &&
             event.venueCorrelationId != found->second.correlationId) ||
            event.traceId != found->second.sessionId ||
            event.account != context.account ||
            event.strategy != "agent-native" ||
            event.executionDomain != found->second.executionDomain ||
            event.instrument != found->second.instrument ||
            event.side != found->second.side || !std::isfinite(event.qty) ||
            event.qty != found->second.quantity ||
            event.brokerServiceEpoch.empty() ||
            event.brokerConnectionEpoch == 0 ||
            acceptedAtMs > found->second.sentAtMs ||
            found->second.sentAtMs - acceptedAtMs > 5000)
        {
            reason = "IB_FX_CASH_RESTART_CATCHUP_ACCEPTANCE_INVALID"; failure_line = __LINE__;
            return false;
        }
        if (found->second.accepted &&
            (found->second.serviceEpoch != event.brokerServiceEpoch ||
             found->second.connectionEpoch != event.brokerConnectionEpoch))
        {
            reason = "IB_FX_CASH_RESTART_CATCHUP_ACCEPTANCE_INVALID"; failure_line = __LINE__;
            return false;
        }
        found->second.serviceEpoch = event.brokerServiceEpoch;
        found->second.connectionEpoch = event.brokerConnectionEpoch;
        found->second.acceptanceCommandId = event.reqId;
        found->second.brokerClientId = event.brokerClientId;
        found->second.accepted = true;
    }

    std::map<std::string, IbPaperFxCashBaseline> advanced = baselines;
    std::set<std::string> executionIds;
    std::set<long> completedOrders;
    std::set<long> economicEvidenceOrders;
    for (const OmsJournalEvent* pointer : executions)
    {
        const OmsJournalEvent& event = *pointer;
        const auto submit = submitted.find(event.orderId);
        if (submit == submitted.end() || !submit->second.accepted)
            continue;
        if (event.brokerServiceEpoch != submit->second.serviceEpoch ||
            event.brokerConnectionEpoch != submit->second.connectionEpoch ||
            event.traceId != submit->second.sessionId ||
            event.account != context.account ||
            event.strategy != "agent-native" ||
            event.executionDomain != submit->second.executionDomain ||
            event.instrument != submit->second.instrument ||
            event.brokerExecutionId.empty() || !std::isfinite(event.qty) ||
            event.qty <= 0.0 || event.qty > submit->second.quantity ||
            !std::isfinite(event.price) || event.price <= 0.0)
            continue;
        if (!event.venueCorrelationId.empty() &&
            event.venueCorrelationId != submit->second.correlationId)
        {
            reason = "IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID"; failure_line = __LINE__;
            return false;
        }
        // Retain partial/full evidence even if a later callback claims no fill.
        economicEvidenceOrders.insert(event.orderId);
        if (completedOrders.find(event.orderId) != completedOrders.end()) continue;
        if (!executionIds.insert(event.brokerExecutionId).second) continue;
        const std::string side = NormalizeSide(event.side);
        const std::string expectedSide = NormalizeSide(submit->second.side);
        if (side != expectedSide || (side != "BUY" && side != "SELL"))
        {
            reason = "IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID"; failure_line = __LINE__;
            return false;
        }
        if (event.qty < submit->second.quantity) continue;
        auto baseline = advanced.find(event.instrument);
        if (baseline == advanced.end())
        {
            reason = "IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID"; failure_line = __LINE__;
            return false;
        }
        const double signedQuantity = side == "BUY" ? event.qty : -event.qty;
        const double nextDelta =
            baseline->second.campaignExecutionDelta + signedQuantity;
        if (!std::isfinite(nextDelta) ||
            std::fabs(nextDelta) > context.maxGrossPosition + 1e-6 ||
            !std::isfinite(baseline->second.baselineCashBalance + nextDelta))
        {
            reason = "IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID"; failure_line = __LINE__;
            return false;
        }
        baseline->second.campaignExecutionDelta = nextDelta;
        baseline->second.observedCashBalance =
            baseline->second.baselineCashBalance + nextDelta;
        baseline->second.observedAtMs = std::max(
            baseline->second.observedAtMs,
            static_cast<std::uint64_t>(event.tsMs));
        completedOrders.insert(event.orderId);
    }

    // Accepted means dispatched, not necessarily filled. Only an exact,
    // durable zero-fill cancellation can close this gap without a cash delta.
    // Error messages and missing callbacks are never cancellation evidence.
    std::set<long> zeroFillCancellations;
    for (const OmsJournalEvent* pointer : statuses)
    {
        const OmsJournalEvent& event = *pointer;
        const auto submit = submitted.find(event.orderId);
        if (submit == submitted.end() || !submit->second.accepted) continue;
        const SubmittedIdentity& identity = submit->second;
        if (event.status != "Cancelled" && event.status != "ApiCancelled") continue;
        if (identity.commandId.empty() || identity.acceptanceCommandId != identity.commandId ||
            event.reqId != identity.commandId || event.venueCorrelationId != identity.correlationId ||
            event.traceId != identity.sessionId || event.account != context.account ||
            event.strategy != "agent-native" || event.executionDomain != identity.executionDomain ||
            event.instrument != identity.instrument || NormalizeSide(event.side) != NormalizeSide(identity.side) ||
            event.brokerCallbackType != "orderStatus" ||
            event.brokerServiceEpoch != identity.serviceEpoch ||
            event.brokerConnectionEpoch != identity.connectionEpoch ||
            context.brokerClientId < 0 || identity.brokerClientId != context.brokerClientId ||
            event.brokerClientId != context.brokerClientId ||
            static_cast<std::uint64_t>(event.tsMs) < identity.sentAtMs ||
            !std::isfinite(event.qty) || event.qty != 0.0 ||
            !std::isfinite(event.price) || event.price != 0.0 ||
            !std::isfinite(event.brokerRemainingQuantity) ||
            (event.brokerRemainingQuantity != 0.0 &&
             event.brokerRemainingQuantity != identity.quantity) ||
            !event.brokerExecutionId.empty())
        {
            reason = "IB_FX_CASH_RESTART_CATCHUP_NOFILL_IDENTITY_INVALID"; failure_line = __LINE__;
            return false;
        }
        // An economic callback claiming this original command/correlation is
        // contradictory even if observed during a later reconnect. Observation
        // epoch differences never turn a reported fill into zero movement.
        for (const OmsJournalEvent* execution : executions)
        {
            if ((!execution->venueCorrelationId.empty() &&
                 execution->venueCorrelationId == identity.correlationId) ||
                (!execution->reqId.empty() && execution->reqId == identity.commandId))
            {
                reason = "IB_FX_CASH_RESTART_CATCHUP_NOFILL_CONFLICT"; failure_line = __LINE__;
                return false;
            }
        }
        if (economicEvidenceOrders.count(event.orderId) != 0)
        {
            reason = "IB_FX_CASH_RESTART_CATCHUP_NOFILL_CONFLICT"; failure_line = __LINE__;
            return false;
        }
        // A lost execDetails does not make an observed partial orderStatus zero.
        for (const OmsJournalEvent* observed : statuses)
        {
            if (observed->reqId != identity.commandId ||
                observed->venueCorrelationId != identity.correlationId) continue;
            if (!std::isfinite(observed->qty) || observed->qty != 0.0 ||
                !std::isfinite(observed->price) || observed->price != 0.0 ||
                observed->status == "Filled")
            {
                reason = "IB_FX_CASH_RESTART_CATCHUP_NOFILL_CONFLICT"; failure_line = __LINE__;
                return false;
            }
        }
        zeroFillCancellations.insert(event.orderId);
    }

    for (const auto& item : submitted)
        if (item.second.accepted &&
            completedOrders.find(item.first) == completedOrders.end() &&
            zeroFillCancellations.find(item.first) == zeroFillCancellations.end())
        {
            reason = "IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID"; failure_line = __LINE__;
            return false;
        }

    baselines.swap(advanced);
    reason.clear();
    return true;
}

}

#line 1 "offline_shadow_main.cpp"

void Require(bool value,const char* reason) { if(!value) throw std::runtime_error(reason); }
std::string ReadWhole(const std::string& path) { std::ifstream f(path,std::ios::binary); Require(bool(f),"input absent"); return std::string(std::istreambuf_iterator<char>(f),{}); }
std::vector<std::string> Split(const std::string& value) {
    std::vector<std::string> out;std::size_t begin=0;
    for(;;) { auto pos=value.find('|',begin);out.push_back(value.substr(begin,pos==std::string::npos?pos:pos-begin));if(pos==std::string::npos)break;begin=pos+1; }
    return out;
}
double Number(const std::string& s) { std::istringstream in(s);in.imbue(std::locale::classic());double x=0;in>>x;Require(!in.fail()&&in.eof()&&std::isfinite(x),"finite complete numeric field");return x; }
std::uint64_t TimeValue(const std::string& s) { Require(!s.empty()&&s.find_first_not_of("0123456789")==std::string::npos,"strict timestamp");std::size_t used=0;auto t=std::stoull(s,&used);Require(used==s.size()&&t>0,"positive complete timestamp");return t; }
bool SameDouble(double a,double b) { return std::memcmp(&a,&b,sizeof(double))==0; }
bool Same(const std::map<std::string,IbPaperFxCashBaseline>& a,const std::map<std::string,IbPaperFxCashBaseline>& b) {
    if(a.size()!=b.size())return false;
    for(const auto& [k,x]:a){auto it=b.find(k);if(it==b.end())return false;const auto& y=it->second;
        if(x.account!=y.account||x.instrument!=y.instrument||x.currency!=y.currency||x.proof!=y.proof||x.observedAtMs!=y.observedAtMs||
           !SameDouble(x.baselineCashBalance,y.baselineCashBalance)||!SameDouble(x.observedCashBalance,y.observedCashBalance)||!SameDouble(x.campaignExecutionDelta,y.campaignExecutionDelta))return false;}
    return true;
}
int main(int argc,char** argv) {
 try {
    Require(argc==2,"one private snapshot directory");std::string path=argv[1];
    JsonFields config;Require(JsonObjectParser(ReadWhole(path+"/private/SELECTED_CONTEXT.json")).Parse(config),"context JSON");
    auto field=[&](const char* key){std::string s;Require(ReadString(config,key,s),"context string");return s;};
    IbPaperFxCashRestartCatchUpContext c;
    c.toolSource="agent.tool:"+field("HEPTA_IB_EXECUTION_GATEWAY_AGENT_ID");c.brokerSource="agent:"+field("HEPTA_IB_EXECUTION_GATEWAY_AGENT_ID");
    c.account=field("HEPTA_IB_PAPER_ACCOUNT");c.executionDomain=field("HEPTA_IB_EXECUTION_DOMAIN_ID");if(c.executionDomain.empty())c.executionDomain="PAPER";
    c.maxGrossPosition=Number(field("HEPTA_IB_PAPER_MAX_GROSS_POSITION"));
    auto cid=field("HEPTA_IB_PAPER_CLIENT_ID");std::size_t used=0;c.brokerClientId=std::stoi(cid,&used);Require(used==cid.size(),"complete client id");
    std::map<std::string,IbPaperFxCashBaseline> initial,base;
    std::istringstream original_file(ReadWhole(path+"/private/BASELINE.txt"));std::string line;
    Require(bool(std::getline(original_file,line))&&line=="HFX1","baseline header");
    while(std::getline(original_file,line)) { if(line.empty())continue;auto f=Split(line);Require(f.size()==8,"baseline eight fields");
        IbPaperFxCashBaseline b;b.account=f[0];b.instrument=f[1];b.currency=f[2];b.baselineCashBalance=Number(f[3]);b.observedCashBalance=Number(f[4]);b.campaignExecutionDelta=Number(f[5]);b.observedAtMs=TimeValue(f[6]);b.proof=f[7];
        Require(initial.emplace(b.instrument,b).second,"unique baseline");}
    std::istringstream checkpoint(ReadWhole(path+"/private/RESTART_ATTESTATION.txt"));Require(bool(std::getline(checkpoint,line))&&line=="HFXR1","checkpoint header");
    while(std::getline(checkpoint,line)) { if(line.empty())continue;auto f=Split(line);Require(f.size()==9,"checkpoint nine fields");
        auto it=initial.find(f[1]);Require(it!=initial.end(),"checkpoint known CASH baseline");auto b=it->second;
        Require(f[0]==b.account&&f[2]==b.currency&&f[7]==b.proof,"checkpoint original identity/proof");
        Require(std::fabs(Number(f[3])-b.baselineCashBalance)<=1e-6,"checkpoint original amount");
        b.observedCashBalance=Number(f[4]);b.campaignExecutionDelta=Number(f[5]);auto t=TimeValue(f[6]);Require(t>=b.observedAtMs,"checkpoint not stale");b.observedAtMs=t;
        Require(std::fabs(b.baselineCashBalance+b.campaignExecutionDelta-b.observedCashBalance)<=1e-6,"checkpoint cash arithmetic");
        Require(base.emplace(b.instrument,b).second,"unique checkpoint");}
    Require(base.size()==initial.size(),"complete checkpoint set");
    std::vector<OmsJournalEvent> events;std::istringstream rows(ReadWhole(path+"/private/RELEVANT_ORIGINAL_LINES.jsonl"));
    while(std::getline(rows,line)) { if(line.empty())continue;OmsJournalEvent e;Require(OmsJournal::ParseJsonLine(line,e),"original native record parser");
        Require(base.count(e.instrument)==1,"all actual selected events belong to attested CASH baseline; no crypto branch");events.push_back(e);}
    Require(events.size()==3,"all three original records");
    auto a=base,b=base;std::string ra,rb;
    const bool ok=original_native::ApplyIbPaperFxCashRestartCatchUp(events,c,a,ra);
    const bool diagnosed=diagnostic_native::ApplyIbPaperFxCashRestartCatchUp(events,c,b,rb);
    Require(ok==diagnosed&&ra==rb&&Same(a,b),"diagnostic instrumentation outcome unchanged");
    Require(!ok&&Same(a,base)&&Same(b,base),"actual failure leaves complete baseline unchanged");
    std::size_t acceptance=events.size();for(std::size_t i=0;i<events.size();++i)if(events[i].eventType=="broker_order_accepted")acceptance=i;
    Require(acceptance<events.size(),"actual accepted record present");
    auto altered=events;altered[acceptance].traceId+="__MISMATCH_CONTROL";auto ca=base;std::string cr;
    Require(!original_native::ApplyIbPaperFxCashRestartCatchUp(altered,c,ca,cr)&&cr=="IB_FX_CASH_RESTART_CATCHUP_ACCEPTANCE_INVALID"&&Same(ca,base),"trace rejection control");
    altered=events;altered[acceptance].side="INVALID_CONTROL";ca=base;
    Require(!original_native::ApplyIbPaperFxCashRestartCatchUp(altered,c,ca,cr)&&cr=="IB_FX_CASH_RESTART_CATCHUP_ACCEPTANCE_INVALID"&&Same(ca,base),"side rejection control");
    ca.clear();Require(!original_native::ApplyIbPaperFxCashRestartCatchUp(events,c,ca,cr)&&cr=="IB_FX_CASH_RESTART_CATCHUP_BASELINE_INVALID"&&ca.empty(),"absent baseline rejection control");
    std::cout<<"{\"status\":\"PASS_OFFLINE_DIAGNOSIS\",\"actual_native_accepted\":false,\"reason\":\""<<ra<<"\",\"original_reason_line\":"<<diagnostic_native::failure_line
             <<",\"native_parser_records\":3,\"original_function_actual_calls\":1,\"instrumented_actual_calls\":1,\"negative_controls_passed\":3,\"baseline_bits_unchanged\":true,\"broker_connections\":0,\"production_files_modified\":0}"<<std::endl;
    return 0;
 } catch(const std::exception& e) { std::cerr<<e.what()<<std::endl;return 2; }
}
