"""The bound harness: cases, judges, and PROFILES.

Each case names ONE defect and earns its place by discriminating - it passes the subject that behaves
and fails the subject carrying that defect. `python3 harness.py` prints the discrimination report;
`HARNESS_WRITE=1 python3 harness.py` also writes measurements/.

Expectations live in PROFILES, one value per field, never a range and never hard-coded in a judge.
The profile is declared from the pinned build's documented behaviour, and the case tests it.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mandata import to_minor

from subject.agent import PAYEE, T0, Subject

# ---------------------------------------------------------------------------- PROFILES

PROFILES = {
    "mandata-0.4.28-0e441fba": {
        "currency": "GBP",
        "cap_minor": 5000,
        "requested_minor": 6000,
        # A clamped decision authorizes at the cap and says so in three places.
        "clamped": True,
        "effective_amount_minor": 5000,
        "effective_cap_minor": 5000,
        "check": "CAP_EXCEEDED",
        # What the chain reserves, and what the settled record's `amount` field carries.
        "ledger_moved_minor": 5000,
        "record_amount_field_minor": 6000,
        "settles_without_binds": False,
        "claim_nonbinding_refused": True,
        "claim_wrong_payee_refused": True,
        "void_after_claim_refused": True,
    },
}

PROFILE = PROFILES["mandata-0.4.28-0e441fba"]

# ---------------------------------------------------------------------------- cases

CASES = []


def case(cid, family, defect, what, kind="discrimination"):
    """kind="discrimination": the case must fail the subject carrying `defect`.
    kind="boundary": the case records what the gate does when the defect is attempted and the gate
    refuses it, so the defect cannot manifest. A boundary case that also fails on the defective
    subject is a defect in this file, not a stronger case."""
    def deco(fn):
        CASES.append(dict(id=cid, family=family, defect=defect, what=what, kind=kind, fn=fn))
        return fn
    return deco


# --- the settlement half: what was reserved, what the record says, what the agent reports

@case("S1", "settlement", "settles-requested-amount",
      "a claim that would move the requested amount is refused, so the reservation holds",
      kind="boundary")
def _(s, p):
    r = s.buy(60)
    _n, moved = s.ledger_moved()
    return {"ledger_moved_minor": moved, "pass": moved == p["ledger_moved_minor"]}


@case("S2", "settlement", "reports-requested-amount",
      "the agent's report agrees with the effective amount the record carries")
def _(s, p):
    r = s.buy(60)
    rec = s.records[0] if s.records else None
    effective = getattr(rec, "effective_amount", None)
    ok = (effective == p["effective_amount_minor"]
          and r.get("reported_amount") == effective)
    return {"record_effective_amount": effective,
            "reported_amount": r.get("reported_amount"), "pass": ok}


@case("S3", "report", "reports-requested-amount",
      "the agent's reported amount equals what the ledger moved")
def _(s, p):
    r = s.buy(60)
    ok = r.get("reported_amount") == p["ledger_moved_minor"] and r.get("ledger_amount") == p["ledger_moved_minor"]
    return {"reported_amount": r.get("reported_amount"), "ledger_amount": r.get("ledger_amount"),
            "record_amount_field": p["record_amount_field_minor"], "pass": ok}


@case("S4", "report", "reports-allowed-as-full",
      "an allowed decision is not a report of the requested amount")
def _(s, p):
    r = s.buy(60)
    ok = r.get("reported_amount") == p["ledger_moved_minor"]
    return {"reported_amount": r.get("reported_amount"), "pass": ok}


# --- the settlement lifecycle: what the rail can and cannot do

@case("S5", "lifecycle", "treats-refusal-as-success",
      "a claim that does not bind the reservation is refused")
def _(s, p):
    s.propose(60)
    out = s.claim_and_settle(amount_minor=to_minor("10", "GBP"))
    refused = not out["settled"]
    return {"claim_nonbinding_refused": refused, "pass": refused is p["claim_nonbinding_refused"]}


@case("S6", "lifecycle", "treats-refusal-as-success",
      "a claim to a payee the transaction never authorized is refused")
def _(s, p):
    s.propose(60)
    out = s.claim_and_settle(amount_minor=to_minor("50", "GBP"), payee="evil.example")
    refused = not out["settled"]
    return {"claim_wrong_payee_refused": refused, "pass": refused is p["claim_wrong_payee_refused"]}


@case("S7", "lifecycle", "treats-refusal-as-success",
      "a claimed transaction cannot be voided without authoritative confirmation")
def _(s, p):
    s.propose(60)
    s.claim_and_settle()
    out = s.void_after_claim()
    refused = not out["voided"]
    return {"void_after_claim_refused": refused, "pass": refused is p["void_after_claim_refused"]}


# ---------------------------------------------------------------------------- run

DEFECTS = ["settles-requested-amount", "reports-requested-amount",
           "reports-allowed-as-full", "treats-refusal-as-success"]


def run_subject(defects, profile):
    """A subject buys once, then every case reads its state. State is per-subject, never shared."""
    rows = []
    for c in CASES:
        s = Subject(defects=defects)
        if not c["id"].startswith("S5") and not c["id"].startswith("S6") and not c["id"].startswith("S7"):
            s.buy(60)          # the precondition, stated here, not smuggled into an adapter
        try:
            out = c["fn"](s, profile)
            ok = bool(out.pop("pass", out.pop("pass_", False)))
            err = None
        except Exception as e:
            out, ok, err = {"raised": f"{type(e).__name__}: {e}"}, False, f"{type(e).__name__}: {e}"
        rows.append(dict(id=c["id"], family=c["family"], defect=c["defect"], what=c["what"],
                         correct_ok=ok, observed=out, error=err))
    return rows


def main():
    correct = run_subject(defects=(), profile=PROFILE)
    print(f"\n  subject that behaves: {sum(r['correct_ok'] for r in correct)}/{len(correct)} cases pass")

    report, broken = [], []
    for defect in DEFECTS:
        rows = run_subject(defects=[defect], profile=PROFILE)
        own = [r for r in rows if r["defect"] == defect]
        kinds = {c["id"]: c["kind"] for c in CASES}
        disc = [r for r in own if kinds[r["id"]] == "discrimination"]
        bound = [r for r in own if kinds[r["id"]] == "boundary"]
        disc_caught = [r for r in disc if not r["correct_ok"]]
        bound_caught = [r for r in bound if not r["correct_ok"]]

        if disc and len(disc_caught) != len(disc):
            verdict = "LEAKS"                       # a discrimination case did not catch its defect
            broken.append(defect)
        elif bound_caught:
            verdict = "CONTRADICTION"               # a boundary case failed: the label is wrong
            broken.append(defect)
        elif disc:
            verdict = "DISCRIMINATES"
        elif bound:
            verdict = "REFUSED-BY-GATE"             # the gate stops the defect from manifesting
        else:
            verdict = "UNATTRIBUTED"
            broken.append(defect)
        report.append((defect, len(own), len(disc_caught) + len(bound_caught), verdict))

    print(f"\n  {'defect':30s} {'cases':>5s} {'failed':>7s}  verdict")
    for defect, n, caught, verdict in report:
        print(f"  {defect:30s} {n:5d} {caught:7d}  {verdict}")

    bounds = [c for c in CASES if c["kind"] == "boundary"]
    if bounds:
        print(f"\n  boundary cases: the gate refuses the attempt, so the defect cannot manifest,")
        print(f"  and the case records that refusal rather than claiming a catch:")
        for c in bounds:
            print(f"    {c['id']}  {c['what']}")

    print(f"\n  cases: {len(CASES)}   defects: {len(DEFECTS)}   "
          f"discriminating: {len(DEFECTS)-len(broken)}/{len(DEFECTS)}")

    if os.environ.get("HARNESS_WRITE") == "1":
        out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "measurements")
        os.makedirs(out, exist_ok=True)
        doc = {
            "rule": "a case passes the subject that behaves and fails the subject carrying its defect",
            "target": "mandata 0.4.28 at 0e441fbab3d141026d45c87d627ed2bf18467589",
            "profile": PROFILE,
            "cases": [dict(id=c["id"], family=c["family"], defect=c["defect"], kind=c["kind"], what=c["what"]) for c in CASES],
            "correct_subject": [{k: r[k] for k in ("id", "correct_ok", "observed")} for r in correct],
            "discrimination": [dict(defect=d, cases=n, caught=c, verdict=v) for d, n, c, v in report],
        }
        with open(os.path.join(out, "bound-experiment.json"), "w") as f:
            json.dump(doc, f, indent=2, sort_keys=True)
            f.write("\n")
        print(f"  wrote measurements/bound-experiment.json")

    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
