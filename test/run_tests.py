"""Run proactive_command.lua against the mock battle with real Lua 5.1 (lupa).

    python run_tests.py            # all scenarios
    python run_tests.py -v         # also print the mod's log
"""
import os
import sys
import tempfile

from lupa import lua51

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MOD = os.path.join(ROOT, "mod_src", "script", "battle", "mod", "proactive_command.lua")
CAST = os.path.join(ROOT, "mod_src", "script", "battle", "mod", "proactive_command_cast.lua")
CATALOG = os.environ.get("PC_CATALOG", os.path.join(HERE, "test_catalog.lua"))

COMMON = r"""
M = MOCK
player = M.add_alliance()
enemy = M.add_alliance()
P = M.add_army(player, { player = true, winds = 30, reserve = 40 })
E = M.add_army(enemy, {})
function setup_done()
    dofile_mod()
    dofile_cast()
    M.phase("Deployed")
end
function names(list)
    local t = {}
    for _, e in ipairs(list) do t[#t + 1] = string.format("%.1f:%s>%s(%s)", e.t, e.key:gsub("^wh%d?_[%w]+_", ""), e.target or "?", e.how) end
    return table.concat(t, " ")
end
function write_config(extra)
    local f = io.open("proactive_command_config.lua", "w")
    f:write("return { start_grace_seconds = 0, idle_delay = 0, idle_delay_under_attack = 0, cast_start_grace_seconds = 0, auto_cast = true, engage_mode = \"mod\", " .. (extra or "") .. " }")
    f:close()
end
function expect(cond, msg) if not cond then error("EXPECTATION FAILED: " .. msg, 2) end end
"""

SCENARIOS = {}


def scenario(fn):
    SCENARIOS[fn.__name__] = fn.__doc__
    return fn


@scenario
def multiplayer_own_army_only():
    """
    M.multiplayer = true
    local friend_army = M.add_army(player, { player = true, winds = 30, reserve = 0 })  -- the other human's army
    M.local_army = 1
    local kf = M.add_unit(P, { name = "karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    local mine = M.add_unit(P, { name = "my_swordsmen", type = "wh_main_emp_inf_swordsmen", x = 40, z = 0 })
    local fk = M.add_unit(friend_army, { name = "friends_karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    local theirs = M.add_unit(friend_army, { name = "friends_swordsmen", type = "wh_main_emp_inf_swordsmen", x = -40, z = 0 })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 5, melee = true })
    M.add_unit(E, { name = "warriors2", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 80 })
    setup_done()
    M.advance(5)
    expect(#M.attacks("friends_swordsmen") == 0 and #M.attacks("friends_karl") == 0, "never commands the other player's army")
    expect(#M.attacks("my_swordsmen") == 1, "my own units still engage")
    """


@scenario
def multiplayer_second_player():
    """
    M.multiplayer = true
    local host_army = P                                   -- army 1 belongs to the other human
    local my_army = M.add_army(player, { player = true, winds = 30, reserve = 0 })
    M.local_army = 2
    M.add_unit(host_army, { name = "host_karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    M.add_unit(host_army, { name = "host_swordsmen", type = "wh_main_emp_inf_swordsmen", x = -40, z = 0 })
    M.add_unit(my_army, { name = "my_karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    M.add_unit(my_army, { name = "my_swordsmen", type = "wh_main_emp_inf_swordsmen", x = 40, z = 0 })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 5, melee = true })
    M.add_unit(E, { name = "warriors2", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 80 })
    setup_done()
    M.advance(5)
    expect(#M.attacks("host_swordsmen") == 0 and #M.attacks("host_karl") == 0, "leaves the host's army alone")
    expect(#M.attacks("my_swordsmen") == 1, "the second player's units engage")
    """


@scenario
def multiplayer_switched_off():
    """
    M.multiplayer = true
    write_config("allow_in_multiplayer = false")
    local kf = M.add_unit(P, { name = "karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 5, melee = true })
    setup_done()
    M.advance(5)
    expect(#M.attacks() == 0 and #M.ai_events("ai_add") == 0, "does nothing in multiplayer when switched off")
    """


@scenario
def reinforcements_included():
    """
    local hero = M.add_unit(P, { name = "reinf_karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    hero.reinforcement = true
    local sw = M.add_unit(P, { name = "reinf_swordsmen", type = "wh_main_emp_inf_swordsmen", x = 40, z = 0 })
    sw.reinforcement = true
    local foe = M.add_unit(E, { name = "reinf_marauders", type = "wh_main_chs_inf_chaos_marauders_0", x = 60, z = 60 })
    foe.reinforcement = true
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 5, melee = true })
    setup_done()
    M.advance(5)
    expect(#M.attacks("reinf_swordsmen") == 1, "reinforcing units engage")
    """


@scenario
def dev_mode_loose_copy():
    """
    local src = io.open(MOD_PATH):read("*a")
    local dev = src:gsub('local VERSION = "[^"]+"', 'local VERSION = "9.9.9-dev"', 1)
    local f = io.open("pc_dev_copy.lua", "w"); f:write(dev); f:close()
    write_config('dev_script_path = "pc_dev_copy.lua"')
    local kf = M.add_unit(P, { name = "karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 5, melee = true })
    M.add_unit(P, { name = "swordsmen", type = "wh_main_emp_inf_swordsmen", x = 40, z = 0 })
    setup_done()
    M.advance(5)
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("9.9.9-dev", 1, true), "the development copy ran")
    expect(log:find("running the development copy", 1, true), "the log says so")
    expect(#M.attacks("swordsmen") == 1, "it works normally, once")
    """


@scenario
def dev_mode_broken_copy_falls_back():
    """
    local f = io.open("pc_dev_copy.lua", "w"); f:write("this is not lua ("); f:close()
    write_config('dev_script_path = "pc_dev_copy.lua"')
    local kf = M.add_unit(P, { name = "karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 5, melee = true })
    M.add_unit(P, { name = "swordsmen", type = "wh_main_emp_inf_swordsmen", x = 40, z = 0 })
    setup_done()
    M.advance(5)
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("using the packed copy", 1, true), "a syntax error falls back to the packed copy")
    expect(#M.attacks("swordsmen") == 1, "the packed copy works")
    """


@scenario
def heartbeat_and_pause_logged():
    """
    local kf = M.add_unit(P, { name = "karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 200 })
    setup_done()
    M.advance(2)
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("tick 1: 1 of your units under the mod", 1, true), "heartbeat shows how many units the mod controls")
    proactive_command.toggle()
    M.advance(3)
    log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("paused: doing nothing", 1, true), "pausing shows up in the log right away")
    M.advance(10)
    log = io.open("proactive_command_log.txt"):read("*a")
    expect(not log:find("summary", 1, true), "no summaries while paused")
    proactive_command.toggle()
    M.advance(12)
    log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("summary", 1, true), "summaries resume")
    """


@scenario
def model_timers_dying_is_reported():
    """
    local kf = M.add_unit(P, { name = "karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 20, dur = 5 } } })
    local en = M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 5, melee = true })
    setup_done()
    M.advance(1.5)
    M.kill_model_timers()                 -- both game-clock timers stop
    M.advance(10)                         -- the UI side keeps running but never queries the game model
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("no game-clock tick for 4 s", 1, true), "a stall is reported in the log")
    """


@scenario
def no_double_ticks():
    """
    local kf = M.add_unit(P, { name = "karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, melee = true })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 300 })
    setup_done()
    M.advance(30)
    expect(math.abs(proactive_command.state.now - 30) <= 1.5, "one tick per second with two timers, now=" .. tostring(proactive_command.state.now))
    """


@scenario
def user_config_file():
    """
    write_config("default_mode_characters = 'off', log_level = 2")
    local kf = M.add_unit(P, { name = "karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 5, melee = true })
    setup_done()
    M.advance(4)
    expect(#M.casts() == 0, "characters off via user config")
    expect(proactive_command.config.log_level == 2, "config applied")
    """


@scenario
def engage_guard_and_leash():
    """
    local sw = M.add_unit(P, { name = "swordsmen", type = "wh_main_emp_inf_swordsmen", x = 0, z = 0 })
    local gd = M.add_unit(P, { name = "guarded", type = "wh_main_emp_inf_swordsmen", x = 40, z = 0, guard = true })
    local en = M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 400 })
    setup_done()
    M.advance(5)
    expect(#M.attacks() == 0, "no charge across the map at battle start: " .. #M.attacks())
    en.z = 90
    M.advance(2)
    expect(#M.attacks("swordsmen") == 1, "idle unit engages an enemy that comes within range")
    expect(#M.attacks("guarded") == 0, "guard mode holds position")
    """


@scenario
def engage_unlimited_reach_after_contact():
    """
    -- a fight far to the left starts the battle; our cavalry far to the right has nothing nearby
    local sw = M.add_unit(P, { name = "swordsmen", type = "wh_main_emp_inf_swordsmen", x = -300, z = 0, melee = true })
    local cav = M.add_unit(P, { name = "reiksguard", type = "wh_main_emp_cav_reiksguard", x = 300, z = 0 })
    local hurt = M.add_unit(P, { name = "hurt_cav", type = "wh_main_emp_cav_reiksguard", x = 320, z = 0, hp = 0.2 })
    local foe = M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = -300, z = 10, melee = true })
    local far = M.add_unit(E, { name = "archers", type = "wh3_main_kho_inf_marauder_archers", x = 300, z = 650 })
    setup_done()
    M.advance(3)
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("contact: the fighting has started", 1, true), "first contact is detected")
    local a = M.attacks("reiksguard")
    expect(#a >= 1, "healthy cavalry goes for a target far outside its old 180 m reach")
    expect(#M.attacks("hurt_cav") == 0, "a unit below 25% health stays out")
    """


