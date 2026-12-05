#!/usr/bin/env python3
"""One Angry Shot -- the calculator behind every percentage in the supplement.

Exact wound probabilities for a single hit in Mythras Imperative, under the
Rules As Written and under the One Angry Shot rules.

    python3 lethality.py 1d8+2 2d4+4 "1d8+2+1d4"
    python3 lethality.py --mode missile --hp 6,8,7,5,6 --ap 6 "1d8+2+1d4"
    python3 lethality.py --limb 6,37 1d8+2

Modes:
  raw      Rules As Written: only a Major Wound (location at -HP) kills.
  firearm  Penetrating Wound + Brain Shot rules.
  missile  Penetrating Wound rule only (arrows, bolts, thrusts).

"Kill" means a Major Wound to head, chest or abdomen: death without prompt
treatment.  The victim is assumed to lose the opposed Endurance roll with
probability --lose (default 0.5).

Limb figures are per hit to an arm or leg (the two weighted equally).  With
--limb MAJOR,USELESS they follow the Limb Wounds rule: a Serious-or-worse limb
wound becomes Major on d100 <= MAJOR and leaves the limb useless on d100 <=
USELESS.  Without it they follow the core rules (Major at -HP, otherwise a
Serious wound disables the limb when the victim loses the Endurance roll).
"""
import argparse

# Mythras Imperative humanoid hit locations (1d20)
WEIGHT = {"head": 2 / 20, "chest": 3 / 20, "abdomen": 3 / 20}


def dice(expr):
    """Exact distribution of an expression like '2d4+4' or '1d8+2+1d4'."""
    dist = {0: 1.0}
    for term in expr.replace("-", "+-").split("+"):
        term = term.strip()
        if not term:
            continue
        if "d" in term:
            n, x = term.split("d")
            for _ in range(int(n)):
                new = {}
                for s, p in dist.items():
                    for face in range(1, int(x) + 1):
                        new[s + face] = new.get(s + face, 0) + p / int(x)
                dist = new
        else:
            dist = {s + int(term): p for s, p in dist.items()}
    return dist


def at_least(dist, t):
    return sum(p for s, p in dist.items() if s >= t)


def analyse(expr, hp, ap=0, mode="firearm", lose=0.5, limb=None):
    head, chest, abdomen, arm, leg = hp
    dist = {}
    for s, p in dice(expr).items():
        v = max(0, s - ap)
        dist[v] = dist.get(v, 0) + p

    def kill(h, brain=False):
        major, serious = at_least(dist, 2 * h), at_least(dist, h)
        if mode == "raw":
            return major
        if brain:
            return serious
        return major + (serious - major) * lose

    k = {
        "head": kill(head, brain=(mode == "firearm")),
        "chest": kill(chest),
        "abdomen": kill(abdomen),
    }
    serious = (at_least(dist, arm) + at_least(dist, leg)) / 2
    major = (at_least(dist, 2 * arm) + at_least(dist, 2 * leg)) / 2
    if limb:
        limb_major, limb_useless = serious * limb[0] / 100, serious * limb[1] / 100
    else:
        limb_major, limb_useless = major, major + (serious - major) * lose
    return {
        "head kill": k["head"],
        "torso kill": (k["chest"] + k["abdomen"]) / 2,
        "random-hit kill": sum(WEIGHT[loc] * k[loc] for loc in WEIGHT),
        "limb useless": limb_useless,
        "limb major": limb_major,
        "mean damage": sum(s * p for s, p in dist.items()),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dice", nargs="+")
    ap.add_argument("--mode", choices=["raw", "firearm", "missile"], default="firearm")
    ap.add_argument("--hp", default="5,7,6,4,5", help="head,chest,abdomen,arm,leg (default: CON+SIZ 21-25)")
    ap.add_argument("--ap", type=int, default=0, help="armour points")
    ap.add_argument("--lose", type=float, default=0.5, help="P(victim loses opposed Endurance)")
    ap.add_argument("--limb", help="MAJOR,USELESS d100 values from the Limb column")
    a = ap.parse_args()
    hp = tuple(int(x) for x in a.hp.split(","))
    for expr in a.dice:
        limb = tuple(int(x) for x in a.limb.split(",")) if a.limb else None
        r = analyse(expr, hp, a.ap, a.mode, a.lose, limb)
        print(f"{expr:12} " + "  ".join(f"{k} {v:.0%}" if k != "mean damage" else f"{k} {v:.1f}" for k, v in r.items()))


if __name__ == "__main__":
    main()
