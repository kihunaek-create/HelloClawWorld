from claude_orchestrator.scorer import calculate_bias, apply_bias


def test_calculate_bias_no_adjustments():
    bias = calculate_bias([])
    assert bias == {}


def test_calculate_bias_single_adjustment():
    adjustments = [
        {"field": "difficulty", "ai_proposed": 4, "user_set": 2},
    ]
    bias = calculate_bias(adjustments)
    assert bias["difficulty"] == -2.0


def test_calculate_bias_multiple_adjustments():
    adjustments = [
        {"field": "difficulty", "ai_proposed": 4, "user_set": 2},
        {"field": "difficulty", "ai_proposed": 3, "user_set": 2},
        {"field": "value", "ai_proposed": 3, "user_set": 5},
    ]
    bias = calculate_bias(adjustments)
    assert bias["difficulty"] == -1.5
    assert bias["value"] == 2.0


def test_apply_bias_adjusts_scores():
    scores = {"value": 3, "difficulty": 4, "complexity": 2, "priority": 3}
    bias = {"difficulty": -1.5, "value": 1.0}
    adjusted = apply_bias(scores, bias)
    assert adjusted["difficulty"] == 3
    assert adjusted["value"] == 4
    assert adjusted["complexity"] == 2
    assert adjusted["priority"] == 3


def test_apply_bias_clamps_to_1_5():
    scores = {"value": 1, "difficulty": 5, "complexity": 3, "priority": 3}
    bias = {"value": -2.0, "difficulty": 3.0}
    adjusted = apply_bias(scores, bias)
    assert adjusted["value"] == 1
    assert adjusted["difficulty"] == 5