@scenario
def engage_unlimited_off():
    """
    write_config("engage_unlimited = false")
    local sw = M.add_unit(P, { name = "swordsmen", type = "wh_main_emp_inf_swordsmen", x = -300, z = 0, melee = true })
    local cav = M.add_unit(P, { name = "reiksguard", type = "wh_main_emp_cav_reiksguard", x = 300, z = 0 })
    local foe = M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = -300, z = 10, melee = true })
    local far = M.add_unit(E, { name = "archers", type = "wh3_main_kho_inf_marauder_archers", x = 300, z = 650 })
    setup_done()
    M.advance(3)
    expect(#M.attacks("reiksguard") == 0, "with engage_unlimited = false the 180 m reach applies")
    """


@scenario
def engage_matchups():
    """
    local sp = M.add_unit(P, { name = "spearmen", type = "wh_main_emp_inf_spearmen_0", x = 0, z = 0 })
    local sw = M.add_unit(P, { name = "swordsmen", type = "wh_main_emp_inf_swordsmen", x = 30, z = 0 })
    local cav = M.add_unit(P, { name = "reiksguard", type = "wh_main_emp_cav_reiksguard", x = -80, z = 0 })
    local ek = M.add_unit(E, { name = "chaos_knights", type = "wh3_main_kho_cav_chaos_knights_0", x = 0, z = 80 })
    local ei = M.add_unit(E, { name = "bloodletters", type = "wh3_main_kho_inf_bloodletters_0", x = 30, z = 80 })
    local es = M.add_unit(E, { name = "enemy_spears", type = "wh3_main_kho_inf_chaos_warriors_spears", x = -60, z = 90 })
    local ea = M.add_unit(E, { name = "archers", type = "wh3_main_kho_inf_marauder_archers", x = 60, z = 150 })
    setup_done()
    M.advance(2)
    local function target_of(n) local a = M.attacks(n); return a[1] and a[1].target end
    expect(target_of("spearmen") == "chaos_knights", "spears take the cavalry, got " .. tostring(target_of("spearmen")))
    expect(target_of("swordsmen") == "bloodletters", "swordsmen take the infantry, got " .. tostring(target_of("swordsmen")))
    expect(target_of("reiksguard") ~= "enemy_spears", "cavalry avoids fresh spears, got " .. tostring(target_of("reiksguard")))
    print("   reiksguard -> " .. tostring(target_of("reiksguard")))
    """


@scenario
def engage_spread_and_focus():
    """
    local a = {}
    for i = 1, 4 do a[i] = M.add_unit(P, { name = "sw" .. i, type = "wh_main_emp_inf_swordsmen", x = (i - 2.5) * 30, z = 0 }) end
    local e1 = M.add_unit(E, { name = "furies1", type = "wh3_main_kho_inf_chaos_furies_0", x = -30, z = 70 })
    local e2 = M.add_unit(E, { name = "furies2", type = "wh3_main_kho_inf_chaos_furies_0", x = 30, z = 70 })
    setup_done()
    M.advance(2)
    local count = {}
    for _, e in ipairs(M.attacks()) do count[e.target] = (count[e.target] or 0) + 1 end
    print("   furies1=" .. tostring(count.furies1) .. " furies2=" .. tostring(count.furies2))
    expect((count.furies1 or 0) >= 1 and (count.furies2 or 0) >= 1, "splits over both enemies")
    expect((count.furies1 or 0) <= 3 and (count.furies2 or 0) <= 3, "no pile-up")
    """


@scenario
def engage_support_and_intercept():
    """
    local hurt = M.add_unit(P, { name = "hurt_swordsmen", type = "wh_main_emp_inf_swordsmen", x = 0, z = 0, melee = true, idle = false })
    hurt.hp = 0.3; hurt.wavering = true
    local xb = M.add_unit(P, { name = "crossbows", type = "wh_main_emp_inf_crossbowmen", x = 120, z = -40, guard = true })
    local helper = M.add_unit(P, { name = "helper", type = "wh_main_emp_inf_swordsmen", x = 60, z = 0 })
    local cav = M.add_unit(P, { name = "reiksguard", type = "wh_main_emp_cav_reiksguard", x = 140, z = 40, speed = 8 })
    local presser = M.add_unit(E, { name = "presser", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 10, melee = true })
    hurt.target = presser; presser.target = hurt
    local fresh = M.add_unit(E, { name = "fresh", type = "wh3_main_kho_inf_chaos_warriors_0", x = 60, z = 80 })
    local raider = M.add_unit(E, { name = "raider", type = "wh3_main_kho_inf_chaos_furies_0", x = 140, z = 0, moving = true, moving_fast = true })
    raider.target = xb
    setup_done()
    M.advance(2)
    local function target_of(n) local a = M.attacks(n); return a[1] and a[1].target end
    expect(target_of("helper") == "presser", "helper supports the friend in trouble, got " .. tostring(target_of("helper")))
    expect(target_of("reiksguard") == "raider", "cavalry intercepts the unit running at the crossbows, got " .. tostring(target_of("reiksguard")))
    """


@scenario
def engage_casters_and_hurt_stay():
    """
    local wiz = M.add_unit(P, { name = "wizard", type = "wh_main_emp_cha_wizard_fire_0", men = 1, is_character = true, magic = true, x = 0, z = 0 })
    local hurt = M.add_unit(P, { name = "hurt", type = "wh_main_emp_inf_swordsmen", x = 30, z = 0 })
    hurt.hp = 0.15
    local kf = M.add_unit(P, { name = "karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, x = -30, z = 0 })
    local en = M.add_unit(E, { name = "furies", type = "wh3_main_kho_inf_chaos_furies_0", x = 0, z = 50 })
    setup_done()
    M.advance(2)
    expect(#M.attacks("wizard") == 0, "casters keep their distance")
    expect(#M.attacks("hurt") == 0, "badly hurt units stay out")
    expect(#M.attacks("karl") == 1, "melee lord joins the fight")
    """


@scenario
def engage_only_idle_units_after_delay():
    """
    write_config("idle_delay = 6, idle_delay_under_attack = 1.5")
    local idle = M.add_unit(P, { name = "idle_unit", type = "wh_main_emp_inf_swordsmen", x = 0, z = 0 })
    -- carrying out an order of the player (walking somewhere): must never be touched
    local busy = M.add_unit(P, { name = "busy_unit", type = "wh_main_emp_inf_swordsmen", x = 40, z = 0, idle = false, moving = true })
    local shot = M.add_unit(P, { name = "shot_unit", type = "wh_main_emp_inf_swordsmen", x = -40, z = 0, under_fire = true })
    local en = M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 70 })
    setup_done()
    M.advance(4)
    expect(#M.attacks("idle_unit") == 0, "a unit waits for idle_delay before choosing a target")
    expect(#M.attacks("shot_unit") == 1, "a unit that is being shot at reacts after the short delay")
    M.advance(8)
    expect(#M.attacks("idle_unit") == 1, "an idle unit chooses a target after the delay")
    expect(#M.attacks("busy_unit") == 0, "a unit carrying out an order is never given another one")
    """


@scenario
def start_grace_period():
    """
    write_config("start_grace_seconds = 15")
    local sw = M.add_unit(P, { name = "swordsmen", type = "wh_main_emp_inf_swordsmen", x = 0, z = 0 })
    local en = M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 60 })
    local kf = M.add_unit(P, { name = "karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, x = 40, z = 0, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    setup_done()
    M.advance(14)
    expect(#M.attacks() == 0, "no automatic orders during the start grace period: " .. #M.attacks())
    M.advance(4)
    expect(#M.attacks("swordsmen") == 1, "idle units get their orders once the grace period is over")
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("start grace over", 1, true), "the log says when the grace period ends")
    """


@scenario
def units_are_handed_back_to_the_player():
    """
    local sw = M.add_unit(P, { name = "swordsmen", type = "wh_main_emp_inf_swordsmen", x = 0, z = 0 })
    local kf = M.add_unit(P, { name = "karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, x = 40, z = 0, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    local en = M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 60 })
    setup_done()
    M.advance(1.2)
    expect(#M.attacks("swordsmen") == 1, "the unit got an order")
    expect(sw.script_ctrl, "the mod holds the unit right after its order")
    M.advance(5)
    expect(not sw.script_ctrl, "the unit is back under the player's control a moment later")
    expect(#M.releases("swordsmen") >= 1, "release_control was called for the engaging unit")
    expect(not kf.script_ctrl or #M.ai_events("ai_add", "karl") == 0, "lord stays under the player's control")
    """


@scenario
def release_can_be_switched_off():
    """
    write_config("release_control = false")
    local sw = M.add_unit(P, { name = "swordsmen", type = "wh_main_emp_inf_swordsmen", x = 0, z = 0 })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 60 })
    setup_done()
    M.advance(6)
    expect(#M.attacks("swordsmen") == 1 and #M.releases() == 0, "no release when release_control = false")
    """


@scenario
def engage_retaliates_against_attackers_first():
    """
    -- two cavalry units are charging this unit from 10 m away; a soft target sits far behind them
    local sw = M.add_unit(P, { name = "swordsmen", type = "wh_main_emp_inf_swordsmen", x = 0, z = 0 })
    local c1 = M.add_unit(E, { name = "charging1", type = "wh_main_emp_cav_reiksguard", x = 0, z = 12, moving = true, moving_fast = true })
    local c2 = M.add_unit(E, { name = "charging2", type = "wh_main_emp_cav_reiksguard", x = 8, z = 14, moving = true, moving_fast = true })
    c1.target = sw; c2.target = sw
    M.add_unit(E, { name = "far_archers", type = "wh_main_emp_inf_crossbowmen", x = 0, z = 330, missile_range = 160, ammo = 20 })
    setup_done()
    M.advance(2)
    local a = M.attacks("swordsmen")
    expect(#a == 1, "the unit picks a target")
    expect(a[1].target == "charging1" or a[1].target == "charging2", "it hits back at what is charging it, got " .. tostring(a[1] and a[1].target))
    """


