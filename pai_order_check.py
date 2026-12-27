"""A synthetic illustration for a PAI case study. Python 3.8+, no dependencies.

Keep the first place in the queue even if quantity arrives later.
Use the last known quantity. Omit IDs whose quantity is still unknown.
All three functions run locally. No LLM, network, or file operations.
"""
from itertools import product


def candidate(rows):
    latest = {}
    for key, qty in rows:
        if qty is not None:
            latest[key] = qty
    return list(latest.items())


def revised(rows):
    latest = {}
    for key, qty in rows:
        latest.setdefault(key, None)
        if qty is not None:
            latest[key] = qty
    return [(k, q) for k, q in latest.items() if q is not None]


def reference(rows):
    # Deliberately separate ordering from quantity lookup.
    keys = [key for key, _ in rows]
    out = []
    for k in sorted(set(keys), key=keys.index):
        for key, qty in reversed(rows):
            if key == k and qty is not None:
                out.append((k, qty))
                break
    return out


def run():
    examples = [
        ([("B", 7), ("A", 3)], [("B", 7), ("A", 3)]),
        ([("A", 3), ("A", 5)], [("A", 5)]),
        ([("A", 3), ("B", None), ("A", None)], [("A", 3)]),
    ]
    incident = [("B", None), ("A", 3), ("B", 7), ("A", 5)]
    expected = [("B", 7), ("A", 5)]
    if reference(incident) != expected:
        raise RuntimeError("Reference conflicts with the written example.")
    alphabet = list(product("AB", (None, 3, 5, 7)))
    print("Synthetic queue check | not an LLM benchmark")
    print("Expected:", expected)
    for fn in (candidate, revised):
        passed = sum(fn(rows) == wanted for rows, wanted in examples)
        actual = fn(incident)
        total = sum(q for _, q in actual)
        print(f"{fn.__name__}: examples {passed}/3, result {actual}, total {total}")
        if passed != 3 or total != 12 or (actual == expected) != (fn is revised):
            raise RuntimeError("Unexpected outcome on the fixed examples.")
        errors = count = 0
        for size in range(5):
            for rows in product(alphabet, repeat=size):
                count += 1
                errors += fn(rows) != reference(rows)
        print(f"  Exhaustive check: {errors}/{count} disagree with reference")
        if count != 4681 or (errors == 0) != (fn is revised):
            raise RuntimeError("Unexpected outcome on bounded enumeration.")


if __name__ == "__main__":
    run()
