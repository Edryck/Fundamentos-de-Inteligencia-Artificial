import csv
import math
import os
import struct
from collections import namedtuple

AUTHOR = "Edryck Freitas Nascimento"
HERE = os.path.dirname(os.path.abspath(__file__))

Rule = namedtuple("Rule", "name premises value cnf")


def real48(value):
    if value == 0:
        return bytes(6)
    exp = math.floor(math.log2(value))
    mant = round((value / 2.0 ** exp - 1) * 2 ** 39)
    if mant == 2 ** 39:  # arredondou pra cima e estourou a mantissa
        mant, exp = 0, exp + 1
    return bytes([exp + 129]) + mant.to_bytes(5, "little")


def pascal_string(text):
    try:
        raw = text.encode("cp1252")
    except UnicodeEncodeError:
        raise ValueError(f"texto fora do cp1252: {text!r}")
    if len(raw) > 255:
        raise ValueError(f"texto passa de 255 bytes: {text!r}")
    return bytes([len(raw)]) + raw.ljust(255, b"\0")


def write_bcm(path, title, overture, variables, questions, target, rules):
    s = pascal_string
    h = lambda n: struct.pack("<h", n)
    out = bytearray(bytes([45, 12, 189, 22, 99, 40, 243, 151, 202, 34]))
    out += s("") + h(1) + b"\0"
    out += s(title) + s(AUTHOR) + h(len(overture)) + b"".join(s(l) for l in overture)
    out += s("") + b"\1"
    out += (s("") + b"\1") * 3

    var_code = {name: i for i, name in enumerate(variables, 1)}
    out += h(len(variables))
    for name, code in var_code.items():
        out += h(code) + s(name) + bytes([int(name == target), 0])

    value_code = {}
    for name, values in variables.items():
        for value in values:
            value_code[(name, value)] = len(value_code) + 1
    out += h(len(value_code))
    for (var, value), code in value_code.items():
        out += h(code) + s(value) + h(var_code[var]) + h(variables[var].index(value) + 1)

    out += h(len(rules))
    for code, rule in enumerate(rules, 1):
        out += h(code) + h(var_code[target]) + h(value_code[(target, rule.value)]) + real48(rule.cnf)

    out += h(sum(len(r.premises) for r in rules))
    for code, rule in enumerate(rules, 1):
        for i, (var, value) in enumerate(rule.premises):
            last = i == len(rule.premises) - 1
            out += h(code) + h(var_code[var]) + b"\1=\0" + h(value_code[(var, value)])
            out += h(2 if last else 0) + b"\0"

    out += h(len(rules))
    for code, rule in enumerate(rules, 1):
        out += h(code) + s(rule.name) + h(code)

    out += h(0)
    out += h(len(questions))
    for var, text in questions.items():
        out += h(var_code[var]) + s(text) + h(0) + b"\1"
    out += h(1) + h(var_code[target]) + b"\1"
    out += h(0)
    out += h(0) + real48(0.5) + b"\0"

    with open(path, "wb") as f:
        f.write(out)


def cnf_for(count):
    if count == 1:
        return 0.95
    if count == 2:
        return 0.85
    return 0.70 if count <= 4 else 0.55


