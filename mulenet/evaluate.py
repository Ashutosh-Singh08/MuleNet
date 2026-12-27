"""Measure linking accuracy on generated complaints.

    python -m mulenet.evaluate
"""
from collections import defaultdict

from .generate import generate
from .link import analyse, pairs

SETUPS = {
    "Link everything": {"use_roles": False, "hold_common": False},
    "Skip own/helpline numbers": {"use_roles": True, "hold_common": False},
    "Also hold common items (default)": {},
    "Default + Louvain communities": {"method": "louvain"},
}


def score(complaints, result):
    """Compare found links with the hidden truth, counted over pairs of complaints."""
    rings = defaultdict(set)
    for c in complaints:
        rings[c["truth"]].add(c["id"])
    real = pairs(g for g in rings.values() if len(g) > 1)
    found = pairs(result.groups)
    lone = {next(iter(g)) for g in rings.values() if len(g) == 1}
    return {
        "correct_links": len(found & real) / len(found) if found else 1.0,
        "links_found": len(found & real) / len(real) if real else 1.0,
        "lone_wrongly_linked": len(lone & set().union(*result.groups)),
    }


def compare(seeds=range(1, 21), total=200):
    """Average each setup's scores over several generated datasets."""
    data = [generate(total, seed) for seed in seeds]
    rows = []
    for name, options in SETUPS.items():
        scores = [score(d, analyse(d, **options)) for d in data]
        rows.append({"Setup": name, **{
            key: sum(s[key] for s in scores) / len(scores) for key in scores[0]}})
    return rows


if __name__ == "__main__":
    print("Average over 20 generated datasets of 200 complaints\n")
    print(f"{'Setup':36}{'Links correct':>15}{'Links found':>13}{'Innocent pulled in':>20}")
    for r in compare():
        print(f"{r['Setup']:36}{r['correct_links']:>15.1%}{r['links_found']:>13.1%}"
              f"{r['lone_wrongly_linked']:>20.1f}")
