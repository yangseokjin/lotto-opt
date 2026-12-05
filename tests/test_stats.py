import numpy as np

from lotto_opt import stats
from lotto_opt.constraints.set_level import group_combos


def test_groups_partition_all_numbers(cfg_and_analysis):
    cfg, a = cfg_and_analysis()
    assert (len(a.hot), len(a.warm), len(a.cold)) == (14, 17, 14)
    assert sorted(a.hot + a.warm + a.cold) == list(range(1, 46))
    assert a.top == a.hot[:5]
    assert (a.first, a.last) == (1144, 1243)
    assert a.carry == [9, 18, 24, 38, 43, 44]


def test_ranking_tie_break(draws, cfg_and_analysis):
    """가중치 동률이면 최근 10회 출현 많은 순 → 최근 출현 회차 최신 순 → 번호 오름차순."""
    cfg, a = cfg_and_analysis()
    window = draws[-100:]
    recent = {n: sum(n in d["numbers"] for d in window[-10:]) for n in range(1, 46)}
    for x, y in zip(a.rank, a.rank[1:]):
        assert a.weight[x] >= a.weight[y]
        if a.weight[x] == a.weight[y]:
            assert (recent[x], a.last_seen[x], -x) > (recent[y], a.last_seen[y], -y)


def test_mean_reversion_weight_mode(cfg_and_analysis):
    _, forced = cfg_and_analysis("to_be")
    _, weighted = cfg_and_analysis("to_be", rules__mean_reversion={"mode": "weight", "candidates": 5, "bonus": 0.2})
    for n in weighted.long_absent:
        assert abs(weighted.weight[n] - forced.weight[n] - 0.2) < 1e-9
    assert set(forced.long_absent) <= set(forced.cold)


AUTO = {f"targets__{name}": "auto" for name in ("odd_even", "low_high", "carry", "group_mix", "sum_bins")}
EXACT = {f"targets__{name}": "exact" for name in ("odd_even", "low_high", "carry", "group_mix", "sum_bins")}


def _check_distributions(cfg, a):
    T = a.targets
    for name in ("odd_even", "low_high", "carry", "group_mix", "sum_bins"):
        assert abs(sum(T[name].values()) - 1) < 1e-9, name
    lo, hi = cfg["rules"]["carry_over"]["per_set"]
    assert set(T["carry"]) == set(range(lo, hi + 1))
    assert set(T["group_mix"]) == set(group_combos(cfg["rules"]["group_mix"]))
    bins = sorted(T["sum_bins"])
    assert bins[0][0] == cfg["rules"]["sum_range"][0] and bins[-1][1] == cfg["rules"]["sum_range"][1]
    assert all(b[1] + 1 == c[0] for b, c in zip(bins, bins[1:]))  # 빈틈·겹침 없는 구간


def test_auto_targets_are_distributions(cfg_and_analysis):
    _check_distributions(*cfg_and_analysis(**AUTO))


def test_exact_targets_are_distributions(cfg_and_analysis):
    _check_distributions(*cfg_and_analysis(**EXACT))


def test_presets_use_exact_targets_and_no_group_mix_target(cfg_and_analysis):
    """v0.4: 기본 목표는 이론값이고, 세트 구성(Hot-Warm-Cold) 비율 목표는 두지 않는다 (범위 규칙은 유지)."""
    for preset in ("to_be", "spread"):
        cfg, a = cfg_and_analysis(preset)
        assert a.targets["group_mix"] is None
        assert cfg["rules"]["group_mix"]["hot"] == [2, 4]
        assert a.targets["odd_even"] == stats.exact_targets("odd_even")
        assert a.targets["low_high"] == stats.exact_targets("low_high")
        assert abs(sum(a.targets["carry"].values()) - 1) < 1e-9 and set(a.targets["carry"]) == {0, 1, 2}


def test_exact_targets_match_brute_force():
    """이론 분포를 가능한 추첨 결과 8,145,060개를 직접 세어 확인한다."""
    from lotto_opt import odds
    d = odds.all_draws()
    n = len(d)
    odd = np.bitwise_count(d & np.uint64(sum(1 << (k - 1) for k in range(1, 46, 2))))
    low = np.bitwise_count(d & np.uint64(sum(1 << (k - 1) for k in range(1, 23))))
    carry = np.bitwise_count(d & np.uint64(sum(1 << (k - 1) for k in (3, 11, 19, 27, 35, 43))))
    for name, counts, buckets in (("odd_even", odd, stats.OE_BUCKETS), ("low_high", low, stats.LH_BUCKETS)):
        for key, ks in buckets.items():
            assert abs(stats.exact_targets(name)[key] - np.isin(counts, ks).sum() / n) < 1e-12, (name, key)
    for k, p in stats.exact_targets("carry").items():
        assert abs(p - (carry == k).sum() / n) < 1e-12
    # 그룹 구성: 번호 1~14 를 Hot, 15~31 을 Warm 이라 치고 센다
    hot = np.bitwise_count(d & np.uint64(sum(1 << (k - 1) for k in range(1, 15))))
    warm = np.bitwise_count(d & np.uint64(sum(1 << (k - 1) for k in range(15, 32))))
    gm = stats.exact_targets("group_mix", (14, 17, 14))
    assert abs(sum(gm.values()) - 1) < 1e-12
    for combo in ((2, 2, 2), (4, 1, 1), (0, 3, 3)):
        assert abs(gm[combo] - ((hot == combo[0]) & (warm == combo[1])).sum() / n) < 1e-12
    assert abs(sum(k[0] * p for k, p in gm.items()) - 6 * 14 / 45) < 1e-12  # 회차당 Hot 평균 1.867개


def test_exact_sum_bins_split_all_combinations_evenly():
    bins = stats.exact_targets("sum_bins", sum_range=[100, 175])
    assert list(bins) == [(100, 118), (119, 132), (133, 144), (145, 157), (158, 175)]
    assert all(0.19 < p < 0.22 for p in bins.values())
    counts = stats._sum_counts()
    assert sum(counts.values()) == stats.TOTAL and min(counts) == 21 and max(counts) == 255
    assert counts[21] == 1 and counts[22] == 1 and counts[23] == 2  # 1+2+3+4+5+6, …+7, (…+8 | 1,2,3,4,6,7)


def test_spec_targets_switch(cfg_and_analysis):
    _, a = cfg_and_analysis(targets__odd_even="spec", targets__low_high="spec", targets__carry="spec")
    assert a.targets["odd_even"] == stats.SPEC_TARGETS["odd_even"]
    assert a.targets["low_high"] == stats.SPEC_TARGETS["low_high"]
    assert a.targets["carry"] == stats.SPEC_TARGETS["carry"]
    _, auto = cfg_and_analysis(**AUTO)
    assert auto.targets["odd_even"] == auto.observed["odd_even"]


def test_explicit_group_mix_target(cfg_and_analysis):
    _, a = cfg_and_analysis(targets__group_mix={"2-3-1": 1, "3-2-1": 1})
    assert a.targets["group_mix"][(2, 3, 1)] == 0.5
    assert a.targets["group_mix"][(2, 2, 2)] == 0
