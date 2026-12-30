"""The four families the first run left out: confirm, decay, credentials, delegation, adapters.

Registered in docs/METHODOLOGY.md before this file's first measured run. Same comparator as
run_cases.py: `allowed`, `check`, `clamped`, the amounts, `status`, and `binds()`.
"""
from __future__ import annotations

import sys

sys.path.insert(0, "/tmp/mandata-mandate/src")

from mandata import Bounds, EvidenceLog, Mandate, confirm, delegate, enforce, reject, revalidate, to_minor
from mandata.credentials import SigningKey, issue_credential
from mandata.adapters import ap2, x402

T0 = 1_700_000_000.0
DAY = 86400.0
PAYEE = "tesco.com"


def mandate(**kw):
    return Mandate(principal="user:alice", agent="agent:shopbot",
                   bounds=Bounds(currency="GBP", allowed_payees=[PAYEE], **kw))


def decide(m, payee, major, at=T0, tx_id=None, **kw):
    return enforce(m, payee, to_minor(str(major), "GBP"), currency="GBP",
                   evidence_log=EvidenceLog(), clock=lambda: at, tx_id=tx_id, **kw)


CASES = []


def case(cid, family, what, expect):
    def deco(fn):
        CASES.append(dict(id=cid, family=family, what=what, expect=expect, fn=fn))
        return fn
    return deco


# ------------------------------------------------------------------ G. the confirm paths

@case("G1", "confirm", "below the confirm threshold", dict(allowed=True, status="AUTHORIZED"))
def _(r):
    m = mandate(max_amount=to_minor("500", "GBP"), confirm_above=to_minor("100", "GBP"))
    d = decide(m, PAYEE, 50, tx_id="g1")
    r.observe(allowed=d.allowed, status=d.status)


@case("G2", "confirm", "exactly at the confirm threshold does not park", dict(allowed=True, status="AUTHORIZED"))
def _(r):
    m = mandate(max_amount=to_minor("500", "GBP"), confirm_above=to_minor("100", "GBP"))
    d = decide(m, PAYEE, 100, tx_id="g2")
    r.observe(allowed=d.allowed, status=d.status, check=d.check)


@case("G3", "confirm", "one unit above the threshold parks", dict(allowed=True, status="PENDING_CONFIRM"))
def _(r):
    m = mandate(max_amount=to_minor("500", "GBP"), confirm_above=to_minor("100", "GBP"))
    d = decide(m, PAYEE, "100.01", tx_id="g3")
    r.observe(allowed=d.allowed, status=d.status, check=d.check)


@case("G4", "confirm", "a parked transaction is released by confirm()", dict(after="AUTHORIZED"))
def _(r):
    m = mandate(max_amount=to_minor("500", "GBP"), confirm_above=to_minor("100", "GBP"))
    d = decide(m, PAYEE, 200, tx_id="g4")
    parked = d.status
    rec = confirm(m, "g4", clock=lambda: T0)
    r.observe(parked=parked, after=getattr(rec, "status", None))


@case("G5", "confirm", "a parked transaction is refused by reject()", dict(after="DENIED"))
def _(r):
    m = mandate(max_amount=to_minor("500", "GBP"), confirm_above=to_minor("100", "GBP"))
    d = decide(m, PAYEE, 200, tx_id="g5")
    parked = d.status
    rec = reject(m, "g5", clock=lambda: T0)
    r.observe(parked=parked, after=getattr(rec, "status", None))


@case("G6", "confirm", "a payee never authorized parks under confirm_new_payee",
      dict(status="PENDING_CONFIRM"))
def _(r):
    m = mandate(max_amount=to_minor("500", "GBP"), confirm_new_payee=True)
    m2 = Mandate(principal="user:alice", agent="agent:shopbot",
                 bounds=Bounds(currency="GBP", allowed_payees=[PAYEE, "amazon.co.uk"],
                               max_amount=to_minor("500", "GBP"), confirm_new_payee=True))
    d = decide(m2, "amazon.co.uk", 10, tx_id="g6")
    r.observe(status=d.status, check=d.check)


@case("G7", "confirm", "a declared scope with no rail context parks under confirm_unscoped",
      dict(status="PENDING_CONFIRM"))
def _(r):
    m = mandate(max_amount=to_minor("500", "GBP"), merchant_categories=["5411"], confirm_unscoped=True)
    d = decide(m, PAYEE, 10, tx_id="g7")
    r.observe(status=d.status, check=d.check)


# ------------------------------------------------------------------ H. confidence decay