@scenario
def engage_prefers_near_targets():
    """
    local sw = M.add_unit(P, { name = "swordsmen", type = "wh_main_emp_inf_swordsmen", x = 0, z = 0 })
    M.add_unit(E, { name = "near", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 45 })
    M.add_unit(E, { name = "far", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 260 })
    setup_done()
    M.advance(2)
    local a = M.attacks("swordsmen")
    expect(#a == 1 and a[1].target == "near", "the nearer equal target wins, got " .. tostring(a[1] and a[1].target))
    """


@scenario
def ai_mode_hands_idle_units_to_the_game_ai():
    """
    write_config('engage_mode = "ai", ai_hold_seconds = 10, ai_trigger_range = 100')
    local sw = M.add_unit(P, { name = "swordsmen", type = "wh_main_emp_inf_swordsmen", x = 0, z = 0 })
    local busy = M.add_unit(P, { name = "busy", type = "wh_main_emp_inf_swordsmen", x = 40, z = 0, idle = false, moving = true })
    local kf = M.add_unit(P, { name = "karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, x = -40, z = 0 })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 80 })
    setup_done()
    M.advance(3)
    expect(#M.ai_events("ai_add", "swordsmen") == 1, "an idle unit is handed to the game AI")
    expect(#M.ai_events("ai_add", "karl") == 1, "so is an idle lord (the AI also casts for him)")
    expect(#M.ai_events("ai_add", "busy") == 0, "a unit that is moving is never touched")
    expect(#M.ai_events("ai_defend", "swordsmen") == 1, "the AI is told to defend / respond to threats")
    expect(#M.attacks() == 0, "the mod gives no target of its own")
    expect(sw.script_ctrl, "the unit is under AI control")
    M.advance(14)
    expect(#M.ai_events("ai_remove", "swordsmen") == 1, "the unit is taken from the AI after the hold time")
    expect(#M.releases("swordsmen") >= 1, "and control is released")
    expect(not sw.script_ctrl, "the player has it back")
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("AI HANDOVER", 1, true) and log:find("AI RELEASE", 1, true), "the log shows hand-over and release")
    expect(not log:find("ERROR", 1, true), "no errors: " .. log)
    """


@scenario
def ai_mode_waits_for_enemy_within_trigger_range():
    """
    write_config('engage_mode = "ai", ai_trigger_range = 50')
    local sw = M.add_unit(P, { name = "swordsmen", type = "wh_main_emp_inf_swordsmen", x = 0, z = 0 })
    local e = M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 250 })
    setup_done()
    M.advance(4)
    expect(#M.ai_events("ai_add", "swordsmen") == 0, "no hand-over while the enemy is further than 50 m")
    e.z = 45
    M.advance(4)
    expect(#M.ai_events("ai_add", "swordsmen") == 1, "handed to the game AI once the enemy is within 50 m")
    """


@scenario
def ai_mode_stops_chasing_routing_enemies():
    """
    write_config('engage_mode = "ai"')
    local sw = M.add_unit(P, { name = "swordsmen", type = "wh_main_emp_inf_swordsmen", x = 0, z = 0, melee = true, idle = false })
    local e = M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 8, melee = true })
    local fresh = M.add_unit(E, { name = "fresh", type = "wh3_main_kho_inf_chaos_warriors_0", x = 30, z = 20 })
    setup_done()
    M.advance(2)
    e.routing = true; e.melee = false
    sw.melee = false; sw.moving = true; sw.idle = false; sw.target = e
    M.advance(2)
    local stopped = false
    for _, ev in ipairs(M.events) do if ev.kind == "restore_move" and ev.by == "swordsmen" then stopped = true end end
    expect(stopped, "a unit chasing a routing enemy is stopped while another enemy is near")
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("STOP CHASE", 1, true), "the log shows the stop")
    expect(not log:find("ERROR", 1, true), "no errors: " .. log)
    """


@scenario
def ai_mode_lets_units_chase_when_no_other_enemy_is_near():
    """
    write_config('engage_mode = "ai"')
    local sw = M.add_unit(P, { name = "swordsmen", type = "wh_main_emp_inf_swordsmen", x = 0, z = 0, melee = true, idle = false })
    local e = M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 8, melee = true })
    M.add_unit(E, { name = "far", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 300 })
    setup_done()
    M.advance(2)
    e.routing = true; e.melee = false
    sw.melee = false; sw.moving = true; sw.idle = false; sw.target = e
    M.advance(2)
    local stopped = false
    for _, ev in ipairs(M.events) do if ev.kind == "restore_move" and ev.by == "swordsmen" then stopped = true end end
    expect(not stopped, "with no other enemy within 50 m the chase of the fleeing unit is left alone")
    """


@scenario
def missile_unit_without_line_of_fire_is_repositioned():
    """
    write_config('engage_mode = "ai"')
    local hg = M.add_unit(P, { name = "handgunners", type = "wh_main_emp_inf_handgunners", x = 0, z = 0, missile_range = 150, ammo = 20 })
    M.add_unit(P, { name = "wall", type = "wh_main_emp_inf_swordsmen", x = 0, z = 25 })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 60 })
    setup_done()
    M.advance(8)
    local ev
    for _, e in ipairs(M.events) do if e.kind == "restore_move" and e.by == "handgunners" then ev = e end end
    expect(ev, "a missile unit with an enemy at 60 m and no target is moved")
    if ev then
        local d = math.sqrt((ev.x - 0) ^ 2 + (ev.z - 60) ^ 2)
        expect(d >= 40, "the new spot is at least 40 m from the enemy, got " .. d)
        expect(d <= 145, "and inside missile range, got " .. d)
    end
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("REPOSITION", 1, true) and not log:find("ERROR", 1, true), "logged, no errors")
    """


@scenario
def missile_unit_with_a_target_or_far_enemy_is_not_moved():
    """
    write_config('engage_mode = "ai"')
    local hg = M.add_unit(P, { name = "handgunners", type = "wh_main_emp_inf_handgunners", x = 0, z = 0, missile_range = 150, ammo = 20 })
    local e = M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 200 })
    setup_done()
    M.advance(8)
    for _, ev in ipairs(M.events) do expect(not (ev.kind == "restore_move" and ev.by == "handgunners"), "enemy beyond 75 m: no move") end
    """


@scenario
def missile_unit_about_to_be_charged_shelters_behind_idle_melee_unit():
    """
    write_config('engage_mode = "ai", reposition_missiles = false')
    local hg = M.add_unit(P, { name = "handgunners", type = "wh_main_emp_inf_handgunners", x = 0, z = 0, missile_range = 150, ammo = 20 })
    M.add_unit(P, { name = "guard_dog", type = "wh_main_emp_inf_swordsmen", x = 0, z = -50 })
    local e = M.add_unit(E, { name = "charger", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 45 })
    setup_done()
    e.target = hg; e.moving = true; e.idle = false
    M.advance(2)
    local ev
    for _, x in ipairs(M.events) do if x.kind == "restore_move" and x.by == "handgunners" then ev = x end end
    expect(ev and ev.z < -50, "the shooters go behind the idle melee unit, got " .. tostring(ev and ev.z))
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("SHELTER", 1, true) and not log:find("ERROR", 1, true), "logged, no errors")
    """


@scenario
def missile_unit_runs_only_when_faster_than_the_charger():
    """
    write_config('engage_mode = "ai", reposition_missiles = false')
    local hg = M.add_unit(P, { name = "handgunners", type = "wh_main_emp_inf_handgunners", x = 0, z = 0, missile_range = 150, ammo = 20, speed = 8 })
    local e = M.add_unit(E, { name = "charger", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 15, speed = 6 })
    setup_done()
    e.target = hg; e.moving = true; e.idle = false
    M.advance(2)
    local ev
    for _, x in ipairs(M.events) do if x.kind == "restore_move" and x.by == "handgunners" then ev = x end end
    expect(ev and ev.z < -40, "faster than the charger: runs far enough to shoot, got " .. tostring(ev and ev.z))
    """


@scenario
def missile_unit_stays_when_the_charger_is_as_fast():
    """
    write_config('engage_mode = "ai", reposition_missiles = false')
    local hg = M.add_unit(P, { name = "handgunners", type = "wh_main_emp_inf_handgunners", x = 0, z = 0, missile_range = 150, ammo = 20, speed = 5 })
    local e = M.add_unit(E, { name = "charger", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 45, speed = 8 })
    setup_done()
    e.target = hg; e.moving = true; e.idle = false
    M.advance(2)
    for _, x in ipairs(M.events) do expect(not (x.kind == "restore_move" and x.by == "handgunners"), "slower than the charger: stays and shoots") end
    """


@scenario
def idle_cavalry_charges_the_charger_of_a_missile_unit():
    """
    write_config('engage_mode = "ai", reposition_missiles = false')
    local hg = M.add_unit(P, { name = "handgunners", type = "wh_main_emp_inf_handgunners", x = 0, z = 0, missile_range = 150, ammo = 20, speed = 5 })
    M.add_unit(P, { name = "knights", type = "wh_main_emp_cav_reiksguard", x = 24, z = -8 })
    local e = M.add_unit(E, { name = "charger", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 45, speed = 5.5 })
    setup_done()
    e.target = hg; e.moving = true; e.idle = false
    M.advance(2)
    local a = M.attacks("knights")
    expect(#a == 1 and a[1].target == "charger", "the idle cavalry charges the unit that charges the shooters")
    local ev
    for _, x in ipairs(M.events) do if x.kind == "restore_move" and x.by == "handgunners" then ev = x end end
    expect(ev and ev.z < -25, "and the shooters step back from the charge, got " .. tostring(ev and ev.z))
    """


