--------------------------------------------------------------------------------
-- Proactive Command: auto-cast (Total War: WARHAMMER III battle mod)
--
-- A small script of its own, next to proactive_command.lua (idle units). It only reads what
-- that script publishes (the battlefield snapshot, the "off" modes) and has its own timers,
-- config keys, hotkey and state, so an error here can never stop idle units from moving.
--
-- How it casts: it does NOT score spells itself. When one of your units has an ability or
-- spell ready and an enemy is within reach, the unit is handed to the game's own battle AI
-- (the engine's AI unit planner, the same thing that plays enemy lords) for a few seconds.
-- The AI uses its own ability rules (CA's battle_ai_abilities_usage tables) and its own
-- Winds of Magic management. As soon as the unit has cast (or the hold time is over) it is
-- handed straight back to you. Your own commands are never overridden: units that are
-- moving, that you are aiming a spell with, or that you have set to "off" are left alone.
--
-- Optional user config (same file as the main script, next to Warhammer3.exe):
--   proactive_command_config.lua   ->  return { auto_cast = true, cast_hold_seconds = 8, ... }
-- Log lines go into proactive_command_log.txt through the main script, tagged [cast].
--------------------------------------------------------------------------------

local VERSION = "0.1.1"

if proactive_command_cast_loaded then return end

-- Development mode (see proactive_command.lua): run a loose copy of this script instead.
if not PROACTIVE_COMMAND_CAST_DEV_CHILD and loadfile then
    local dev_path
    local cfg_chunk = loadfile("proactive_command_config.lua")
    if cfg_chunk then
        if setfenv then setfenv(cfg_chunk, {}) end
        local ok, t = pcall(cfg_chunk)
        if ok and type(t) == "table" and type(t.dev_cast_script_path) == "string" and t.dev_cast_script_path ~= "" then
            dev_path = t.dev_cast_script_path
        end
    end
    if dev_path then
        local chunk, err = loadfile(dev_path)
        if chunk then
            if setfenv and getfenv then setfenv(chunk, getfenv(1)) end
            PROACTIVE_COMMAND_CAST_DEV_STATUS = "running the development copy " .. dev_path
            PROACTIVE_COMMAND_CAST_DEV_CHILD = true
            local ok, e = pcall(chunk)
            PROACTIVE_COMMAND_CAST_DEV_CHILD = nil
            if not ok then
                PROACTIVE_COMMAND_CAST_DEV_STATUS = "the development copy " .. dev_path .. " stopped with an error: " .. tostring(e)
                if out then pcall(out, "Proactive Command cast: " .. PROACTIVE_COMMAND_CAST_DEV_STATUS) end
            end
            if proactive_command_cast_loaded then return end
        else
            PROACTIVE_COMMAND_CAST_DEV_STATUS = "could not load the development copy (" .. tostring(err) .. "), using the packed copy"
        end
    end
end
proactive_command_cast_loaded = true

--------------------------------------------------------------------------------
-- Configuration
--------------------------------------------------------------------------------

local DEFAULTS = {
    auto_cast = true,                 -- start each battle with auto-cast on (hotkey toggles it)
    allow_in_multiplayer = true,      -- same setting as the idle-unit script: each player's copy
                                      -- only acts on that player's own army (from the shared snapshot)
    cast_start_grace_seconds = 15,    -- no automatic casting for this long after the battle starts
    cast_hold_seconds = 8,            -- longest a unit stays with the game AI
    cast_release_after_cast = 2,      -- hand the unit back this long after it used an ability
    cast_cooldown = 10,               -- seconds before the same unit may be handed over again
    cast_cooldown_no_cast = 20,       -- ...if the AI did not cast anything during the hold
    cast_enemy_range = 150,           -- an enemy must be this close (m) for a ranged spell
    cast_self_range = 70,             -- ...or this close for buffs and abilities without a target
    cast_defend_radius = 40,          -- while held, the AI holds around the unit's position
    cast_max_holds = 2,               -- units held by the AI for casting at the same time
    cast_while_moving = false,        -- also take units that are moving (you gave them a move order)
    cast_watch = true,                -- log every ability use (needed to see what the AI does)
    allow_overcast = false,           -- count "_upgraded" (overcast) spells as ready
    allow_miscast = false,            -- count spells that can miscast as ready
    allow_transformations = false,
    allow_summons = true,
    allow_self_rooting = false,
    death_logic = true,               -- Lore of Death casters (Amethyst wizard...): spells are chosen and aimed by
                                      -- the mod (Spirit Leech > Fate of Bjuna > Soulblight > Doom & Darkness)
                                      -- instead of being left to the game AI
    death_dry_run = false,            -- only log what would be cast
    death_cast_gap = 4,               -- seconds between two casts of the same caster
    death_retry_gap = 10,             -- seconds before the same spell is ordered again if it was not used
    death_min_men = 25,               -- Fate of Bjuna: target units with at least this many soldiers
    death_reserve = true,             -- keep Winds of Magic for Fate of Bjuna while it has a target
    death_low_morale = 0.4,           -- Doom & Darkness: target morale at or below this (0-1), or wavering
    life_logic = true,                -- Lore of Life casters (Jade Wizard...): spells are chosen and aimed by the mod
                                      -- (Shield of Thorns > The Dwellers Below > Awakening of the Wood > Regrowth)
    life_dry_run = false,             -- only log what would be cast
    life_vision = 150,                -- allies must be this close (m) to the wizard to be buffed / healed
    life_isolated_range = 50,         -- Awakening of the Wood: no ally within this distance of the wizard...
    life_attacker_range = 30,         -- ...and an enemy this close (or fighting the wizard) is the target
    life_regrowth_hp = 0.30,          -- Regrowth: ally at or below this fraction of health
    life_friendly_clearance = 30,     -- The Dwellers Below: no ally within this distance (m) of the target (0 = ignore)
    heavens_logic = true,             -- Lore of Heavens casters (Celestial Wizard...): spells are chosen and aimed by the
                                      -- mod (Chain Lightning > Comet of Casandora > Curse of the Midnight Wind);
                                      -- Urannon's Thunderbolt and Wind Blast are not cast
    heavens_dry_run = false,          -- only log what would be cast
    heavens_comet_fight_time = 5,     -- Comet: the target must have been fighting on the same spot this long (s)
    heavens_comet_fight_drift = 12,   -- ...without moving further than this (m)
    heavens_chain_max_width = 25,     -- Chain Lightning: target frontage (m) at or below this = a tight unit
    heavens_chain_min_men = 15,       -- ...and at least this many soldiers
    heavens_curse_radius = 25,        -- Curse of the Midnight Wind: enemy units fighting within this distance of the target
    heavens_curse_min_units = 2,      -- ...at least this many fighting enemy units (itself included)
    heavens_hold_mana = true,         -- a ready spell with a target that lacks mana blocks the cheaper spells after it
                                      -- (so the Winds of Magic can build up for Chain Lightning / the Comet)
    heavens_check_allies = true,      -- Chain Lightning: never aimed near an ally
    priest_logic = true,              -- Warrior Priest prayers are pressed by the mod: Hammer of Sigmar and Shield of
                                      -- Faith when another ally is fighting within their radius, Soulfire when the
                                      -- priest is in melee. He moves and charges like any melee unit (idle-unit script)
    priest_dry_run = false,           -- only log what would be cast
    hunter_logic = true,              -- Witch Hunter: Accusation on the best enemy unit (no lord / hero) in melee,
                                      -- Slippery on himself when he is in melee
    hunter_dry_run = false,           -- only log what would be cast
    engineer_logic = true,            -- Engineer: Restock and Mercurial Shot are cast by the mod (limited uses)
    engineer_dry_run = false,         -- only log what would be cast
    engineer_restock_ammo = 0.2,      -- Restock: a friendly missile unit with less ammunition left than this...
    engineer_restock_men = 0.5,       -- ...and at least this share of its soldiers (never a lord / hero)
    engineer_shot_min_men = 16,       -- Mercurial Shot: only units of at least this many soldiers (more than 15)
    elspeth_logic = true,             -- Elspeth: Death's Timekeeper on the best enemy unit fighting our troops,
                                      -- Darkwalker when she is in melee
    elspeth_dry_run = false,          -- only log what would be cast
    elspeth_timekeeper_min_health = 0.5,  -- ...Timekeeper (2 uses): not on a unit below this health
    never_use = {},                   -- { wh_main_spell_fire_fireball = true }: never trigger on these
    hotkey_toggle_casting = "camera_bookmark_save11",
    user_config_file = "proactive_command_config.lua",
    log_level = 1,                    -- only used if the main script is not running
    dev_cast_script_path = false,     -- development: run this loose copy of the script
}

local cfg = {}
for k, v in pairs(DEFAULTS) do cfg[k] = v end

local C = {
    now = 0,              -- seconds of battle time (counted by this script's own timer)
    running = false,
    on = true,
    holds = {},           -- uid -> { planner, state, at, ordered_at, cast_at }
    casts = {},           -- uid -> { uc, release_at } (unit controller holding a caster for a moment)
    press = {},           -- priest abilities waiting for the UI timer to press them
    plan_next = {},       -- uid -> time before which the Death plan does not look again
    fx = { pending = {}, stat = {}, order = {} },   -- spell effect report (see check_effects)
    tlock = {},           -- uid..spell key -> time until which that ally is not buffed / healed again
    attempt = {},         -- uid .. key -> time of the last order
    cool = {},            -- uid -> time before which the unit is not handed over again
    ab = {},              -- uid -> ability states read on the UI side
    listed = {},          -- uid -> abilities already written to the log
    seen = {},            -- uid -> key -> last 'can' state (to notice ability use)
    stats = { holds = 0, used = 0, used_by_ai = 0, failed = 0 },
    ui_watch = {},
    next_summary = 30,
}

-- units held by the AI, by either script: uid -> "cast" | "engage"
PROACTIVE_COMMAND_HOLDS = PROACTIVE_COMMAND_HOLDS or {}
local HOLDS = PROACTIVE_COMMAND_HOLDS

--------------------------------------------------------------------------------
-- Helpers
--------------------------------------------------------------------------------

local function main() return proactive_command end

local function log(level, fmt, ...)
    local ok, msg = pcall(string.format, fmt, ...)
    if not ok then msg = tostring(fmt) end
    local M = main()
    if M and M.log then
        pcall(M.log, level, "[cast] " .. msg)
    elseif level <= (cfg.log_level or 0) and out then
        pcall(out, string.format("[ProactiveCommand cast] [%7.1f] %s", C.now, msg))
    end
end

local function flush()
    local M = main()
    if M and M.flush then pcall(M.flush) end
end

local seen_errors = {}
local function guarded(name, fn)
    return function(...)
        local ok, err = pcall(fn, ...)
        if not ok then
            local msg = tostring(err)
            local n = (seen_errors[msg] or 0) + 1
            seen_errors[msg] = n
            if n <= 3 then
                log(0, "ERROR in %s: %s%s", name, msg, n == 3 and " (further repeats hidden)" or "")
            end
            flush()
        end
    end
end

local function try(fn, ...)
    local ok, r = pcall(fn, ...)
    if ok then return r end
    return nil
end

local function clock() return (os and os.clock and os.clock()) or 0 end

local function cco_call(obj, expr)
    if not obj then return nil end
    local ok, r = pcall(function() return obj:Call(expr) end)
    if ok then return r end
    return nil
end

local function dist(a, b)
    local dx, dz = a.x - b.x, a.z - b.z
    return math.sqrt(dx * dx + dz * dz)
end

local function vec(x, y, z)
    if type(v) == "function" then return v(x, y, z) end
    return battle_vector:new(x, y, z)
end

local function load_user_config()
    if not loadfile or not cfg.user_config_file then return end
    local chunk = loadfile(cfg.user_config_file)
    if not chunk then return end
    if setfenv then setfenv(chunk, {}) end
    local ok, t = pcall(chunk)
    if ok and type(t) == "table" then
        for k, v in pairs(t) do
            if DEFAULTS[k] ~= nil then cfg[k] = v end
        end
    end
end

local function load_catalog()
    local original = package.path
    package.path = "data/script/proactive_command/?.lua;script/proactive_command/?.lua;" .. (original or "")
    local ok, cat = pcall(require, "pc_catalog")
    package.path = original
    if ok and type(cat) == "table" and cat.abilities then return cat end
    return nil
end

--------------------------------------------------------------------------------
-- Ability states (UI side: the same data the HUD uses)
--------------------------------------------------------------------------------

local function ui_read_abilities(root, uid)
    local uc = cco_call(root, "UnitList.FirstContext(UniqueUiId == " .. tostring(uid) .. ")")
    if not uc then return nil end
    local entry = { at = clock(), list = {} }
    local n = tonumber(cco_call(uc, "BattleAbilityList.Size")) or 0
    for k = 0, n - 1 do
        local ab = cco_call(uc, "BattleAbilityList.At(" .. k .. ")")
        if ab then
            local key = cco_call(ab, "SetupAbilityContext.RecordKey")
            if key and not cco_call(ab, "SetupAbilityContext.IsPassive") then
                local info = {
                    key = key,
                    can = cco_call(ab, "CanCurrentlyPerform") and true or false,
                    active = cco_call(ab, "IsActive") and true or false,
                    aiming = cco_call(ab, "IsCurrentlyTargetting") and true or false,
                }
                if cco_call(ab, "HasLimitedUses") then
                    info.remaining = tonumber(cco_call(ab, "RemainingUses"))
                end
                entry.list[#entry.list + 1] = info
            end
        end
    end
    return entry
end

-- notice abilities that were used. While a unit is held by a unit controller or the AI planner,
-- the game reports EVERY ability as "cannot perform", which is not a cast: then only an ability
-- that turns active counts. (Before this, the log showed a burst of false "USED" lines.)
local function watch_use(uid, entry, type_name, controlled)
    local seen = C.seen[uid]
    if not seen then seen = {}; C.seen[uid] = seen end
    local seen_active = C.seen_active and C.seen_active[uid]
    if not C.seen_active then C.seen_active = {} end
    if not seen_active then seen_active = {}; C.seen_active[uid] = seen_active end
    for _, info in ipairs(entry.list) do
        local A = C.catalog and C.catalog.abilities[info.key]
        if A then
            local was = seen[info.key]
            local was_active = seen_active[info.key]
            seen[info.key] = info.can
            seen_active[info.key] = info.active
            local used = false
            if info.active and was_active == false then used = true end
            if not controlled and was == true and not info.can and not info.aiming and not info.active then used = true end
            if used then
                C.stats.used = C.stats.used + 1
                local h = C.holds[uid]
                local owner = HOLDS[uid]
                if h then h.cast_at = h.cast_at or C.now end
                if owner then C.stats.used_by_ai = C.stats.used_by_ai + 1 end
                if cfg.cast_watch then
                    log(1, "USED %s: %s%s", type_name or "unit", info.key,
                        owner and (" (while with the game AI: " .. owner .. ")") or " (under your control)")
                end
            end
        end
    end
end

local ui_press   -- defined with the priest prayers

local function ui_step()
    if not C.running then return end
    local root = cco("CcoBattleRoot", "")
    if not root then return end
    local M = main()
    local snap = M and M.state and M.state.last_snap
    ui_press(root)
    for uid in pairs(C.ui_watch) do
        local entry = ui_read_abilities(root, uid)
        if entry then
            C.ab[uid] = entry
            local u = snap and snap.by_uid[uid]
            -- once per unit: what it can do (to write rules for new characters)
            if u and #entry.list > 0 and not C.listed[uid] then
                C.listed[uid] = true
                local t = {}
                for _, info in ipairs(entry.list) do
                    local A = C.catalog and C.catalog.abilities[info.key]
                    t[#t + 1] = string.format("%s = %s%s", tostring(A and A.n or "?"), info.key,
                        info.remaining and (" x" .. info.remaining) or "")
                end
                log(1, "ABILITIES %s: %s", u.type, table.concat(t, " | "))
            end
            watch_use(uid, entry, u and u.type, (HOLDS[uid] ~= nil) or (C.casts[uid] ~= nil) or (u and u.script_ctrl) or false)
        end
    end
end

--------------------------------------------------------------------------------
-- Which abilities count as "ready" (rules carried over from the old in-script casting)
--------------------------------------------------------------------------------

local function allowed(A, key, mode)
    if mode == "off" then return false end
    if (A.mana or 0) > 0 and mode ~= "full" then return false end
    if cfg.never_use and cfg.never_use[key] then return false end
    if A.upg and not cfg.allow_overcast then return false end
    if (A.mc or 0) > 0 and not cfg.allow_miscast then return false end
    if A.tr and not cfg.allow_transformations then return false end
    if A.fm then return false end
    if A.sum and not cfg.allow_summons then return false end
    if A.cm and not cfg.allow_self_rooting then return false end
    if A.src == "cataclysm" then return false end
    return true
end

local function self_only(A)
    local r = A.rng or 0
    return (not A.te and not A.tf and not A.tg) or r == 0
end

-- reach (m) at which an enemy makes this ability worth letting the AI loose
local function trigger_range(A)
    if self_only(A) then return cfg.cast_self_range end
    local r = A.rng or 0
    if r < 0 then r = 300 end
    return math.min(math.max(r, cfg.cast_self_range), cfg.cast_enemy_range + 50)
end

-- returns the closest enemy distance, or nil
local function nearest_enemy(u, snap)
    local best
    for _, e in ipairs(snap.enemies) do
        if not e.routing and not e.shattered then
            local d = dist(u, e)
            if not best or d < best then best = d end
        end
    end
    return best
end

-- is there something this unit could cast now that the AI would want to use?
local function wants_ai(u, snap, winds, mode)
    local c = C.ab[u.uid]
    if not c or clock() - c.at > 3 then return false end
    local d = nearest_enemy(u, snap)
    if not d then return false end
    local why
    for _, info in ipairs(c.list) do
        if info.aiming then return false end   -- the player is aiming something right now
    end
    for _, info in ipairs(c.list) do
        local A = C.catalog.abilities[info.key]
        if A and info.can and not info.active and (info.remaining == nil or info.remaining > 0)
            and allowed(A, info.key, mode) then
            local cost = A.mana or 0
            if cost == 0 or not winds or winds >= cost then
                if d <= trigger_range(A) then return true, info.key end
            end
        end
    end
    return false
end

--------------------------------------------------------------------------------
-- Lore of Death: the mod chooses and aims the spells (Spirit Leech, Fate of Bjuna, Soulblight,
-- Doom & Darkness). The decision only reads the cached ability states and the snapshot.
--------------------------------------------------------------------------------

local mode_of   -- defined further down

local DEATH = {
    -- Elspeth's item: damages one enemy and heals her (2 uses)
    timekeeper = { key = "wh3_dlc25_item_abilities_deaths_timekeeper", mana = 0, rng = 100 },
    leech = { key = "wh_main_spell_death_spirit_leech", mana = 8, rng = 100 },
    bjuna = { key = "wh_main_spell_death_the_fate_of_bjuna", mana = 22, rng = 100 },
    soul = { key = "wh_main_spell_death_soulblight", mana = 7, rng = 200 },
    doom = { key = "wh_main_spell_death_doom_and_darkness", mana = 5, rng = 200 },
}
local DEATH_ORDER = { "timekeeper", "leech", "bjuna", "soul", "doom" }

local function enemy_is_character(e)
    local st = e.stats or {}
    if st.c then return st.c == "com" end
    return e.men == 1
end

local function enemy_morale(e)
    local m = try(function() return e.unit:morale() end)
    if type(m) == "number" then
        if m > 1 then m = m / 100 end
        return m
    end
    return nil
end

-- the best target for one spell, or nil
local function timekeeper_target(u, snap)
    if cfg.elspeth_logic == false then return nil end
    local best, bscore
    for _, e in ipairs(snap.enemies) do
        if not e.routing and not e.shattered and e.melee and dist(u, e) <= DEATH.timekeeper.rng - 5
            and (e.hp_frac or 1) >= cfg.elspeth_timekeeper_min_health then
            local st = e.stats or {}
            local v = math.max(st.mcp or 0, (st.rcp or 0) * 0.5, 50) * (e.hp_frac or 1)
            if not bscore or v > bscore then best, bscore = e, v end
        end
    end
    return best, best and "best enemy unit in the fight" or nil
end

local function death_target(name, u, snap)
    if name == "timekeeper" then return timekeeper_target(u, snap) end
    local sp = DEATH[name]
    local reach = sp.rng - 5
    local best, bscore, why
    for _, e in ipairs(snap.enemies) do
        if not e.routing and not e.shattered and dist(u, e) <= reach then
            local score, w
            if name == "leech" then
                if enemy_is_character(e) then score, w = -dist(u, e), "lord/hero" end
            elseif name == "bjuna" then
                if not enemy_is_character(e) and e.men >= cfg.death_min_men then
                    score, w = e.men, e.men .. " soldiers"
                end
            elseif name == "soul" then
                if e.melee and not enemy_is_character(e) then
                    local st = e.stats or {}
                    score, w = (st.a or 0) + (st.md or 0), "in melee, defence " .. ((st.a or 0) + (st.md or 0))
                end
            elseif name == "doom" then
                if not enemy_is_character(e) then
                    local m = enemy_morale(e)
                    if m then
                        if m <= cfg.death_low_morale then score, w = 1 - m, string.format("morale %.0f%%", m * 100) end
                    elseif e.wavering or (e.melee and (e.hp_frac or 1) < 0.5) then
                        score, w = 0.5, "wavering / losing"
                    end
                end
            end
            if score and (not bscore or score > bscore) then best, bscore, why = e, score, w end
        end
    end
    return best, why
end

-- returns spell name, target, reason (or nil)
local function death_plan(u, snap, winds)
    local c = C.ab[u.uid]
    local ready = {}
    local any = false
    for _, info in ipairs(c.list) do
        if info.aiming then return nil end   -- the player is aiming something
        for name, sp in pairs(DEATH) do
            if info.key == sp.key then
                ready[name] = info.can and not info.active and (info.remaining == nil or info.remaining > 0)
                    and (C.now - (C.attempt[u.uid .. info.key] or -100)) >= cfg.death_retry_gap
                    and not (cfg.never_use and cfg.never_use[info.key])
                if ready[name] then any = true end
            end
        end
    end
    if not any then return nil end
    local bt, bwhy
    if ready.bjuna then bt, bwhy = death_target("bjuna", u, snap) end
    for _, name in ipairs(DEATH_ORDER) do
        local sp = DEATH[name]
        if ready[name] and (not winds or winds >= sp.mana) then
            local reserved = cfg.death_reserve and name ~= "bjuna" and bt and winds and winds >= DEATH.bjuna.mana
                and winds - sp.mana < DEATH.bjuna.mana
            if not reserved then
                local t, why
                if name == "bjuna" then t, why = bt, bwhy else t, why = death_target(name, u, snap) end
                if t then return name, t, why end
            end
        end
    end
    return nil
end

--------------------------------------------------------------------------------
-- Lore of Life (Jade Wizard): Shield of Thorns > The Dwellers Below > Awakening of the Wood > Regrowth
--------------------------------------------------------------------------------

local LIFE = {
    thorns = { key = "wh_dlc05_spell_life_shield_of_thorns", mana = 7, rng = 200, lock = 30 },
    dwellers = { key = "wh_dlc05_spell_life_the_dwellers_below", mana = 17, rng = 200, rad = 26 },   -- 3 s to land
    awakening = { key = "wh_dlc05_spell_life_awakening_of_the_wood", mana = 6, rng = 200 },
    regrowth = { key = "wh_dlc05_spell_life_regrowth", mana = 13, rng = 200, lock = 26 },
}
local LIFE_ORDER = { "thorns", "dwellers", "awakening", "regrowth" }

local function friend_value(f)
    local st = f.stats or {}
    return math.max(st.mcp or 0, (st.rcp or 0) * 0.5, 50) * (f.hp_frac or 1)
end

local function alive(f) return not f.routing and not f.shattered end

local function targets_locked(f, sp)
    return sp.lock and (C.tlock[f.uid .. sp.key] or 0) > C.now
end

-- the spell takes seconds to land: the target must stand still (or be locked in a fight) and sit in a crowd of
-- enemy units. Returns the number of enemy units within `rad` of it (itself included), or nil if not suitable.
local function crowd_around(e, snap, rad)
    if e.moving and not e.melee then return nil end
    local n = 1
    for _, o in ipairs(snap.enemies) do
        if o ~= e and alive(o) and dist(o, e) <= rad then n = n + 1 end
    end
    if n < (cfg.aoe_cluster_min or 2) then return nil end
    return n
end

-- ally (other than the caster) within d of a point-like unit?
local function ally_within(u, snap, e, d)
    for _, f in ipairs(snap.friends) do
        if f.uid ~= u.uid and alive(f) and dist(f, e) <= d then return true end
    end
    return false
end

-- the closest enemy attacking a wizard that stands alone (no ally within life_isolated_range), or nil
local function isolated_attacker(u, snap)
    for _, f in ipairs(snap.friends) do
        if f.uid ~= u.uid and alive(f) and dist(u, f) <= cfg.life_isolated_range then return nil end
    end
    local best, bd
    for _, e in ipairs(snap.enemies) do
        if alive(e) then
            local d = dist(u, e)
            if d <= cfg.life_attacker_range and (u.melee or e.target_uid == u.uid or d <= 15) then
                if not bd or d < bd then best, bd = e, d end
            end
        end
    end
    return best
end

local function life_target(name, u, snap)
    local sp = LIFE[name]
    local reach = sp.rng - 5
    local best, bscore, why
    if name == "thorns" then
        -- the most valuable ally that is fighting in melee and close enough to the wizard
        for _, f in ipairs(snap.friends) do
            if f.uid ~= u.uid and alive(f) and f.melee and not enemy_is_character(f)
                and dist(u, f) <= math.min(cfg.life_vision, reach) and not targets_locked(f, sp) then
                local v = friend_value(f)
                if not bscore or v > bscore then best, bscore, why = f, v, f.men .. " soldiers in melee" end
            end
        end
    elseif name == "dwellers" then
        -- lands after 3 s: a big unit that stands still (or is fighting) inside a crowd of enemy units;
        -- allies caught in it are accepted
        for _, e in ipairs(snap.enemies) do
            if alive(e) and not enemy_is_character(e) and e.men >= cfg.death_min_men and dist(u, e) <= reach then
                local n = crowd_around(e, snap, sp.rad)
                if n then
                    local score = n * 1000 + e.men
                    if not bscore or score > bscore then
                        best, bscore, why = e, score, string.format("%d soldiers, %d units in the crowd%s", e.men, n, e.melee and ", fighting" or ", still")
                    end
                end
            end
        end
    elseif name == "awakening" then
        -- the wizard stands alone and is being attacked: hit the closest attacker
        best = isolated_attacker(u, snap)
        why = "isolated and attacked"
    elseif name == "regrowth" then
        for _, f in ipairs(snap.friends) do
            if f.uid ~= u.uid and alive(f) and (f.hp_frac or 1) <= cfg.life_regrowth_hp
                and dist(u, f) <= math.min(cfg.life_vision, reach) and not targets_locked(f, sp) then
                if not bscore or f.hp_frac < bscore then
                    best, bscore, why = f, f.hp_frac, string.format("health %.0f%%", f.hp_frac * 100)
                end
            end
        end
    end
    return best, why
end

-- the spells of one lore that are ready, then the first one (in the lore's order) with a target
local function plan_from(spells, order, target_fn, u, snap, winds, hold_mana)
    local c = C.ab[u.uid]
    local ready = {}
    local mana_short = {}   -- off cooldown (by our own count) but the game says "cannot": the Winds of Magic are too low
    local any = false
    for _, info in ipairs(c.list) do
        if info.aiming then return nil end   -- the player is aiming something
        for name, sp in pairs(spells) do
            if info.key == sp.key then
                local free = not info.active and (info.remaining == nil or info.remaining > 0)
                    and not (cfg.never_use and cfg.never_use[info.key])
                ready[name] = info.can and free
                    and (C.now - (C.attempt[u.uid .. info.key] or -100)) >= cfg.death_retry_gap
                if ready[name] then any = true end
                if hold_mana and free and not info.can and winds and sp.cd and winds < sp.mana
                    and (C.now - (C.attempt[u.uid .. info.key] or -1e9)) >= sp.cd + 1 then
                    mana_short[name] = true
                end
            end
        end
    end
    if not any and not next(mana_short) then return nil end
    for _, name in ipairs(order) do
        local sp = spells[name]
        if ready[name] or mana_short[name] then
            local t, why = target_fn(name, u, snap)
            if t then
                if ready[name] and (not winds or winds >= sp.mana) then return name, t, why end
                -- a better spell has a target but not enough mana yet: keep the Winds of Magic for it
                if hold_mana then return nil end
            end
        end
    end
    return nil
end

local function life_plan(u, snap, winds)
    return plan_from(LIFE, LIFE_ORDER, life_target, u, snap, winds)
end

--------------------------------------------------------------------------------
-- Lore of Heavens (Celestial Wizard): Urannon's Thunderbolt > Chain Lightning > Comet of Casandora > Wind Blast
--------------------------------------------------------------------------------

local HEAVENS = {
    chain = { key = "wh_main_spell_heavens_chain_lightning", mana = 14, rng = 150, clear = 30, cd = 50 },
    comet = { key = "wh_main_spell_heavens_comet_of_casandora", mana = 13, rng = 200, rad = 28, cd = 49, check = 18 },   -- ~5 s wind-up, then ~7 s to land
    curse = { key = "wh_main_spell_heavens_curse_of_the_midnight_wind", mana = 8, rng = 200, cd = 38 },
}
local HEAVENS_ORDER = { "chain", "comet", "curse" }

-- how long each enemy has been fighting on the same spot (C.fight[uid] = { since, seen, x, z })
local function track_fights(snap)
    C.fight = C.fight or {}
    for _, e in ipairs(snap.enemies) do
        local f = C.fight[e.uid]
        if e.melee then
            local moved = f and math.sqrt((e.x - f.x) ^ 2 + (e.z - f.z) ^ 2) or 0
            if not f or C.now - f.seen > 2 or moved > cfg.heavens_comet_fight_drift then
                C.fight[e.uid] = { since = C.now, seen = C.now, x = e.x, z = e.z }
            else
                f.seen = C.now
            end
        end
    end
end

local function settled_fight(e)
    local f = C.fight and C.fight[e.uid]
    return e.melee and f ~= nil and C.now - f.since >= cfg.heavens_comet_fight_time
end

local function heavens_target(name, u, snap)
    local sp = HEAVENS[name]
    local reach = sp.rng - 5
    local clear = cfg.heavens_check_allies ~= false and sp.clear or 0
    local best, bscore, why
    if name == "chain" then
        -- a tight unit (small frontage, many soldiers): the spell hits a small area
        for _, e in ipairs(snap.enemies) do
            if alive(e) and not enemy_is_character(e) and e.men >= cfg.heavens_chain_min_men and dist(u, e) <= reach then
                local w = try(function() return e.unit:ordered_width() end)
                if type(w) ~= "number" then w = nil end
                if (not w or w <= cfg.heavens_chain_max_width) and not (clear > 0 and ally_within(u, snap, e, clear)) then
                    local score = e.men / math.max(w or 25, 5)
                    if not bscore or score > bscore then
                        best, bscore, why = e, score, e.men .. " soldiers, frontage " .. (w and string.format("%.0f m", w) or "?")
                    end
                end
            end
        end
    elseif name == "comet" then
        -- expensive and slow to land: only on a big unit that has been fighting on the same spot for a while; the
        -- one with the most enemy units around it wins (a crowd is preferred, not required); allies are accepted
        for _, e in ipairs(snap.enemies) do
            if alive(e) and not enemy_is_character(e) and e.men >= cfg.death_min_men and dist(u, e) <= reach
                and settled_fight(e) then
                local n = 1
                for _, o in ipairs(snap.enemies) do
                    if o ~= e and alive(o) and dist(o, e) <= sp.rad then n = n + 1 end
                end
                local score = n * 1000 + e.men
                if not bscore or score > bscore then
                    best, bscore, why = e, score, string.format("%d soldiers, %d units around, fighting", e.men, n)
                end
            end
        end
    elseif name == "curse" then
        -- a hex on a group of enemy units that are fighting: the unit with the most fighting enemy units around it
        for _, e in ipairs(snap.enemies) do
            if alive(e) and e.melee and dist(u, e) <= reach then
                local n = 1
                for _, o in ipairs(snap.enemies) do
                    if o ~= e and alive(o) and o.melee and dist(o, e) <= cfg.heavens_curse_radius then n = n + 1 end
                end
                if n >= (cfg.heavens_curse_min_units or 2) and (not bscore or n > bscore) then
                    best, bscore, why = e, n, n .. " enemy units fighting"
                end
            end
        end
    end
    return best, why
end

local function heavens_plan(u, snap, winds)
    return plan_from(HEAVENS, HEAVENS_ORDER, heavens_target, u, snap, winds, cfg.heavens_hold_mana ~= false)
end

-- Witch Hunter: Accusation on the most valuable enemy unit (not a lord / hero) that is fighting
local HUNTER = { accusation = { key = "wh_main_hero_abilities_accusation", mana = 0, rng = 75 } }

local function hunter_target(_, u, snap)
    local best, bscore
    for _, e in ipairs(snap.enemies) do
        if alive(e) and e.melee and not enemy_is_character(e) and dist(u, e) <= HUNTER.accusation.rng - 5 then
            local v = friend_value(e)
            if not bscore or v > bscore then best, bscore = e, v end
        end
    end
    return best, best and (best.men .. " soldiers in melee") or nil
end

local function hunter_plan(u, snap, winds)
    return plan_from(HUNTER, { "accusation" }, hunter_target, u, snap, winds)
end

-- Engineer: both abilities have few uses. Restock goes on the most valuable friendly shooter that is nearly out of
-- ammunition and still worth it; Mercurial Shot on the strongest enemy unit (not a single model) he can see in range.
local ENGINEER = {
    restock = { key = "wh2_dlc17_hero_abilities_more_powder_generic", mana = 0, rng = 100, lock = 40, friendly = true },
    restock_school = { key = "wh3_dlc25_abilities_restock_gunnery_school", mana = 0, rng = 100, lock = 40, friendly = true },
    restock_powder = { key = "wh2_dlc11_hero_abilities_more_powder", mana = 0, rng = 100, lock = 40, friendly = true },
    shot = { key = "wh3_dlc25_character_abilities_mercurial_shot", mana = 0, rng = 130 },
}

local function engineer_target(name, u, snap)
    local sp = ENGINEER[name]
    local best, bscore, why
    if sp.friendly then
        for _, f in ipairs(snap.friends) do
            if f.uid ~= u.uid and alive(f) and f.missile_unit and not enemy_is_character(f)
                and (f.ammo_ratio or 1) < cfg.engineer_restock_ammo
                and (f.men_frac or 1) >= cfg.engineer_restock_men
                and dist(u, f) <= sp.rng - 5 and (C.tlock[f.uid .. sp.key] or -1) <= C.now then
                local v = friend_value(f)
                if not bscore or v > bscore then
                    best, bscore = f, v
                    why = string.format("ammo %.0f%%, soldiers %.0f%%", (f.ammo_ratio or 0) * 100, (f.men_frac or 1) * 100)
                end
            end
        end
    else
        for _, e in ipairs(snap.enemies) do
            if alive(e) and e.men >= cfg.engineer_shot_min_men and dist(u, e) <= sp.rng - 5 then
                local v = friend_value(e)
                if not bscore or v > bscore then best, bscore, why = e, v, e.men .. " soldiers, strongest in range" end
            end
        end
    end
    return best, why
end

local function engineer_plan(u, snap, winds)
    return plan_from(ENGINEER, { "restock", "restock_school", "restock_powder", "shot" }, engineer_target, u, snap, winds)
end

-- lores whose casters are driven by the mod: detected by one of their spells
local LORES = {
    { id = "engineer", label = "ENGINEER", spells = ENGINEER, plan = engineer_plan, flag = "engineer_logic", dry = "engineer_dry_run" },
    { id = "death", label = "DEATH", spells = DEATH, plan = death_plan, flag = "death_logic", dry = "death_dry_run" },
    { id = "heavens", label = "HEAVENS", spells = HEAVENS, plan = heavens_plan, flag = "heavens_logic", dry = "heavens_dry_run" },
    { id = "hunter", label = "HUNTER", spells = HUNTER, plan = hunter_plan, flag = "hunter_logic", dry = "hunter_dry_run" },
    { id = "life", label = "LIFE", spells = LIFE, plan = life_plan, flag = "life_logic", dry = "life_dry_run" },
}

local function caster_lore(uid)
    local c = C.ab[uid]
    if not c then return nil end
    for _, lore in ipairs(LORES) do
        if cfg[lore.flag] ~= false then
            for _, info in ipairs(c.list) do
                for _, sp in pairs(lore.spells) do
                    if info.key == sp.key then return lore end
                end
            end
        end
    end
    return nil
end


-- Warrior Priest: prayers centred on himself, no Winds of Magic. They are pressed from the UI side (like the HUD
-- button), so no unit controller takes him out of his fight or away from the AI.
local PRAYERS = {
    { name = "hammer", when = "allies", radius = 35, keys = {
        "wh_main_spell_bound_hammer_of_sigmar", "wh_dlc04_spell_bound_hammer_of_sigmar_upgraded" } },
    { name = "shield", when = "allies", radius = 55, keys = {
        "wh_main_spell_bound_shield_of_faith", "wh_dlc04_spell_bound_shield_of_faith_upgraded" } },
    { name = "soulfire", when = "melee", keys = {
        "wh_main_spell_bound_soulfire", "wh_dlc04_spell_bound_soulfire_upgraded" } },
    { name = "darkwalker", when = "melee", flag = "elspeth_logic", dry = "elspeth_dry_run", label = "ELSPETH",
        keys = { "wh3_dlc25_lord_abilities_darkwalker" } },
    { name = "slippery", when = "melee", flag = "hunter_logic", keys = { "wh_main_hero_abilities_slippery" } },
}
local PRAYER_BY_KEY = {}
for _, p in ipairs(PRAYERS) do
    for _, key in ipairs(p.keys) do PRAYER_BY_KEY[key] = p end
end

local function is_priest(uid)
    local c = C.ab[uid]
    if not c then return false end
    for _, info in ipairs(c.list) do
        local p = PRAYER_BY_KEY[info.key]
        if p and cfg[p.flag or "priest_logic"] ~= false then return true end
    end
    return false
end

-- why the prayer should be cast now, or nil
local function prayer_reason(p, key, u, snap)
    if p.when == "melee" then
        return u.melee and "in melee" or nil
    end
    local A = C.catalog and C.catalog.abilities[key]
    local radius = (A and A.er and A.er > 0) and A.er or p.radius
    local n = 0
    for _, f in ipairs(snap.friends) do
        if f.uid ~= u.uid and f.melee and not f.routing and not f.shattered and dist(u, f) <= radius then n = n + 1 end
    end
    if n > 0 then return string.format("%d allied unit(s) fighting within %d m", n, radius) end
    return nil
end

-- model tick: decide from the ability cache, leave the button press to the UI timer
local function run_priests(snap)
    for _, pa in ipairs(snap.player_armies) do
        for _, u in ipairs(pa.units) do
            if is_priest(u.uid) and mode_of(u.uid) == "full" and not u.routing and not u.shattered then
                for _, info in ipairs(C.ab[u.uid].list) do
                    local p = PRAYER_BY_KEY[info.key]
                    if p and cfg[p.flag or "priest_logic"] ~= false and info.can and not info.active and not info.aiming
                        and (info.remaining == nil or info.remaining > 0)
                        and not (cfg.never_use and cfg.never_use[info.key])
                        and C.now - (C.attempt[u.uid .. info.key] or -100) >= cfg.death_retry_gap then
                        local why = prayer_reason(p, info.key, u, snap)
                        if why then
                            C.attempt[u.uid .. info.key] = C.now
                            if cfg[p.dry or p.flag == "hunter_logic" and "hunter_dry_run" or "priest_dry_run"] then
                                log(1, "%s (dry run) %s: %s (%s)", p.label or "PRIEST", u.type, p.name, why)
                            else
                                C.press[#C.press + 1] = { uid = u.uid, key = info.key, name = p.name, type = u.type,
                                    why = why, at = C.now, label = p.label or "PRIEST" }
                            end
                        end
                    end
                end
            end
        end
    end
end

-- UI side: press the queued ability buttons
function ui_press(root)
    local queue = C.press
    if #queue == 0 then return end
    C.press = {}
    for _, q in ipairs(queue) do
        if C.now - q.at <= 3 then
            local uc = cco_call(root, "UnitList.FirstContext(UniqueUiId == " .. tostring(q.uid) .. ")")
            local n = tonumber(cco_call(uc, "BattleAbilityList.Size")) or 0
            local ok, err = false, "ability not found"
            for k = 0, n - 1 do
                local ab = cco_call(uc, "BattleAbilityList.At(" .. k .. ")")
                if ab and cco_call(ab, "SetupAbilityContext.RecordKey") == q.key then
                    ok, err = pcall(function() ab:Call("PerformAbilityForOwner") end)
                    break
                end
            end
            if ok then
                log(1, "%s %s: %s (%s)", q.label, q.type, q.name, q.why)
            else
                C.stats.failed = C.stats.failed + 1
                log(1, "%s FAILED %s: %s: %s", q.label, q.type, q.name, tostring(err))
            end
        end
    end
end

-- Spell effect report: what happened to the target a few seconds after a lore spell was ordered.
-- Only a rough guide (other units fight the same target), but it shows if a spell does anything.
local function fx_record(lore, name, sp, u, target)
    local A = C.catalog and C.catalog.abilities[sp.key]
    local dur = (A and A.dur) or 5
    if dur < 4 then dur = 4 elseif dur > 20 then dur = 20 end
    dur = sp.check or dur   -- slow spells: measure after they have landed
    C.fx.pending[#C.fx.pending + 1] = { lore = lore.label, name = name, uid = target.uid, type = target.type,
        men = target.men, hp = target.hp_frac or 1, at = C.now, check = C.now + dur,
        ally = target.side ~= "enemy" }
end

local function check_effects(snap)
    local keep = {}
    for _, p in ipairs(C.fx.pending) do
        if C.now >= p.check then
            local t = snap.by_uid[p.uid]
            local men2 = t and t.men or 0
            local hp2 = t and (t.hp_frac or 1) or 0
            local st = C.fx.stat[p.name]
            if not st then
                st = { n = 0, lost = 0, gone = 0, healed = 0 }
                C.fx.stat[p.name] = st
                C.fx.order[#C.fx.order + 1] = p.name
            end
            st.n = st.n + 1
            if not t then st.gone = st.gone + 1 end
            if p.ally then st.healed = st.healed + (hp2 - p.hp) else st.lost = st.lost + (p.men - men2) end
            log(1, "RESULT %s %s on %s after %d s: soldiers %d -> %d, health %.0f%% -> %.0f%%%s", p.lore, p.name, p.type,
                C.now - p.at, p.men, men2, p.hp * 100, hp2 * 100, t and "" or " (gone or out of view)")
        else
            keep[#keep + 1] = p
        end
    end
    C.fx.pending = keep
end

local function fx_summary()
    local parts = {}
    for _, name in ipairs(C.fx.order) do
        local st = C.fx.stat[name]
        parts[#parts + 1] = string.format("%s x%d (soldiers lost on targets %d, health gained %+.0f%%, targets gone %d)",
            name, st.n, st.lost, st.healed * 100, st.gone)
    end
    return table.concat(parts, "; ")
end

local function release_cast(uid, c)
    pcall(function() c.uc:release_control() end)
    C.casts[uid] = nil
    if HOLDS[uid] == "cast" then HOLDS[uid] = nil end
end

local function manage_casts()
    for uid, c in pairs(C.casts) do
        if C.now >= c.release_at then release_cast(uid, c) end
    end
end

local function run_lore_plans(snap)
    check_effects(snap)
    track_fights(snap)
    local M = main()
    local ms = M and M.state
    if ms then ms.plan_casters = {} end
    for _, pa in ipairs(snap.player_armies) do
        local winds, winds_read
        for _, u in ipairs(pa.units) do
            local lore = caster_lore(u.uid)
            if lore then
                if ms then ms.plan_casters[u.uid] = true end
                if mode_of(u.uid) == "full" and not HOLDS[u.uid] and not C.casts[u.uid]
                    and not u.routing and not u.shattered and not u.script_ctrl and not u.moving
                    and (C.plan_next[u.uid] or 0) <= C.now then
                    if not winds_read then
                        winds_read = true
                        winds = try(pa.army.winds_of_magic_current, pa.army)
                        if type(winds) ~= "number" then winds = nil end
                    end
                    local name, target, why = lore.plan(u, snap, winds)
                    if name then
                        local sp = lore.spells[name]
                        C.plan_next[u.uid] = C.now + cfg.death_cast_gap
                        C.attempt[u.uid .. sp.key] = C.now
                        if cfg[lore.dry] then
                            log(1, "%s PLAN (dry run) %s: %s -> %s (%s)", lore.label, u.type, name, target.type, why)
                        else
                            local ok, err = pcall(function()
                                local uc = u.unit:army():create_unit_controller()
                                uc:add_units(u.unit)
                                C.casts[u.uid] = { uc = uc, release_at = C.now + 2.5 }
                                HOLDS[u.uid] = "cast"
                                uc:perform_special_ability(sp.key, target.unit)
                            end)
                            if ok then
                                fx_record(lore, name, sp, u, target)
                                if sp.lock then C.tlock[target.uid .. sp.key] = C.now + sp.lock end
                                log(1, "%s PLAN %s: %s -> %s (%s, %d m, winds %s)", lore.label, u.type, name, target.type, why,
                                    dist(u, target), winds and string.format("%.0f", winds) or "?")
                            else
                                log(1, "%s PLAN FAILED %s: %s -> %s: %s", lore.label, u.type, name, target.type, tostring(err))
                                if C.casts[u.uid] then release_cast(u.uid, C.casts[u.uid]) end
                            end
                        end
                    end
                end
            end
        end
    end
end

--------------------------------------------------------------------------------
-- Handing units to the game AI and back
--------------------------------------------------------------------------------

local function hand_over(u)
    local ok, err = pcall(function()
        local planner = u.unit:army():alliance():create_ai_unit_planner()
        planner:add_units(u.unit)
        C.holds[u.uid] = { planner = planner, state = "added", at = C.now, unit = u.unit, type = u.type }
    end)
    if not ok then
        C.holds[u.uid] = nil
        C.stats.failed = C.stats.failed + 1
        C.cool[u.uid] = C.now + 30
        log(1, "HANDOVER FAILED %s: %s", u.type, tostring(err))
        return false
    end
    HOLDS[u.uid] = "cast"
    C.stats.holds = C.stats.holds + 1
    return true
end

local function release(uid, h, why)
    pcall(function() h.planner:remove_units(h.unit) end)
    pcall(function()
        local uc = h.unit:army():create_unit_controller()
        uc:add_units(h.unit)
        uc:release_control()
    end)
    C.holds[uid] = nil
    if HOLDS[uid] == "cast" then HOLDS[uid] = nil end
    local cd = h.cast_at and cfg.cast_cooldown or cfg.cast_cooldown_no_cast
    C.cool[uid] = C.now + cd
    log(1, "RELEASE %s back to you (%s)", h.type or "unit", why)
end

local function manage_holds(snap)
    for uid, h in pairs(C.holds) do
        local u = snap.by_uid[uid]
        if not u then
            C.holds[uid] = nil
            if HOLDS[uid] == "cast" then HOLDS[uid] = nil end
        elseif h.state == "added" and C.now - h.at >= 1 then
            local ok, err = pcall(function()
                pcall(function()
                    local uc = u.unit:army():create_unit_controller()
                    uc:add_units(u.unit)
                    uc:release_control()
                end)
                local pos = try(u.unit.position, u.unit) or vec(u.x, 0, u.z)
                h.planner:defend_position(pos, cfg.cast_defend_radius)
            end)
            h.state = "active"
            h.ordered_at = C.now
            if not ok then
                log(1, "ORDER FAILED %s: %s", u.type, tostring(err))
                release(uid, h, "order failed")
            else
                log(1, "CAST HOLD %s -> game AI (%s)", u.type, tostring(h.why))
            end
        elseif h.state == "active" then
            if u.routing or u.shattered then
                release(uid, h, "unit is routing")
            elseif h.cast_at and C.now - h.cast_at >= cfg.cast_release_after_cast then
                release(uid, h, "it cast")
            elseif C.now - (h.ordered_at or h.at) >= cfg.cast_hold_seconds then
                release(uid, h, h.cast_at and "hold time over" or "the AI cast nothing")
            end
        end
    end
end

--------------------------------------------------------------------------------
-- Model-side tick (a game-clock timer of its own)
--------------------------------------------------------------------------------

mode_of = function(uid)
    local M = main()
    if M and M.mode_for then
        local m = try(M.mode_for, uid)
        if m then return m end
    end
    return "full"
end

local function tick()
    local M = main()
    local ms = M and M.state
    if not C.running or not ms or not ms.running then return end
    -- dedupe the two timers that call this: once per tick of the main script (battle seconds). The real-time clock
    -- is no use for that: at a faster game speed several battle seconds pass in 0.6 real seconds, and most ticks
    -- (and every timer counted in C.now) ran at a third of the speed.
    local gnow = ms.now
    if type(gnow) == "number" then
        if C.last_main_now and gnow <= C.last_main_now then return end
        C.last_main_now = gnow
        C.now = gnow
    else
        local now = clock()
        if C.last_clock and now - C.last_clock < 0.6 then return end
        C.last_clock = now
        C.now = C.now + 1
    end
    if ms.paused then return end
    local snap = ms.last_snap
    if not snap or (ms.now or 0) - (snap.now or -99) > 3 then return end

    -- the units we watch on the UI side
    local watch = {}
    for _, pa in ipairs(snap.player_armies) do
        for _, u in ipairs(pa.units) do watch[u.uid] = true end
    end
    C.ui_watch = watch

    -- army strength, for comparing battles: soldiers alive on both sides (enemies: the ones we can see)
    local own, enemy, own_units, enemy_units = 0, 0, 0, 0
    for _, pa in ipairs(snap.player_armies) do
        for _, u in ipairs(pa.units) do own = own + u.men; own_units = own_units + 1 end
    end
    for _, e in ipairs(snap.enemies) do
        if not e.routing and not e.shattered then enemy = enemy + e.men; enemy_units = enemy_units + 1 end
    end
    local tot = { own = own, enemy = enemy, own_units = own_units, enemy_units = enemy_units, at = C.now }
    if not C.strength_start then
        C.strength_start = tot
        log(1, "strength at start: yours %d soldiers in %d units, enemy %d soldiers in %d units", own, own_units, enemy, enemy_units)
    end
    C.strength_last = tot

    manage_holds(snap)
    manage_casts()

    if C.now >= C.next_summary then
        C.next_summary = C.now + 30
        local n = 0
        for _ in pairs(C.holds) do n = n + 1 end
        log(1, "cast summary: on=%s holds=%d (now %d) abilities used=%d (while with the game AI: %d) failed=%d",
            tostring(C.on), C.stats.holds, n, C.stats.used, C.stats.used_by_ai, C.stats.failed)
        if #C.fx.order > 0 then log(1, "spell effects so far: %s", fx_summary()) end
    end

    if not C.on or C.now < cfg.cast_start_grace_seconds then flush(); return end

    run_lore_plans(snap)
    run_priests(snap)

    local held = 0
    for _ in pairs(C.holds) do held = held + 1 end
    if held >= cfg.cast_max_holds then flush(); return end

    for _, pa in ipairs(snap.player_armies) do
        local winds
        local need_winds = false
        local list = {}
        for _, u in ipairs(pa.units) do
            local mode = mode_of(u.uid)
            if mode ~= "off" and not HOLDS[u.uid] and not C.holds[u.uid]
                and not caster_lore(u.uid) and not is_priest(u.uid)
                and not u.routing and not u.shattered and not u.script_ctrl
                and (C.cool[u.uid] or 0) <= C.now
                and (cfg.cast_while_moving or not u.moving or u.melee) then
                list[#list + 1] = { u = u, mode = mode }
            end
        end
        if #list > 0 then
            winds = try(pa.army.winds_of_magic_current, pa.army)
            if type(winds) ~= "number" then winds = nil end
        end
        for _, item in ipairs(list) do
            if held >= cfg.cast_max_holds then break end
            local want, key = wants_ai(item.u, snap, winds, item.mode)
            if want then
                local h_ok = hand_over(item.u)
                if h_ok then
                    held = held + 1
                    C.holds[item.u.uid].why = key
                end
            end
        end
    end
    flush()
end

--------------------------------------------------------------------------------
-- Hotkey, start and stop
--------------------------------------------------------------------------------

local function toggle()
    C.on = not C.on
    local M = main()
    local text = C.on and "Proactive Command: auto-cast ON" or "Proactive Command: auto-cast OFF"
    if M and M.toast then pcall(M.toast, text) else log(1, "%s", text) end
    if not C.on then
        -- give units back right away
        for uid, h in pairs(C.holds) do release(uid, h, "auto-cast switched off") end
        for uid, c in pairs(C.casts) do release_cast(uid, c) end
        C.press = {}
    end
end

local function start_battle()
    if C.running then return end
    C.running = true
    C.now = 0
    log(1, "auto-cast %s loaded: %s, hold up to %d s, at most %d unit(s) at a time",
        VERSION, C.on and "on" or "off", cfg.cast_hold_seconds, cfg.cast_max_holds)
    local ms = 1000
    local engine_tick = guarded("cast tick", tick)
    proactive_command_cast_timer = engine_tick
    if _G then _G.proactive_command_cast_timer = engine_tick end
    local ok_engine = pcall(function() bm:register_repeating_timer("proactive_command_cast_timer", ms) end)
    local ok_shared = pcall(function() bm:repeat_callback(engine_tick, ms, "proactive_command_cast_tick") end)
    local ok_ui = pcall(function()
        bm:repeat_real_callback(guarded("cast ui", ui_step), 500, "proactive_command_cast_ui")
    end)
    log(1, "cast timers: game-clock engine %s, shared %s, ui %s", ok_engine and "on" or "unavailable",
        ok_shared and "on" or "unavailable", ok_ui and "on" or "unavailable")
    flush()
end

local function stop_battle(reason)
    if not C.running then return end
    C.running = false
    for uid, h in pairs(C.holds) do pcall(release, uid, h, "battle over") end
    for uid, c in pairs(C.casts) do release_cast(uid, c) end
    pcall(function() bm:remove_process("proactive_command_cast_tick") end)
    pcall(function() bm:unregister_timer("proactive_command_cast_timer") end)
    pcall(function() bm:remove_real_callback("proactive_command_cast_ui") end)
    log(1, "cast stopped (%s): holds=%d abilities used=%d (while with the game AI: %d) failed=%d",
        reason, C.stats.holds, C.stats.used, C.stats.used_by_ai, C.stats.failed)
    if #C.fx.order > 0 then log(1, "spell effects: %s", fx_summary()) end
    local s0, s1 = C.strength_start, C.strength_last
    if s0 and s1 then
        log(1, "strength at end (%d s): yours %d soldiers (%d at start, %+d), enemy %d visible soldiers (%d at start, %+d)",
            s1.at, s1.own, s0.own, s1.own - s0.own, s1.enemy, s0.enemy, s1.enemy - s0.enemy)
    end
    flush()
end

local function init()
    load_user_config()
    C.on = cfg.auto_cast ~= false
    if try(bm.is_tutorial, bm) or try(bm.is_replay, bm) then return end
    if try(bm.is_multiplayer, bm) then
        if not cfg.allow_in_multiplayer then
            log(1, "multiplayer battle: auto-cast not running (allow_in_multiplayer = false)")
            flush()
            return
        end
        -- Own-army filtering is done by the idle-unit script's snapshot (S.last_snap.player_armies).
        -- This script never looks at any other army, so co-op and head-to-head are safe as long as
        -- every player runs the same version.
        C.mp = true
        log(1, "multiplayer battle: auto-cast on (only this player's own army, experimental)")
    end
    C.catalog = load_catalog()
    if not C.catalog then
        log(0, "ERROR: could not load ability catalog; auto-cast is off")
        return
    end
    if PROACTIVE_COMMAND_CAST_DEV_STATUS then log(1, "cast development mode: %s", PROACTIVE_COMMAND_CAST_DEV_STATUS) end
    core:remove_listener("proactive_command_cast_hotkeys")
    if cfg.hotkey_toggle_casting and cfg.hotkey_toggle_casting ~= "" then
        core:add_listener("proactive_command_cast_hotkeys", "ShortcutTriggered",
            function(context) return context.string == cfg.hotkey_toggle_casting end,
            guarded("toggle", toggle), true)
    end
    bm:register_phase_change_callback("Deployed", guarded("cast start", start_battle))
    bm:register_phase_change_callback("VictoryCountdown", guarded("cast victory", function() stop_battle("victory countdown") end))
    bm:register_phase_change_callback("Complete", guarded("cast complete", function() stop_battle("battle complete") end))
    if try(bm.is_conflict_phase, bm) then start_battle() end
end

local ok, err = pcall(init)
if not ok then log(0, "ERROR during init: %s", tostring(err)); flush() end

proactive_command_cast = { state = C, config = cfg, version = VERSION, toggle = toggle }
