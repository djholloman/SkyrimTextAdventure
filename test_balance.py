"""Balance regression tests: Fus Ro Dah cooldown, healing sources, disabled buttons,
and a seeded simulation that guards overall difficulty.
Run from the project root:  python -m unittest discover -s tests -v
"""
import json, os, random, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import game
from game import Game, SHOUT_COOLDOWN, SHOUT_DAMAGE, POTION_PRICE, POTION_CAP, INN_PRICE, POTION_HEAL


def new_game(race="Nord", cls="Warrior"):
    g = Game(); g.start("Tester", race, cls); return g

def opt(g, i):
    return next((o for o in g.options() if o["id"] == i), None)

def ids(g):
    return [o["id"] for o in g.options()]

def in_fight(learned=True, enemy_hp=500, enemy_attack=1):
    """A fleeable fight against a weak, tanky dummy so turns can be spent safely."""
    g = new_game()
    if learned: g.s["shouts"].append("Fus Ro Dah")
    g._combat("Dummy", enemy_hp, enemy_attack, 0, 0, 0, "riverwood", retreat="riverwood")
    return g


class ShoutTests(unittest.TestCase):
    def test_shout_hidden_until_learned(self):
        self.assertNotIn("shout", ids(in_fight(learned=False)))
        self.assertIn("shout", ids(in_fight(learned=True)))

    def test_shout_goes_on_cooldown_and_button_is_disabled(self):
        g = in_fight()
        self.assertFalse(opt(g, "shout")["disabled"])
        hp = g.s["enemy"]["hp"]; g.act("shout")
        self.assertEqual(g.s["enemy"]["hp"], hp - SHOUT_DAMAGE)
        self.assertTrue(opt(g, "shout")["disabled"])
        self.assertIn("recharging", opt(g, "shout")["detail"])

    def test_shout_ready_again_after_exactly_the_cooldown(self):
        g = in_fight(); g.act("shout")
        for turn in range(SHOUT_COOLDOWN):
            self.assertTrue(opt(g, "shout")["disabled"], f"still recharging before turn {turn+1}")
            g.act("attack")
        self.assertFalse(opt(g, "shout")["disabled"])
        hp = g.s["enemy"]["hp"]; g.act("shout")
        self.assertEqual(g.s["enemy"]["hp"], hp - SHOUT_DAMAGE)

    def test_crafted_shout_during_cooldown_does_nothing(self):
        g = in_fight(); g.act("shout")
        hp_enemy, hp_me = g.s["enemy"]["hp"], g.s["hp"]
        r = g.act("shout")
        self.assertEqual((g.s["enemy"]["hp"], g.s["hp"]), (hp_enemy, hp_me))
        self.assertTrue(any("recharging" in l for l in r["lines"]))

    def test_invalid_actions_do_not_tick_the_cooldown(self):
        g = in_fight(); g.act("shout"); cd = g.s["shout_cd"]
        g.s["mana"] = 0; g.act("magic")             # rejected: no magicka
        g.s["hp"] = g.s["max_hp"]; g.act("potion")  # rejected: at full health
        self.assertEqual(g.s["shout_cd"], cd)

    def test_shout_is_ready_at_the_start_of_every_fight(self):
        g = in_fight(); g.act("shout")
        g._combat("Next", 50, 1, 0, 0, 0, "riverwood", retreat="riverwood")
        self.assertEqual(g.s["shout_cd"], 0)
        self.assertFalse(opt(g, "shout")["disabled"])


