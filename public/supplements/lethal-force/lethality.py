#!/usr/bin/env python3
"""One Angry Shot -- the calculator behind every percentage in the supplement.

Exact wound probabilities for a single hit in Mythras Imperative, under the
Rules As Written and under the One Angry Shot rules.

    python3 lethality.py 1d8+2 2d4+4 "1d8+2+1d4"
    python3 lethality.py --mode missile --hp 6,8,7,5,6 --ap 6 "1d8+2+1d4"
    python3 lethality.py --grade easy 1d12-1
    python3 lethality.py --grade easy --attack 70 --endurance 65 --hp 6,8,7,5,6 2d12
    python3 lethality.py --mode missile --attack 60 --endurance 50 1d8+2

Modes (ignored with --grade):
  raw      Rules As Written: only a Major Wound (location at -HP) kills.
  firearm  first-edition firearm rules (Penetrating Wound + Brain Shot).
  missile  Arrows and Bolts rule (arrows, bolts, optionally thrusts).

"Kill" means a Major Wound to head, chest or abdomen: death without prompt
treatment.  The victim is assumed to lose the opposed Endurance roll with
probability --lose (default 0.5).

Limb figures are per hit to an arm or leg (the two weighted equally), under
the core rules (Major at -HP, otherwise a Serious wound disables the limb when
the victim loses the Endurance roll).

--grade applies the One Angry Shot firearm rules (Brain Shot, Penetrating
Wound at the weapon's Endurance grade, Limb Wounds, Bullets) and prints the
per-hit chance of each outcome.  Without --attack and --endurance it assumes a
shooter of 60% and a victim with Endurance 45.

--attack A --endurance E replace --lose with the exact chance that a victim
with Endurance E loses the opposed roll against a successful attack roll by a
shooter or archer with skill A (Mythras Imperative opposed-roll rules).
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


GRADES = {"very-easy": 2.0, "easy": 1.5, "standard": 1.0, "hard": 2 / 3, "formidable": 0.5, "herculean": 0.1}
ORDER = list(GRADES)


def oas(expr, hp, ap, grade, attack, endurance, brain=True):
    """One Angry Shot firearm rules: Brain Shot, Penetrating Wound at the weapon's grade
    (chest one grade harder), limbs shattered at twice Hit Points, Bleed only on a
    Critical that shatters a limb.  Returns per-hit chances."""
    dist = {}
    for s, p in dice(expr).items():
        dist[max(0, s - ap)] = dist.get(max(0, s - ap), 0) + p
    head, chest, abdomen, arm, leg = hp
    harder = ORDER[min(ORDER.index(grade) + 1, len(ORDER) - 1)]
    lose = p_lose(attack, round(endurance * GRADES[grade]))
    lose_chest = p_lose(attack, round(endurance * GRADES[harder]))
    hits = [r for r in range(1, 101) if level(r, attack) >= 2]
    crit = sum(level(r, attack) == 3 for r in hits) / len(hits)

    def penetrating(h, l):
        major = at_least(dist, 2 * h)
        return major + (at_least(dist, h) - major) * l

    out = {
        "head lethal": at_least(dist, head) if brain else at_least(dist, 2 * head),
        "chest lethal": penetrating(chest, lose_chest),
        "abdomen lethal": penetrating(abdomen, lose),
    }
    for name, h in (("arm", arm), ("leg", leg)):
        shattered = at_least(dist, 2 * h)
        out[name + " useless"] = shattered
        out[name + " lethal"] = shattered * crit * lose
    return out


def level(roll, skill):
    """3 critical, 2 success, 1 failure, 0 fumble."""
    crit = max(1, -(-skill // 10))
    if roll == 100 or (roll == 99 and skill < 100):
        return 0
    if roll <= crit:
        return 3
    if roll <= 5:
        return 2
    if roll >= 96:
        return 1
    return 2 if roll <= skill else 1


def p_lose(attack, endurance):
    """Chance the victim loses an opposed Endurance roll against a successful attack roll."""
    hits = [r for r in range(1, 101) if level(r, attack) >= 2]
    lost = 0
    for ra in hits:
        la = level(ra, attack)
        for re in range(1, 101):
            le = level(re, endurance)
            lost += le < la or (le == la and re < ra)
    return lost / (len(hits) * 100)


def analyse(expr, hp, ap=0, mode="firearm", lose=0.5):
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
    ap.add_argument("--grade", choices=ORDER, help="firearm: apply the One Angry Shot rules at this Endurance grade")
    ap.add_argument("--no-brain", action="store_true", help="shotgun pellets beyond 12 m: no Brain Shot")
    ap.add_argument("--attack", type=int, help="attacker's skill (with --endurance)")
    ap.add_argument("--endurance", type=int, help="victim's Endurance (with --attack)")
    a = ap.parse_args()
    hp = tuple(int(x) for x in a.hp.split(","))
    if a.attack and a.endurance:
        a.lose = p_lose(a.attack, a.endurance)
        print(f"victim loses the opposed roll {a.lose:.0%} of the time")
    for expr in a.dice:
        if a.grade:
            r = oas(expr, hp, a.ap, a.grade, a.attack or 60, a.endurance or 45, not a.no_brain)
            print(f"{expr:12} " + "  ".join(f"{k} {v:.1%}" for k, v in r.items()))
            continue
        r = analyse(expr, hp, a.ap, a.mode, a.lose)
        print(f"{expr:12} " + "  ".join(f"{k} {v:.0%}" if k != "mean damage" else f"{k} {v:.1f}" for k, v in r.items()))


if __name__ == "__main__":
    main()
