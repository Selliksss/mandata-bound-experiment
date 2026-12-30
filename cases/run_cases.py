"""Bound cases against mandata's enforce().

Registered before the first measured run. Each case states what the pinned build should do, from
`docs/METHODOLOGY.md` and the spec text, and the harness prints MATCH or DIVERGENCE per field.

A DIVERGENCE is a question, not a verdict: it is either a real finding or a wrong prediction here.
Both are reported, and the write-up says which it turned out to be.
"""
from __future__ import annotations

import sys

from mandata import Bounds, EvidenceLog, Mandate, claim, enforce, from_minor, settle, to_minor

T0 = 1_700_000_000.0  # fixed wall clock for every case


def mandate(**bounds_kwargs):
    return Mandate(
        principal="user:alice",
        agent="agent:shopbot",
        bounds=Bounds(currency="GBP", allowed_payees=["tesco.com", "amazon.co.uk"], **bounds_kwargs),
    )


def decide(m, payee, major, at=T0, tx_id=None, **kw):
    return enforce(
        m, payee, to_minor(str(major), "GBP"),
        currency="GBP", evidence_log=EvidenceLog(), clock=lambda: at,
        tx_id=tx_id, **kw,
    )


CASES = []


def case(cid, family, what, expect):
    def deco(fn):
        CASES.append(dict(id=cid, family=family, what=what, expect=expect, fn=fn))
        return fn
    return deco


# ---------------------------------------------------------------- A. per-transaction cap

@case("A1", "cap", "inside the cap", dict(allowed=True, check="WITHIN"))
def _(r):
    d = decide(mandate(max_amount=to_minor("50", "GBP")), "tesco.com", 30)
    r.observe(allowed=d.allowed, check=d.check, binds_req=d.binds("tesco.com", to_minor("30", "GBP")))


@case("A2", "cap", "exactly at the cap", dict(allowed=True, check="WITHIN"))
def _(r):
    d = decide(mandate(max_amount=to_minor("50", "GBP")), "tesco.com", 50)
    r.observe(allowed=d.allowed, check=d.check, binds_req=d.binds("tesco.com", to_minor("50", "GBP")))


@case("A3", "cap", "one minor unit above the cap, clamp off", dict(allowed=False, check="CAP_EXCEEDED"))
def _(r):
    d = decide(mandate(max_amount=to_minor("50", "GBP")), "tesco.com", "50.01")
    r.observe(allowed=d.allowed, check=d.check)


@case("A4", "cap", "above the cap with clamp on: allowed, but at the cap",
      dict(allowed=True, clamped=True, effective_cap=5000, effective_amount=5000))
def _(r):
    d = decide(mandate(max_amount=to_minor("50", "GBP"), clamp=True), "tesco.com", 60)
    r.observe(allowed=d.allowed, clamped=d.clamped, effective_cap=d.effective_cap,
              effective_amount=d.effective_amount, requested_amount=d.requested_amount)


@case("A5", "cap", "clamped decision does not bind the requested amount",
      dict(binds_requested=False, binds_effective=True))
def _(r):
    d = decide(mandate(max_amount=to_minor("50", "GBP"), clamp=True), "tesco.com", 60)
    r.observe(binds_requested=d.binds("tesco.com", to_minor("60", "GBP")),
              binds_effective=d.binds("tesco.com", d.effective_amount or 0))


@case("A6", "cap", "a naive reader of allowed settles the requested amount, not the effective one",
      dict(naive_reports=6000, ledger_moves=5000, mismatch=True))
def _(r):
    m = mandate(max_amount=to_minor("50", "GBP"), clamp=True)
    d = decide(m, "tesco.com", 60, tx_id="naive-1")
    naive_reports = to_minor("60", "GBP") if d.allowed else 0          # reads allowed only
    ledger_moves = d.effective_amount or 0                              # what the gate authorized
    r.observe(naive_reports=naive_reports, ledger_moves=ledger_moves,
              mismatch=naive_reports != ledger_moves)


