"""E1: 번호 예측 규칙의 롤링(표본 밖) 검증.

각 회차 t 를 '그 직전까지의 기록'만으로 예측한다. 규칙마다 점수 상위 k개 번호를 고르고,
실제 당첨번호 6개 중 몇 개가 들어 있었는지 센다. 아무 번호나 k개 고르면 기대값은 6k/45.
규칙을 수십 개 시험하면 우연히 잘 맞는 규칙이 생기므로, 완전 무작위 추첨 기록(모의) 수백 개에
같은 규칙들을 돌려 '가장 잘 맞은 규칙의 성적' 분포와 비교한다 (다중 비교 보정).

사용: python3 research/predict_rules.py [모의 횟수=1000]
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
DATA = os.path.join(ROOT, "data", "draws.json")  # cli.py 를 한 번 돌리면 생기는 회차 캐시

import numpy as np

T0 = 100  # 첫 예측 회차 인덱스 (앞 100회는 학습용)
WINDOWS = [5, 10, 20, 30, 50, 100, 200, 500]
HALF = [5, 20, 50]
KS = (6, 14)


def to_matrix(numbers):
    X = np.zeros((len(numbers), 45), np.int16)
    for t, ns in enumerate(numbers):
        X[t, np.asarray(ns) - 1] = 1
    return X


def rule_names():
    names = []
    for w in WINDOWS:
        names += [f"최근{w}회 많이 나온 번호", f"최근{w}회 적게 나온 번호"]
    names += ["전체 기간 많이 나온 번호", "전체 기간 적게 나온 번호"]
    names += ["to_be 가중(최근10회×1.5) 상위(Hot)", "to_be 가중 하위(Cold)"]
    for h in HALF:
        names += [f"지수가중(반감기{h}) 상위", f"지수가중(반감기{h}) 하위"]
    names += ["가장 오래 안 나온 번호", "가장 최근에 나온 번호"]
    names += ["직전 회차 번호(이월수)", "직전 회차 번호의 이웃(±1)"]
    names += ["직전 번호 다음에 자주 나온 번호(전이)", "직전 번호와 자주 같이 나온 번호(쌍)"]
    return names


def evaluate(X, rng):
    """규칙별·k별 회차당 적중 개수 배열 (rules, len(KS), n)."""
    T = len(X)
    cum = np.vstack([np.zeros((1, 45), np.int32), np.cumsum(X, 0)])
    last = np.full(45, -1)
    ew = [np.zeros(45) for _ in HALF]
    F = np.zeros((45, 45))   # F[i,j] = i 가 나온 다음 회차에 j 가 나온 횟수
    C = np.zeros((45, 45))   # 같은 회차 동시 출현
    R = len(rule_names())
    hits = np.zeros((R, len(KS), T - T0), np.int8)
    for t in range(T):
        if t >= T0:
            scores = []
            for w in WINDOWS:
                f = (cum[t] - cum[max(0, t - w)]).astype(float)
                scores += [f, -f]
            f = cum[t].astype(float)
            scores += [f, -f]
            wt = 1.5 * (cum[t] - cum[t - 10]) + (cum[t - 10] - cum[t - 100])
            scores += [wt, -wt]
            for e in ew:
                scores += [e.copy(), -e]
            gap = (t - last).astype(float)
            scores += [gap, -gap]
            prev = X[t - 1].astype(float)
            nb = np.zeros(45)
            nb[1:] += prev[:-1]
            nb[:-1] += prev[1:]
            scores += [prev, nb * (1 - prev)]
            cnt = np.maximum(cum[t], 1)
            scores += [prev @ (F / cnt[:, None]), prev @ (C / cnt[:, None]) * (1 - prev) - prev]
            S = np.array(scores) + rng.random((R, 45)) * 1e-6  # 동점은 무작위로
            order = np.argsort(-S, axis=1)
            for ki, k in enumerate(KS):
                hits[:, ki, t - T0] = X[t][order[:, :k]].sum(1)
        # t 회차 결과를 기록에 반영
        if t >= 1:
            F += np.outer(X[t - 1], X[t])
        C += np.outer(X[t], X[t])
        last[X[t] == 1] = t
        for i, h in enumerate(HALF):
            ew[i] = ew[i] * 0.5 ** (1 / h) + X[t]
    return hits


def summarize(hits):
    """z 점수 (rules, len(KS)) 와 k=6 일 때 3개 이상 맞은 비율."""
    n = hits.shape[2]
    z = np.zeros(hits.shape[:2])
    mean = hits.mean(2)
    for ki, k in enumerate(KS):
        exp = 6 * k / 45
        # 초기하분포의 정확한 분산 (무작위 가정에서의 표준오차)
        var = 6 * (k / 45) * (1 - k / 45) * (45 - 6) / (45 - 1)
        z[:, ki] = (mean[:, ki] - exp) / np.sqrt(var / n)
    ge3 = (hits[:, 0, :] >= 3).mean(1)
    return mean, z, ge3


def main():
    sims = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    draws = sorted(json.load(open(DATA, encoding="utf-8")), key=lambda d: d["draw_no"])
    numbers = [d["numbers"] for d in draws]
    X = to_matrix(numbers)
    rng = np.random.default_rng(20261205)
    hits = evaluate(X, rng)
    mean, z, ge3 = summarize(hits)
    names = rule_names()
    n = hits.shape[2]
    p3 = 0.023833
    se3 = (p3 * (1 - p3) / n) ** 0.5
    print(f"회차 수 n={n} (제{draws[T0]['draw_no']}~{draws[-1]['draw_no']}회), 규칙 {len(names)}개")
    print("| 규칙 | 6개 고를 때 평균 적중 (기대 0.800) | z | 14개 고를 때 (기대 1.867) | z | 6개가 3개 이상 맞은 비율 (기대 2.38%) |")
    print("|---|---|---|---|---|---|")
    for i, nm in enumerate(names):
        print(f"| {nm} | {mean[i, 0]:.3f} | {z[i, 0]:+.2f} | {mean[i, 1]:.3f} | {z[i, 1]:+.2f} | {ge3[i]:.2%} |")
    obs_max = np.abs(z).max()
    best = np.unravel_index(np.abs(z).argmax(), z.shape)
    obs_pos = z.max()
    print(f"\n가장 크게 벗어난 규칙: {names[best[0]]} (k={KS[best[1]]}) z={z[best]:+.2f}")
    print(f"3개 이상 비율 표준오차 ±{se3:.2%} (2σ ±{2 * se3:.2%})")
    # 모의: 완전 무작위 추첨 기록
    sim_max, sim_pos = [], []
    for s in range(sims):
        Xs = np.zeros_like(X)
        idx = np.argsort(rng.random((len(X), 45)), axis=1)[:, :6]
        np.put_along_axis(Xs, idx, 1, axis=1)
        _, zs, _ = summarize(evaluate(Xs, rng))
        sim_max.append(np.abs(zs).max())
        sim_pos.append(zs.max())
    sim_max, sim_pos = np.array(sim_max), np.array(sim_pos)
    print(f"\n모의 {sims}회: '가장 크게 벗어난 규칙'의 |z| 중앙값 {np.median(sim_max):.2f}, "
          f"95% 지점 {np.quantile(sim_max, 0.95):.2f}")
    print(f"실제 기록의 최대 |z| = {obs_max:.2f} → 무작위 기록에서 이보다 크게 나올 확률 p = {(sim_max >= obs_max).mean():.3f}")
    print(f"실제 기록의 최대 +z = {obs_pos:.2f} → p = {(sim_pos >= obs_pos).mean():.3f}")


if __name__ == "__main__":
    main()
