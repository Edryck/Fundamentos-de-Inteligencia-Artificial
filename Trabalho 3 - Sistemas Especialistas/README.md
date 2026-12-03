# Sistemas Especialistas: Famosos e Filmes

Trabalho 3 de Fundamentos de Sistemas Inteligentes (UTFPR), prof. Thiago Naves.
Autor: Edryck Freitas Nascimento.

Duas bases de conhecimento para o Expert SINTA, no estilo "adivinhe quem eu estou pensando":

- `famosos.bcm`: recomenda um famoso (ator, cantor, personagem, atleta...) a partir da descrição.
- `filmes.bcm`: recomenda um filme, série ou novela.

Os dois `.bcm` são gerados pelo script `build_bases.py` a partir de `data/celebrities.csv` e `data/movies.csv`.

## Como rodar

```
python3 build_bases.py                  # gera famosos.bcm e filmes.bcm
python3 -m unittest -v test_build_bases # testes do gerador
```

O Expert SINTA é um programa Windows de 32 bits. No Linux usa-se o Wine em prefixo 32 bits:

```
wine ExSINTA.exe
```

Depois, no menu, abrir o arquivo `.bcm` desejado e iniciar a consulta.

## Os dois sistemas

Variável objetivo de `famosos.bcm`: `famoso recomendado`. Variável objetivo de `filmes.bcm`: `título recomendado`. Cada pergunta pode ficar sem resposta (DESCONHECIDO).

**Famosos** (11 variáveis):

| Variável | Opções |
|---|---|
| tipo | ator/atriz, cantor(a), personagem fictício, atleta, apresentador(a), outro |
| sexo | masculino, feminino |
| origem | Brasil, EUA, Reino Unido, Europa, América Latina, Ásia, outro |
| época de destaque | até 1970, 1971-1990, 1991-2010, 2011 em diante |
| cor do cabelo | preto, castanho, loiro, ruivo, grisalho, sem cabelo |
| comprimento do cabelo | careca, curto, médio, longo |
| cor dos olhos | castanhos, azuis, verdes, outra |
| altura | baixa, média, alta |
| traço marcante | barba, bigode, óculos, tatuagem, chapéu, máscara, uniforme, nenhum |
| gênero das obras | 15 opções (texto livre na base, ex.: MPB, esporte, drama) |
| obra famosa | 91 opções (texto livre na base) |

**Filmes** (10 variáveis):

| Variável | Opções |
|---|---|
| formato | filme, série, novela |
| gênero | ação, animação, comédia, drama, fantasia, ficção científica, romance, suspense, terror, policial, musical |
| estilo | leve, emocionante, sombrio, engraçado, épico, reflexivo, tenso |
| década | até 1979, anos 1980, anos 1990, anos 2000, anos 2010, anos 2020 |
| duração | até 90 min, 91-120 min, 121-150 min, mais de 150 min |
| origem | nacional, internacional |
| ator principal | 87 opções (texto livre na base) |
| diretor | 74 opções (texto livre na base) |
| público | infantil, família, jovem, adulto |
| baseado em | original, livro, quadrinhos, fatos reais, outro |

(O `build_bases.py` só inclui na base as opções que aparecem no CSV.)

## Como as regras são geradas

- Cada item (pessoa ou título) ganha 4 regras, uma por template de atributos. Nos famosos: aparência (cabelo, comprimento, olhos), obras (tipo, gênero, obra famosa), contexto (tipo, origem, época) e sexo + traço + gênero. Nos filmes: gênero + estilo + década, ator + gênero, duração + origem + estilo, formato + público + baseado em.
- Toda regra tem 2 ou mais premissas ligadas por E. Se o template tem atributo vazio, ou se a combinação serve a mais de 8 itens, o script acrescenta premissas de uma lista de colunas de reserva até caber. Combinação repetida para o mesmo item é descartada.
- A confiança (CNF) vem de quantos itens dividem as mesmas premissas: 1 item = 95%, 2 = 85%, 3 a 4 = 70%, 5 a 8 = 55%.
- Várias regras que concluem o mesmo valor do objetivo se combinam por `a + b - a*b` (o cálculo do próprio motor), por isso o mesmo item pode chegar a 100% quando muitas respostas batem.
- Confiança mínima da base: 50%. Itens abaixo disso não aparecem. Precedência E, `ExamineAll` desligado.

Resultado do build atual:

| Base | Itens | Regras |
|---|---|---|
| famosos.bcm | 100 | 400 |
| filmes.bcm | 100 | 400 |

Composição dos dados. Famosos: 30 atores/atrizes, 25 cantores, 25 personagens fictícios, 11 atletas, 5 apresentadores e 4 outros; 37 do Brasil, 36 dos EUA, 12 do Reino Unido e 15 de outras origens. Filmes: 70 filmes, 18 séries e 12 novelas; 47 nacionais e 53 internacionais; 13 até 1979, 6 dos anos 1980, 18 dos anos 1990, 36 dos anos 2000, 22 dos anos 2010 e 5 dos anos 2020.

## Fontes

Cada linha dos CSVs tem uma coluna `source` com a URL usada (em geral a página do item na Wikipedia). Atributos físicos (cabelo, olhos, altura) vieram da própria página, do Wikidata, de wiki de fãs (personagens) ou da imagem principal da página.

## Consultas

As 10 consultas abaixo foram feitas no Expert SINTA (Wine) e o autor confirmou que funcionaram. Os resultados esperados vêm de uma simulação em Python do motor (mesmas regras do `.bcm`, combinação `a + b - a*b`, mínimo de 50%); as porcentagens exatas não foram anotadas na tela do SINTA, então não afirmo tê-las observado lá. Pergunta não citada = DESCONHECIDO.

**Famosos**

| # | Respostas | Resultado esperado |
|---|---|---|
| 1 | tipo atleta, sexo masculino, origem Brasil, época até 1970, cabelo preto e curto, altura média, traço uniforme, gênero esporte, obra Copa do Mundo de 1970 | Pelé 100%, Jackie Chan 85%, Cristiano Ronaldo e Usain Bolt 70% |
| 2 | cabelo castanho e longo, altura baixa, traço nenhum (resto desconhecido) | Salma Hayek, Angelina Jolie, Anitta e Fernanda Lima, 55% cada |
| 3 | cabelo preto, olhos azuis, altura baixa (resto desconhecido) | Mario e Marta 85%; Superman, Mulher-Maravilha, Wolverine, Homem de Ferro e Batman 55% |
| 4 | tipo cantor(a), gênero MPB, obra Carolina | Seu Jorge 95% |
| 5 (incomum) | tipo atleta, sexo feminino, origem Ásia, época até 1970 | nenhum resultado |

**Filmes**

| # | Respostas | Resultado esperado |
|---|---|---|
| 6 | formato filme, gênero policial, estilo sombrio, anos 2000, 121-150 min, origem nacional, ator Alexandre Rodrigues, diretor Fernando Meirelles, público adulto, baseado em livro | Cidade de Deus 99,9%; Breaking Bad 85%; Pixote, Carandiru, Tropa de Elite e Meu Nome Não É Johnny 70%; Cidade dos Homens 55% |
| 7 | gênero terror, estilo tenso, anos 1980 | O Iluminado 95% |
| 8 | formato novela, gênero romance, estilo emocionante, anos 2000, origem nacional, atriz Giovanna Antonelli, diretor Jayme Monjardim, público adulto | O Clone 100%; Senhora do Destino e Caminho das Índias 96%; Diário de uma Paixão e A Escrava Isaura 85% |
| 9 | ator Wagner Moura, gênero ação | Tropa de Elite 2 95% |
| 10 (incomum) | formato novela, gênero terror, estilo engraçado, até 1979, origem internacional, público infantil, baseado em quadrinhos | Friends e The Office 55% (são séries: a regra que casou não usa o formato) |

As consultas 5 e 10 testam respostas incomuns: a 5 não casa nada, e a 10 ainda recomenda algo mesmo com respostas contraditórias entre si.

## Limitações

- O sistema precisa de várias respostas. Uma resposta sozinha quase sempre não casa nenhuma regra (todas têm 2 ou mais premissas) e o resultado vem vazio.
- Há células vazias nos dados, principalmente cor dos olhos (62 de 100 famosos) e altura (52 de 100); itens sem esses dados dependem de outras regras.
- Estilo, público e época são julgamento do autor, não fato objetivo.
- `obra famosa` é texto livre com 91 opções, e `ator principal` e `diretor` também; o usuário precisa escolher da lista, sem digitação livre.
- Filmes com mais de um diretor listam só o primeiro. Para série e novela, `duração` deve ficar sem resposta.