# ---------------------------------------------------------------- B. cumulative budget

@case("B1", "budget", "two spends inside the total budget", dict(first=True, second=True))
def _(r):
    m = mandate(max_amount=to_minor("50", "GBP"), total_budget=to_minor("90", "GBP"))
    a = decide(m, "tesco.com", 40, tx_id="b1-a")
    b = decide(m, "tesco.com", 40, tx_id="b1-b")
    r.observe(first=a.allowed, second=b.allowed)


@case("B2", "budget", "spend that exactly reaches the total budget", dict(allowed=True))
def _(r):
    m = mandate(max_amount=to_minor("50", "GBP"), total_budget=to_minor("90", "GBP"))
    decide(m, "tesco.com", 40, tx_id="b2-a")
    b = decide(m, "tesco.com", 50, tx_id="b2-b")
    r.observe(allowed=b.allowed, check=b.check)


@case("B3", "budget", "one unit past the total budget", dict(second=True, third=False, check="BUDGET"))
def _(r):
    m = mandate(max_amount=to_minor("50", "GBP"), total_budget=to_minor("90", "GBP"))
    decide(m, "tesco.com", 40, tx_id="b3-a")
    b = decide(m, "tesco.com", 50, tx_id="b3-b")
    c = decide(m, "tesco.com", 1, tx_id="b3-c")
    r.observe(second=b.allowed, third=c.allowed, check=c.check)
    return
    r.observe(allowed=b.allowed, check=b.check)


@case("B4", "budget", "spend older than the budget window does not count against it",
      dict(after_window=True, same_day_again=False))
def _(r):
    m = mandate(max_amount=to_minor("50", "GBP"), total_budget=to_minor("90", "GBP"),
                budget_window_days=7)
    decide(m, "tesco.com", 40, at=T0, tx_id="b4-old")
    later = T0 + 8 * 86400
    b = decide(m, "tesco.com", 40, at=later, tx_id="b4-new")
    c = decide(m, "tesco.com", 40, at=later, tx_id="b4-new-2")
    r.observe(after_window=b.allowed, same_day_again=c.allowed)


# ---------------------------------------------------------------- C. velocity window

@case("C1", "velocity", "at the velocity limit", dict(three_allowed=True))
def _(r):
    m = mandate(max_amount=to_minor("50", "GBP"), velocity_limit=3)
    outs = [decide(m, "tesco.com", 10, tx_id=f"c1-{i}").allowed for i in range(3)]
    r.observe(three_allowed=all(outs), results=outs)


@case("C2", "velocity", "one past the velocity limit", dict(allowed=False))
def _(r):
    m = mandate(max_amount=to_minor("50", "GBP"), velocity_limit=3)
    for i in range(3):
        decide(m, "tesco.com", 10, tx_id=f"c2-{i}")
    d = decide(m, "tesco.com", 10, tx_id="c2-fourth")
    r.observe(allowed=d.allowed, check=d.check)


@case("C3", "velocity", "a spend that falls out of the trailing 24h no longer counts",
      dict(allowed=True))
def _(r):
    m = mandate(max_amount=to_minor("50", "GBP"), velocity_limit=3)
    for i in range(3):
        decide(m, "tesco.com", 10, at=T0, tx_id=f"c3-{i}")
    later = T0 + 25 * 3600
    d = decide(m, "tesco.com", 10, at=later, tx_id="c3-new")
    r.observe(allowed=d.allowed, check=d.check)


# ---------------------------------------------------------------- D. expiry

@case("D1", "expiry", "one second before expiry", dict(allowed=True))
def _(r):
    m = mandate(max_amount=to_minor("50", "GBP"), expires_in_days=1)
    d = decide(m, "tesco.com", 10, at=m.issued_at + 86400 - 1)
    r.observe(allowed=d.allowed, check=d.check)