class HealingTests(unittest.TestCase):
    def test_magic_and_potion_buttons_reflect_availability(self):
        g = in_fight(learned=False)
        self.assertTrue(opt(g, "potion")["disabled"])                 # full health
        g.s["hp"] = 10
        self.assertFalse(opt(g, "potion")["disabled"])
        g.s["inventory"] = [i for i in g.s["inventory"] if i != "Healing Potion"]
        self.assertTrue(opt(g, "potion")["disabled"])                 # none left
        g.s["mana"] = 5
        self.assertTrue(opt(g, "magic")["disabled"])

    def test_potion_heals_the_configured_amount(self):
        g = in_fight(learned=False); g.s["hp"] = 20; g.act("potion")
        self.assertEqual(g.s["inventory"].count("Healing Potion"), 0)
        self.assertGreaterEqual(g.s["hp"], 20 + POTION_HEAL - 5)      # minus the dummy's tiny hit

    def test_buy_potion_in_riverwood_shop(self):
        g = new_game(); g.s["stage"] = "shop"; g.s["gold"] = POTION_PRICE
        n = g._potions(); g.act("potion")
        self.assertEqual((g._potions(), g.s["gold"]), (n + 1, 0))
        self.assertTrue(opt(g, "potion")["disabled"])                 # broke now
        g.act("potion"); self.assertEqual(g._potions(), n + 1)        # crafted repeat does nothing

    def test_potion_carry_cap(self):
        g = new_game(); g.s["stage"] = "shop"; g.s["gold"] = 10_000
        for _ in range(POTION_CAP + 3): g.act("potion")
        self.assertEqual(g._potions(), POTION_CAP)
        self.assertEqual(g.s["gold"], 10_000 - POTION_PRICE * (POTION_CAP - 1))  # started with 1
        self.assertTrue(opt(g, "potion")["disabled"])

    def test_inn_rest_costs_gold_and_restores_everything(self):
        g = new_game(); g.s["stage"] = "riverwood"; g.s["gold"] = 40
        g.s["hp"], g.s["mana"] = 5, 0; g.act("rest")
        self.assertEqual((g.s["hp"], g.s["mana"], g.s["gold"]), (g.s["max_hp"], g.s["max_mana"], 40 - INN_PRICE))

    def test_inn_is_free_of_charge_when_already_rested_and_blocked_when_broke(self):
        g = new_game(); g.s["stage"] = "riverwood"; gold = g.s["gold"]
        self.assertTrue(opt(g, "rest")["disabled"]); g.act("rest")
        self.assertEqual(g.s["gold"], gold)
        g.s["hp"] = 5; g.s["gold"] = INN_PRICE - 1
        self.assertTrue(opt(g, "rest")["disabled"]); g.act("rest")
        self.assertEqual(g.s["hp"], 5)

    def test_hub_rest_is_free_and_alchemist_round_trip(self):
        g = new_game(); g.s["stage"] = "branching"; g.s["hp"], g.s["mana"] = 3, 0; gold = g.s["gold"]
        g.act("rest")
        self.assertEqual((g.s["hp"], g.s["mana"], g.s["gold"]), (g.s["max_hp"], g.s["max_mana"], gold))
        g.s["gold"] = 100; g.act("alchemist"); self.assertEqual(g.s["stage"], "alchemist")
        g.act("potion"); self.assertEqual(g.s["gold"], 100 - POTION_PRICE)
        g.act("back"); self.assertEqual(g.s["stage"], "branching")

    def test_rest_and_alchemist_not_available_in_the_wrong_place(self):
        g = new_game(); g.s["stage"] = "riverwood"
        before = json.dumps(g.s, sort_keys=True)
        g.act("alchemist")
        self.assertEqual(json.dumps(g.s, sort_keys=True), before)
        g.s["stage"] = "branching"; self.assertNotIn("shop", ids(g))

    def test_old_save_without_shout_cd_loads(self):
        g = new_game(); old = json.loads(g.export_state()); old.pop("shout_cd")
        self.assertEqual(Game(old).s["shout_cd"], 0)


class RaceTests(unittest.TestCase):
    def test_khajiit_has_survivability_bonus(self):
        k, n = new_game("Khajiit"), new_game("Nord")
        self.assertEqual((k.s["max_hp"], k.s["defense"]), (100 + 15, 5 + 1))
        self.assertEqual(k.s["hp"], k.s["max_hp"])
        self.assertGreater(n.s["max_hp"], k.s["max_hp"])               # Nords stay the toughest


