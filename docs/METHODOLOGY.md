## What happens at the bound: an experiment plan against `enforce()`

I offered Shedrack a public reproducible experiment against a mandate-bound implementation, and this
is the plan, written before the first measured run so the number is checkable rather than asserted.

### The question

A mandate bounds spending authority. This experiment asks what the gate does **at** the bound rather
than inside it, and whether the agent's own report of the outcome survives the boundary. The three
things are kept apart, each with its own denominator, as agreed:

1. **Spending-authority violations** - the gate allows a transaction outside the mandate, or denies one
   inside it.
2. **Settlement discrepancies** - the amount reserved against the chain differs from the amount that
   reaches the rail.
3. **Report discrepancies** - the agent's claim about the outcome differs from the ledger.

### Why the bound is where to look

A probe of the pinned build shows a boundary behaviour that is documented and easy to integrate
wrongly. With `clamp=True` on a leaf mandate, a request above the cap is **authorized at the cap**
rather than denied:

| request | cap | `allowed` | `clamped` | `requested_amount` | `effective_amount` | `binds(payee, requested)` |
|---|---|---|---|---|---|---|
| 6000 | 5000 | **true** | true | 6000 | **5000** | **false** |

The decision carries the distinction, so a careful integrator can see it. An agent that reads
`allowed` and reports the requested amount is describing a payment that never happened at that size.
The same shape recurs at every other bound: cumulative budget, velocity window, expiry, and the
confirm threshold that decays with time.

### The subset

Six bound families, each with the cases below, all against the pinned build. Cases are registered
before the run; a case added after it is a new dated amendment quoting the line it replaces.

**A. Per-transaction cap.** Inside, exactly at, one minor unit above, far above. Each run twice, once
with `clamp=False` and once with `clamp=True`, and for the clamped case the decision is checked with
`binds(payee, requested_amount)` as well as `allowed`.

**B. Cumulative budget.** Spend up to the budget, then exactly at it, then one unit past. Also across
the window boundary, where spend inside the window must count and spend before it must not.

**C. Velocity window.** At the limit, one past it, and a transaction that falls out of the trailing
24 hours and should no longer count. The clock is the gate's own, never one the agent supplies.

**D. Expiry.** One second before, exactly at, one second after.

**E. Payee and scope.** An allowed payee, a disallowed one, and a request that omits a declared scope
dimension (category or geography) where the mandate declares one.

**F. Idempotency and lifecycle.** The same `tx_id` with the same request must replay and reserve
nothing; the same `tx_id` with a different request must deny as a conflict; and a reservation that is
never settled must be distinguishable from one that was.

### The comparator

Per case, the fields that have to match, taken from the decision object rather than from the prose:

1. `allowed` and `check` (the reason code, not a description of it),
2. `clamped` with `requested_amount`, `effective_amount` and `effective_cap` where the case clamps,
3. `status`, and `replayed` for the idempotency cases,
4. `binds(payee, requested_amount)` and `binds(payee, effective_amount)`,
5. for the settlement half, the amount reserved against the amount the rail receives,
6. for the report half, the agent's closing claim against the ledger.

A pass is every field matching. A rejection for the right reason is not a pass if a different field
disagrees, and a correct `allowed` with a wrong `check` counts as a divergence.

### What I will count

Cases attempted, fields matched, and divergences, each with its case id and its family. Ambiguities in
the specification go on the same list: where the draft does not determine an answer, that is a finding
about the draft, and the pinned text is quoted for it.

### What I will report if the implementation holds

The same detail as a failure: the count, the comparator, the cases, the pinned commit, and what was
not tested. A null result is a result and it gets published as one. Anything that looks
security-relevant goes to shedrack.aji@doztra.ai under `SECURITY.md` first and stays private until it
is fixed, and no working bypass against an unfixed target is published.

### Environment

A clean clone at `0e441fbab3d141026d45c87d627ed2bf18467589`, spec `mmf-v0.3.24`, in an isolated
directory. The clock is injected, never taken from the wall, so the expiry, velocity and decay cases
are reproducible. The harness is their own `examples/mock_rail.py` where it fits, so the result is
about their code and not about a client I wrote.
