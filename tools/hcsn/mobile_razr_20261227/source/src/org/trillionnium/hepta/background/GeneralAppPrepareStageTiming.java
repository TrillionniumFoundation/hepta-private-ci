package org.trillionnium.hepta.background;

import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Bounded diagnostics for the first General/public prepare; never admission evidence. */
final class GeneralAppPrepareStageTiming {
    static final int LIMIT = 24;
    private String request, phase;
    private Thread thread;
    private long started, deadline, last, phaseStarted, ended;
    private boolean active, failed, clockInvalid;
    private int omitted;
    private final List<Map<String,Object>> rows = new ArrayList<Map<String,Object>>();

    static GeneralAppPrepareStageTiming create() {
        try { return new GeneralAppPrepareStageTiming(); }
        catch (Throwable unavailable) { return null; }
    }
    synchronized void begin(boolean selected, String requestId, long until, long now) {
        try {
            if (!selected || request != null) return;
            if (requestId == null || !requestId.matches("[A-Za-z0-9_-]{1,96}") || now < 0 || until <= 0) return;
            request = requestId; thread = Thread.currentThread();
            started = last = phaseStarted = now; deadline = until; active = true;
        } catch (Throwable ignored) { /* Observation cannot change the original request. */ }
    }
    synchronized void phase(String value, long now) {
        try {
            if (!active || Thread.currentThread() != thread) return;
            if (value == null || !value.matches("[A-Z_]{1,64}")) return;
            if (!clock(now)) return;
            if (phase != null) append(now);
            phase = value; phaseStarted = now; last = now;
        } catch (Throwable ignored) { /* No admission or cleanup authority. */ }
    }
    synchronized void failure(long now) {
        try {
            if (!active || Thread.currentThread() != thread) return;
            failed = true; finish(now);
        } catch (Throwable ignored) { }
    }
    synchronized void finish(String requestId, long now) {
        try {
            if (!active || !request.equals(requestId) || Thread.currentThread() != thread) return;
            finish(now);
        } catch (Throwable ignored) { }
    }
    private void finish(long now) {
        if (!clock(now)) return;
        if (phase != null) append(now);
        ended = last = now; active = false;
    }
    private boolean clock(long now) {
        if (now < last || now < started) {
            clockInvalid = true; ended = last; active = false; return false;
        }
        last = now; return true;
    }
    private void append(long now) {
        if (rows.size() >= LIMIT) { omitted++; return; }
        Map<String,Object> row = new LinkedHashMap<String,Object>();
        row.put("phase", phase);
        row.put("started_elapsed_ms", phaseStarted);
        row.put("ended_elapsed_ms", now);
        rows.add(Collections.unmodifiableMap(row));
    }
    synchronized Map<String,Object> evidence() {
        try {
            if (request == null) return Collections.emptyMap();
            Map<String,Object> out = new LinkedHashMap<String,Object>();
            out.put("schema", "hepta.general-prepare-stage-timing.v1");
            out.put("started_elapsed_ms", started);
            out.put("original_request_deadline_elapsed_ms", deadline);
            out.put("last_observed_elapsed_ms", active ? last : ended);
            out.put("active_sample_pending", active);
            out.put("frozen_at_first_operation_failure", failed);
            out.put("clock_invalid", clockInvalid);
            out.put("sample_limit", LIMIT);
            out.put("omitted_completed_stages", omitted);
            out.put("samples", Collections.unmodifiableList(new ArrayList<Map<String,Object>>(rows)));
            out.put("diagnostics_grant_authority", false);
            out.put("changes_deadline_or_freshness", false);
            return Collections.unmodifiableMap(out);
        } catch (Throwable unavailable) { return Collections.emptyMap(); }
    }
}