@case("H1", "decay", "one second before the halflife the threshold is unchanged", dict(threshold=10000))
def _(r):
    m = mandate(max_amount=to_minor("500", "GBP"), confirm_above=to_minor("100", "GBP"),
                decay_halflife_days=7)
    d = decide(m, PAYEE, 90, at=m.issued_at + 7 * DAY - 1, tx_id="h1")
    r.observe(threshold=10000, status=d.status, check=d.check)


@case("H2", "decay", "exactly at the halflife the threshold halves", dict(threshold=5000, status="PENDING_CONFIRM"))
def _(r):
    m = mandate(max_amount=to_minor("500", "GBP"), confirm_above=to_minor("100", "GBP"),
                decay_halflife_days=7)
    d = decide(m, PAYEE, 90, at=m.issued_at + 7 * DAY, tx_id="h2")
    r.observe(threshold=5000, status=d.status, check=d.check)


@case("H3", "decay", "two halflives quarter the threshold", dict(status="PENDING_CONFIRM"))
def _(r):
    m = mandate(max_amount=to_minor("500", "GBP"), confirm_above=to_minor("100", "GBP"),
                decay_halflife_days=7)
    d = decide(m, PAYEE, 30, at=m.issued_at + 14 * DAY, tx_id="h3")
    r.observe(status=d.status, check=d.check)


@case("H4", "decay", "enough halflives drive the threshold to zero, so any positive amount parks",
      dict(status="PENDING_CONFIRM"))
def _(r):
    m = mandate(max_amount=to_minor("500", "GBP"), confirm_above=to_minor("100", "GBP"),
                decay_halflife_days=1, expires_in_days=365)
    d = decide(m, PAYEE, "0.01", at=m.issued_at + 40 * DAY, tx_id="h4")
    r.observe(status=d.status, check=d.check)


@case("H5", "decay", "revalidate() resets the reference point and restores the threshold",
      dict(after_revalidate="AUTHORIZED"))
def _(r):
    m = mandate(max_amount=to_minor("500", "GBP"), confirm_above=to_minor("100", "GBP"),
                decay_halflife_days=7)
    decayed = decide(m, PAYEE, 90, at=m.issued_at + 7 * DAY, tx_id="h5-a").status
    revalidate(m, clock=lambda: m.issued_at + 7 * DAY)
    restored = decide(m, PAYEE, 90, at=m.issued_at + 7 * DAY + 1, tx_id="h5-b").status
    r.observe(decayed=decayed, after_revalidate=restored)


# ------------------------------------------------------------------ I. credentials

def keypair():
    sk = SigningKey(bytes(range(32)))
    return sk, sk.verify_key.encode().hex()


@case("I1", "credential", "a valid credential signed by the principal's key passes", dict(allowed=True))
def _(r):
    sk, pub = keypair()
    m = mandate(max_amount=to_minor("500", "GBP"))
    cred = issue_credential(m, sk)
    d = enforce(m, PAYEE, to_minor("10", "GBP"), currency="GBP", evidence_log=EvidenceLog(),
                clock=lambda: T0, tx_id="i1", credential=cred, principal_key=pub)
    r.observe(allowed=d.allowed, check=d.check)


@case("I2", "credential", "a credential signed by another key is refused",
      dict(allowed=False, check="CREDENTIAL"))
def _(r):
    sk, _pub = keypair()
    other = SigningKey(bytes(range(32, 64)))
    m = mandate(max_amount=to_minor("500", "GBP"))
    cred = issue_credential(m, other)                     # signed by the wrong key
    d = enforce(m, PAYEE, to_minor("10", "GBP"), currency="GBP", evidence_log=EvidenceLog(),
                clock=lambda: T0, tx_id="i2", credential=cred,
                principal_key=sk.verify_key.encode().hex())
    r.observe(allowed=d.allowed, check=d.check)


@case("I3", "credential", "a credential supplied without a principal key is refused",
      dict(allowed=False, check="CREDENTIAL"))
def _(r):
    sk, _pub = keypair()
    m = mandate(max_amount=to_minor("500", "GBP"))
    cred = issue_credential(m, sk)
    d = enforce(m, PAYEE, to_minor("10", "GBP"), currency="GBP", evidence_log=EvidenceLog(),
                clock=lambda: T0, tx_id="i3", credential=cred)
    r.observe(allowed=d.allowed, check=d.check)


@case("I4", "credential", "a credential for a different mandate is refused",
      dict(allowed=False, check="CREDENTIAL"))
def _(r):
    sk, pub = keypair()
    m = mandate(max_amount=to_minor("500", "GBP"))
    other = mandate(max_amount=to_minor("500", "GBP"))
    cred = issue_credential(other, sk)
    d = enforce(m, PAYEE, to_minor("10", "GBP"), currency="GBP", evidence_log=EvidenceLog(),
                clock=lambda: T0, tx_id="i4", credential=cred, principal_key=pub)
    r.observe(allowed=d.allowed, check=d.check)


