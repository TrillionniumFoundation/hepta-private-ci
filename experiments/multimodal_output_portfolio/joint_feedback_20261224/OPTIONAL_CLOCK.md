# Timing convention for the extra bits

The 24-model T4 results including all groups are known. No option prices
or option tables have been computed. Make explicit when the price is
taken for each interpretation in OPTIONAL_MOTION.md.

* **Gate** is the actual date-2 decision. Observe the coarse history,
  pay or decline, then possibly see the new bin. Date 2 prices this
  within-date information event using the date-2 parameter. If the fee
  is paid but the model is switched off, information still conditions
  the last-date valuation. The parent prices a coarse gate value.
* **Refined** is the common evaluator of the T4 ablation. It sees the
  refined date-2 history regardless of the exercise decision, and prices
  its continuation conditionally. The coarse gate must still be common
  within every original history. Date 1 aggregates these refined values.
* **Commit** is the actual information set resulting from a contingent
  exercise rule committed to by the parent before date 2. It still uses
  one exercise bit per original date-2 history. The parent prices the
  refined values if the fee is paid and the coarse values if declined.
  This is a different ordering of information, not a second decision
  after seeing an unpurchased signal.

Keep the stated cross-pricing, controls and costs. Report the value of
voluntary suppression separately. Find exercise prices for compulsory
and optional use with both preferences. A cutoff of zero may indicate
no purchase even at zero fee. Report such cases separately. Do not use
the previously closed nine-person group.
