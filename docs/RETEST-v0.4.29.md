## Retest against v0.4.29

Shedrack Aji addressed the findings and froze a new target, so the same registered case set was run
against it. Both sets were registered before their own first runs and neither was edited for this one.

**Target:** `mandataformat/mandata` at `3210e8bbc3301818f2aba145a2c9ac13d4a6b3d6`, release v0.4.29,
published to GitHub, PyPI and npm on 30 Dec. The previous target was `0e441fba`, v0.4.28.

### The result

**44 cases, 44 matched, no divergences.** No regression: every case that held on v0.4.28 still holds on
v0.4.29, and the four families the first run left out are unaffected by the change.

### What changed, checked in the files rather than taken from the release notes

**PQ trusted-key binding, which was the first gap.** The draft now defines the verifier's expected key,
and two negative vectors cover substitution:
`pq-credential-policy.json` carries **`PQ-K01`** with `{'valid': False, 'reason': 'credential signed by
unexpected pq key'}` and **`PQ-K02`** with `{'valid': False, 'reason': 'credential signed by unexpected
key'}`. The gap was that `expected_pq_public_key` appeared in all seven policy vectors, zero times in
the draft, and no vector exercised a mismatch. All three of those are now false.

**Signed revalidation, which was the one question rather than a defect.** The signature changed:

```
revalidate(mandate, instruction=None, expected_public_key='', evidence_log=None, at=None, clock=...)
sign_revalidation(mandate_id, principal, revalidated_at, instruction_expires_at, seed)
verify_revalidation_signature(instruction, expected_public_key_hex)
```

A new module `src/mandata/revalidation.py` carries the instruction type and the verifier. The question
was that `revalidate()` moved the reference point the confidence decay is measured from and took nothing
that identified its caller, so the party the decay constrains could reset it. It now takes an
instruction and an expected key, which is the fix the question implied. **This is the only place in the
exchange where a question became an API change rather than a documented behaviour.**

**Canonical numbers.** `canonical-number.json` carries **23 vectors**, `CN01` to `CN23`, including
`0.30000000000000004`, `0.3333333333333333` and subnormals down to a 1 followed by ninety-odd zeroes.
The gap was that the rule was defined only for integral values.

**Checkpoint coverage.** `pq-checkpoint-coverage.json` carries one vector, `PQ-E`, whose own note says
each case applies a structured mutation to a pristine hash chain and states the coverage verdict, with
six cases inside it (`PQ-E01` to `PQ-E06`). The chain is real and pinned per-record. The gap was that
the checkpoint was signed but never recomputed.

**And a defect they found while fixing ours.** Their canonicalisation work uncovered a previously
undetected fault in the Python implementation, present from v0.3.0 through v0.4.28, where the host
application's decimal precision could alter canonical representations and break independent
verification. That is a finding about the same class this experiment is about, and it came out of
chasing the third gap.

Their own numbers: Python 413 passed and 3 skipped, TypeScript 150 passed, eight CI checks green.
Declared out of scope: cross-process concurrency, crash consistency, key rotation, the TypeScript
revalidation port, and the remaining PQ groups.

### One finding, and it is in the same class as everything above

`mandata.__version__` returns **`0.4.28`** while `pyproject.toml` declares `0.4.29` and the release tag
is `v0.4.29`:

```
pyproject.toml  version = "0.4.29"
src/mandata/__init__.py  __version__ = "0.4.28"
>>> import mandata; mandata.__version__
'0.4.28'
```

A consumer or a conformance harness that reads the version off the imported package, which is the
obvious way to pin a target, records the previous release while running the new code. This is a record
saying something different from the fact, which is the class the whole exchange is about, so it is
reported rather than left. The code under test is v0.4.29: the clone is at `3210e8bb` and
`PYTHONPATH` points at that tree's `src`, so the 44 passes are against the new implementation and not a
stale install.

### What this does not say

The four families are not re-verified beyond the 44 cases; nothing here covers the vectors they added,
only that the gaps those vectors exist for are now closed in the draft. The areas they declare out of
scope are still out of scope, and the settlement and report halves are unchanged from the earlier
result. A retest is a run of a fixed set against a new target, not a new audit.

### Reproduce

```bash
git clone https://github.com/mandataformat/mandata /tmp/mandata-429
git -C /tmp/mandata-429 checkout 3210e8bbc3301818f2aba145a2c9ac13d4a6b3d6
python3 -m venv /tmp/mandata-429/.venv && . /tmp/mandata-429/.venv/bin/activate
pip install -e /tmp/mandata-429
PYTHONPATH=/tmp/mandata-429/src python cases/run_cases.py
PYTHONPATH=/tmp/mandata-429/src python cases/run_cases2.py
```
