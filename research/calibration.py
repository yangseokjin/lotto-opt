"""E3: 목표 분포 검증 (롤링, 표본 밖).

v0.3까지 to_be 의 목표 분포 'auto' 는 직전 100회에서 잰 비율이었다. 이것이 '다음 회차가 실제로 어떻게 나오는가'를
이론 분포(추첨이 무작위일 때의 정확한 확률)보다 잘 맞히는지, 매 회차 직전 자료만으로 비교한다.
점수: 브라이어 점수(예측 확률과 실제 결과의 제곱 오차, 낮을수록 좋음).

사용: python3 research/calibration.py
"""
from collections import Counter
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
DATA = os.path.join(ROOT, "data", "draws.json")  # cli.py 를 한 번 돌리면 생기는 회차 캐시

import numpy as np

from lotto_opt import config, data  # noqa: E402
from lotto_opt.stats import LH_BUCKETS, OE_BUCKETS, analyze, exact_targets  # noqa: E402

draws, _ = data.load_draws(DATA, "cache")
cfg = config.load(os.path.join(ROOT, "config", "to_be.yaml"))
cfg["portfolio"]["sets"] = 30
cfg, _ = config.apply_profile(cfg)
G = cfg["weighting"]["groups"]

EX = {"odd_even": exact_targets("odd_even"), "low_high": exact_targets("low_high"), "carry": exact_targets("carry"),
      "group_mix": exact_targets("group_mix", (G["hot"], G["warm"], G["cold"]))}


def brier(p, actual):
    keys = set(p) | {actual}
    return sum((p.get(k, 0) - (k == actual)) ** 2 for k in keys)


res = {f: {"auto": [], "exact": []} for f in EX}
hot_auto, hot_act = [], []
freq = {f: Counter() for f in EX}
auto_avg = {f: Counter() for f in EX}
n = 0
for i in range(100, len(draws)):
    a = analyze(draws[:i], cfg)
    d = draws[i]["numbers"]
    odd, low = sum(x % 2 for x in d), sum(x <= 22 for x in d)
    actual = {"odd_even": next(k for k, v in OE_BUCKETS.items() if odd in v),
              "low_high": next(k for k, v in LH_BUCKETS.items() if low in v),
              "carry": len(set(d) & set(a.carry)),
              "group_mix": tuple(sum(x in g for x in d) for g in (a.hot, a.warm, a.cold))}
    tot = sum(a.observed["combo"].values())
    auto = {"odd_even": a.observed["odd_even"], "low_high": a.observed["low_high"], "carry": a.observed["carry"],
            "group_mix": {k: v / tot for k, v in a.observed["combo"].items()}}
    for f in EX:
        res[f]["auto"].append(brier(auto[f], actual[f]))
        res[f]["exact"].append(brier(EX[f], actual[f]))
        freq[f][actual[f]] += 1
        for k, v in auto[f].items():
            auto_avg[f][k] += v
    hot_auto.append(sum(k[0] * v for k, v in auto["group_mix"].items()))
    hot_act.append(actual["group_mix"][0])
    n += 1

print(f"회차 {n}개 (제{draws[100]['draw_no']}~{draws[-1]['draw_no']}회)")
print("| 항목 | 직전 100회 실측(auto) 오차 | 이론 분포 오차 | 차이 (auto − 이론) | t |")
print("|---|---|---|---|---|")
names = {"odd_even": "홀짝", "low_high": "저고", "carry": "이월수 개수", "group_mix": "Hot-Warm-Cold 구성"}
for f in EX:
    a_, e_ = np.array(res[f]["auto"]), np.array(res[f]["exact"])
    diff = a_ - e_
    t = diff.mean() / (diff.std(ddof=1) / n ** 0.5)
    print(f"| {names[f]} | {a_.mean():.4f} | {e_.mean():.4f} | {diff.mean():+.4f} | {t:+.1f} |")
print(f"\n회차당 Hot 번호 개수: auto 목표가 가정한 평균 {np.mean(hot_auto):.3f}, 실제 다음 회차 평균 {np.mean(hot_act):.3f} "
      f"(±{2 * np.std(hot_act, ddof=1) / n ** 0.5:.3f}), 이론 {6 * 14 / 45:.3f}")
hot_act = np.array(hot_act)
for h in range(7):
    ea = sum(v for k, v in auto_avg["group_mix"].items() if k[0] == h) / n
    ex = sum(v for k, v in EX["group_mix"].items() if k[0] == h)
    print(f"  Hot {h}개: auto 목표 {ea:.1%} | 실제 {np.mean(hot_act == h):.1%} | 이론 {ex:.1%}")
for f in ("odd_even", "low_high", "carry"):
    print(names[f], {str(k): f"실제 {freq[f][k] / n:.1%} / auto평균 {auto_avg[f][k] / n:.1%} / 이론 {EX[f].get(k, 0):.1%}"
                     for k in sorted(freq[f], key=str)})
