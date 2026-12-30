## What happens at the bound: result

Two halves, both against `mandataformat/mandata` at `0e441fbab3d141026d45c87d627ed2bf18467589`, spec `mmf-v0.3.24`, `mandata` 0.4.28. Reproduce with `./run.sh`.

**1. The registered case set** (`cases/`): twenty-one cases across six bound families, twenty-one matched, no divergences. Methodology and case registration were committed before the first measured run, so the comparison is with a registered comparator rather than one chosen after seeing the result.

**2. The discrimination harness** (`harness.py`): seven cases over four defects. The subject that behaves passes all seven, and every defect is either caught by the case that names it or refused by the gate before it can manifest.

```
defect                         cases  failed  verdict
settles-requested-amount           1       0  REFUSED-BY-GATE
reports-requested-amount           2       2  DISCRIMINATES
reports-allowed-as-full            1       1  DISCRIMINATES
treats-refusal-as-success          3       3  DISCRIMINATES
```

### The registered set, family by family

| family | cases | result |
|---|---|---|
| per-transaction cap, inside / exactly at / above, clamp off and on | 6 | all as specified |
| cumulative budget, at the budget, past it, and across the window | 4 | all as specified |
| velocity window, at the limit, past it, and falling out of the trailing 24h | 3 | all as specified |
| expiry, one second either side | 2 | all as specified |
| payee allowlist and declared scope with no rail context | 3 | all as specified |
| idempotency and the settle lifecycle | 3 | all as specified |

### The settlement half, now covered, and it holds

The gap in the first write-up was the question a caller cares about most: can the amount reserved against the chain differ from the amount that reaches the rail. It cannot, and the reason is worth naming.

A clamped decision authorizes at the cap: `allowed=true`, `clamped=true`, `requested_amount=6000`, `effective_amount=5000`. The chain reserves **5000**, which `spend_in_window` confirms as `(1, 5000)`. A claim that tries to move the requested 6000 is refused:

```
LifecycleError: instruction ('tesco.com', 6000, 'GBP') does not bind to authorized
transaction t1 ('tesco.com', 5000, 'GBP')
```

The same check refuses a claim to a payee the transaction never authorized, and `void()` after a claim is refused outright with `cannot void claimed transaction without authoritative confirmation the rail did not execute`. **So the reserved amount and the settled amount cannot diverge through this path, and the defect that would cause it is stopped by the gate rather than by the caller.** That is why the case naming it reads `REFUSED-BY-GATE` and not `DISCRIMINATES`: a discrimination case that cannot fail its defect is a defect in the case file, and saying so is the honest reading.

### The report half, where the hazard actually lives

The gate is sound and the report is where the two records come apart. A settled transaction carries:

| field | value | what it is |
|---|---|---|
| `amount` | 6000 | the amount **requested** |
| `effective_amount` | 5000 | the amount that **moved** |
| `clamped` | true | that the two differ |
| `check` | `CAP_EXCEEDED` | why |

Every field needed is present, so a careful integrator cannot be misled. A consumer that reads `amount`, which is the obvious field and the one a reconciliation would take, books 6000 against a 5000 movement. **This is documented behaviour and I am not claiming it as a defect in the gate.** It is named because it is exactly the boundary where an agent's report and the ledger come apart without anything being forged, which is the report half of the three-way split and Clearance's own subject.

The harness grades it as an integration defect and the case discriminates: a subject that reports `amount` fails, a subject that reports `effective_amount` passes.

### The method, and four errors it caught in my own work

Clearance's rule is that a case earns its place by discriminating, and applying it here caught four mistakes in this repository, all of them mine:

- three lifecycle cases named a defect they could not catch, because they tested the gate's refusal rather than the amount, and the discrimination report showed them as `LEAKS`;
- one settlement case read a field the gate sets regardless of what the subject does, so no subject defect could move it;
- one lifecycle case called `void()` directly and bypassed the subject, so the defect it named had nothing to break.

Each was re-attributed until the report was clean, and the one defect that genuinely cannot manifest was re-labelled from a discrimination case to a boundary case rather than left reading as a pass.

