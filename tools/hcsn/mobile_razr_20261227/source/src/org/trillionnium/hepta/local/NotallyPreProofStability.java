package org.trillionnium.hepta.local;

import android.os.SystemClock;

/** A read-only preflight; it is never an ownership proof or an input grant. */
final class NotallyPreProofStability {
    private NotallyPreProofStability() {}

    interface Probe extends AutoCloseable {
        boolean same(Probe other);
        void close();
    }
    interface Port {
        long now();
        void requireCurrent() throws Exception;
        void pause(long millis) throws Exception;
        Probe read(long originalDeadline) throws Exception;
    }

    static boolean eligible(boolean image, boolean preparation, String code,
            boolean grant, boolean localWrite, boolean forbidden, boolean created,
            int actions, boolean titleTyped, boolean bodyTyped, boolean left,
            boolean reopened, boolean supported) {
        return !image && !preparation && "GENERAL_APP_CAPTURE".equals(code)
                && grant && localWrite && !forbidden && created && actions == 1
                && !titleTyped && !bodyTyped && !left && !reopened && supported;
    }

    static void beforeFirstOwnershipRead(final GeneralAppSession.Run run,
            GeneralAppObservation.Graph first, final long deadline,
            final GeneralAppObservation.GraphReadRecovery recovery,
            boolean image, boolean preparation, String code) throws Exception {
        if (image || preparation || !"GENERAL_APP_CAPTURE".equals(code)
                || run.notallyWriteGrant == null || run.notes == null) return;
        GeneralAppNotes.Progress p = run.notes;
        if (!eligible(image, preparation, code, true, p.localWrite, p.writeForbidden,
                p.created, run.actions, p.titleTyped, p.bodyTyped, p.leftEditor,
                p.reopenAccepted, GeneralAppNotallyNotes.supports(run.resource.target()))) return;
        need(first != null && !first.closed && first.run == run
                && recovery != null && recovery.deadline == deadline, "CUSTODY");
        final GeneralAppNotallyWriteTool.Grant grant = run.notallyWriteGrant;
        requireStable(new Port() {
            public long now() { return SystemClock.elapsedRealtime(); }
            public void requireCurrent() throws Exception {
                need(run.notallyWriteGrant == grant, "GRANT_CHANGED");
                run.requireCurrent();
                run.resource.requireReadActive();
                grant.requireCurrent();
            }
            public void pause(long millis) throws Exception { Thread.sleep(millis); }
            public Probe read(long originalDeadline) throws Exception {
                need(originalDeadline == deadline, "DEADLINE_CHANGED");
                return new GraphProbe(GeneralAppObservation.Graph.readCapture(run, deadline, recovery), true);
            }
        }, new GraphProbe(first, false), deadline);
    }

    static void requireStable(Port port, Probe first, long originalDeadline) throws Exception {
        need(port != null && first != null, "MISSING_FIRST_GRAPH");
        port.requireCurrent();
        long began = port.now();
        GeneralAppObservation.requireGraphReadBudget(began, originalDeadline, false);
        long pause = Math.min(125L, Math.max(0L, originalDeadline - began - 1001L));
        if (pause > 0L) port.pause(pause);
        long after = port.now();
        need(after >= began, "CLOCK_CHANGED");
        port.requireCurrent();
        GeneralAppObservation.requireGraphReadBudget(after, originalDeadline, false);
        Probe second = port.read(originalDeadline);
        need(second != null, "MISSING_SECOND_GRAPH");
        try {
            port.requireCurrent();
            long completed = port.now();
            need(completed >= after, "CLOCK_CHANGED");
            GeneralAppObservation.requireGraphReadBudget(completed, originalDeadline, false);
            if (!first.same(second)) {
                throw new GeneralAppObservation.StaleFrame("GENERAL_APP_NOTALLY_PRE_PROOF_GRAPH_CHANGED");
            }
        } finally {
            second.close();
        }
    }

    private static final class GraphProbe implements Probe {
        private final GeneralAppObservation.Graph graph;
        private final boolean owned;
        GraphProbe(GeneralAppObservation.Graph graph, boolean owned) {
            need(graph != null, "MISSING_GRAPH");
            this.graph = graph;
            this.owned = owned;
        }
        public boolean same(Probe other) {
            if (!(other instanceof GraphProbe)) return false;
            GeneralAppObservation.Graph right = ((GraphProbe) other).graph;
            return !graph.closed && !right.closed && graph.run == right.run
                    && graph.sha256 != null && graph.sha256.equals(right.sha256)
                    && graph.window.same(right.window);
        }
        public void close() { if (owned) graph.close(); }
    }

    private static void need(boolean ok, String code) {
        if (!ok) throw new IllegalStateException("GENERAL_APP_NOTALLY_PRE_PROOF_" + code);
    }
}