@scenario
def cavalry_stays_in_support_and_evades_a_charge():
    """
    write_config('engage_mode = "ai"')
    local k = M.add_unit(P, { name = "knights", type = "wh_main_emp_cav_reiksguard", x = 0, z = 0, speed = 9 })
    local slow = M.add_unit(P, { name = "slow_knights", type = "wh_main_emp_cav_reiksguard", x = 200, z = 0, speed = 3 })
    M.add_unit(E, { name = "near", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 120, speed = 4 })
    local far = M.add_unit(E, { name = "charger", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 100, speed = 4 })
    M.add_unit(E, { name = "charger2", type = "wh3_main_kho_inf_chaos_warriors_0", x = 200, z = 100, speed = 4 })
    setup_done()
    M.advance(3)
    expect(#M.ai_events("ai_add", "knights") == 0, "cavalry is never handed to the game AI")
    -- an enemy within 50 m of the cavalry does not change that, but a charge does
    far.z = 40; far.target = k; far.moving = true; far.idle = false
    M.advance(2)
    expect(#M.ai_events("ai_add", "knights") == 0, "still not handed to the AI with an enemy within 50 m")
    local ev
    for _, x in ipairs(M.events) do if x.kind == "restore_move" and x.by == "knights" then ev = x end end
    expect(ev and ev.z < -30, "faster cavalry pulls back from the charge, got " .. tostring(ev and ev.z))
    """


@scenario
def mounted_missile_units_evade_but_do_not_defend_shooters():
    """
    write_config('engage_mode = "ai", reposition_missiles = false')
    local hg = M.add_unit(P, { name = "handgunners", type = "wh_main_emp_inf_handgunners", x = 0, z = 0, missile_range = 150, ammo = 20, speed = 5 })
    local ha = M.add_unit(P, { name = "horse_archers", type = "wh3_main_kho_inf_marauder_horsemen_mis", x = 300, z = 0, missile_range = 150, ammo = 20, speed = 9 })
    local near = M.add_unit(P, { name = "near_horse_archers", type = "wh3_main_kho_inf_marauder_horsemen_mis", x = 22, z = -5, missile_range = 150, ammo = 20, speed = 9 })
    local e = M.add_unit(E, { name = "charger", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 45, speed = 5.5 })
    local e2 = M.add_unit(E, { name = "charger2", type = "wh3_main_kho_inf_chaos_warriors_0", x = 300, z = 40, speed = 5 })
    setup_done()
    e.target = hg; e.moving = true; e.idle = false
    M.advance(2)
    expect(#M.attacks("near_horse_archers") == 0, "mounted shooters never charge to defend the shooters")
    e2.target = ha; e2.moving = true; e2.idle = false
    M.advance(2)
    local ev
    for _, x in ipairs(M.events) do if x.kind == "restore_move" and x.by == "horse_archers" then ev = x end end
    expect(ev and ev.z < -30, "a charged mounted shooter runs away, got " .. tostring(ev and ev.z))
    expect(#M.ai_events("ai_add", "horse_archers") == 0, "and is not handed to the game AI")
    """


@scenario
def ai_mode_attack_order_and_melee_hold():
    """
    write_config('engage_mode = "ai", ai_order = "attack", ai_hold_seconds = 5, ai_trigger_range = 100')
    local sw = M.add_unit(P, { name = "swordsmen", type = "wh_main_emp_inf_swordsmen", x = 0, z = 0 })
    M.add_unit(E, { name = "near", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 60 })
    M.add_unit(E, { name = "far", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 300 })
    setup_done()
    M.advance(3)
    local a = M.ai_events("ai_attack", "swordsmen")
    expect(#a == 1 and a[1].target == "near", "attack order goes to the nearest visible enemy, got " .. tostring(a[1] and a[1].target))
    sw.melee = true
    M.advance(1.5)
    expect(#M.ai_events("ai_remove", "swordsmen") == 0, "not released the moment a fight starts")
    M.advance(3)
    expect(#M.ai_events("ai_remove", "swordsmen") == 1, "released a few seconds into the melee: it keeps fighting, the player has it back")
    expect(not sw.script_ctrl, "and the player can command it again")
    """


@scenario
def ai_mode_player_units_in_guard_or_off_are_left_alone():
    """
    write_config('engage_mode = "ai"')
    local guard = M.add_unit(P, { name = "guard", type = "wh_main_emp_inf_swordsmen", x = 0, z = 0, guard = true })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 60 })
    setup_done()
    M.advance(4)
    expect(#M.ai_events("ai_add") == 0, "guard mode units are never handed to the AI")
    """


@scenario
def engage_ranged_no_friendly_fire():
    """
    local xb = M.add_unit(P, { name = "crossbows", type = "wh_main_emp_inf_crossbowmen", x = 0, z = 0, missile_range = 160, ammo = 20 })
    local sw = M.add_unit(P, { name = "swordsmen", type = "wh_main_emp_inf_swordsmen", x = 0, z = 100, melee = true, idle = false })
    local e1 = M.add_unit(E, { name = "in_melee", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 108, melee = true })
    local e2 = M.add_unit(E, { name = "free", type = "wh3_main_kho_inf_bloodletters_0", x = 70, z = 120 })
    local e3 = M.add_unit(E, { name = "too_far", type = "wh3_main_kho_inf_bloodletters_0", x = 0, z = 300 })
    setup_done()
    M.advance(2)
    local a = M.attacks("crossbows")
    expect(#a == 1 and a[1].target == "free", "shoots the free target in range: " .. tostring(a[1] and a[1].target))
    expect(a[1].fast == false, "missile units don't run")
    """


@scenario
def engage_no_infantry_chase():
    """
    local sw = M.add_unit(P, { name = "swordsmen", type = "wh_main_emp_inf_swordsmen", x = 0, z = 0 })
    local cav = M.add_unit(P, { name = "reiksguard", type = "wh_main_emp_cav_reiksguard", x = 40, z = 0 })
    local r = M.add_unit(E, { name = "routing", type = "wh3_main_kho_inf_bloodletters_0", x = 0, z = 60 })
    r.routing = true
    setup_done()
    M.advance(2)
    expect(#M.attacks("swordsmen") == 0, "infantry doesn't chase routers")
    expect(#M.attacks("reiksguard") == 1, "cavalry rides them down")
    """


@scenario
def engage_full_battle_sim():
    """
    MOCK.catalog = dofile(CATALOG_PATH)
    M.simulate = true
    local mine = {
        { "sw1", "wh_main_emp_inf_swordsmen", -60, 0 }, { "sw2", "wh_main_emp_inf_swordsmen", -20, 0 },
        { "sp1", "wh_main_emp_inf_spearmen_0", 20, 0 }, { "sp2", "wh_main_emp_inf_spearmen_0", 60, 0 },
        { "xb1", "wh_main_emp_inf_crossbowmen", -20, -40 }, { "xb2", "wh_main_emp_inf_crossbowmen", 20, -40 },
        { "rg1", "wh_main_emp_cav_reiksguard", -120, -20 }, { "kf", "wh_main_emp_cha_karl_franz_0", 0, -20 },
    }
    for _, d in ipairs(mine) do
        local def = { name = d[1], type = d[2], x = d[3], z = d[4] }
        if d[1]:sub(1, 2) == "xb" then def.missile_range = 160; def.ammo = 20 end
        if d[1] == "rg1" then def.speed = 8 end
        if d[1] == "kf" then def.men = 1; def.is_character = true end
        M.add_unit(P, def)
    end
    local theirs = {
        { "cw1", "wh3_main_kho_inf_chaos_warriors_0", -40, 260 }, { "cw2", "wh3_main_kho_inf_chaos_warriors_0", 0, 260 },
        { "bl1", "wh3_main_kho_inf_bloodletters_0", 40, 260 }, { "ck1", "wh3_main_kho_cav_chaos_knights_0", 120, 240 },
        { "ma1", "wh3_main_kho_inf_marauder_archers", 0, 300 }, { "sk1", "wh3_main_kho_mon_spawn_of_khorne_0", -100, 250 },
    }
    for _, d in ipairs(theirs) do
        local def = { name = d[1], type = d[2], x = d[3], z = d[4] }
        if d[1] == "ck1" then def.speed = 8 end
        local u = M.add_unit(E, def)
        u.target_point = true
    end
    setup_done()
    -- enemy advances
    for step = 1, 20 do
        for _, u in ipairs(E.unit_list) do if not u.target then u.z = u.z - 8 end end
        M.advance(1)
    end
    M.advance(90)
    local per_unit = {}
    for _, e in ipairs(M.attacks()) do per_unit[e.by] = (per_unit[e.by] or 0) + 1 end
    local parts = {}
    for k, v in pairs(per_unit) do parts[#parts + 1] = k .. "=" .. v end
    table.sort(parts)
    print("   orders per unit: " .. table.concat(parts, " "))
    local first = {}
    for _, e in ipairs(M.attacks()) do if not first[e.by] then first[e.by] = e.target end end
    print("   first targets: sp1->" .. tostring(first.sp1) .. " sp2->" .. tostring(first.sp2) .. " rg1->" .. tostring(first.rg1) .. " kf->" .. tostring(first.kf))
    for k, v in pairs(per_unit) do expect(v <= 12, "no order thrashing for " .. k .. " (" .. v .. ")") end
    local routed = 0
    for _, u in ipairs(E.unit_list) do if u.routing then routed = routed + 1 end end
    print("   enemy units routed: " .. routed .. "/" .. #E.unit_list)
    """

