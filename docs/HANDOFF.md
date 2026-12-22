# Passation — Proactive Command (branche `claude/compassionate-goldberg-ubf1vp`)

**Prêtre guerrier implémenté** (table `PRAYERS`, config `priest_logic`, pas encore testé en jeu) : remplace la tâche 1 plus bas.
Marteau et Bouclier de foi si un autre allié est au corps à corps dans le rayon de la prière, Feu de l'âme si le prêtre est au
corps à corps ; bouton pressé côté UI (`PerformAbilityForOwner`). Essais utilisateur : sorcier à cheval bien meilleur qu'à pied
(Mort 131, Cieux 128, Vie 160 soldats restants sur 287 ; une bataille chacun).

**Répurgateur implémenté** (`hunter_logic`, pas encore testé en jeu) : Elspeth (Gardien du temps, Darkwalker, à cheval = prêtre guerrier) ajoutée, non testée en jeu.
Ingénieur (restock, tir mercuriel, tir sur la ligne ennemie la plus
blindée) ajouté, non testé en jeu. `hunt` dans le script principal (charge au CaC les seigneurs/héros
uniquement ; chargé par une autre unité, fuit s'il est 25 % plus rapide, sinon reste), Accusation (table `HUNTER`) et Glissant (table `PRAYERS`) dans le script de sorts.
Prêtre guerrier vérifié en jeu : 11 `PRIEST` sur 11 suivis du `USED`, y compris pendant qu'il est tenu par l'IA.

**Dernière session** : la branche de travail est maintenant `claude/compassionate-goldberg-ubf1vp` (contient toute
`claude/vibrant-fermat-raypjt`). La Comète exige une cible au corps à corps stable depuis 5 s ; ses lignes `RESULT` sont mesurées à
18 s (les anciennes, à 7 s, précédaient l'impact et ne valent rien). Chain Lightning n'est parti qu'une fois dans la dernière bataille :
probablement à cause de la marge de 30 m sans allié en mêlée (question posée à l'utilisateur).

Résumé des sessions précédentes pour repartir au même point. L'utilisateur parle français (répondre en français). Il n'a pas de copie
locale du code : je construis le pack ici (`python3 tools/build_mod.py --no-catalog`) et je lui envoie `dist/proactive_command.pack`
avec `SendUserFile` (il le copie dans `F:\Steam\steamapps\common\Total War WARHAMMER III\data`). Il teste en bataille fictive et colle
`proactive_command_log.txt` (à côté de `Warhammer3.exe`) dans la conversation. Je ne peux rien vérifier dans le jeu moi-même.

Tests hors ligne : `pip install lupa` puis `python3 test/run_tests.py` (61 scénarios, tous OK à la fin de la session).
Branche de travail : `claude/vibrant-fermat-raypjt` (poussée). Elle contient toute la branche `claude/keen-wright-cliowd` (PR #1,
https://github.com/K4erel/twwh3-proactive-command/pull/1, ne pas en créer d'autre, ne pas surveiller la PR) **plus** 7 commits listés plus bas.
Ne pas créer de PR sans demande explicite. Messages de commit : terminer par les lignes d'attribution demandées par le système.

## Méthode de travail avec l'utilisateur

1. Pour un nouveau lanceur : lui lister les sorts depuis `mod_src/script/proactive_command/pc_catalog.lua` (nom, clé, type `ty`/`ai`,
   portée `rng`, mana, recharge `cd`, durée, cible `te` ennemi / `tf` allié, `ff` = tir ami), il donne les priorités et les règles de cible.
2. J'implémente dans le script de sorts, j'ajoute des scénarios dans `test/run_tests.py`, je mets à jour `CHANGELOG.md` (section Unreleased),
   je construis le pack, je commite, je pousse et j'envoie le pack.
3. Il rejoue **le même départ** (287 soldats en 8 unités contre 1141 soldats en 20 unités ; ses logs commencent par `strength at start`)
   et colle le journal. Il laisse ensuite les unités se débrouiller seules. Il joue à **vitesse accélérée** (voir le bug d'horloge plus bas).
4. Les logs donnent : lignes `PLAN` (ordre de sort), `USED` (sort lancé), `RESULT` (effet mesuré 4 à 20 s après), totaux `spell effects`,
   `strength at start` / `strength at end` (soldats vivants des deux camps ; ennemis = visibles seulement).

## Ce qui a été fait depuis la branche de la PR

Script de sorts `mod_src/script/battle/mod/proactive_command_cast.lua` :
- **Table de lores** `LORES` (Mort, Cieux, Vie) avec un seul exécuteur `run_lore_plans` ; chaque lore a sa table de sorts, son ordre,
  ses règles de cible (`death_target`, `life_target`, `heavens_target`) et un drapeau de config (`death_logic`, `life_logic`, `heavens_logic`)
  plus `*_dry_run`. Le lanceur est détecté par l'un de ses sorts (`caster_lore(uid)`), n'est jamais confié à l'IA du jeu
  (`S.plan_casters`). Fonction commune `plan_from(spells, order, target_fn, u, snap, winds, hold_mana)`.
- **Sorcier de la Vie / de jade** (`wh_dlc05_emp_cha_wizard_life_*`) : Shield of Thorns (unité non-personnage la plus précieuse au corps à corps,
  ≤150 m, pas deux fois la même unité pendant `lock`), The Dwellers Below (grosse unité ≥25 soldats **immobile ou au corps à corps dans un
  attroupement** d'au moins `aoe_cluster_min` = 2 unités, alliés touchés acceptés), Awakening of the Wood (sorcier isolé : aucun allié à
  50 m et un ennemi à ≤30 m qui l'attaque), Regrowth (allié ≤30 % de vie). Ordre : Thorns > Dwellers > Awakening > Regrowth. Pas de réserve de mana.
- **Sorcier céleste** (`wh_main_emp_cha_wizard_heavens_*`) : ordre actuel **Chain Lightning** (unité non-personnage ≥15 soldats, largeur
  `ordered_width()` ≤25 m, aucun allié à ≤30 m) > **Comet of Casandora** (grosse unité immobile ou au corps à corps, préférence à celle qui a le
  plus d'unités autour, pas de contrainte d'alliés) > **Curse of the Midnight Wind** (« souffle de minuit », unité ennemie avec le plus d'unités
  ennemies **au corps à corps** à ≤`heavens_curse_radius` 25 m, au moins `heavens_curse_min_units` 2). Thunderbolt et Wind Blast ont été
  **retirés** à la demande de l'utilisateur (ils vidaient le mana). Harmonic Convergence n'est jamais lancé.
  `heavens_hold_mana = true` : si un sort mieux classé a une cible mais que le mana manque, les moins chers attendent. **Non vérifié en jeu** :
  on ne sait pas si `CanCurrentlyPerform` devient faux quand le mana manque, donc l'état « prêt mais mana insuffisant » est reconstitué avec
  `sp.cd` et `C.attempt` (voir `plan_from`).
- **Bilan des sorts** : `fx_record` / `check_effects` / `fx_summary` (lignes `RESULT`, totaux dans `cast summary` et `cast stopped`).
  Les mesures mélangent l'effet du sort et celui du combat ; Shield of Thorns/Regrowth ne sont pas lisibles ainsi (« health gained » négatif sans sens).
- **Journal de forces** : `strength at start` / `strength at end` (début/fin de bataille).
- **Bug d'horloge corrigé** : le script de sorts dédupliquait ses deux timers avec `os.clock()` (temps réel) ; à vitesse de jeu accélérée il
  tournait à ~1/3 de vitesse et tous ses délais étaient allongés. `C.now` suit maintenant `proactive_command.state.now` (secondes de bataille).
  Les anciens journaux (avant ce correctif) ne sont pas comparables.

Script principal `mod_src/script/battle/mod/proactive_command.lua` :
- **La cavalerie qui se bat ne fuit pas** : `cavalry_evade_melee_memory` (10 s) et `cavalry_evade_min_enemy` (15 m) dans `evade_cavalry`
  (aussi pour les tireurs montés et les sorciers montés). Plus aucun `EVADE` à ≤15 m dans les derniers journaux.

Commits depuis la PR (du plus ancien au plus récent) : `d6a9dcd` Vie, `7e524e6` Cieux, `667d901` bilan des sorts, `1662929` cavalerie + Comète/Dwellers,
`e77293f` Thunderbolt/Comète immobiles + forces, `79f3b82` horloge, `9765dfc` Cieux sans Thunderbolt/Wind Blast + Curse + réserve de mana.

## Résultats mesurés (même départ, une seule bataille par cas, anciennes versions avant le correctif d'horloge pour Cieux/Vie/Mort)

| Cas | Soldats à la fin (début 287, 316 sans sorcier avec une cavalerie ajoutée pour égaliser la valeur d'armée) | Ennemis visibles | Durée |
|---|---|---|---|
| Mort | 198 (−89) | 12 | 467 s |
| Vie | 108 (−179) | 31 | 577 s |
| Cieux | 69 (−218) | 21 | 1041 s |
| Sans sorcier | 40 (−276) | 34 | 708 s |

Tous gagnent en tuant ~1110-1130 ennemis ; la différence est dans les pertes. Le Mort ressort devant (ses malus semblent compter plus que ses dégâts
directs), mais une bataille par cas ne suffit pas : à refaire au moins deux fois avec la version actuelle. Problème trouvé chez les Cieux : Chain Lightning
(le meilleur sort : 60 → 30-33 soldats par lancer) n'a été lancé qu'une fois dans la bataille parce que Wind Blast/Thunderbolt dépensaient le mana
dès 5-6 ; Thunderbolt a presque toujours raté. C'est ce que corrige la dernière version (à vérifier avec un nouveau journal : combien de lancers de
Chain Lightning/Comète/Curse).

Les Vents de Magie sont communs à toute l'armée : l'utilisateur se limite à **un sorcier par bataille**, pas de coordination multi-sorciers.

## Pièges et leçons (à garder)

- Pas de `str:method()` sur le tick modèle (voir AGENTS.md). Le script de sorts lit les capacités côté UI (`C.ab`) et ne fait que des appels
  de contrôleur côté modèle. Le mock refuse les mélanges.
- Pièges de test : un ennemi à moins de 50 m déclenche le transfert à l'IA avant la logique testée (placer à >50 m ou l'approcher après
  `M.advance(2)`) ; le mock lit `hp` (pas `hp_frac`), `width` est lu par `ordered_width()` (affecter après `add_unit`) ; `can()` du mock
  inclut le mana ; les scénarios sont du Lua dans des docstrings Python ; ajouter les types d'unités à `test/test_catalog.lua` si leur catégorie compte.
- Pour envoyer un fichier : `SendUserFile` avec un JSON propre (un envoi a échoué une fois sur un JSON mal formé, le renvoyer).

## Prochaines tâches

1. **Prêtre guerrier** (Empire, `wh_main_emp_cha_warrior_priest_0/_1/_2`) : liste des capacités déjà donnée à l'utilisateur, **il doit encore
   donner ses priorités**. Capacités sans mana, centrées sur le prêtre (portée 0, pas de cible à choisir : il faut choisir le *moment*) :
   Hammer of Sigmar `wh_main_spell_bound_hammer_of_sigmar` (augment de zone, cd 60, durée 25), Soulfire `wh_main_spell_bound_soulfire`
   (bombardement centré sur lui, rayon 18, **tir ami**, cd 90), versions « Grand » `wh_dlc04_spell_bound_hammer_of_sigmar_upgraded` /
   `wh_dlc04_spell_bound_soulfire_upgraded`. Possibles prières `wh3_cp1_character_abilities_{magic,offense,protection}_prayer` (Arcane Hymn,
   Mantra of Righteousness, Mantra of Invigoration ; non confirmées pour ce prêtre). Demander : quand lancer (nombre d'ennemis proches,
   prêtre au corps à corps ou non, alliés autour), dans quel ordre. Le mécanisme `LORES` ne suffit peut-être pas tel quel (pas de cible, pas de mana) :
   adapter (`perform_special_ability(key, unité)` sur lui-même ?) et vérifier avec le journal.
2. Confirmer en jeu la réserve de mana des Cieux et le nouveau Curse (nouveau journal), puis éventuellement ajouter une réserve équivalente pour
   The Dwellers Below (Vie).
3. Les seigneurs (Karl Franz) restent sur l'ancien système (« the AI cast nothing » fréquent) : l'utilisateur a dit de les laisser pour l'instant.
4. Idées non faites : `SHELTER CAVALRY` a été vu une fois en jeu (cavalerie qui charge le chargeur des tireurs), mais l'utilisateur a signalé une charge où les cavaliers ne sont pas venus aider ; le message « went idle right after its unit was handed back (was the order
   lost?) » apparaît souvent pour la cavalerie, cause non étudiée.
