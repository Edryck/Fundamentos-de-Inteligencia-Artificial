import os
import struct
import tempfile
import unittest

from build_bases import BASES, Rule, build_base, cnf_for, load_items, make_rules, pascal_string, real48, write_bcm

HERE = os.path.dirname(os.path.abspath(__file__))
SCR = os.path.join(HERE, "sinta", "SINTA", "sintascr")


def read_bcm(path):
    with open(path, "rb") as f:
        data = f.read()
    pos = 0

    def take(fmt):
        nonlocal pos
        size = struct.calcsize(fmt)
        out = struct.unpack_from(fmt, data, pos)
        pos += size
        return out if len(out) > 1 else out[0]

    def string():
        nonlocal pos
        n = data[pos]
        text = data[pos + 1:pos + 1 + n].decode("cp1252")
        pos += 256
        return text

    def items(read_one):
        return [read_one() for _ in range(take("<h"))]

    def real():
        nonlocal pos
        raw = data[pos:pos + 6]
        pos += 6
        if raw[0] == 0:
            return 0.0
        m = int.from_bytes(raw[1:6], "little")
        return 2.0 ** (raw[0] - 129) * (1 + m / 2 ** 39)

    out = {}
    take("<10B")
    string(); take("<h"); take("<B")
    out["title"] = string()
    out["author"] = string()
    out["overture"] = items(string)
    string(); out["show_intro"] = take("<B")
    for _ in range(3):
        string(); take("<B")
    out["vars"] = items(lambda: (take("<h"), string(), take("<B"), take("<B")))
    out["values"] = items(lambda: (take("<h"), string(), take("<h"), take("<h")))
    out["heads"] = items(lambda: (take("<h"), take("<h"), take("<h"), real()))

    def tail():
        nonlocal pos
        rule, var = take("<hh")
        n = data[pos]
        op = data[pos + 1:pos + 1 + n].decode("cp1252")
        pos += 3
        value, conn = take("<hh")
        take("<B")
        return (rule, var, op, value, conn)

    out["tails"] = items(tail)
    out["rules"] = items(lambda: (take("<h"), string(), take("<h")))
    items(lambda: None)  # formulas, sempre vazio
    out["questions"] = items(lambda: (take("<h"), string(), take("<h"), take("<B")))
    out["targets"] = items(lambda: (take("<h"), take("<B")))
    items(lambda: take("<hh"))  # help contexts
    out["priority"] = take("<h")
    out["minimum"] = real()
    out["examine_all"] = take("<B")
    assert pos == len(data), f"sobraram {len(data) - pos} bytes"
    return out