@scenario
def cast_hands_a_ready_caster_to_the_game_ai():
    """
    local kf = M.add_unit(P, { name = "karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, x = 0, z = 0, idle = false, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 5, melee = true })
    setup_done()
    M.advance(3.2)
    expect(#M.ai_events("ai_add", "karl") == 1, "the caster is handed to the game AI")
    M.advance(2)
    expect(#M.ai_events("ai_defend", "karl") == 1, "and told to hold its position")
    expect(#M.casts() == 0, "the mod casts nothing itself")
    expect(kf.script_ctrl, "the unit is with the AI")
    kf.abilities[1]:perform(nil, "ai")             -- what the game AI would do
    M.advance(5)
    expect(#M.ai_events("ai_remove", "karl") == 1, "taken back from the AI after it cast")
    expect(not kf.script_ctrl, "the player has the unit again")
    M.advance(8)
    expect(#M.ai_events("ai_add", "karl") == 1, "not handed over again while the ability is on cooldown")
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("[cast] USED", 1, true) and log:find("while with the game AI", 1, true), "the log shows the use: " .. log)
    expect(log:find("[cast] CAST HOLD", 1, true) and log:find("[cast] RELEASE", 1, true), "hold and release are logged")
    expect(not log:find("ERROR", 1, true), "no errors")
    """


@scenario
def cast_waits_for_a_reason():
    """
    local kf = M.add_unit(P, { name = "karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, x = 0, z = 0, idle = false,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    local en = M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 400 })
    setup_done()
    M.advance(5)
    expect(#M.ai_events("ai_add", "karl") == 0, "no enemy near, no hand-over")
    en.z = 20
    kf.moving = true
    M.advance(3)
    expect(#M.ai_events("ai_add", "karl") == 0, "a unit with a move order is left alone")
    kf.moving = false
    kf.abilities[1].aiming = true
    M.advance(3)
    expect(#M.ai_events("ai_add", "karl") == 0, "never while the player is aiming an ability")
    kf.abilities[1].aiming = false
    M.advance(3)
    expect(#M.ai_events("ai_add", "karl") == 1, "handed over once there is a reason")
    """


@scenario
def cast_respects_winds_and_modes():
    """
    local wiz = M.add_unit(P, { name = "wizard", type = "wh_main_emp_cha_wizard_fire_0", men = 1, is_character = true, x = 0, z = 0, idle = false,
        abilities = { { key = "wh_main_spell_fire_fireball", targeted = true, mana = 6, cd = 15 } } })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 60 })
    P.winds = 3
    setup_done()
    M.advance(4)
    expect(#M.ai_events("ai_add", "wizard") == 0, "not enough Winds of Magic for the spell")
    P.winds = 30
    M.selection = { wiz }
    M.shortcut("camera_bookmark_save9")             -- full -> off
    M.advance(3)
    expect(#M.ai_events("ai_add", "wizard") == 0, "a unit set to off is left alone")
    M.shortcut("camera_bookmark_save9")             -- off -> abilities (no spells)
    M.advance(3)
    expect(#M.ai_events("ai_add", "wizard") == 0, "mode 'abilities' does not trigger on spells")
    M.shortcut("camera_bookmark_save9")             -- abilities -> full
    M.advance(3)
    expect(#M.ai_events("ai_add", "wizard") == 1, "full mode: the wizard goes to the game AI")
    """


@scenario
def cast_hold_ends_without_a_cast():
    """
    write_config('cast_hold_seconds = 5')
    local kf = M.add_unit(P, { name = "karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, x = 0, z = 0, idle = false, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 5, melee = true })
    setup_done()
    M.advance(3)
    expect(#M.ai_events("ai_add", "karl") == 1, "handed over")
    M.advance(8)
    expect(#M.ai_events("ai_remove", "karl") == 1 and not kf.script_ctrl, "given back when the AI cast nothing")
    M.advance(15)
    expect(#M.ai_events("ai_add", "karl") == 1, "and not taken again straight away")
    M.advance(15)
    expect(#M.ai_events("ai_add", "karl") == 2, "but again after the cool-down")
    """


@scenario
def cast_hotkey_and_pause():
    """
    local kf = M.add_unit(P, { name = "karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, x = 0, z = 0, idle = false, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    local sw = M.add_unit(P, { name = "swordsmen", type = "wh_main_emp_inf_swordsmen", x = 40, z = 0 })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 5, melee = true })
    setup_done()
    M.shortcut("camera_bookmark_save11")           -- auto-cast off before anything happens
    expect(string.find(M.last_toast, "auto-cast OFF", 1, true), "toast: " .. tostring(M.last_toast))
    M.advance(10)
    expect(#M.ai_events("ai_add", "karl") == 0, "no hand-over while auto-cast is off")
    expect(#M.attacks("swordsmen") + #M.ai_events("ai_add", "swordsmen") >= 1, "idle units still move with auto-cast off")
    M.shortcut("camera_bookmark_save11")
    M.advance(3)
    expect(#M.ai_events("ai_add", "karl") == 1, "hand-over once auto-cast is back on")
    M.shortcut("camera_bookmark_save11")           -- switching off gives the unit back at once
    expect(not kf.script_ctrl, "and switching it off gives the unit back")
    M.shortcut("camera_bookmark_save8")             -- the engage key is a different switch
    expect(string.find(M.last_toast, "auto-engage OFF", 1, true), "toast: " .. tostring(M.last_toast))
    """


@scenario
def cast_and_engage_share_units_politely():
    """
    write_config('engage_mode = "ai"')
    local kf = M.add_unit(P, { name = "karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, x = 0, z = 0,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 40 })
    setup_done()
    M.advance(4)
    expect(#M.ai_events("ai_add", "karl") == 1, "an idle lord near an enemy is handed over exactly once (by one script)")
    expect(PROACTIVE_COMMAND_HOLDS[kf.uid] ~= nil, "the hold is registered")
    """


@scenario
def death_wizard_follows_the_spell_priorities():
    """
    write_config('engage_mode = "ai"')
    P.winds = 80
    local wiz = M.add_unit(P, { name = "wizard", type = "wh2_pro07_emp_cha_wizard_death_0", men = 1, is_character = true, x = 0, z = 0,
        abilities = {
            { key = "wh_main_spell_death_spirit_leech", mana = 8, cd = 32, dur = 13, targeted = true },
            { key = "wh_main_spell_death_the_fate_of_bjuna", mana = 22, cd = 52, dur = 18, targeted = true },
            { key = "wh_main_spell_death_soulblight", mana = 7, cd = 45, dur = 20, targeted = true },
            { key = "wh_main_spell_death_doom_and_darkness", mana = 5, cd = 43, dur = 36, targeted = true } } })
    M.add_unit(E, { name = "lord", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, x = 70, z = 0 })
    M.add_unit(E, { name = "block", type = "wh3_main_kho_inf_chaos_warriors_0", men = 100, x = 0, z = 80 })
    M.add_unit(E, { name = "small", type = "wh3_main_kho_inf_chaos_warriors_0", men = 10, x = 0, z = 55 })
    setup_done()
    M.advance(3)
    local a = M.casts("spirit_leech")
    expect(#a == 1 and a[1].target == "lord", "Spirit Leech goes to the lord, got " .. tostring(a[1] and a[1].target))
    M.advance(6)
    local b = M.casts("fate_of_bjuna")
    expect(#b == 1 and b[1].target == "block", "then Fate of Bjuna on the big unit, got " .. tostring(b[1] and b[1].target))
    expect(#M.casts("soulblight") == 0 and #M.casts("doom") == 0, "no melee target, no low morale: nothing else is cast")
    expect(#M.ai_events("ai_add", "wizard") == 0, "the game AI never gets the wizard")
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("DEATH PLAN", 1, true) and not log:find("ERROR", 1, true), "logged, no errors")
    """


@scenario
def life_wizard_follows_the_spell_priorities():
    """
    write_config('engage_mode = "ai"')
    P.winds = 80
    local wiz = M.add_unit(P, { name = "jade", type = "wh_dlc05_emp_cha_wizard_life_0", men = 1, is_character = true, x = 0, z = 0,
        abilities = {
            { key = "wh_dlc05_spell_life_shield_of_thorns", mana = 7, cd = 44, dur = 30, targeted = true },
            { key = "wh_dlc05_spell_life_the_dwellers_below", mana = 17, cd = 45, dur = 15, targeted = true },
            { key = "wh_dlc05_spell_life_awakening_of_the_wood", mana = 6, cd = 31, dur = 1, targeted = true },
            { key = "wh_dlc05_spell_life_regrowth", mana = 13, cd = 48, dur = 26, targeted = true } } })
    M.add_unit(P, { name = "idle_front", type = "wh_main_emp_inf_swordsmen", men = 60, x = 20, z = 20 })
    M.add_unit(P, { name = "fighter", type = "wh_main_emp_inf_swordsmen", men = 60, x = 30, z = 60, melee = true, idle = false })
    local hurt = M.add_unit(P, { name = "hurt", type = "wh_main_emp_inf_swordsmen", men = 20, x = -30, z = 20 })
    hurt.hp = 0.2
    M.add_unit(E, { name = "block", type = "wh3_main_kho_inf_chaos_warriors_0", men = 100, x = -90, z = 100 })
    M.add_unit(E, { name = "crowd_mate", type = "wh3_main_kho_inf_chaos_warriors_0", men = 10, x = -80, z = 110 })
    setup_done()
    M.advance(3)
    local a = M.casts("shield_of_thorns")
    expect(#a == 1 and a[1].target == "fighter", "Shield of Thorns goes to the ally in melee, got " .. tostring(a[1] and a[1].target))
    M.advance(5)
    local b = M.casts("dwellers_below")
    expect(#b == 1 and b[1].target == "block", "then The Dwellers Below on the big enemy unit, got " .. tostring(b[1] and b[1].target))
    M.advance(5)
    local c = M.casts("regrowth")
    expect(#c == 1 and c[1].target == "hurt", "Regrowth on the ally under 30%, got " .. tostring(c[1] and c[1].target))
    expect(#M.casts("awakening") == 0, "Awakening of the Wood: not alone, not attacked")
    expect(#M.ai_events("ai_add", "jade") == 0, "the game AI never gets the wizard")
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("LIFE PLAN", 1, true) and not log:find("ERROR", 1, true), "logged, no errors")
    """


