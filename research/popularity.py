"""번호 인기도(같이 맞는 사람 수) 분석. 사용: python3 research/popularity.py [all.json]
(all.json = 등수별 당첨자 수가 든 공개 미러 원본. 생략하면 내려받는다.)

당첨 '확률'은 못 바꾸지만 1~3등 당첨금은 당첨자끼리 나눠 갖는다. 사람들이 많이 고르는 번호로 맞으면
나눠 갖는 사람이 많아 1인당 금액이 줄어든다. 회차별 등수별 당첨자 수가 '무작위였다면 나왔을 수'의 몇 배였는지를
당첨번호로 설명할 수 있는지, 그리고 그것이 다음 회차들에서도 맞는지(표본 밖) 본다.
"""
import json
from math import comb
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
DATA = os.path.join(ROOT, "data", "draws.json")  # cli.py 를 한 번 돌리면 생기는 회차 캐시

import numpy as np

from lotto_opt import data  # noqa: E402

T = comb(45, 6)
P = {1: 1 / T, 2: 6 / T, 3: 228 / T, 4: 11115 / T, 5: 182780 / T}


def load(path):
    raw = json.load(open(path, encoding="utf-8")) if path else data._get_json(data.MIRROR, 60)
    rows = sorted(raw, key=lambda r: r["draw_no"])
    out = []
    for r in rows:
        if r["draw_no"] < 88:  # 제87회까지는 한 게임 2,000원
            continue
        div = r["divisions"]
        if len(div) != 5 or not all("winners" in d for d in div):
            continue
        n = r["total_sales_amount"] / 1000
        out.append({"no": r["draw_no"], "nums": r["numbers"], "tickets": n,
                    "ratio": {k: div[k - 1]["winners"] / (n * P[k]) for k in P},
                    "winners": {k: div[k - 1]["winners"] for k in P}, "prize": {k: div[k - 1]["prize"] for k in P}})
    return out


def design(rows):
    X = np.zeros((len(rows), 46))
    X[:, 0] = 1
    for i, r in enumerate(rows):
        X[i, r["nums"]] = 1
    return X


def fit(X, y, lam=1.0):
    A = X.T @ X + lam * np.eye(X.shape[1])
    A[0, 0] -= lam
    return np.linalg.solve(A, X.T @ y)


def main():
    rows = load(sys.argv[1] if len(sys.argv) > 1 else None)
    X = design(rows)
    print(f"회차 {rows[0]['no']}~{rows[-1]['no']} ({len(rows)}회)")
    for k in (5, 4, 3, 1):
        r = np.array([row["ratio"][k] for row in rows])
        print(f"{k}등 당첨자 수 ÷ 무작위 기대: 평균 {r.mean():.3f}, 표준편차 {r.std():.3f}, 최소 {r.min():.2f}, 최대 {r.max():.2f}")
    # 표본 내 계수 (3등 기준)
    y3 = np.log(np.array([row["ratio"][3] for row in rows]))
    b = fit(X, y3)
    order = np.argsort(b[1:])
    print("\n[전체 기간 3등 기준] 덜 고르는 번호 10개:", [(int(n + 1), round(float(b[n + 1]), 3)) for n in order[:10]])
    print("많이 고르는 번호 10개:", [(int(n + 1), round(float(b[n + 1]), 3)) for n in order[::-1][:10]])
    # 표본 밖: 확장 창. t0 이후 회차를 직전까지의 자료로 예측
    t0 = 400
    pred = {k: [] for k in (3, 4, 5)}
    act = {k: [] for k in (1, 2, 3, 4, 5)}
    score = []
    for i in range(t0, len(rows)):
        if (i - t0) % 20 == 0:
            coef = {k: fit(X[:i], np.log(np.array([row["ratio"][k] for row in rows[:i]]))) for k in (3, 4, 5)}
        for k in (3, 4, 5):
            pred[k].append(float(X[i] @ coef[k]))
        for k in act:
            act[k].append(rows[i]["ratio"][k])
        score.append(float(X[i, 1:] @ coef[3][1:]))
    n = len(score)
    print(f"\n표본 밖 검증 {n}회차 (제{rows[t0]['no']}~{rows[-1]['no']}회)")
    for k in (3, 4, 5):
        c = np.corrcoef(pred[k], np.log(act[k]))[0, 1]
        print(f"  {k}등: 예측한 인기도와 실제 당첨자 비율의 상관 {c:+.3f} (설명력 R² {c * c:.2f})")
    score = np.array(score)
    q = np.quantile(score, [0.2, 0.8])
    for name, mask in (("인기 없는 번호 조합(하위 20%)", score <= q[0]), ("중간", (score > q[0]) & (score < q[1])),
                       ("인기 많은 번호 조합(상위 20%)", score >= q[1])):
        line = f"  {name}: "
        for k in (1, 2, 3, 4, 5):
            a = np.array(act[k])[mask]
            line += f"{k}등 {a.mean():.2f}배  "
        prize = np.array([rows[t0 + j]["prize"][1] for j in range(n)])[mask]
        w1 = np.array([rows[t0 + j]["winners"][1] for j in range(n)])[mask]
        line += f"| 1등 1인당 평균 {prize[prize > 0].mean() / 1e8:.1f}억 (평균 당첨자 {w1.mean():.1f}명)"
        print(line)


if __name__ == "__main__":
    main()
