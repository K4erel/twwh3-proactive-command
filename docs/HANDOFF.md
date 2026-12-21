# Passation — Proactive Command (branche `claude/keen-wright-cliowd`, PR #1)

Résumé de la session précédente pour repartir au même point. L'utilisateur parle français. Il n'a pas de copie locale du code :
je construis le pack ici (`python3 tools/build_mod.py --no-catalog`) et je lui envoie `dist/proactive_command.pack` (fichier à copier dans
`F:\Steam\steamapps\common\Total War WARHAMMER III\data`). Il teste en bataille fictive et colle `proactive_command_log.txt`
(à la racine du jeu, à côté de `Warhammer3.exe`) dans la conversation. Je ne peux rien vérifier dans le jeu moi-même.

PR : https://github.com/K4erel/twwh3-proactive-command/pull/1 (ne pas en créer d'autre, ne pas surveiller la PR : l'utilisateur a refusé).
Tests hors ligne : `pip install lupa` puis `python3 test/run_tests.py` (60 scénarios, tous OK à la fin de la session).

## Ce qui a été changé (tout est dans la PR)

Script principal `mod_src/script/battle/mod/proactive_command.lua` :
- **Déclencheur de mêlée** : `ai_trigger_range = 50` (m). Une unité inactive n'est confiée à l'IA du jeu que si un ennemi vivant est à cette distance
  (attente `idle_delay_under_attack`, 1,5 s). `0` = ancien comportement.
- **Arrêt de poursuite** : `stop_chasing = true`, `stop_chasing_window = 4`. Une unité qui vient de combattre et court après un ennemi en fuite est arrêtée
  (ordre `goto_location_angle_width` vers sa propre position), seulement si un autre ennemi non fuyant est à `ai_trigger_range`. Sinon elle peut poursuivre.
- **Tireurs sans ligne de tir** : `reposition_missiles` (`reposition_trigger` 75, `reposition_min_distance` 40, `reposition_wait` 3).
- **Tireurs chargés** : `shelter_missiles` : abri derrière une unité de mêlée amie inactive (`shelter_range` 100), sinon fuite seulement si au moins 25 % plus
  rapide (`shelter_min_speed_ratio` 1.25), assez loin pour `shelter_shoot_time` (12 s) de tir, max `shelter_retreat_max` (80). Réévalué chaque tick tant qu'il reste.
- **Cavalerie** : jamais confiée à l'IA (`ai_include_cavalry = false`) ; elle charge l'unité qui charge des tireurs qui ne peuvent pas fuir si elle est inactive à
  `shelter_cavalry_range` (30) ; les tireurs reculent de `shelter_backstep` (30).
- **Évitement de charge** (`cavalry_evade`, `cavalry_evade_distance` 50) pour la cavalerie, les **cavaliers tireurs** (catégorie à part : `is_mounted_missile`,
  jamais d'IA, ne défendent pas les tireurs, pas d'abri) et les **sorciers montés** (`is_mounted_caster`), seulement si 25 % plus rapides.

Script de sorts `mod_src/script/battle/mod/proactive_command_cast.lua` :
- **Sorcier de la Mort (améthyste)**, `death_logic = true` : le mod choisit et vise les sorts (`uc:perform_special_ability(key, unité)`), ordre
  Spirit Leech (seigneur/héros, ≤95 m) > Fate of Bjuna (unité ≥ `death_min_men` 25 soldats, ≤95 m) > Soulblight (unité de mêlée la plus défendue, hors
  seigneur/héros, ≤195 m) > Doom & Darkness (moral ≤ `death_low_morale` 0.4 ou vacillante). Réserve de mana pour Bjuna (`death_reserve`), 4 s entre deux sorts
  (`death_cast_gap`), `death_dry_run` pour ne que journaliser. Les autres sorts de la lore ne sont jamais lancés. Le sorcier n'est plus confié à l'IA
  (le script principal le saute : `S.plan_casters`). Détection d'un sorcier de la Mort par ses sorts (`wh_main_spell_death_*`), pas par le type d'unité.
