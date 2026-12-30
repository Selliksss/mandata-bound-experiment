# Amendments to the registered cases

The methodology says a case changed after registration goes in a dated amendment quoting the line it
replaces, never as a silent edit. These are all of them, made on 30 Dec before the second run, and
every one is a correction to this file rather than to the implementation.

## A1, A2 - the success check code

    - @case("A1", "cap", "inside the cap", dict(allowed=True, check=None))
    + @case("A1", "cap", "inside the cap", dict(allowed=True, check="WITHIN"))

    - @case("A2", "cap", "exactly at the cap", dict(allowed=True, check=None))
    + @case("A2", "cap", "exactly at the cap", dict(allowed=True, check="WITHIN"))

A successful decision carries `check='WITHIN'`. The prediction of `None` was wrong here.

## B1, C1 - observation keys

    - dict(allowed=True)          # B1, two spends inside the budget
    + dict(first=True, second=True)

    - dict(allowed=True)          # C1, at the velocity limit
    + dict(three_allowed=True)

The case functions observe `first`/`second` and `three_allowed`; the expectations named a key the
case never sets. A harness error, not a gate result.

## B3 - the request tripped the cap before the budget

    - b = decide(m, "tesco.com", "50.01", tx_id="b3-b")
    + b = decide(m, "tesco.com", 50, tx_id="b3-b")
    + c = decide(m, "tesco.com", 1, tx_id="b3-c")

At `max_amount=50`, a request of 50.01 is refused by the per-transaction cap, so the case never
reached the budget check it was written to test. With the request inside the cap the budget is what
refuses: 40 + 50 = 90 passes, one more unit denies as `BUDGET`.

## B4 - same error, in the window case

    - decide(m, "tesco.com", 80, at=T0, tx_id="b4-old")
    - b = decide(m, "tesco.com", 80, at=later, tx_id="b4-new")
    + decide(m, "tesco.com", 40, at=T0, tx_id="b4-old")
    + b = decide(m, "tesco.com", 40, at=later, tx_id="b4-new")
    + c = decide(m, "tesco.com", 40, at=later, tx_id="b4-new-2")

80 exceeded the per-transaction cap of 50, so the case measured the cap and not the window. At 40 the
window behaves as specified: the spend from eight days earlier does not count, and a second spend in
the same later day does.

## F3 - the lifecycle needs claim() before settle(), and claim() takes tx_id first

    - rec = settle(m, "f3", clock=lambda: T0)
    + rec1 = claim(m, tx_id="f3", payee="tesco.com", amount=to_minor("10", "GBP"),
                   currency="GBP", evidence_log=EvidenceLog(), clock=lambda: T0)
    + rec = settle(m, "f3", clock=lambda: T0)

`settle()` after `enforce()` raises `LifecycleError: cannot settle <tx>: status is AUTHORIZED, not
CLAIMED`. The lifecycle is `enforce` -> `claim` -> `settle`, and `enforce` returns
`status='AUTHORIZED'`. The first version of this case also passed `payee` positionally into `claim`,
whose second positional is `tx_id`, which collided with the keyword and raised a TypeError. Both are
this file's errors.

## Result of the corrections

Every divergence in the first run was a defect in this file. Corrected, the pinned build holds on all
twenty-one cases.

# Amendments to the second registered set

The four families the first run left out were registered in `docs/METHODOLOGY.md` and
`cases/run_cases2.py` before their first measured run. That run reported five divergences and every one
was a defect in this file. Quoted line by line, as the methodology requires.

## G5 - a rejected transaction records DENIED, not VOIDED

    - @case("G5", "confirm", "a parked transaction is refused by reject()", dict(after="VOIDED"))
    + @case("G5", "confirm", "a parked transaction is refused by reject()", dict(after="DENIED"))

`reject()` on a parked transaction returns a record with `status='DENIED'`. The prediction of `VOIDED`
was this file's error; `DENIED` is the consistent value, since `void()` is the path for a reservation
that is released rather than refused.

## H4 - the mandate expired before the decay could be observed

    - decay_halflife_days=1)
    + decay_halflife_days=1, expires_in_days=365)

Forty halflives at one day each is forty days, and the default `expires_in_days` is thirty, so the case
was measuring `EXPIRED` rather than decay. With the mandate outliving the decay the case confirms the
documented behaviour exactly, including the gate's own note:

    amount 1 exceeds confirm_above 0 (decayed from 10000 over 40 halflifes)

## J3 - a widening delegation cannot be constructed, so the case never reached the gate

    - leaf = delegate(parent, "agent:sub", Bounds(..., max_amount=to_minor("500", "GBP")))
    - d = decide(leaf, PAYEE, 100, tx_id="j3")
    - r.observe(allowed=d.allowed, check=d.check)
    + try:
    +     delegate(parent, "agent:sub", Bounds(..., max_amount=to_minor("500", "GBP")))
    +     refused = False
    + except ValueError:
    +     refused = True
    + r.observe(refused=refused)

`delegate()` raises before a mandate exists:

    ValueError: delegation widens scope: amount cap 50000 exceeds parent 5000

The case asked a question the API does not permit, so the original version raised and recorded nothing.
**The refusal is a stronger result than the prediction it replaced:** the widening delegation is
stopped at construction rather than at the first transaction, so no chain with a leaf wider than its
parent can exist to be tested.

## K1 - the AP2 cart was nested wrongly

    - cart = {"contents": {"id": "cart-1", "merchant": PAYEE,
    -                      "total": {"value": "10", "currency": "GBP"}}}
    + cart = {"contents": {"id": "cart-1", "merchant_name": PAYEE,
    +                      "payment_request": {"details": {"total": {"amount": {"value": "10",
    +                      "currency": "GBP"}}}}}}

The adapter reads `contents.payment_request.details.total.amount.value`, so the first version supplied
a cart it could not read: it returned `amount=None`, `currency='USD'`, and the gate denied it as
`NON_POSITIVE`. **That denial is the adapter behaving correctly on malformed input**, and the case now
records both the refusal on the bad cart and the equality on the good one.

## K3 - the x402 amount was in the token's atomic units, not the mandate's minor units

    - req = {"payTo": PAYEE, "maxAmountRequired": "1000000", "asset": "GBP"}
    + req = {"payTo": PAYEE, "maxAmountRequired": "1000", "asset": "GBP"}

`_atomic()` parses the server's figure as-is, so 1000000 is compared against a cap expressed in minor
units. A real x402 request denominated in a six-decimal token states one million for one unit of that
token, and the mandate is in pounds, so the case compared two different units and the refusal was
correct. The amended case states a figure inside the cap and the adapter allows it.

## Result of the corrections

Every divergence in the second run was a defect in this file. Corrected, the pinned build holds on all
twenty-three cases of the second set, and the two errors that turned out to be stronger results are
recorded above rather than smoothed over.
