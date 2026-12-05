"""프리셋 파일들을 같은 데이터·같은 시드로 돌려 정확한 '하나라도 5등 이상일 확률'을 비교한다.

사용: python3 research/compare_presets.py <세트 수> <시드,시드,...> <마지막 회차 또는 0> <out.jsonl> <설정.yaml> [설정.yaml ...]
"""
import itertools
import json
import time
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
DATA = os.path.join(ROOT, "data", "draws.json")  # cli.py 를 한 번 돌리면 생기는 회차 캐시
from lotto_opt import config, data, odds, solver, validate  # noqa: E402
from lotto_opt.objective import VALUES  # noqa: E402


def run(path, sets, seed, draws):
    cfg = config.load(path)
    cfg["portfolio"]["sets"] = sets
    cfg["portfolio"]["seed"] = seed
    cfg, _ = config.apply_profile(cfg)
    t = time.time()
    res, a, final, stages, relaxed = solver.run(cfg, draws, log=lambda *_: None)
    sec = time.time() - t
    o = odds.portfolio(res)
    inter = [len(set(p) & set(q)) for p, q in itertools.combinations(res, 2)]
    bad = validate.validate(res, final, a)
    return {"preset": cfg["name"], "sets": sets, "seed": seed, "last": draws[-1]["draw_no"],
            "p_any": o["best"][3], "p_any4": o["best"][4], "random": o["random_best"][3],
            "dist": VALUES["distribution_error"](res, a, final["rules"]),
            "share": [inter.count(k) for k in range(5)], "sec": round(sec, 1), "relaxed": relaxed,
            "violations": bool(bad["sets"] or bad["global"]),
            "stages": {s["name"]: [s["value"], s["bound"], s["status"]] for s in stages},
            "hot_per_set": sum(n in a.hot for s in res for n in s) / sets, "portfolio": [list(s) for s in res]}


if __name__ == "__main__":
    sets, seeds, cutoff, out = int(sys.argv[1]), [int(s) for s in sys.argv[2].split(",")], int(sys.argv[3]), sys.argv[4]
    draws, _ = data.load_draws(DATA, "cache")
    if cutoff:
        draws = [d for d in draws if d["draw_no"] <= cutoff]
    for seed in seeds:
        for path in sys.argv[5:]:
            r = run(path, sets, seed, draws)
            print(f"{r['preset']:12s} sets={sets} seed={seed} last={r['last']} P(any)={r['p_any']:.4f} dist={r['dist']} "
                  f"share={r['share']} hot/set={r['hot_per_set']:.2f} {r['sec']}s relaxed={r['relaxed']} viol={r['violations']}",
                  flush=True)
            with open(out, "a") as f:
                f.write(json.dumps(r) + "\n")