class BuildBasesTest(unittest.TestCase):
    def test_real48(self):
        self.assertEqual(real48(0.5), bytes([0x80, 0, 0, 0, 0, 0]))
        self.assertEqual(real48(1.0), bytes([0x81, 0, 0, 0, 0, 0]))
        self.assertEqual(real48(0.4)[0], 0x7F)
        self.assertEqual(real48(0.4)[5], 0x4C)
        self.assertEqual(real48(0.0), bytes(6))

    def test_sample_bases_parse(self):
        cases = [
            ("BASES/SECAJU.BCM", (36, 39, 36, 65, 32, 4)),
            ("LIBRARY/EXEMPLOS/VINHOS/VINHOS.BCM", (17, 49, 65, 117, 56, 1)),
        ]
        for rel, expected in cases:
            base = read_bcm(os.path.join(SCR, rel))
            got = tuple(len(base[k]) for k in ("vars", "values", "heads", "tails", "rules", "targets"))
            self.assertEqual(got, expected, rel)

    def test_round_trip(self):
        variables = {
            "Cor": ["Clara", "Escura"],
            "Teor": ["Alto", "Baixo"],
            "Classe": ["Tinto", "Branco"],
        }
        rules = [
            Rule("R1", [("Cor", "Escura"), ("Teor", "Alto")], "Tinto", 0.9),
            Rule("R2", [("Cor", "Clara"), ("Teor", "Baixo")], "Branco", 0.75),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "t.bcm")
            write_bcm(path, "Vinhos é bom", ["linha 1"], variables,
                      {"Cor": "Qual a cor?", "Teor": "Qual o teor?"}, "Classe", rules)
            base = read_bcm(path)
        self.assertEqual(base["title"], "Vinhos é bom")
        self.assertEqual(base["author"], "Edryck Freitas Nascimento")
        self.assertEqual(base["overture"], ["linha 1"])
        self.assertEqual((len(base["vars"]), len(base["values"])), (3, 6))
        self.assertEqual((len(base["heads"]), len(base["tails"]), len(base["rules"])), (2, 4, 2))
        self.assertEqual(len(base["questions"]), 2)
        self.assertEqual(len(base["targets"]), 1)
        self.assertEqual([v[2] for v in base["vars"]], [0, 0, 1])
        self.assertEqual(base["show_intro"], 1)
        self.assertEqual((base["priority"], base["minimum"], base["examine_all"]), (0, 0.5, 0))
        for rule_code in (1, 2):
            conns = [t[4] for t in base["tails"] if t[0] == rule_code]
            self.assertEqual(conns, [0, 2])
        var_codes = {v[0] for v in base["vars"]}
        value_codes = {v[0] for v in base["values"]}
        rule_codes = {r[0] for r in base["rules"]}
        for rule, var, value, _ in base["heads"]:
            self.assertIn(rule, rule_codes)
            self.assertIn(var, var_codes)
            self.assertIn(value, value_codes)
        for rule, var, op, value, _ in base["tails"]:
            self.assertIn(rule, rule_codes)
            self.assertIn(var, var_codes)
            self.assertIn(value, value_codes)
            self.assertEqual(op, "=")
        self.assertAlmostEqual(base["heads"][0][3], 0.9, places=6)
        self.assertEqual(base["targets"][0][0], 3)
        for var_code, _, _, _ in base["questions"]:
            self.assertIn(var_code, var_codes)

    def test_rejects_bad_text(self):
        with self.assertRaises(ValueError) as ctx:
            pascal_string("ō")
        self.assertIn("ō", str(ctx.exception))
        with self.assertRaises(ValueError) as ctx:
            pascal_string("a" * 256)
        self.assertIn("a" * 256, str(ctx.exception))

def make_items(rows):
    return [dict(zip(("name", "source", "a", "b", "c"), row)) for row in rows]


class RulesTest(unittest.TestCase):
    def write_csv(self, text):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = os.path.join(tmp.name, "items.csv")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def test_cnf_for(self):
        got = [cnf_for(n) for n in (1, 2, 3, 4, 5, 8)]
        self.assertEqual(got, [0.95, 0.85, 0.70, 0.70, 0.55, 0.55])

    def test_load_normalizes(self):
        path = self.write_csv("name,source,genre\nA,x, Terror \nB,x,terror\nC,x,  Drama   noir\n")
        items = load_items(path)
        self.assertEqual([i["genre"] for i in items], ["Terror", "Terror", "Drama noir"])

    def test_load_keeps_source(self):
        path = self.write_csv("name,source\nA, http://x/AbC \nB,http://x/abc\n")
        items = load_items(path)
        self.assertEqual([i["source"] for i in items], ["http://x/AbC", "http://x/abc"])

    def test_load_rejects(self):
        with self.assertRaises(ValueError):
            load_items(self.write_csv("name,source\nA,\n"))
        with self.assertRaises(ValueError):
            load_items(self.write_csv("name,source\nA,x\nA,y\n"))

    def test_blank_never_premise(self):
        items = make_items([("A", "s", "x", "", "p"), ("B", "s", "y", "q", "p")])
        rules, _ = make_rules(items, [("a", "b")] * 4, ["c"], "name")
        mine = [r for r in rules if r.value == "A"]
        self.assertTrue(mine)
        for rule in mine:
            self.assertEqual([col for col, _ in rule.premises], ["a", "c"])

    def test_adds_premises_above_eight(self):
        rows = [(f"I{n}", "s", "x", "y", f"v{n}") for n in range(9)]
        rules, warnings = make_rules(make_items(rows), [("a", "b")] * 4, ["c"], "name")
        first = [r for r in rules if r.value == "I0"][0]
        self.assertEqual(first.premises, [("a", "x"), ("b", "y"), ("c", "v0")])
        self.assertEqual(first.cnf, 0.95)
        self.assertEqual(first.name, "I0 1")
        self.assertNotIn("I0: 9 itens", warnings)

    def test_warns_when_indistinguishable(self):
        rows = [(f"I{n}", "s", "x", "y", "z") for n in range(9)]
        rules, warnings = make_rules(make_items(rows), [("a", "b")] * 4, ["c"], "name")
        self.assertIn("I0: 9 itens", warnings)
        self.assertEqual(len([r for r in rules if r.value == "I0"]), 1)
        self.assertEqual(rules[0].cnf, 0.55)


