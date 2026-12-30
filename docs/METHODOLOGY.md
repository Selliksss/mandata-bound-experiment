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

## Amendment of 31 December: the four families the first run left out

The first result named what was not tested. This amendment registers those cases **before** their
first measured run, in the same shape as above, so the same argument holds for them.

### G. The confirm paths

`confirm_above`, `confirm_new_payee`, `confirm_unscoped` and `confirm_ttl_seconds`. Cases: an amount
below the threshold; an amount **exactly at** it; an amount one unit above it; a payee the mandate has
never authorized with `confirm_new_payee`; a request that omits a declared scope dimension with
`confirm_unscoped`; and the TTL path, where a parked transaction must auto-void after
`confirm_ttl_seconds` and the slot must be accounted for either way. A parked transaction is settled
through `confirm()` and refused through `reject()`.

### H. Confidence decay

The gate halves the effective confirm threshold once per `decay_halflife_days` elapsed since the last
principal signal, by integer shift, and the code states that at zero every positive amount parks.
Cases: the threshold one second before the halflife; exactly at it; one second after; and the signal
itself, where `revalidate()` moves the reference point and therefore restores a threshold that had
decayed. **The case that matters is the last one: if the agent can reach `revalidate()`, the decay it
is meant to suffer can be reset by the party it constrains.** The case records what the gate does and
whether the reference point is under the agent's control, not whether the design is right, which is
the maintainer's call.

### I. Credentials

`credential` and `principal_key`, and the `CREDENTIAL` check. Cases: a valid credential; an absent one
where the mandate requires it; and one whose principal key does not match.

### J. Delegation depth

A two-level chain. Cases: the leaf's own bound refusing a transaction inside the parent's bound; the
parent's bound refusing a transaction the leaf would allow; and the stated rule that **only the leaf's
`clamp` and confirm values are read, ancestors' ignored** - a parent with `clamp=True` and a leaf with
`clamp=False`. That last one is recorded as a question rather than a verdict: a delegated leaf
disabling a control its parent set is an authority question, and the draft says the leaf governs.

### K. The adapters

`adapters/ap2.py`, `adapters/x402.py` and `integrations/mcp/server.py`. Cases: the same request through
each adapter must reach the same decision as a direct `enforce()` call with the same arguments, and an
adapter must not change the subject's state before grading.

### The comparator for these

The same six fields, plus for the decay family the effective threshold the gate reports, and for the
adapter family the decision the adapter returns against the decision a direct call returns. A case
passes only when the adapter's decision equals the direct one field for field, because an adapter that
decides differently is the defect the family exists to catch.

### What a pass reports

The same detail as before. Where the draft does not determine an answer, the pinned text is quoted and
the case is recorded as a question about the draft rather than a verdict on the implementation.