@scenario
def life_wizard_awakening_only_when_alone_and_attacked():
    """
    write_config('engage_mode = "ai"')
    P.winds = 40
    local wiz = M.add_unit(P, { name = "jade", type = "wh_dlc05_emp_cha_wizard_life_0", men = 1, is_character = true, x = 0, z = 0,
        abilities = {
            { key = "wh_dlc05_spell_life_awakening_of_the_wood", mana = 6, cd = 31, dur = 1, targeted = true } } })
    local ally = M.add_unit(P, { name = "near", type = "wh_main_emp_inf_swordsmen", men = 60, x = 40, z = 0 })
    local atk = M.add_unit(E, { name = "attacker", type = "wh3_main_kho_inf_chaos_warriors_0", men = 20, x = 0, z = 60 })
    setup_done()
    M.advance(2)
    atk.z = 20
    M.advance(4)
    expect(#M.casts("awakening") == 0, "an ally within 50 m: the wizard is not isolated")
    ally.x = 200
    atk.target = wiz; atk.moving = true; atk.idle = false
    M.advance(5)
    expect(#M.casts("awakening") == 1, "alone with an enemy on him: Awakening of the Wood")
    """


@scenario
def heavens_wizard_follows_the_spell_priorities():
    """
    write_config('engage_mode = "ai"')
    P.winds = 80
    local wiz = M.add_unit(P, { name = "celestial", type = "wh_main_emp_cha_wizard_heavens_0", men = 1, is_character = true, x = 0, z = 0,
        abilities = {
            { key = "wh_main_spell_heavens_urannons_thunderbolt", mana = 6, cd = 42, dur = 4, targeted = true },
            { key = "wh_main_spell_heavens_chain_lightning", mana = 14, cd = 50, dur = 20, targeted = true },
            { key = "wh_main_spell_heavens_comet_of_casandora", mana = 13, cd = 49, dur = 7, targeted = true },
            { key = "wh_main_spell_heavens_wind_blast", mana = 5, cd = 32, dur = 2, targeted = true },
            { key = "wh_main_spell_heavens_curse_of_the_midnight_wind", mana = 8, cd = 38, dur = 25, targeted = true },
            { key = "wh_main_spell_heavens_harmonic_convergence", mana = 5, cd = 30, dur = 27, targeted = true } } })
    M.add_unit(P, { name = "front", type = "wh_main_emp_inf_swordsmen", men = 60, x = 0, z = 60 })
    M.add_unit(E, { name = "lord", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, x = 70, z = 0 })
    M.add_unit(E, { name = "armoured", type = "wh3_main_kho_inf_chaos_warriors_0", men = 60, x = -120, z = 150 })
    local tight = M.add_unit(E, { name = "tight", type = "wh3_main_kho_inf_bloodletters_0", men = 40, x = 100, z = 100 })
    tight.width = 12
    local wide = M.add_unit(E, { name = "wide", type = "wh3_main_kho_inf_bloodletters_0", men = 80, x = 100, z = 130 })
    wide.width = 40
    wide.melee = true
    M.add_unit(E, { name = "wide_mate", type = "wh3_main_kho_inf_bloodletters_0", men = 10, x = 110, z = 135 })
    setup_done()
    M.advance(3)
    local b = M.casts("chain_lightning")
    expect(#b == 1 and b[1].target == "tight", "Chain Lightning first, on the tight unit, got " .. tostring(b[1] and b[1].target))
    M.advance(5)
    local c = M.casts("comet_of_casandora")
    expect(#c == 1 and c[1].target == "wide", "then the Comet on a fighting unit, got " .. tostring(c[1] and c[1].target))
    expect(#M.casts("urannons_thunderbolt") == 0 and #M.casts("wind_blast") == 0, "Thunderbolt and Wind Blast are never cast")
    expect(#M.casts("harmonic_convergence") == 0, "Harmonic Convergence is never cast")
    expect(#M.ai_events("ai_add", "celestial") == 0, "the game AI never gets the wizard")
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("HEAVENS PLAN", 1, true) and not log:find("ERROR", 1, true), "logged, no errors")
    expect(log:find("RESULT HEAVENS chain", 1, true), "spell effect is reported")
    """


@scenario
def heavens_curse_goes_to_a_group_in_combat_and_mana_is_kept_for_better_spells():
    """
    write_config('engage_mode = "ai"')
    P.winds = 9
    local wiz = M.add_unit(P, { name = "celestial", type = "wh_main_emp_cha_wizard_heavens_0", men = 1, is_character = true, x = 0, z = 0,
        abilities = {
            { key = "wh_main_spell_heavens_chain_lightning", mana = 14, cd = 50, dur = 20, targeted = true },
            { key = "wh_main_spell_heavens_curse_of_the_midnight_wind", mana = 8, cd = 38, dur = 25, targeted = true } } })
    M.add_unit(P, { name = "front", type = "wh_main_emp_inf_swordsmen", men = 60, x = 0, z = 60, melee = true, idle = false })
    local f1 = M.add_unit(E, { name = "fight1", type = "wh3_main_kho_inf_chaos_warriors_0", men = 20, x = 0, z = 100, melee = true })
    local f2 = M.add_unit(E, { name = "fight2", type = "wh3_main_kho_inf_chaos_warriors_0", men = 20, x = 10, z = 105, melee = true })
    local tight = M.add_unit(E, { name = "tight", type = "wh3_main_kho_inf_bloodletters_0", men = 40, x = 100, z = 100 })
    tight.width = 12
    setup_done()
    M.advance(4)
    expect(#M.casts("chain_lightning") == 0, "not enough mana for Chain Lightning yet")
    expect(#M.casts("curse_of_the_midnight_wind") == 0, "the curse waits: the Winds of Magic are kept for Chain Lightning")
    P.winds = 30
    M.advance(4)
    expect(#M.casts("chain_lightning") == 1, "Chain Lightning once there is mana")
    M.advance(6)
    local a = M.casts("curse_of_the_midnight_wind")
    expect(#a == 1 and (a[1].target == "fight1" or a[1].target == "fight2"), "then the curse on enemies in combat, got " .. tostring(a[1] and a[1].target))
    """


@scenario
def comet_needs_a_target_in_a_settled_fight():
    """
    write_config('engage_mode = "ai"')
    P.winds = 80
    local wiz = M.add_unit(P, { name = "celestial", type = "wh_main_emp_cha_wizard_heavens_0", men = 1, is_character = true, x = 0, z = 0,
        abilities = { { key = "wh_main_spell_heavens_comet_of_casandora", mana = 13, cd = 49, dur = 7, targeted = true } } })
    M.add_unit(P, { name = "front", type = "wh_main_emp_inf_swordsmen", men = 60, x = 0, z = 60 })
    local big = M.add_unit(E, { name = "big", type = "wh3_main_kho_inf_chaos_warriors_0", men = 80, x = 0, z = 120 })
    local mate = M.add_unit(E, { name = "mate", type = "wh3_main_kho_inf_chaos_warriors_0", men = 20, x = 10, z = 130 })
    setup_done()
    M.advance(8)
    expect(#M.casts("comet_of_casandora") == 0, "no Comet on a still unit that is not fighting")
    big.melee = true
    M.advance(3)
    expect(#M.casts("comet_of_casandora") == 0, "no Comet on a fight that has just started")
    big.z = 145
    M.advance(3)
    expect(#M.casts("comet_of_casandora") == 0, "no Comet on a fight that moves")
    M.advance(5)
    local a = M.casts("comet_of_casandora")
    expect(#a == 1 and a[1].target == "big", "Comet once the fight has settled, got " .. tostring(a[1] and a[1].target))
    """


@scenario
def warrior_priest_charges_and_prays():
    """
    write_config('engage_mode = "ai"')
    local priest = M.add_unit(P, { name = "priest", type = "wh_main_emp_cha_warrior_priest_0", men = 1, is_character = true, x = 0, z = 0,
        abilities = {
            { key = "wh_main_spell_bound_hammer_of_sigmar", cd = 60, dur = 25 },
            { key = "wh_main_spell_bound_shield_of_faith", cd = 90, dur = 25 },
            { key = "wh_main_spell_bound_soulfire", cd = 90, dur = 7 } } })
    local front = M.add_unit(P, { name = "front", type = "wh_main_emp_inf_swordsmen", men = 60, x = 0, z = 45 })
    local foe = M.add_unit(E, { name = "foe", type = "wh3_main_kho_inf_chaos_warriors_0", men = 60, x = 0, z = 200 })
    setup_done()
    M.advance(20)
    expect(#M.casts() == 0, "nothing while nobody is fighting, got " .. #M.casts())
    front.melee = true; front.idle = false; foe.melee = true; foe.z = 47
    M.advance(3)
    expect(#M.casts("shield_of_faith") == 1, "Shield of Faith: an ally fights within 55 m")
    expect(#M.casts("hammer_of_sigmar") == 0, "no Hammer: the ally is beyond 35 m")
    expect(#M.ai_events("ai_add", "priest") >= 1, "he goes to the game AI to charge, like a melee unit")
    priest.z = 20
    M.advance(25)
    expect(#M.casts("hammer_of_sigmar") == 1, "Hammer once the ally is within 35 m")
    expect(#M.casts("soulfire") == 0, "no Soulfire before he is in melee")
    priest.z = 44; priest.melee = true; priest.idle = false
    M.advance(8)
    local sf = M.casts("soulfire")
    expect(#sf == 1 and sf[1].how == "cco", "Soulfire in melee, pressed like the HUD button")
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("PRIEST", 1, true) and not log:find("ERROR", 1, true), "logged, no errors")
    """


