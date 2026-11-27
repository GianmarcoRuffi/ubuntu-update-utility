# Fresh APT Scan Design

## Intent

A user-requested update search should not rely on stale APT package indexes. The initial automatic scan must remain usable without prompting for administrator authentication.

## Approved Approach

Keep startup scanning read-only and based on existing indexes. When the user presses the search button, run a fixed privileged `apt-get update` operation through Polkit, then run the existing APT, Snap, and standalone scans. Refreshing indexes must never install or upgrade packages.

## Failure Behavior

If Polkit authorization is cancelled or the APT refresh fails, do not continue into the follow-up scan using stale APT indexes. Report the failure in the existing operation summary. Existing update/install flows remain unchanged.
