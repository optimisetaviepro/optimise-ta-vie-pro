---
name: duel-courbes
description: Crée des vidéos verticales animées (Reels, TikTok, Shorts 1080×1920) qui comparent deux courbes ou plus en « duel » façon « x² vs 1.1ˣ, qui gagne à la fin ? » : la caméra suit les courbes, zoome à mesure que les valeurs explosent, marque les croisements, ralentit au moment où l'une dépasse l'autre et annonce le gagnant. Marche avec des fonctions mathématiques ET des données réelles (actions Nvidia vs AMD, Apple vs Microsoft, Bitcoin vs or, S&P 500 vs CAC 40, « 1 000 $ investis en 2015 »…). À utiliser dès que l'utilisateur demande de comparer deux choses en vidéo ou en courbes animées, une vidéo « X vs Y », un duel de courbes, ou une vidéo du même style qu'un exemple de comparaison de courbes.
---

# Duel de courbes : vidéo verticale

Moteur : `scripts/render.py` (matplotlib + ffmpeg). Données boursières : `scripts/fetch_data.py` (Yahoo Finance).
Exemples de config : `examples/maths.json`, `examples/nvidia-amd.json` et `examples/nasdaq-sp500.json` (données FRED).

Prérequis (une fois) : `python3`, `ffmpeg`, puis `pip install matplotlib numpy scipy`.

## Procédure

