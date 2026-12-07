"""Merge two v4 state.json files into the first.

Used by the workflow's Save state step when its push is rejected because
another run pushed first. Git can't merge state.json line by line (both runs
rewrite the same keys), so this merges by meaning instead: anything either run
saw counts as seen, keeping the later day.

    python3 merge_state.py state.json ours.json   # writes merged into state.json
"""
import json
import sys


def load(path):
    try:
        with open(path) as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) and d.get("version") == 4 else {}


def latest(a, b):
    out = dict(a)
    for k, t in b.items():
        if k not in out or t > out[k]:
            out[k] = t
    return out


def merge(theirs, ours):
    seen = {}
    for src in set(theirs.get("seen", {})) | set(ours.get("seen", {})):
        seen[src] = latest(theirs.get("seen", {}).get(src, {}),
                           ours.get("seen", {}).get(src, {}))
    return {"version": 4, "seen": seen,
            "roles": latest(theirs.get("roles", {}), ours.get("roles", {})),
            "boards": latest(theirs.get("boards", {}), ours.get("boards", {})),
            "held": held(theirs.get("held", []), ours.get("held", []))}


def held(theirs, ours):
    """Listings waiting for quiet hours to end. Union by listing, but one
    run's held list can't tell sent from never-held, so a row the other run
    already sent may be sent twice; that beats dropping one."""
    out, keys = [], set()
    for h in list(theirs) + list(ours):
        k = (h.get("src"), h.get("sk"))
        if k not in keys:
            keys.add(k)
            out.append(h)
    return out


def main(target, other):
    theirs, ours = load(target), load(other)
    if not ours:              # our copy is unreadable: keep what's pushed
        return
    merged = merge(theirs, ours) if theirs else ours
    with open(target, "w") as f:
        json.dump(merged, f, indent=0, sort_keys=True)


def merge_listings(target, other):
    """listings.json: union of both runs' open roles. One the other run
    closed comes back until the next run closes it again."""
    def get(p):
        try:
            with open(p) as f:
                return (json.load(f) or {}).get("listings") or {}
        except (OSError, ValueError, AttributeError):
            return {}
    merged = get(target)
    merged.update(get(other))
    with open(target, "w") as f:
        json.dump({"version": 1, "listings": merged}, f, indent=0,
                  sort_keys=True, ensure_ascii=False)


if __name__ == "__main__":
    if sys.argv[1] == "--listings":
        merge_listings(sys.argv[2], sys.argv[3])
    else:
        main(sys.argv[1], sys.argv[2])