@scenario
def engineer_shoots_restocks_and_uses_mercurial_shot():
    """
    write_config('engage_mode = "ai"')
    local w = M.add_unit(P, { name = "engineer", type = "wh3_dlc25_emp_cha_engineer", men = 1, is_character = true, x = 0, z = 0,
        missile_range = 130, ammo = 20, speed = 3.4,
        abilities = { { key = "wh2_dlc17_hero_abilities_more_powder_generic", cd = 60, dur = 10, targeted = true },
            { key = "wh3_dlc25_character_abilities_mercurial_shot", cd = 90, targeted = true } } })
    local dry = M.add_unit(P, { name = "dry", type = "wh_main_emp_inf_handgunners", men = 90, x = 30, z = 0, missile_range = 130, ammo = 20 })
    dry.ammo = 2
    local few = M.add_unit(P, { name = "few", type = "wh_main_emp_inf_handgunners", men = 30, men0 = 90, x = -30, z = 0, missile_range = 130, ammo = 20 })
    few.ammo = 1
    local soft = M.add_unit(E, { name = "bows", type = "wh3_main_kho_inf_marauder_archers", men = 100, x = 0, z = 80, missile_range = 150, ammo = 20 })
    local hard = M.add_unit(E, { name = "quarrellers", type = "wh_main_emp_inf_handgunners", men = 90, x = 20, z = 90, missile_range = 120, ammo = 20 })
    local far = M.add_unit(E, { name = "far", type = "wh_main_emp_inf_handgunners", men = 90, x = 0, z = 400, missile_range = 120, ammo = 20 })
    setup_done()
    M.advance(30)
    local restock = M.casts("more_powder")
    expect(#restock == 1 and restock[1].target == "dry", "restocks the dry unit, not the decimated one, once")
    local shot = M.casts("mercurial")
    expect(#shot == 1 and (shot[1].target == "quarrellers" or shot[1].target == "bows"), "Mercurial Shot on a unit in range")
    local attacks = {}
    for _, x in ipairs(M.events) do if x.kind == "attack" and x.by == "engineer" then attacks[#attacks + 1] = x end end
    expect(#attacks >= 1 and attacks[#attacks].target == "quarrellers", "shoots the armoured missile unit in range, got "
        .. tostring(attacks[#attacks] and attacks[#attacks].target))
    expect(#M.ai_events("ai_add", "engineer") == 0, "never given to the game AI")
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("ABILITIES wh3_dlc25_emp_cha_engineer: ", 1, true), "abilities listed")
    expect(log:find("ENGINEER", 1, true) and not log:find("ERROR", 1, true) and not log:find("FAILED", 1, true), "no errors")
    """


@scenario
def mounted_elspeth_fights_and_uses_her_abilities():
    """
    write_config('engage_mode = "ai"')
    local w = M.add_unit(P, { name = "elspeth", type = "wh3_dlc25_emp_cha_elspeth_von_draken_warhorse", men = 1, is_character = true,
        x = 0, z = 0, speed = 7.8, magic = true,
        abilities = { { key = "wh3_dlc25_item_abilities_deaths_timekeeper", cd = 120, dur = 10, targeted = true },
            { key = "wh3_dlc25_lord_abilities_darkwalker", cd = 120, dur = 30 } } })
    local grunt = M.add_unit(E, { name = "grunt", type = "wh3_main_kho_inf_chaos_warriors_0", men = 60, x = 0, z = 45, speed = 3.0 })
    grunt.target = w
    setup_done()
    M.advance(25)
    expect(#M.ai_events("ai_add", "elspeth") == 0, "never given to the game AI")
    local charges = 0
    for _, x in ipairs(M.events) do if x.kind == "attack" and x.by == "elspeth" and x.target == "grunt" then charges = charges + 1 end end
    expect(charges >= 1, "the mod charges her")
    expect(#M.casts("timekeeper") == 0 and #M.casts("darkwalker") == 0, "nothing without a fight")
    grunt.melee = true; grunt.z = 3; w.melee = true
    M.advance(40)
    local t = M.casts("timekeeper")
    expect(#t == 1 and t[1].target == "grunt", "Timekeeper on the enemy in the fight, got " .. #t)
    expect(#M.casts("darkwalker") == 1, "Darkwalker in melee")
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("ELSPETH", 1, true) and not log:find("ERROR", 1, true) and not log:find("FAILED", 1, true), "no errors")
    """


@scenario
def idle_unit_steps_aside_from_enemy_artillery():
    """
    write_config('engage_mode = "ai"')
    local g = M.add_unit(P, { name = "guns", type = "wh_main_emp_inf_greatswords", men = 90, x = 0, z = 0, speed = 3.0 })
    local art = M.add_unit(E, { name = "cannon", type = "wh_main_emp_art_great_cannon", men = 2, x = 0, z = 150, missile_range = 200 })
    art.target = g
    setup_done()
    M.advance(25)
    local r = {}
    for _, x in ipairs(M.events) do if x.kind == "restore_move" and x.by == "guns" then r[#r + 1] = x end end
    expect(#r >= 1, "an idle unit aimed at by artillery moves")
    expect(math.abs(r[1].z - g.z) < 3 and math.abs(math.abs(r[1].x - g.x) - 25) < 1, "25 m sideways, got x " .. tostring(r[1].x))
    expect(#r == 1 or r[2].t - r[1].t >= 15, "at most once per 15 s")
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("DODGE", 1, true) and not log:find("DODGE FAILED", 1, true), "logged, no errors")
    """


@scenario
def witch_hunter_charges_lords_and_stands_or_flees():
    """
    write_config('engage_mode = "ai"')
    local w = M.add_unit(P, { name = "hunter", type = "wh_main_emp_cha_witch_hunter", men = 1, is_character = true, x = 0, z = 0,
        missile_range = 120, ammo = 20, speed = 3.4,
        abilities = { { key = "wh_main_hero_abilities_accusation", cd = 90, dur = 35, targeted = true },
            { key = "wh_main_hero_abilities_slippery", cd = 60, dur = 25 } } })
    local grunt = M.add_unit(E, { name = "grunt", type = "wh3_main_kho_inf_chaos_warriors_0", men = 60, x = 0, z = 90, speed = 3.0 })
    local lord = M.add_unit(E, { name = "lord", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, x = 0, z = 300 })
    local function orders(kind)
        local t = {}
        for _, x in ipairs(M.events) do if x.kind == kind and x.by == "hunter" then t[#t + 1] = x end end
        return t
    end
    setup_done()
    M.advance(20)
    expect(#orders("attack") == 0, "a lord at 300 m is left alone")
    lord.z = 70
    M.advance(5)
    local a = orders("attack")
    expect(#a >= 1 and a[#a].target == "lord", "runs at a lord within 75 m")
    local stops = #orders("restore_move")
    lord.z = 300; w.target = lord; w.idle = false
    M.advance(3)
    expect(#orders("restore_move") == stops + 1, "stops when the lord gets further than 75 m")
    lord.z = 70; w.idle = true; w.target = nil
    M.advance(5)
    for _, x in ipairs(a) do expect(x.target == "lord", "never attacks anything else, got " .. x.target) end
    expect(#orders("melee_mode") >= 1, "melee, not pistol")
    expect(#M.ai_events("ai_add", "hunter") == 0, "never given to the game AI")
    -- charged by a unit he cannot outrun by 25 %: he stops and stays
    local n, na = #orders("restore_move"), #orders("attack")
    grunt.z = 30; grunt.target = w; grunt.moving = true; grunt.idle = false
    M.advance(8)
    local r = orders("restore_move")
    expect(#r == n + 1 and math.abs(r[#r].z - w.z) < 1, "stays where he is, got " .. (#r - n))
    expect(#orders("attack") == na, "no new charge while he is being charged")
    -- a slow charger: he flees
    grunt._fast = 2.0; grunt.fast = 2.0; grunt.speed = 2.0
    M.advance(8)
    r = orders("restore_move")
    expect(r[#r].z < w.z - 5, "flees from a slow unit")
    grunt.z = 60; grunt.target = nil; grunt.moving = false; grunt.melee = true
    M.advance(8)
    local acc = M.casts("accusation")
    expect(#acc == 1 and acc[1].target == "grunt", "Accusation on the unit in melee")
    grunt.z = 300; lord.z = 2; lord.melee = true; w.melee = true
    M.advance(10)
    expect(#M.casts("slippery") == 1, "Slippery in melee")
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("HUNTER", 1, true) and not log:find("ERROR", 1, true) and not log:find("FAILED", 1, true), "no errors")
    """