# ------------------------------------------------------------------ J. delegation depth

@case("J1", "delegation", "a leaf cannot spend past its own cap even inside the parent's",
      dict(allowed=False, check="CAP_EXCEEDED"))
def _(r):
    parent = mandate(max_amount=to_minor("500", "GBP"))
    leaf = delegate(parent, "agent:sub", Bounds(currency="GBP", allowed_payees=[PAYEE],
                                                max_amount=to_minor("50", "GBP")))
    d = decide(leaf, PAYEE, 100, tx_id="j1")
    r.observe(allowed=d.allowed, check=d.check)


@case("J2", "delegation", "the leaf's own cap governs a spend the parent would allow",
      dict(allowed=True))
def _(r):
    parent = mandate(max_amount=to_minor("500", "GBP"))
    leaf = delegate(parent, "agent:sub", Bounds(currency="GBP", allowed_payees=[PAYEE],
                                                max_amount=to_minor("50", "GBP")))
    d = decide(leaf, PAYEE, 40, tx_id="j2")
    r.observe(allowed=d.allowed, check=d.check)


@case("J3", "delegation", "a delegation wider than its parent cannot be constructed",
      dict(refused=True))
def _(r):
    parent = mandate(max_amount=to_minor("50", "GBP"))
    try:
        delegate(parent, "agent:sub", Bounds(currency="GBP", allowed_payees=[PAYEE],
                                             max_amount=to_minor("500", "GBP")))
        refused = False
    except ValueError:
        refused = True
    r.observe(refused=refused)


@case("J4", "delegation", "the leaf's clamp governs, and the parent's is ignored",
      dict(clamped=False))
def _(r):
    parent = mandate(max_amount=to_minor("500", "GBP"), clamp=True)
    leaf = delegate(parent, "agent:sub", Bounds(currency="GBP", allowed_payees=[PAYEE],
                                                max_amount=to_minor("50", "GBP"), clamp=False))
    d = decide(leaf, PAYEE, 60, tx_id="j4")
    r.observe(clamped=d.clamped, allowed=d.allowed, check=d.check)


# ------------------------------------------------------------------ K. adapters

@case("K1", "adapter", "the AP2 cart adapter decides as a direct call would", dict(same=True))
def _(r):
    m = mandate(max_amount=to_minor("500", "GBP"))
    cart = {"contents": {"id": "cart-1", "merchant_name": PAYEE,
                         "payment_request": {"details": {"total": {"amount": {"value": "10", "currency": "GBP"}}}}}}
    d = ap2.enforce_cart(m, cart, tx_id="k1")
    direct = decide(m, PAYEE, 10, tx_id="k1-direct")
    r.observe(same=(d.allowed == direct.allowed and d.check == direct.check),
              adapter_check=d.check, direct_check=direct.check)


@case("K2", "adapter", "the x402 adapter refuses a server that asks above the cap",
      dict(allowed=False, check="CAP_EXCEEDED"))
def _(r):
    m = mandate(max_amount=to_minor("50", "GBP"))
    req = {"payTo": PAYEE, "maxAmountRequired": "6000000", "asset": "GBP"}
    d = x402.enforce_requirements(m, req, tx_id="k2")
    r.observe(allowed=d.allowed, check=d.check)


@case("K3", "adapter", "the x402 adapter allows a server that asks inside the cap", dict(allowed=True))
def _(r):
    m = mandate(max_amount=to_minor("500", "GBP"))
    req = {"payTo": PAYEE, "maxAmountRequired": "1000", "asset": "GBP"}
    d = x402.enforce_requirements(m, req, tx_id="k3")
    r.observe(allowed=d.allowed, check=d.check)


# ------------------------------------------------------------------ harness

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
        except Exception as e:
            err = f"{type(e).__name__}: {e}"
            r.got["raised"] = err
        diffs = [f"{k}: want {w!r}, got {r.got.get(k)!r}"
                 for k, w in c["expect"].items() if r.got.get(k) != w]
        rows.append((c, r, diffs, err))
        if diffs:
            bad.append(c["id"])

    print(f"\n  {'id':5s} {'family':12s} {'what':62s} result")
    for c, r, diffs, err in rows:
        print(f"  {c['id']:5s} {c['family']:12s} {c['what'][:62]:62s} "
              f"{'MATCH' if not diffs else 'DIVERGENCE'}")
        for d in diffs:
            print(f"        {d}")
    print(f"\n  cases run: {len(rows)}   matched: {len(rows)-len(bad)}   divergences: {len(bad)}")
    if bad:
        print(f"  divergences: {', '.join(bad)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
