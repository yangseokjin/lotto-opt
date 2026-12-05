"""E2: '모양' 조건(합계 100~175, 연속수, 구간 분산, AC값, 홀짝·저고 범위)을 지킨 세트가 실제로 더 잘 맞았는가.

무작위 세트 4만 개를 조건을 지킨 것 / 못 지킨 것으로 나누고, 실제 전체 회차에 대입해 3개 이상 맞은 비율을 비교한다.

사용: python3 research/shape_filter.py
"""
import json
import random
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
DATA = os.path.join(ROOT, "data", "draws.json")  # cli.py 를 한 번 돌리면 생기는 회차 캐시

import numpy as np

from lotto_opt import config  # noqa: E402
from lotto_opt.constraints.set_level import ZONES  # noqa: E402

cfg = config.load(os.path.join(ROOT, "config", "to_be.yaml"))
R = cfg["rules"]
ZONE = {n: i for i, z in enumerate(ZONES) for n in z}


def ok(s):
    total = sum(s)
    if not R["sum_range"][0] <= total <= R["sum_range"][1]:
        return False
    pairs, run, best = 0, 1, 1
    for i in range(5):
        if s[i + 1] - s[i] == 1:
            pairs += 1; run += 1; best = max(best, run)
        else:
            run = 1
    if best > R["consecutive"]["max_run"] or pairs > R["consecutive"]["max_pairs"]:
        return False
    zc = [0] * 5
    for n in s:
        zc[ZONE[n]] += 1
    if max(zc) > R["zones"]["max_per_zone"] or sum(z > 0 for z in zc) < R["zones"]["min_zones"]:
        return False
    odd, low = sum(n % 2 for n in s), sum(n <= 22 for n in s)
    if not (R["odd_count"][0] <= odd <= R["odd_count"][1] and R["low_count"][0] <= low <= R["low_count"][1]):
        return False
    return len({s[j] - s[i] for i in range(6) for j in range(i + 1, 6)}) - 5 >= R["ac_min"]


draws = sorted(json.load(open(DATA, encoding="utf-8")), key=lambda d: d["draw_no"])
D = np.array([sum(1 << (n - 1) for n in d["numbers"]) for d in draws], dtype=np.uint64)
rng = random.Random(1)
tickets = [tuple(sorted(rng.sample(range(1, 46), 6))) for _ in range(40000)]
mask = np.array([sum(1 << (n - 1) for n in t) for t in tickets], dtype=np.uint64)
good = np.array([ok(t) for t in tickets])
M = np.bitwise_count(mask[:, None] & D[None, :])  # (세트, 회차) 일치 개수
print(f"세트 {len(tickets)}개 중 조건 통과 {good.mean():.1%}, 회차 {len(draws)}개 (제{draws[0]['draw_no']}~{draws[-1]['draw_no']}회)")
drawok = np.array([ok(tuple(d["numbers"])) for d in draws])
print(f"실제 당첨번호 중 이 조건을 지킨 회차: {drawok.mean():.1%}")
for name, sel in (("조건을 지킨 세트", good), ("조건을 못 지킨 세트", ~good)):
    per_draw = (M[sel] >= 3).mean(0)          # 회차별 비율
    avg = M[sel].mean()
    se = per_draw.std(ddof=1) / len(draws) ** 0.5
    print(f"{name}: 평균 일치 {avg:.4f}개 (기대 0.8000), 3개 이상 {per_draw.mean():.3%} ± {2 * se:.3%} (기대 2.383%), "
          f"4개 이상 {(M[sel] >= 4).mean():.4%} (기대 0.1409%)")
diff = (M[good] >= 3).mean(0) - (M[~good] >= 3).mean(0)
print(f"차이(지킨 − 못 지킨): {diff.mean():+.3%} ± {2 * diff.std(ddof=1) / len(draws) ** 0.5:.3%} (2σ)")