# sem dado físico confirmado o bastante pra uma regra só com atributos físicos
NO_PHYSICAL_RULE = set()


class CelebritiesTest(unittest.TestCase):
    def test_celebrities_base(self):
        cfg = BASES["celebrities"]
        with tempfile.TemporaryDirectory() as tmp:
            items, rules, warnings = build_base(cfg, tmp)
            base = read_bcm(os.path.join(tmp, cfg["out"]))
        self.assertGreaterEqual(len(items), 95)
        for item in items:
            self.assertTrue(item["source"].startswith("http"), item["name"])
        self.assertEqual(len(rules), 4 * len(items))
        for column, _, options in cfg["variables"]:
            if options:
                for item in items:
                    self.assertIn(item[column], [""] + options, (item["name"], column))
        self.assertEqual(len(base["targets"]), 1)
        self.assertEqual(base["targets"][0][1], 1)
        self.assertEqual(len(base["questions"]), 11)
        self.assertEqual(warnings, [])
        self.assertEqual(len(base["heads"]), 4 * len(items))
        physical = {"cor do cabelo", "comprimento do cabelo", "cor dos olhos", "altura", "traço marcante"}
        works = {"gênero das obras", "obra famosa"}
        by_name = {}
        for rule in rules:
            by_name.setdefault(rule.value, []).append({col for col, _ in rule.premises})
        for item in items:
            sets = by_name[item["name"]]
            if item["name"] not in NO_PHYSICAL_RULE:
                self.assertTrue(any(s <= physical for s in sets), item["name"])
            self.assertTrue(any(s & works for s in sets), item["name"])


class MoviesTest(unittest.TestCase):
    def test_movies_base(self):
        cfg = BASES["movies"]
        with tempfile.TemporaryDirectory() as tmp:
            items, rules, warnings = build_base(cfg, tmp)
            base = read_bcm(os.path.join(tmp, cfg["out"]))
        formats = [i["format"] for i in items]
        self.assertGreaterEqual(formats.count("filme"), 65)
        self.assertGreaterEqual(formats.count("série"), 18)
        self.assertGreaterEqual(formats.count("novela"), 12)
        brazilian = [i for i in items if i["format"] == "filme" and i["origin"] == "nacional"]
        self.assertGreaterEqual(len(brazilian), 25)
        for item in items:
            self.assertTrue(item["source"].startswith("http"), item["name"])
            if item["format"] != "filme":
                self.assertEqual(item["duration"], "", item["name"])
        self.assertEqual(len(rules), 4 * len(items))
        self.assertEqual(len(base["rules"]), 4 * len(items))
        self.assertEqual(len(base["heads"]), 4 * len(items))
        for column, _, options in cfg["variables"]:
            if options:
                for item in items:
                    self.assertIn(item[column], [""] + options, (item["name"], column))
        self.assertEqual(len(base["targets"]), 1)
        self.assertEqual(base["targets"][0][1], 1)
        self.assertEqual(len(base["questions"]), 10)
        self.assertEqual(warnings, [])
        people = {"ator principal", "diretor"}
        by_name = {}
        for rule in rules:
            by_name.setdefault(rule.value, []).append({col for col, _ in rule.premises})
        for item in items:
            if item["lead_actor"] or item["director"]:
                self.assertTrue(any(s & people for s in by_name[item["name"]]), item["name"])


if __name__ == "__main__":
    unittest.main()
