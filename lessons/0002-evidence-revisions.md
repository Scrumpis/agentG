# 0002: Hash outputs, record revisions for code

- Status: proposed; implemented in candidate 0.2.0.
- Version introduced: candidate 0.2.0, pending maintainer approval.
- Origin: agentG's own 0.2 development state (project lesson L001); not private.
- Failure: evidence that hashed evolving source files became stale after every
  edit. `agentg validate` flagged E002 and E003 within one session.
- Proposed rule: hash produced outputs as evidence artifacts; record the Git
  revision (with a dirty marker) for code; add superseding evidence rather
  than editing or deleting the earlier record.
- Counterexample: a frozen fixture or released script is a legitimate artifact
  to hash, because it must not change.
- Test: `test_superseding_evidence_keeps_history` and
  `test_artifact_hash_drift_detected` in `tests/test_state.py`.
- Baseline comparison: none; deterministic tests only, no behavioral trial.
- Approval: none recorded.
- Propagation: none.
