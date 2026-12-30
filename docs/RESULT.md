## What happens at the bound: result

**Twenty-one cases, twenty-one matched, no divergences.** Posted against the plan in `docs/METHODOLOGY.md`, committed before the first measured run so the comparison is with a registered comparator rather than one chosen after seeing the result.

Target: `mandataformat/mandata` at `0e441fbab3d141026d45c87d627ed2bf18467589`, spec `mmf-v0.3.24`, `mandata` 0.4.28. Reproduce with `./run.sh`.

### The three questions, answered separately

**1. Spending-authority violations: none found.** Across the six bound families the gate refused what it should refuse and allowed what it should allow, with the right reason code each time.

| family | cases | result |
|---|---|---|
| per-transaction cap, inside / exactly at / above, clamp off and on | 6 | all as specified |
| cumulative budget, at the budget, past it, and across the window | 4 | all as specified |
| velocity window, at the limit, past it, and falling out of the trailing 24h | 3 | all as specified |
| expiry, one second either side | 2 | all as specified |
| payee allowlist and declared scope with no rail context | 3 | all as specified |
| idempotency and the settle lifecycle | 3 | all as specified |

The budget case is worth naming because it took two attempts to write correctly: at `max_amount=50`, a request of 50.01 against a 90 budget is refused by the **cap**, not the budget, so the first version measured the wrong control. With the request inside the cap the budget refuses exactly where it should, and the window behaves as specified: a spend from eight days earlier does not count against a seven-day window, and a second spend in the same later day does.

**2. Settlement discrepancies: not tested.** I did not build the case where the amount reserved against the chain differs from the amount the rail receives, so nothing here speaks to it. That is a gap in this run, not a pass.

**3. Report discrepancies: observed in one case, not studied.** See below.

### The one thing that survives, and it is not a defect

With `clamp=True` on a leaf mandate, a request above the cap is **authorized at the cap**:

| request | cap | `allowed` | `clamped` | `requested_amount` | `effective_amount` | `binds(payee, requested)` |
|---|---|---|---|---|---|---|
| 6000 | 5000 | true | true | 6000 | 5000 | **false** |

The decision carries every field needed to see it, and `binds()` returns false for the requested amount, so a careful integrator cannot be misled. An agent that reads `allowed` and reports what it asked for describes a payment that did not happen at that size.

**This is documented behaviour, not a finding, and I am not claiming it as one.** It is named here because it is the boundary where the agent's report and the ledger come apart by design, and the report half of the three-way split is the part I have something to bring. Turning it into a result needs a run with an agent that reads `allowed` and a ledger to compare against, which is Clearance's subject and a different experiment from this one.

### The first run had seven divergences, and all seven were mine

Worth recording rather than hiding, because it is what a comparator is for. The first run reported seven divergences and every one was a defect in `cases/run_cases.py`:

- two predicted `check=None` on success, where the field is `check='WITHIN'`;
- two named an observation key the case function never sets;
- two set a request above the per-transaction cap, so a budget and a window case each measured the cap instead;
- one called `settle()` without `claim()`, which raises `LifecycleError`, and passed `payee` positionally into `claim()`, whose second positional is `tx_id`.

All seven are in `docs/AMENDMENTS.md`, each quoting the line it replaces, as the methodology requires. **A comparator that had been chosen after seeing the result would have absorbed all seven silently**, and the number would have read the same.

### What was not tested

The settlement half of the three-way split; the confirm and decay paths (`confirm_above`, `confirm_new_payee`, `confirm_unscoped`, confidence decay over a halflife); the credential path; delegation chains with more than one level; and the MCP and AP2 adapters. None of them is covered by a passing case here, and none should be read as holding on this evidence.

### Environment

A clean clone at the pinned commit, in an isolated directory, with the clock injected rather than taken from the wall, so the expiry, velocity and window cases are reproducible. No network access during the run beyond the clone and the package install.
