# Fresh APT Scan Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Refresh APT package indexes before a user-requested search while keeping startup scanning non-privileged.

**Architecture:** Add one fixed root-helper operation that runs only `apt-get update`. The GUI's explicit search runs that operation through Polkit, then the existing APT/Snap/standalone scans; startup keeps the current read-only scan. A failed or cancelled refresh must stop the sequence before stale-index scanning.

**Tech Stack:** Python 3, GTK4/Libadwaita, Polkit, unittest.

**Spec:** [Fresh APT Scan Design](../specs/2026-11-27-apt-index-refresh.md)

## Global Constraints

- Refreshing indexes must never install or upgrade packages.
- Startup scanning must not prompt for administrator authentication.
- Use the existing fixed-operation root helper and Polkit flow.
- A failed/cancelled refresh must not proceed to the regular scan.

## Review Focus

- Helper invoked with the wrong mode: assert the command is exactly an APT index refresh, with no install/upgrade verbs.
- Refresh authorization cancelled: assert no follow-up scans run and the UI reports the authentication failure.
- APT refresh exits unsuccessfully: assert no cached-index scan follows.
- Automatic startup scan: assert it remains unprivileged and does not refresh indexes.
- Successful explicit search: assert refresh precedes the normal APT and user scans.

---

### Task 1: Add a fixed APT refresh operation

**Files:**

- Modify: `ubuntu_update/engine.py`
- Test: `tests/test_engine.py`

**Interfaces:**

- Produce `apt_refresh(session)`, issuing only `apt-get update` and reporting a completed index refresh.
- Accept the helper mode `--refresh`; require root for this operation.

- [x] Add a test proving `apt_refresh` invokes only the index-refresh command.
- [x] Run the focused engine tests and confirm the new test fails first.
- [x] Add the helper operation and root-only mode dispatch.
- [x] Run the focused engine tests and confirm they pass.

### Task 2: Refresh before explicit GUI searches

**Files:**

- Modify: `ubuntu_update/app.py`
- Test: `tests/gui_smoke.py`

**Interfaces:**

- Add a `refresh-scan` action whose command sequence is Polkit helper `--refresh`, `engine.py`, then `user_worker.py`.
- Keep startup action `scan` unchanged.
- Treat both scan actions as candidate discovery in the UI.
- Stop after a failed first command in `refresh-scan`.

- [x] Add smoke assertions for command order and unchanged startup scan.
- [x] Run the GUI smoke test and confirm the new assertions fail first.
- [x] Wire the search button to `refresh-scan`, preserving startup `scan`.
- [x] Stop subsequent commands after refresh failure and handle both scan actions as scans.
- [x] Run the GUI smoke test and confirm it passes.

### Task 3: Document and verify

**Files:**

- Modify: `README.md`
- Verify: full unittest suite and `tests/read_only_check.py`

- [x] Document that explicit search refreshes APT indexes via Polkit and does not install packages.
- [x] Run `PYTHONPATH=. python3 -m unittest discover -s tests -v` (100 tests pass).
- [x] Run `python3 tests/gui_smoke.py`.
- [x] Run `python3 tests/read_only_check.py` to confirm startup/read-only mode remains non-privileged.
- [x] Run `git diff --check`.