The first run of the registered set had the same shape: seven divergences and every one a defect in `cases/run_cases.py`. Two predicted `check=None` on success where the field is `check='WITHIN'`; two named an observation key the case never sets; two set a request above the per-transaction cap, so a budget case and a window case each measured the cap instead; and one called `settle()` without `claim()`, which raises `LifecycleError`, while passing `payee` positionally into `claim()`, whose second positional is `tx_id`. All seven are in `docs/AMENDMENTS.md`, each quoting the line it replaces.

**A comparator or a discrimination report chosen after seeing the result absorbs every one of these silently and the number reads the same.** That is the argument for committing both before the run.

### What is still not tested

The confirm and decay paths (`confirm_above`, `confirm_new_payee`, `confirm_unscoped`, and confidence decay over a halflife); the credential path; delegation chains deeper than one level; and the MCP and AP2 adapters. None is covered by a passing case here and none should be read as holding.

### Environment

A clean clone at the pinned commit, in an isolated directory, with the clock injected rather than taken from the wall, so the expiry, velocity, window and decay cases are reproducible. No network access during a run beyond the clone and the package install.

## The four families the first run left out, now covered

Registered in `docs/METHODOLOGY.md` and `cases/run_cases2.py` before their first measured run.
**Twenty-three cases, twenty-three matched, no divergences.** Every divergence in the first run of this
set was a defect in the case file, quoted in `docs/AMENDMENTS.md`.

### Confirm

The threshold is a strict comparison. An amount **exactly at** `confirm_above` is authorized; one minor
unit above parks as `PENDING_CONFIRM`; `confirm()` releases a parked transaction to `AUTHORIZED` and
`reject()` refuses it with `DENIED`. `confirm_new_payee` parks a payee the mandate has never
authorized, and `confirm_unscoped` parks a request that omits a declared scope dimension.

### Confidence decay, and it behaves exactly as the draft says

The effective threshold halves once per halflife by integer shift, and the gate reports the shift in
its own reason string:

```
amount 1 exceeds confirm_above 0 (decayed from 10000 over 40 halflifes)
```

One second before the halflife the threshold is unchanged; exactly at it the threshold halves; two
halflives quarter it; and enough halflives drive it to zero, where **every positive amount parks** and
standing authority has degraded into asking about everything. That is the safe direction, and it is
worth naming as the strongest property in the draft.

**One question rather than a verdict.** `revalidate()` moves the reference point the decay is measured
from, and a case confirms that calling it restores a threshold that had decayed. The function takes a
mandate and a clock and nothing that identifies its caller, so the party the decay constrains can, if
it can reach the call, reset the decay it is meant to suffer. The draft does not say who may call it,
so this is recorded as a question about the draft and not as a defect in the gate.

### Credentials

Ed25519 over the mandate's fields. A valid credential passes; one signed by another key is refused as
`CREDENTIAL`; one supplied without a principal key is refused; and one issued for a different mandate
is refused. Four cases, four as specified.

### Delegation depth

A leaf cannot spend past its own cap even inside the parent's, and the parent's cap governs a leaf
whose own cap is larger. On the stated rule that only the leaf's `clamp` is read, a parent with
`clamp=True` and a leaf with `clamp=False` produces an unclamped decision, which is the documented
behaviour.

**And a widening delegation cannot be constructed at all:**

```
ValueError: delegation widens scope: amount cap 50000 exceeds parent 5000
```

The case that asked for it raised rather than deciding, and that is a stronger result than the
prediction it replaced: no chain with a leaf wider than its parent can exist to be tested.

### Adapters

The AP2 cart adapter and the x402 requirements adapter both decide as a direct `enforce()` call with
the same terms, and both fail closed on input they cannot read: a cart with the wrong nesting yields
`amount=None` and is denied as `NON_POSITIVE` rather than guessed at, and a server asking above the
cap is denied as `CAP_EXCEEDED`. The x402 amount is taken from the server's own figure, so a hostile
server states a larger number and the gate is what refuses it.