1. **Interpréter la demande.** Choisis les défauts toi-même, sans poser de questions, sauf si la demande est vraiment ambiguë.
   - Deux entreprises ou deux actifs cotés (« Nvidia vs AMD ») → mode `data`, `normalize: "invest"`, 1 000 investis il y a environ 10 ans, cours hebdomadaires ajustés. C'est la seule comparaison juste : le prix brut d'une action ne veut rien dire d'une société à l'autre.
   - Deux formules → mode `function`. Pour `x_range`, va un peu au-delà du dernier croisement (environ ×2).
   - Autre métrique (chiffre d'affaires, capitalisation, population…) → mode `data` avec un CSV fait main (voir « Données »).
2. **Récupérer les données** (mode `data`) :
   ```bash
   python3 scripts/fetch_data.py NVDA AMD --start 2015-01-01 --interval 1wk --outdir <dossier>/data
   ```
   La sortie JSON donne, par ticker, le nom, la devise, la source, ainsi que le premier et le dernier point. Vérifie que la période et la devise sont cohérentes.
3. **Écrire la config JSON** dans un dossier de travail, en partant d'un exemple. Les chemins sont relatifs au fichier de config.
4. **Prévisualiser** : `python3 scripts/render.py config.json --preview` produit `<output>_preview.jpg`, une image toutes les 2 s. **Lis cette planche** et vérifie :
   - les étiquettes sont lisibles et ne se chevauchent pas ;
   - les courbes restent dans le cadre ;
   - le verdict est juste ;
   - aucun texte n'est coupé.

   Corrige la config si besoin.
5. **Rendre** : `python3 scripts/render.py config.json`. Compte environ 1 min pour 30 s de vidéo. Vérifie le MP4 (`ffprobe`) et envoie-le à l'utilisateur.
6. **Prévenir l'utilisateur, pour la musique** : elle n'est pas incluse par défaut. Le plus simple est d'ajouter un son tendance directement dans Instagram ou TikTok, ce qui évite les problèmes de droits. Avec un fichier audio libre de droits, utilise `"music": "fichier.mp3"`.

## Données

- **Ne jamais inventer de valeurs.** Les cours viennent de `fetch_data.py` (Yahoo Finance). Si le réseau bloque ce site, demande à l'utilisateur d'autoriser `query1.finance.yahoo.com` et `query2.finance.yahoo.com`. Si Yahoo répond 429 (trop de requêtes, fréquent depuis un serveur cloud), demande à l'utilisateur un CSV exporté depuis Yahoo Finance, Boursorama ou Investing.com : `fetch_data.py` ne sert alors à rien.
- **Tiingo (actions US, cours ajustés), repli automatique quand Yahoo échoue** : il faut une clé gratuite (tiingo.com → API → Token). Dans une session cloud, l'utilisateur l'ajoute dans les réglages de l'environnement, sous « Network secrets » : hôte `api.tiingo.com`, en-tête `Authorization`, valeur `Token <clé>`. Ailleurs, utilise la variable d'environnement `TIINGO_API_KEY`. Pour forcer Tiingo : `fetch_data.py tiingo:NVDA tiingo:AMD …`.
- **FRED (Fed de St. Louis), source de secours fiable pour les indices** : `python3 scripts/fetch_data.py fred:NASDAQ100 fred:SP500 --start 2016-12-19 --outdir data` (hôte `fred.stlouisfed.org`). Séries utiles : `NASDAQ100` (depuis 1986), `NASDAQCOM` (Nasdaq Composite, depuis 1971), `SP500` (**10 dernières années seulement**, licence), `DJIA` (10 ans), `CBBTCUSD` (Bitcoin). Ce sont des indices hors dividendes : précise-le dans `source`.
- **CSV fait main** (chiffre d'affaires annuel, etc.) : colonnes `date,value`, avec une date `AAAA-MM-JJ` ou une année (`2019`). Le séparateur peut être `,` ou `;`. Utilise uniquement des chiffres vérifiables et indique la source dans `source`.
- **Plusieurs colonnes** : `"column": "nom_colonne"` dans la série.
- **Tickers Yahoo usuels** :

| Actif | Ticker | Actif | Ticker |
|---|---|---|---|
| S&P 500 | `^GSPC` | Bitcoin | `BTC-USD` |
| Nasdaq 100 | `^NDX` | Ethereum | `ETH-USD` |
| CAC 40 | `^FCHI` | Or (future) | `GC=F` |
| MSCI World (ETF) | `URTH` | LVMH | `MC.PA` |
| TotalEnergies | `TTE.PA` | Airbus | `AIR.PA` |

  Actions US : le ticker habituel (`NVDA`, `AMD`, `AAPL`, `MSFT`, `TSLA`, `AMZN`, `GOOGL`, `META`, `INTC`).
- **Devises différentes** (par exemple `MC.PA` en EUR contre `AAPL` en USD) : avec `normalize: "invest"`, la courbe montre le multiplicateur de chaque actif dans sa propre devise. Précise-le dans `source`, ou utilise `base100` (`currency` n'est alors pas affichée).

## Couleurs de marque (fond sombre)

NVIDIA `#76B900` · AMD `#ED1C24` · Intel `#0071C5` · Apple `#A2AAAD` · Microsoft `#00A4EF` · Tesla `#E82127` · Amazon `#FF9900` · Google `#4285F4` · Meta `#0866FF` · Bitcoin `#F7931A` · Ethereum `#8C8CFF` · Or `#FFD700` · S&P 500 `#4da3ff` · CAC 40 `#2D6BE4`.

Si deux couleurs se ressemblent (Tesla et AMD sont toutes deux rouges), remplace l'une par une couleur de la palette par défaut (`#4da3ff`, `#ff4d5e`, `#ffc83d`, `#9b6bff`). N'ajoute pas de logos : les noms et les couleurs suffisent.

## Référence de la config

| Clé | Défaut | Rôle |
|---|---|---|
| `series` | (obligatoire) | Liste de 2 à 4 séries `{label, color, expr}` (fonction) ou `{label, color, csv, column?}` (données) |
| `title` / `subtitle` | `""` / `"qui gagne à la fin ?"` | Textes en haut. La syntaxe LaTeX est permise entre `$…$` ; **pour écrire un symbole dollar, tape `\\$` dans le JSON** |
| `brand` / `source` | `""` | Pseudo en bas / ligne de source en petit (recommandée pour la finance) |
| `mode` | auto | `function` si toutes les séries ont une `expr`, sinon `data` |
| `x_range` | `[-1.6, 200]` | Mode `function` : intervalle de x |
| `start` / `end` | toute la période commune | Mode `data` : `"2015-01-01"` ou une année |
| `normalize` | `null` | `"invest"` (montant investi, voir `invest_amount` et `currency`) ou `"base100"` |
| `invest_amount` / `currency` | `1000` / `"$"` | Pour `invest` |
| `duration` | `30` | Secondes ; la fin comprend `hold` (3 s, verdict affiché) et `fade_out` (1,2 s) |
| `pacing` | `log` (function) / `linear` (data) | `log` : x avance de plus en plus vite (effet de zoom arrière) |
| `slowdown` | `true` | Ralentit autour des croisements, fortement autour du dernier |
| `keys` | `null` | Rythme manuel : `[[t_sec, x], …]`, qui remplace `pacing` et `slowdown` |
| `y_scale` | `"linear"` | `"log"` pour des écarts énormes (le linéaire a plus d'impact visuel) |
| `show_date` | `true` en data | Mois et année en cours, en grand dans le graphique |
| `show_values` | `true` en data | Valeur affichée sous le nom en tête de courbe |
| `verdict` | `"auto"` | Texte final : `"auto"`, texte libre, ou `null` pour ne rien afficher |
| `music` | `null` | Fichier audio mixé avec fondu de sortie |
| `width`, `height`, `fps` | `1080`, `1920`, `30` | Format |
| `output` | `"duel.mp4"` | Fichier de sortie |
| `bg`, `accent`, `text`, `grid`, `axis` | thème sombre | Couleurs du thème |

Expressions disponibles en mode `function` : `x`, `+ - * / **`, `sin cos tan exp log ln log2 log10 sqrt abs arctan sinh cosh tanh floor factorial gamma pi e`.

## Idées d'accroches (sous-titre)

- « 1 000 $ investis en 2015 : qui gagne ? »
- « Lequel t'aurait rendu riche ? »
- « Le dépassement arrive à la fin… »
- Maths : « qui gagne à la fin ? », « attends le croisement », « l'exponentielle gagne toujours ? ».
- Duels de maths qui marchent bien : `x**100` vs `1.01**x` (croisement très tardif), `factorial(x)` vs `2**x`, `log(x)` vs `x**0.1`, `x**3` vs `2**x`.

## Série en une commande (`scripts/batch.py`)

Une config peut contenir `"fetch": {"tickers": [...], "start": "AAAA-MM-JJ", "interval": "1wk"}` : `batch.py` télécharge alors les données dans `data/`, à côté de la config, puis rend la vidéo. Un échec n'arrête pas la série, et un résumé final liste les réussites et les échecs.

`examples/populaires/` contient 10 duels prêts à l'emploi (Meta vs Google, Apple vs Microsoft, Nvidia vs Intel, Tesla vs Toyota, Amazon vs Walmart, Netflix vs Disney, Coca vs Pepsi, Bitcoin vs Or, Nike vs Adidas, McDonald's vs Starbucks). Copie d'abord le dossier ailleurs, pour ne pas écrire les vidéos dans le repo :
```bash
cp -r examples/populaires /chemin/travail && python3 scripts/batch.py /chemin/travail --preview   # contrôle
python3 scripts/batch.py /chemin/travail                                                         # 10 MP4 dans videos/
```
Les actions passent par Yahoo, avec repli sur Tiingo (clé requise, voir « Données »).

## Style « trendy » (`scripts/trendy/`), à préférer pour TikTok

Vidéo de 22 s avec cartes VS, compteurs, couronne du leader, alertes « X passe devant », écran de victoire et bande-son synthétisée (libre de droits). Tout est converti en euros et tient hors des zones masquées par TikTok.

1. Duels : `duels.json` (`a` et `b` = nom, emoji, couleur, ticker Yahoo). Les tickers `.PA` sont lus en euros, les autres en dollars.
2. Données : un CSV `date,value` hebdomadaire par ticker, plus `EURUSD=X.csv`. Si `fetch_data.py` reçoit un 429 de Yahoo, un `curl -A "Mozilla/5.0"` espacé d'une seconde par ticker passait le 30/12/2026.
3. `python3 prep.py <csv> <jobs>` puis, avec `FONT_DIR` = dossier `files` du paquet npm `@fontsource/bricolage-grotesque` :
   `node render.js jobs/X.json X --stills 0,8,17.6,20.5` (contrôle), puis `node render.js jobs/X.json X.mp4` (environ 1 min).