@scenario
def cavalry_that_is_fighting_does_not_run():
    """
    write_config('engage_mode = "ai"')
    local k = M.add_unit(P, { name = "knights", type = "wh_main_emp_cav_reiksguard", x = 0, z = 0, speed = 9 })
    local near = M.add_unit(E, { name = "near", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 120, speed = 4 })
    local ch = M.add_unit(E, { name = "charger", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 100, speed = 4 })
    setup_done()
    M.advance(2)
    k.melee = true
    M.advance(2)
    k.melee = false
    ch.z = 40; ch.target = k; ch.moving = true; ch.idle = false
    M.advance(3)
    local ev
    for _, x in ipairs(M.events) do if x.kind == "restore_move" and x.by == "knights" then ev = x end end
    expect(ev == nil, "a unit that was fighting a moment ago does not run from a charge")
    ch.z = 8
    k.melee = false
    M.advance(12)
    for _, x in ipairs(M.events) do if x.kind == "restore_move" and x.by == "knights" then ev = x end end
    expect(ev == nil, "no run when an enemy is already on top of it")
    """


@scenario
def mounted_wizard_runs_from_a_charge_only_when_faster():
    """
    write_config('engage_mode = "ai"')
    local fast = M.add_unit(P, { name = "horse_wizard", type = "wh2_pro07_emp_cha_wizard_death_1", men = 1, is_character = true, magic = true, x = 0, z = 0, speed = 9 })
    local slow = M.add_unit(P, { name = "slow_wizard", type = "wh2_pro07_emp_cha_wizard_death_1", men = 1, is_character = true, magic = true, x = 300, z = 0, speed = 3 })
    local e1 = M.add_unit(E, { name = "charger", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 45, speed = 5 })
    local e2 = M.add_unit(E, { name = "charger2", type = "wh3_main_kho_inf_chaos_warriors_0", x = 300, z = 45, speed = 5 })
    setup_done()
    e1.target = fast; e1.moving = true; e1.idle = false
    e2.target = slow; e2.moving = true; e2.idle = false
    M.advance(2)
    local fast_ev, slow_ev
    for _, x in ipairs(M.events) do
        if x.kind == "restore_move" and x.by == "horse_wizard" then fast_ev = x end
        if x.kind == "restore_move" and x.by == "slow_wizard" then slow_ev = x end
    end
    expect(fast_ev and fast_ev.z < -30, "the faster mounted wizard runs from the charge, got " .. tostring(fast_ev and fast_ev.z))
    expect(slow_ev == nil, "a wizard that cannot outrun the charger stays and casts")
    """


@scenario
def death_wizard_uses_soulblight_and_doom_and_keeps_mana_for_bjuna():
    """
    write_config('engage_mode = "ai"')
    P.winds = 30
    local wiz = M.add_unit(P, { name = "wizard", type = "wh2_pro07_emp_cha_wizard_death_0", men = 1, is_character = true, x = 0, z = 0,
        abilities = {
            { key = "wh_main_spell_death_spirit_leech", mana = 8, cd = 32, dur = 13, targeted = true },
            { key = "wh_main_spell_death_the_fate_of_bjuna", mana = 22, cd = 52, dur = 18, targeted = true },
            { key = "wh_main_spell_death_soulblight", mana = 7, cd = 45, dur = 20, targeted = true },
            { key = "wh_main_spell_death_doom_and_darkness", mana = 5, cd = 43, dur = 36, targeted = true } } })
    M.add_unit(E, { name = "tough", type = "wh3_main_kho_inf_chaos_warriors_0", men = 60, x = 0, z = 70, melee = true })
    local weak = M.add_unit(E, { name = "weak", type = "wh3_main_kho_inf_bloodletters_0", men = 10, x = 40, z = 40 })
    weak.wavering = true
    M.add_unit(P, { name = "front", type = "wh_main_emp_inf_swordsmen", x = 0, z = 65, melee = true, idle = false })
    setup_done()
    M.advance(3)
    expect(#M.casts("fate_of_bjuna") == 1, "Fate of Bjuna first when there is mana and a big unit")
    expect(#M.casts("soulblight") == 0, "mana is kept: 30 - 22 leaves 8, Soulblight (7) waits for the next turn")
    M.advance(6)
    expect(#M.casts("soulblight") == 1, "Soulblight goes to the melee unit once Bjuna is on cooldown")
    M.advance(6)
    expect(#M.casts("doom_and_darkness") == 1 or P.winds < 5, "Doom & Darkness on the wavering unit when mana allows")
    """


@scenario
def cast_failure_does_not_stop_idle_units():
    """
    local kf = M.add_unit(P, { name = "karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, x = 0, z = 0, idle = false,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 40 })
    local sw = M.add_unit(P, { name = "swordsmen", type = "wh_main_emp_inf_swordsmen", x = 40, z = 0 })
    setup_done()
    M.advance(1)
    proactive_command_cast.state.catalog = nil     -- break the casting script on purpose
    proactive_command_cast.state.ab = nil
    M.advance(8)
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("ERROR in cast", 1, true), "the casting script reports its error")
    expect(#M.attacks("swordsmen") + #M.ai_events("ai_add", "swordsmen") >= 1, "idle units keep moving")
    expect(not log:find("ERROR in tick", 1, true), "the main script is not affected")
    """


@scenario
def cast_dev_mode_loose_copy():
    """
    local src = io.open(CAST_PATH):read("*a")
    local dev = src:gsub('local VERSION = "[^"]+"', 'local VERSION = "9.9.9-cast-dev"', 1)
    local f = io.open("pc_cast_dev_copy.lua", "w"); f:write(dev); f:close()
    write_config('dev_cast_script_path = "pc_cast_dev_copy.lua"')
    M.add_unit(P, { name = "karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, x = 0, z = 0, idle = false, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 5, melee = true })
    setup_done()
    M.advance(4)
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("9.9.9-cast-dev", 1, true), "the development copy of the casting script ran")
    expect(#M.ai_events("ai_add", "karl") == 1, "and works")
    """


@scenario
def cast_in_multiplayer_own_army_only():
    """
    M.multiplayer = true
    local friend_army = M.add_army(player, { player = true, winds = 30, reserve = 0 })
    M.local_army = 1
    M.add_unit(P, { name = "karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, x = 0, z = 0, idle = false, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    M.add_unit(friend_army, { name = "friends_karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, x = -40, z = 0, idle = false, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 5, melee = true })
    setup_done()
    M.advance(4)
    expect(#M.ai_events("ai_add", "karl") == 1, "auto-cast hands my own lord to the game AI in multiplayer")
    expect(#M.ai_events("ai_add", "friends_karl") == 0, "never hands the other player's lord over")
    local log = io.open("proactive_command_log.txt"):read("*a")
    expect(log:find("multiplayer battle: auto-cast on", 1, true), "the log says multiplayer auto-cast is on")
    """


@scenario
def cast_multiplayer_second_player():
    """
    M.multiplayer = true
    local host_army = P
    local my_army = M.add_army(player, { player = true, winds = 30, reserve = 0 })
    M.local_army = 2
    M.add_unit(host_army, { name = "host_karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, x = -40, z = 0, idle = false, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    M.add_unit(my_army, { name = "my_karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, x = 0, z = 0, idle = false, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 5, melee = true })
    setup_done()
    M.advance(4)
    expect(#M.ai_events("ai_add", "my_karl") == 1, "the second player's copy casts for its own lord")
    expect(#M.ai_events("ai_add", "host_karl") == 0, "and leaves the host's lord alone")
    """


@scenario
def cast_multiplayer_switched_off():
    """
    M.multiplayer = true
    write_config("allow_in_multiplayer = false")
    M.add_unit(P, { name = "karl", type = "wh_main_emp_cha_karl_franz_0", men = 1, is_character = true, x = 0, z = 0, idle = false, melee = true,
        abilities = { { key = "wh_main_weapon_abilities_sword_of_anti_heroes", cd = 90, dur = 40 } } })
    M.add_unit(E, { name = "warriors", type = "wh3_main_kho_inf_chaos_warriors_0", x = 0, z = 5, melee = true })
    setup_done()
    M.advance(5)
    expect(#M.ai_events("ai_add", "karl") == 0, "auto-cast stays off when allow_in_multiplayer = false")
    """


def run(name, body, verbose):
    lua = lua51.LuaRuntime(unpack_returned_tuples=True)
    workdir = tempfile.mkdtemp(prefix="pc_")
    os.chdir(workdir)  # the mod writes its log relative to the working directory
    lua.execute('package.preload["pc_catalog"] = function() return dofile(%r) end' % CATALOG)
    lua.execute("dofile(%r)" % os.path.join(HERE, "mock_battle.lua"))
    # The game's Lua sandbox lacks some standard pieces; make the mock match so the tests
    # catch scripts that rely on them (math.huge was nil in the real game and crashed the
    # first tick after contact; debug.traceback corrupted the game's script log clock).
    lua.execute("math.huge = nil; if debug then debug.traceback = nil end")
    lua.execute("function dofile_mod() dofile(%r) end" % MOD)
    lua.execute("function dofile_cast() dofile(%r) end" % CAST)
    lua.execute("CATALOG_PATH = %r" % CATALOG)
    lua.execute("MOD_PATH = %r" % MOD)
    lua.execute("CAST_PATH = %r" % CAST)
    lua.execute(COMMON)
    lua.execute("write_config()")
    try:
        lua.execute(body)
        status = "PASS"
        err = None
    except Exception as ex:  # lupa.LuaError
        status = "FAIL"
        err = str(ex)
    logf = os.path.join(workdir, "proactive_command_log.txt")
    log = open(logf).read() if os.path.exists(logf) else ""
    print("%-26s %s" % (name, status))
    if err:
        print("   " + err.replace("\n", "\n   "))
    if verbose or err:
        print("   --- log ---")
        print("   " + log.strip().replace("\n", "\n   "))
    return status == "PASS"


def main():
    verbose = "-v" in sys.argv
    only = [a for a in sys.argv[1:] if not a.startswith("-")]
    ok = True
    for name, body in SCENARIOS.items():
        if only and name not in only:
            continue
        ok = run(name, body, verbose) and ok
    print("ALL PASSED" if ok else "SOME FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