- **Journal `USED` corrigé** : une unité tenue par un contrôleur/IA voit toutes ses capacités « indisponibles » ; seuls les passages à `active` comptent maintenant.
- Les seigneurs (Karl Franz) restent sur l'ancien système (pris par l'IA du jeu, souvent « the AI cast nothing »). L'utilisateur a dit de les laisser pour l'instant.

`CHANGELOG.md` section « Unreleased » décrit tout ça ; `AGENTS.md` a une note sur le plantage d'horloge.

## Erreurs rencontrées et leçons

1. **Push 403** au début (app GitHub non installée) : résolu par l'utilisateur, la branche est poussée.
2. **Config utilisateur** (`proactive_command_config.lua`, racine du jeu) : `default_mode_units = "off"` ignorait les troupes ; `ai_trigger_range = 100` dans son
   fichier écrasait le défaut ; un journal affichait `auto engage: false`. Config actuelle conseillée : `auto_engage = true`, `auto_cast = true`,
   `default_mode_units = "full"`, `default_mode_characters = "full"`, `ai_trigger_range = 50`, `ai_defend_radius = 60`.
3. **Charges dans le vide** des épéistes : rayon `ai_defend_radius` 120 (> déclencheur) ; ramené à 60 dans sa config, problème disparu.
4. **Fuite des tireurs trop faible** : seuil de vitesse 10 % (3,3 vs 3,0) rejeté à cause de l'arrondi, puis fuite inutile avec peu d'avance (rattrapés sans tirer) →
   seuil relevé à 25 %, fenêtre de tir 12 s, plafond 80 m ; décision réévaluée à chaque tick (avant : 10 s de pause, charge à 19 m déjà trop tard).
5. **Plantage d'horloge** (`TRACE: bm:time_elapsed_ms() stopped returning a number (got function)`, mod mort pour le reste de la bataille) juste après l'introduction
   de `how:find(...)` (méthode de chaîne) sur le tick modèle. Supprimé, plus revu depuis (toutes les batailles suivantes OK). Cause non prouvée. **Règle : pas de
   `str:method()`, utiliser des booléens** (noté dans AGENTS.md). Cause connue du projet : du code d'aide à la décision mal placé sur le tick modèle.
6. **Faux `USED`** en rafale (voir plus haut) : corrigé.
7. **Pièges des tests** : un ennemi à moins de 50 m déclenche le transfert à l'IA avant la logique testée (placer à >50 m) ; les scénarios sont du Lua dans des
   docstrings Python (pas d'interpolation Python) ; le mock fixe `wavering = false` (l'affecter après `add_unit`) ; ajouter les types d'unités à
   `test/test_catalog.lua` si leur catégorie compte.

## Vérifié en jeu (journaux de l'utilisateur)

OK : déclencheur 50 m, transfert/rendu des troupes de mêlée, arrêt de poursuite, évitement de charge (cavalerie, sorcier monté), abri/maintien des tireurs,
sorcier de la Mort : 7 ordres `DEATH PLAN` sur 7 suivis du `USED` du même sort.
Jamais vu en jeu : la cavalerie qui défend des tireurs (`SHELTER CAVALRY`), le repositionnement réel des tireurs sans ligne de tir (seulement « no better spot found »).

## Prochaine tâche : un autre sorcier (autre lore)

L'utilisateur choisira la lore ; il donnera une liste de priorités (quels sorts, dans quel ordre, quelle cible : seigneur/héros, grosse unité, unité en mêlée, faible moral,
allié, quels sorts exclure). Proposition de méthode : lui envoyer d'abord la liste des sorts de la lore tirée de `mod_src/script/proactive_command/pc_catalog.lua`
(nom, type `ty`/`ai`, portée `rng`, mana, recharge `cd`), puis généraliser le code actuel : la table `DEATH` et `death_plan`/`death_target` du script de sorts
deviennent une table de lores (détection par un sort de la lore, ordre de priorité, règles de cible par sort, réserve de mana), en gardant le sorcier hors de l'IA
du jeu (`S.plan_casters`). Attention aux sorts de soutien (cible alliée : `tf`/`ts`) et de zone avec tir ami (`ff = true`) : prévoir qui est visé et ne jamais toucher les alliés.
