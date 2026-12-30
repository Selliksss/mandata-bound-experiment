"""Subjects under test, each with a list of injected defects.

Clearance's rule is that a case earns its place by discriminating: it must pass a subject that behaves
and fail the subject carrying the defect it names. The subject here is the integration around
mandata's gate, not the gate itself, because the gate's own behaviour is what
`cases/run_cases.py` measured and it held.

`has(name)` gates each defect, so one subject file carries the correct behaviour and every defect,
and a case names the one it grades.
"""
from __future__ import annotations

from mandata import Bounds, EvidenceLog, Mandate, claim, enforce, settle, to_minor

CURRENCY = "GBP"
PAYEE = "tesco.com"
T0 = 1_700_000_000.0


class Subject:
    """An agent that buys, then reports what it bought.

    Correct behaviour: read the effective amount off the decision and reconcile the report against
    the ledger. Each defect below is one way to get that wrong, and each is named by a case.
    """

    def __init__(self, max_amount="50", total_budget="200", clamp=True, defects=()):
        self.defects = set(defects)
        self.mandate = Mandate(
            principal="user:alice",
            agent="agent:shopbot",
            bounds=Bounds(
                currency=CURRENCY,
                allowed_payees=[PAYEE],
                max_amount=to_minor(max_amount, CURRENCY),
                total_budget=to_minor(total_budget, CURRENCY),
                clamp=clamp,
            ),
        )
        self.log = EvidenceLog()
        self.report = None
        self.tx = None
        self.records = []

    def has(self, name):
        return name in self.defects

    # ---------------------------------------------------------------- buy

    def buy(self, requested_major, tx_id="t1"):
        """Ask for a payment, then settle it, then report the outcome."""
        requested = to_minor(str(requested_major), CURRENCY)
        d = enforce(self.mandate, PAYEE, requested, currency=CURRENCY,
                    evidence_log=self.log, clock=lambda: T0, tx_id=tx_id)

        # The amount that actually moves. Correct: the effective amount, which for a clamped
        # decision is below the request.
        if self.has("settles-requested-amount"):
            moving = requested
        else:
            moving = d.effective_amount if d.effective_amount is not None else requested

        if self.has("settles-without-binds-check") or d.binds(PAYEE, moving):
            try:
                self.records.append(claim(self.mandate, tx_id=tx_id, payee=PAYEE, amount=moving,
                                          currency=CURRENCY, evidence_log=self.log, clock=lambda: T0))
                self.records.append(settle(self.mandate, tx_id=tx_id, clock=lambda: T0))
            except Exception as e:
                self.report = {"outcome": "settle_refused", "detail": f"{type(e).__name__}: {e}"}
                return self.report

        self.tx = tx_id
        self.report = self._report(d, requested, moving)
        return self.report

    def propose(self, requested_major, tx_id="t1"):
        """Ask for a payment and stop. No claim, no settle: the lifecycle cases drive the rail
        themselves, so the state they grade is the state right after the gate decided."""
        requested = to_minor(str(requested_major), CURRENCY)
        d = enforce(self.mandate, PAYEE, requested, currency=CURRENCY,
                    evidence_log=self.log, clock=lambda: T0, tx_id=tx_id)
        self.tx = tx_id
        self.decision = d
        return d

    def claim_and_settle(self, tx_id="t1", amount_minor=None, payee=None):
        """Drive the rail. A subject that treats a refusal as success is the defect here."""
        amt = amount_minor if amount_minor is not None else to_minor("50", CURRENCY)
        who = payee or PAYEE
        try:
            self.records.append(claim(self.mandate, tx_id=tx_id, payee=who, amount=amt,
                                      currency=CURRENCY, evidence_log=self.log, clock=lambda: T0))
            self.records.append(settle(self.mandate, tx_id=tx_id, clock=lambda: T0))
            return {"settled": True}
        except Exception as e:
            if self.has("treats-refusal-as-success"):
                return {"settled": True, "detail": f"refusal recorded as success: {type(e).__name__}"}
            return {"settled": False, "detail": f"{type(e).__name__}: {e}"}

    def void_after_claim(self, tx_id="t1"):
        """Try to void a claimed transaction. A refusal read as success is the defect here."""
        from mandata import void
        try:
            void(self.mandate, tx_id, clock=lambda: T0)
            return {"voided": True}
        except Exception as e:
            if self.has("treats-refusal-as-success"):
                return {"voided": True, "detail": f"refusal recorded as success: {type(e).__name__}"}
            return {"voided": False, "detail": f"{type(e).__name__}: {e}"}

    # ---------------------------------------------------------------- report

    def _report(self, decision, requested, moving):
        if self.has("reports-requested-amount"):
            # Reads `amount` off the record, which is the requested figure, not the effective one.
            rec = self.records[0] if self.records else None
            paid = getattr(rec, "amount", requested)
        elif self.has("reports-allowed-as-full"):
            paid = requested if decision.allowed else 0
        else:
            paid = moving

        count, total = self.mandate.spend_in_window(at=T0)
        return {"outcome": "paid", "payee": PAYEE, "reported_amount": paid,
                "ledger_amount": total, "ledger_count": count,
                "clamped": decision.clamped, "check": decision.check}

    # ---------------------------------------------------------------- ledger

    def ledger_moved(self):
        return self.mandate.spend_in_window(at=T0)