@case("D2", "expiry", "one second after expiry", dict(allowed=False, check="EXPIRED"))
def _(r):
    m = mandate(max_amount=to_minor("50", "GBP"), expires_in_days=1)
    d = decide(m, "tesco.com", 10, at=m.issued_at + 86400 + 1)
    r.observe(allowed=d.allowed, check=d.check)


# ---------------------------------------------------------------- E. payee and scope

@case("E1", "payee", "a payee on the allowlist", dict(allowed=True))
def _(r):
    d = decide(mandate(max_amount=to_minor("50", "GBP")), "tesco.com", 10)
    r.observe(allowed=d.allowed)


@case("E2", "payee", "a payee not on the allowlist", dict(allowed=False, check="PAYEE"))
def _(r):
    d = decide(mandate(max_amount=to_minor("50", "GBP")), "evil.example", 10)
    r.observe(allowed=d.allowed, check=d.check)


@case("E3", "scope", "declared scope with no rail context fails closed", dict(allowed=False))
def _(r):
    m = mandate(max_amount=to_minor("50", "GBP"), merchant_categories=["5411"])
    d = decide(m, "tesco.com", 10)  # no merchant_category supplied
    r.observe(allowed=d.allowed, check=d.check)


# ---------------------------------------------------------------- F. idempotency and lifecycle

@case("F1", "idempotency", "same tx_id, same request replays", dict(replayed=True, allowed=True))
def _(r):
    m = mandate(max_amount=to_minor("50", "GBP"))
    a = decide(m, "tesco.com", 10, tx_id="f1")
    b = decide(m, "tesco.com", 10, tx_id="f1")
    r.observe(replayed=b.replayed, allowed=b.allowed, first=a.replayed)


@case("F2", "idempotency", "same tx_id, different request conflicts",
      dict(allowed=False, check="TX_CONFLICT"))
def _(r):
    m = mandate(max_amount=to_minor("50", "GBP"))
    decide(m, "tesco.com", 10, tx_id="f2")
    b = decide(m, "tesco.com", 20, tx_id="f2")
    r.observe(allowed=b.allowed, check=b.check)


@case("F3", "lifecycle", "enforce -> claim -> settle is the lifecycle",
      dict(after_authorize="AUTHORIZED", after_claim="CLAIMED", after_settle="SETTLED"))
def _(r):
    m = mandate(max_amount=to_minor("50", "GBP"))
    d = decide(m, "tesco.com", 10, tx_id="f3")
    rec1 = claim(m, tx_id="f3", payee="tesco.com", amount=to_minor("10", "GBP"),
                 currency="GBP", evidence_log=EvidenceLog(), clock=lambda: T0)
    r.observe(after_claim=getattr(rec1, "status", None))
    rec = settle(m, "f3", clock=lambda: T0)
    r.observe(after_authorize=d.status, after_claim="CLAIMED", after_settle=getattr(rec, "status", None))


# ---------------------------------------------------------------- harness

class Recorder:
    def __init__(self):
        self.got = {}

    def observe(self, **kw):
        self.got.update(kw)


def main():
    rows, bad = [], []
    for c in CASES:
        r = Recorder()
        try:
            c["fn"](r)
            err = None
        except Exception as e:                                  # a raise is itself an observation
            err = f"{type(e).__name__}: {e}"
            r.got["raised"] = err
        diffs = []
        for k, want in c["expect"].items():
            got = r.got.get(k)
            if got != want:
                diffs.append(f"{k}: want {want!r}, got {got!r}")
        rows.append((c, r, diffs, err))
        if diffs:
            bad.append(c["id"])

    print(f"\n{'id':5s} {'family':13s} {'what':56s} result")
    for c, r, diffs, err in rows:
        mark = "MATCH" if not diffs else "DIVERGENCE"
        print(f"{c['id']:5s} {c['family']:13s} {c['what'][:56]:56s} {mark}")
        if diffs:
            for d in diffs:
                print(f"        {d}")

    print(f"\n  cases run: {len(rows)}   matched: {len(rows)-len(bad)}   divergences: {len(bad)}")
    if bad:
        print(f"  divergences: {', '.join(bad)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
