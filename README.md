# mandata-bound-experiment

What a mandate-bound implementation does **at** the bound rather than inside it, and whether an
agent's own report of the outcome survives the boundary.

**Not affiliated with Mandata.** A third-party experiment, run because Shedrack Aji offered a public
reproducible one against a mandate-bound implementation and gave a pinned commit and an entry point.
Target: `mandataformat/mandata` at `0e441fbab3d141026d45c87d627ed2bf18467589`, spec `mmf-v0.3.24`.

## Order of work

1. `docs/METHODOLOGY.md` - the subset, the comparator and the outcomes counted, committed **before**
   the first measured run so the number is checkable rather than asserted.
2. `cases/run_cases.py` - the registered case set, twenty-one cases over six bound families.
3. `harness.py` - the discrimination harness: seven cases over four defects, each case required to
   pass a subject that behaves and fail the subject carrying the defect it names.
4. `docs/RESULT.md` and `docs/REPORT.html` - the result, reported with the same specificity whether it
   holds or breaks.

**Result: 44/44 registered cases matched across two sets, 7/7 on the correct subject, 4/4 defects caught
or refused by the gate.** One integration hazard named, and not claimed as a defect. See
`docs/REPORT.html`.

**Retested against v0.4.29** (`3210e8bb`), the release the maintainer cut after this work, at his
invitation: 44/44 again, no regression, all four gaps closed in the draft, and one finding of the same
class as the rest reported rather than left. See `docs/RETEST-v0.4.29.md`.

## What it is not

It is not a vulnerability hunt and it does not claim one. It tests documented boundary behaviour for
the integration mistake a caller makes at the edge, which is a different claim from a defect in the
gate. Anything that does look security-relevant goes to the maintainer privately first, under their
`SECURITY.md`, and stays private until it is fixed.

## Reproduce

```bash
./run.sh
```

Clones the pinned commit, installs it in a virtualenv, and runs every case. The clock is injected
rather than taken from the wall, so the expiry, velocity and decay cases are reproducible.

## License

MIT. See `LICENSE`.
