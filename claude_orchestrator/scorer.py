from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

SCORE_FIELDS = ("value", "difficulty", "complexity", "priority")


def calculate_bias(adjustments: list[dict]) -> dict[str, float]:
    sums: dict[str, float] = defaultdict(float)
    counts: dict[str, int] = defaultdict(int)

    for adj in adjustments:
        field = adj["field"]
        offset = adj["user_set"] - adj["ai_proposed"]
        sums[field] += offset
        counts[field] += 1

    return {
        field: sums[field] / counts[field]
        for field in sums
    }


def apply_bias(scores: dict[str, int], bias: dict[str, float]) -> dict[str, int]:
    adjusted = {}
    for field in SCORE_FIELDS:
        raw = scores.get(field, 3)
        offset = bias.get(field, 0.0)
        value = raw + offset
        rounded = int(Decimal(str(value)).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
        adjusted[field] = max(1, min(5, rounded))
    return adjusted