# ---- Seeded simulation: guards overall difficulty ---------------------------------------
def _usable(g, i):
    o = opt(g, i); return o is not None and not o.get("disabled")

def _fight(g, careful):
    for _ in range(400):
        if g.s["stage"] != "combat": break
        s, e = g.s, g.s["enemy"]
        if g._potions() and s["hp"] < s["max_hp"] and s["hp"] / s["max_hp"] < (0.45 if careful else 0.30): g.act("potion")
        elif _usable(g, "shout"): g.act("shout")
        elif s["mana"] >= 15 and max(8, s["spell"] + 5) > max(5, s["attack"] - e["defense"] + 1) and _usable(g, "magic"): g.act("magic")
        else: g.act("attack")
    return g.s["stage"] != "game_over"

def _buy(g):
    while _usable(g, "potion") and g.s["gold"] >= POTION_PRICE:
        g.act("potion")

def _play(race, cls, rng, potions=False, side_content=False):
    """One full playthrough. `potions`: shop at Alvor's and Arcadia's. `side_content`: fight the
    cave bear and do the College + Dark Brotherhood quests (extra levels)."""
    g = Game(); g.start("T", race, cls)
    g.act(rng.choice(["ralof", "hadvar"]))
    if not _fight(g, potions): return False
    if side_content:
        g.act("bear")
        if not _fight(g, potions): return False
    else:
        g.act("sneak")
    if potions:
        g.act("shop")
        if g.s["gold"] >= 50: g.act("blade")
        _buy(g); g.act("back")
    g.act("travel"); g.act("enter_barrow")
    if not _fight(g, potions): return False
    if potions: g.act("shop"); _buy(g); g.act("back")
    g.act("travel")
    if not _fight(g, potions): return False
    if side_content:
        for q in ("college", "brotherhood"):
            if _usable(g, "rest"): g.act("rest")
            g.act(q)
            if q == "brotherhood": g.act("merchant")
            if g.s["stage"] == "combat" and not _fight(g, potions): return False
    if potions and g.s["gold"] >= POTION_PRICE: g.act("alchemist"); _buy(g); g.act("back")
    if _usable(g, "rest"): g.act("rest")
    g.act("main"); g.act("spare_paarthurnax")
    return _fight(g, potions) and g.s["stage"] == "ending"


class DifficultyGuard(unittest.TestCase):
    """Fails if a future change makes the game trivial again, or unwinnable for a prepared player.
    The intended shape: you need EITHER levels from side content OR a stock of potions;
    neither is a likely loss at Alduin."""
    N = 90   # games per race per style (seeded, so results are repeatable)

    def rate(self, **style):
        rng = random.Random(1234); random.seed(1234); per_race = {}
        for race in ("Nord", "High Elf", "Khajiit"):
            per_race[race] = sum(_play(race, ("Warrior", "Mage", "Thief")[i % 3], rng, **style)
                                 for i in range(self.N)) / self.N
        return sum(per_race.values()) / 3, per_race

    def test_main_quest_only_without_potions_is_a_likely_loss_but_possible(self):
        overall, per_race = self.rate()
        self.assertGreater(overall, 0.05, f"unwinnable for the bare path: {per_race}")
        self.assertLess(overall, 0.45, f"too easy without preparation: {per_race}")

    def test_stocking_up_on_potions_is_rewarded(self):
        overall, per_race = self.rate(potions=True)
        self.assertGreater(overall, 0.9, f"{per_race}")
        self.assertTrue(all(v > 0.8 for v in per_race.values()), f"{per_race}")

    def test_doing_side_content_without_potions_is_also_viable_in_every_race(self):
        overall, per_race = self.rate(side_content=True)
        self.assertGreater(overall, 0.8, f"{per_race}")
        self.assertLess(max(per_race.values()) - min(per_race.values()), 0.3, f"races unbalanced: {per_race}")


if __name__ == "__main__":
    unittest.main()