def load_items(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    seen = {}
    items = []
    for row in rows:
        item = {}
        for col, raw in row.items():
            if col == "source":  # url diferente só no case continua diferente
                item[col] = (raw or "").strip()
                continue
            value = " ".join((raw or "").split())
            item[col] = seen.setdefault((col, value.lower()), value) if value else ""
        items.append(item)
    names = set()
    for item in items:
        if not item["name"] or not item["source"]:
            raise ValueError(f"name ou source vazio: {item}")
        if item["name"] in names:
            raise ValueError(f"name repetido: {item['name']}")
        names.add(item["name"])
    return items


def make_rules(items, templates, fallback, target):
    rules, warnings = [], []
    for item in items:
        used = set()
        extras = [c for c in fallback if item.get(c)]
        for n, template in enumerate(templates, 1):
            cols = [c for c in template if item.get(c)]

            def count():
                return sum(all(o.get(c) == item[c] for c in cols) for o in items)

            while len(cols) < 2 or count() > 8 or frozenset(cols) in used:
                nxt = [c for c in extras if c not in cols]
                if not nxt:
                    break
                cols.append(nxt[0])
            total = count()
            if len(cols) < 2 or frozenset(cols) in used:
                warnings.append(f"{item['name']}: regra descartada")
                continue
            if total > 8:
                warnings.append(f"{item['name']}: {total} itens")
            used.add(frozenset(cols))
            rules.append(Rule(f"{item['name']} {n}", [(c, item[c]) for c in cols],
                              item[target], cnf_for(total)))
    return rules, warnings


# variables: (coluna do csv, nome da variável, opções fixas ou None se for texto livre)
BASES = {
    "celebrities": {
        "csv": "data/celebrities.csv",
        "out": "famosos.bcm",
        "title": "Famosos",
        "overture": [
            "Pense em um famoso: ator, cantor, personagem, atleta...",
            "Responda as perguntas e o sistema recomenda quem mais combina com a descrição.",
            "Responda o que souber sobre a pessoa ou o personagem.",
        ],
        "target": ("name", "famoso recomendado"),
        "variables": [
            ("kind", "tipo", ["ator/atriz", "cantor(a)", "personagem fictício", "atleta", "apresentador(a)", "outro"]),
            ("gender", "sexo", ["masculino", "feminino", "outro"]),
            ("origin", "origem", ["Brasil", "EUA", "Reino Unido", "Europa", "América Latina", "Ásia", "outro"]),
            ("era", "época de destaque", ["até 1970", "1971-1990", "1991-2010", "2011 em diante"]),
            ("hair_color", "cor do cabelo", ["preto", "castanho", "loiro", "ruivo", "grisalho", "outra", "sem cabelo"]),
            ("hair_length", "comprimento do cabelo", ["careca", "curto", "médio", "longo"]),
            ("eye_color", "cor dos olhos", ["castanhos", "azuis", "verdes", "outra"]),
            ("height", "altura", ["baixa", "média", "alta"]),
            ("trait", "traço marcante", ["barba", "bigode", "óculos", "tatuagem", "chapéu", "máscara", "uniforme", "nenhum"]),
            ("work_genre", "gênero das obras", None),
            ("famous_work", "obra famosa", None),
        ],
        "questions": {
            "tipo": "Que tipo de famoso é?",
            "sexo": "Qual é o sexo da pessoa ou do personagem?",
            "origem": "De onde a pessoa ou o personagem vem?",
            "época de destaque": "Em que época a pessoa ou o personagem ficou em evidência?",
            "cor do cabelo": "Qual é a cor do cabelo da pessoa ou do personagem?",
            "comprimento do cabelo": "Qual é o comprimento do cabelo da pessoa ou do personagem?",
            "cor dos olhos": "Qual é a cor dos olhos da pessoa ou do personagem?",
            "altura": "Qual é a altura da pessoa ou do personagem (até 1,65 m baixa, até 1,80 m média, acima disso alta)?",
            "traço marcante": "Qual traço marcante a pessoa ou o personagem tem?",
            "gênero das obras": "Qual é o gênero das obras da pessoa ou do personagem?",
            "obra famosa": "Qual é a obra mais famosa da pessoa ou do personagem?",
        },
        "templates": [
            ("hair_color", "hair_length", "eye_color"),
            ("kind", "work_genre", "famous_work"),
            ("kind", "origin", "era"),
            ("gender", "trait", "work_genre"),
        ],
        "fallback": ["height", "trait", "eye_color", "hair_color", "hair_length", "kind", "gender", "origin",
                     "era", "work_genre", "famous_work"],
    },
    "movies": {
        "csv": "data/movies.csv",
        "out": "filmes.bcm",
        "title": "Filmes",
        "overture": [
            "Este sistema recomenda filmes, séries e novelas.",
            "Quanto mais respostas você der, melhor a recomendação; gênero, estilo e década ajudam bastante.",
            "Responda o que souber.",
        ],
        "target": ("name", "título recomendado"),
        "variables": [
            ("format", "formato", ["filme", "série", "novela"]),
            ("genre", "gênero", ["ação", "animação", "aventura", "comédia", "drama", "fantasia", "ficção científica",
                                 "romance", "suspense", "terror", "policial", "musical"]),
            ("style", "estilo", ["leve", "emocionante", "sombrio", "engraçado", "épico", "reflexivo", "tenso"]),
            ("decade", "década", ["até 1979", "anos 1980", "anos 1990", "anos 2000", "anos 2010", "anos 2020"]),
            ("duration", "duração", ["até 90 min", "91-120 min", "121-150 min", "mais de 150 min"]),
            ("origin", "origem", ["nacional", "internacional"]),
            ("lead_actor", "ator principal", None),
            ("director", "diretor", None),
            ("audience", "público", ["infantil", "família", "jovem", "adulto"]),
            ("based_on", "baseado em", ["original", "livro", "quadrinhos", "fatos reais", "outro"]),
        ],
        "questions": {
            "formato": "O que você quer assistir: filme, série ou novela?",
            "gênero": "Qual é o gênero do título?",
            "estilo": "Que estilo o título tem?",
            "década": "Em que década o título foi lançado ou estreou?",
            "duração": "Qual é a duração do filme? (só vale para filmes; para série ou novela, deixe sem resposta)",
            "origem": "O título é de produção nacional ou internacional?",
            "ator principal": "Quem é o ator ou a atriz principal?",
            "diretor": "Quem dirigiu o título?",
            "público": "Para qual público o título é indicado?",
            "baseado em": "O título é baseado em quê?",
        },
        "templates": [
            ("genre", "style", "decade"),
            ("lead_actor", "genre"),
            ("duration", "origin", "style"),
            ("format", "audience", "based_on"),
        ],
        "fallback": ["origin", "format", "genre", "style", "decade", "audience", "based_on", "duration", "director",
                     "lead_actor"],
    },
}


def build_base(cfg, out_dir):
    items = load_items(os.path.join(HERE, cfg["csv"]))
    target_col, target_var = cfg["target"]
    rules, warnings = make_rules(items, cfg["templates"], cfg["fallback"], target_col)
    names = {col: var for col, var, _ in cfg["variables"]}
    variables = {}
    for col, var, fixed in cfg["variables"]:
        used = {item[col] for item in items if item[col]}
        variables[var] = [o for o in fixed if o in used] if fixed else sorted(used)
    variables[target_var] = [item[target_col] for item in items]
    for rule in rules:
        rule.premises[:] = [(names[col], value) for col, value in rule.premises]
    write_bcm(os.path.join(out_dir, cfg["out"]), cfg["title"], cfg["overture"], variables,
              cfg["questions"], target_var, rules)
    return items, rules, warnings


def main():
    for cfg in BASES.values():
        items, rules, warnings = build_base(cfg, HERE)
        for warning in warnings:
            print("aviso:", warning)
        print(f"{cfg['out']}: {len(items)} itens, {len(rules)} regras")


if __name__ == "__main__":
    main()
