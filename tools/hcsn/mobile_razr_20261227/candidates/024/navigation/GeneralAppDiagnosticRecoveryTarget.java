package org.trillionnium.hepta.local;

import android.view.View;
import android.widget.Button;

/** Selects only a scroll target for the existing owner confirmation UI. */
final class GeneralAppDiagnosticRecoveryTarget {
    private GeneralAppDiagnosticRecoveryTarget() {}

    static View choose(View diagnostics, boolean mobi048Blocked, Button ownerRecovery) {
        // The diagnostics parent may still be collapsed. revealStartReadiness expands
        // that same parent before requesting the selected child's rectangle.
        // Button clicks and recovery authority remain with the original listener.
        return mobi048Blocked && ownerRecovery != null
                && ownerRecovery.getVisibility() == View.VISIBLE && ownerRecovery.isEnabled()
                ? ownerRecovery : diagnostics;
    }
}
