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
