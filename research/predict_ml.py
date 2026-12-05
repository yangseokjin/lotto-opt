"""E1b: 머신러닝 모델로 다음 회차 번호를 예측할 수 있는지 (롤링, 표본 밖).

(회차, 번호)마다 특징을 만들고 '그 회차에 그 번호가 나왔는가'를 맞히도록 학습한다.
학습은 항상 예측할 회차보다 앞선 회차만 쓴다 (25회차마다 다시 학습).
모델이 높게 본 번호 6개/14개를 골라 실제 적중 개수를 센다.

사용: python3 -m pip install scikit-learn && python3 research/predict_ml.py   (2~5분)
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
DATA = os.path.join(ROOT, "data", "draws.json")  # cli.py 를 한 번 돌리면 생기는 회차 캐시

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

START, STEP = 300, 25
KS = (6, 14)


def features(X):
    T = len(X)
    cum = np.vstack([np.zeros((1, 45)), np.cumsum(X, 0)])
    last = np.full(45, -1.0)
    feats = np.zeros((T, 45, 12))
    for t in range(T):
        f = feats[t]
        for i, w in enumerate((5, 10, 30, 100)):
            f[:, i] = (cum[t] - cum[max(0, t - w)]) / min(max(t, 1), w)
        f[:, 4] = cum[t] / max(t, 1)
        f[:, 5] = np.minimum(t - last, 60)
        if t >= 1:
            p = X[t - 1].astype(float)
            f[:, 6] = p
            f[1:, 7] += p[:-1]
            f[:-1, 7] += p[1:]
        if t >= 2:
            f[:, 8] = X[t - 2]
        f[:, 9] = np.arange(1, 46) / 45
        f[:, 10] = np.arange(1, 46) % 2
        f[:, 11] = np.arange(1, 46) % 10 / 10
        last[X[t] == 1] = t
    return feats


def rolling(X, make_model, rng):
    feats = features(X)
    T = len(X)
    hits = {k: [] for k in KS}
    ll, ll0 = [], []
    model = None
    for t in range(START, T):
        if (t - START) % STEP == 0:
            A = feats[30:t].reshape(-1, feats.shape[2])
            y = X[30:t].reshape(-1)
            model = make_model().fit(A, y)
        p = model.predict_proba(feats[t])[:, 1]
        order = np.argsort(-(p + rng.random(45) * 1e-9))
        for k in KS:
            hits[k].append(int(X[t][order[:k]].sum()))
        p = np.clip(p, 1e-6, 1 - 1e-6)
        ll.append(-(X[t] * np.log(p) + (1 - X[t]) * np.log(1 - p)).mean())
        b = 6 / 45
        ll0.append(-(X[t] * np.log(b) + (1 - X[t]) * np.log(1 - b)).mean())
    return hits, float(np.mean(ll)), float(np.mean(ll0))


def main():
    draws = sorted(json.load(open(DATA, encoding="utf-8")), key=lambda d: d["draw_no"])
    numbers = [d["numbers"] for d in draws]
    X = np.zeros((len(numbers), 45), np.int8)
    for t, ns in enumerate(numbers):
        X[t, np.asarray(ns) - 1] = 1
    rng = np.random.default_rng(7)
    models = {
        "로지스틱 회귀": lambda: make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=500)),
        "그래디언트 부스팅": lambda: HistGradientBoostingClassifier(max_iter=150, learning_rate=0.05, max_depth=4,
                                                                 random_state=0),
    }
    n = len(X) - START
    print(f"예측 회차 n={n} (제{draws[START]['draw_no']}~{draws[-1]['draw_no']}회)")
    print("| 모델 | 6개 고를 때 평균 적중 (기대 0.800) | z | 14개 고를 때 (기대 1.867) | z | 6개가 3개 이상 맞은 비율 (기대 2.38%) | 예측 오차(로그손실) vs 상수 6/45 |")
    print("|---|---|---|---|---|---|---|")
    for name, mk in models.items():
        hits, ll, ll0 = rolling(X, mk, rng)
        row = [name]
        for k in KS:
            h = np.array(hits[k])
            var = 6 * (k / 45) * (1 - k / 45) * 39 / 44
            row += [f"{h.mean():.3f}", f"{(h.mean() - 6 * k / 45) / (var / n) ** 0.5:+.2f}"]
        row += [f"{(np.array(hits[6]) >= 3).mean():.2%}", f"{ll:.5f} vs {ll0:.5f} ({'나쁨' if ll > ll0 else '좋음'})"]
        print("| " + " | ".join(row) + " |", flush=True)


if __name__ == "__main__":
    main()
